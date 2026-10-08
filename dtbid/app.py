"""Flask application for the RK3326 device identification service."""

import os
import threading
from collections import OrderedDict

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for

from . import config
from .catalog import build_catalog, load_catalog
from .dtsformat import highlight_dts
from .fingerprint import InvalidDtb
from .matching import identify
from .pretty import read_dts, read_meta, render_dts
from .store import Store, UploadTooLarge
from .treecompare import parse_tree
from .vendorrefs import VendorRefError, family_devices, load_manifest, resolve_device


def _catalog():
    try:
        return load_catalog()
    except (FileNotFoundError, ValueError):
        return build_catalog()


def _manifest_families():
    try:
        return {family["id"]: family for family in load_manifest()}
    except VendorRefError:
        return {}


def _download_name(path):
    base = os.path.basename(path)
    if "__" in base:
        base = base.split("__", 1)[1]
    return base


def _catalog_signature(catalog):
    """Signature that changes when the catalog or reference manifest changes."""
    parts = []
    for path in (config.CATALOG_FILE, config.VENDOR_REFS_MANIFEST):
        try:
            stat = os.stat(path)
        except OSError:
            parts.append(None)
        else:
            parts.append((stat.st_mtime_ns, stat.st_size))
    if all(part is None for part in parts):
        return id(catalog)
    return tuple(parts)


class _ResultCache:
    """Bounded cache of built results keyed by content identity."""

    def __init__(self, maxsize=256):
        self.maxsize = maxsize
        self._items = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key, signature):
        with self._lock:
            item = self._items.get(key)
            if item is None or item[0] != signature:
                return None
            self._items.move_to_end(key)
            return item[1]

    def put(self, key, signature, value):
        with self._lock:
            self._items[key] = (signature, value)
            self._items.move_to_end(key)
            while len(self._items) > self.maxsize:
                self._items.popitem(last=False)


def create_app(store=None, catalog=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(config.ROOT, "templates"),
        static_folder=os.path.join(config.ROOT, "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES
    app.store = store or Store()
    app.catalog = catalog or _catalog()
    result_cache = _ResultCache()

    def _result(md5):
        signature = (app.store.generation, _catalog_signature(app.catalog))
        cached = result_cache.get(md5, signature)
        if cached is not None:
            return cached
        entry = app.store.get(md5)
        if entry is None:
            return None
        data = app.store.load(md5)
        if data is None:
            return None
        query_tree = parse_tree(data)
        result = identify(
            query_tree,
            entry["fingerprint"],
            app.catalog,
            corpus_index=app.store.feature_index(),
            top_n=5,
        )
        # Offer each ranked family's reference and variant DTBs for diffing.
        families = _manifest_families()
        for item in result["families"]:
            family = families.get(item["id"])
            item["devices"] = family_devices(family) if family else []
        # Enrich neighbors with their stored filename when they carry no labels.
        for neighbor in result["neighbors"]:
            if not neighbor.get("dtb"):
                stored = app.store.get(neighbor["md5"])
                neighbor["dtb"] = stored["filename"] if stored else None
        value = (entry, result)
        result_cache.put(md5, signature, value)
        return value

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            stats=app.catalog.get("stats", {}),
            error=None,
            current_filename=None,
        )

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "stored": app.store.count()})

    @app.post("/identify")
    def identify_upload():
        upload = request.files.get("dtb")
        if upload is None or not upload.filename:
            return (
                render_template(
                    "index.html",
                    stats=app.catalog.get("stats", {}),
                    error="Please choose a DTB file to upload.",
                    current_filename=None,
                ),
                400,
            )
        data = upload.read()
        try:
            entry = app.store.store(data, os.path.basename(upload.filename))
        except UploadTooLarge:
            return (
                render_template(
                    "index.html",
                    stats=app.catalog.get("stats", {}),
                    error="That file is too large to be a device tree blob.",
                    current_filename=os.path.basename(upload.filename),
                ),
                413,
            )
        except InvalidDtb:
            return (
                render_template(
                    "index.html",
                    stats=app.catalog.get("stats", {}),
                    error="That file is not a valid device tree blob.",
                    current_filename=os.path.basename(upload.filename),
                ),
                400,
            )
        return redirect(
            url_for("result", md5=entry["md5"], name=os.path.basename(upload.filename))
        )

    @app.get("/r/<md5>")
    def result(md5):
        built = _result(md5)
        if built is None:
            abort(404)
        entry, result = built
        requested_name = request.args.get("name", "").strip()
        return render_template(
            "result.html",
            entry=entry,
            result=result,
            current_filename=requested_name or entry["filename"],
        )

    @app.get("/r/<md5>/dts")
    def result_dts(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        dtb_path = os.path.join(app.store.dtb_dir, md5 + ".dtb")
        render_dts(md5, dtb_path)
        text = read_dts(md5)
        if text is None:
            return ("Readable DTS is not available for this file.", 503, {"content-type": "text/plain"})
        return (text, 200, {"content-type": "text/plain; charset=utf-8"})

    @app.get("/r/<md5>/dts.json")
    def result_dts_json(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        dtb_path = os.path.join(app.store.dtb_dir, md5 + ".dtb")
        if render_dts(md5, dtb_path) is None:
            return jsonify({"error": "unavailable"}), 503
        text = read_dts(md5)
        return jsonify({"text": text, "html": highlight_dts(text), "meta": read_meta(md5)})

    def _family_device(family_id):
        family = _manifest_families().get(family_id)
        if family is None:
            abort(404)
        path = resolve_device(family, request.args.get("device"))
        if path is None or not os.path.exists(path):
            abort(404)
        return family, path

    @app.get("/r/<md5>/diff.json")
    def result_diff(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        family_id = request.args.get("family")
        family = _manifest_families().get(family_id)
        if family is None:
            abort(404)

        dtb_path = os.path.join(app.store.dtb_dir, md5 + ".dtb")
        if render_dts(md5, dtb_path) is None:
            return jsonify({"error": "unavailable"}), 503
        right_text = read_dts(md5)

        reference_path = resolve_device(family, request.args.get("device"))
        if reference_path is None:
            abort(404)
        try:
            with open(reference_path, "rb") as handle:
                reference_md5 = Store.md5_of(handle.read())
        except OSError:
            return jsonify({"error": "unavailable"}), 503
        if render_dts(reference_md5, reference_path) is None:
            return jsonify({"error": "unavailable"}), 503
        left_text = read_dts(reference_md5)

        devices = family_devices(family)
        selected = next((d for d in devices if d["path"] == reference_path), None)
        label = selected["display_name"] if selected else family["names"][0]

        return jsonify(
            {
                "left": {
                    "label": label,
                    "path": os.path.basename(reference_path),
                    "text": left_text,
                },
                "right": {
                    "label": request.args.get("name", "").strip() or entry["filename"],
                    "text": right_text,
                },
            }
        )

    @app.get("/family/<family_id>/dtb")
    def family_dtb(family_id):
        _, path = _family_device(family_id)
        return send_file(
            path,
            as_attachment=True,
            download_name=_download_name(path),
            mimetype="application/octet-stream",
        )

    @app.get("/family/<family_id>/dts")
    def family_dts(family_id):
        _, path = _family_device(family_id)
        try:
            with open(path, "rb") as handle:
                reference_md5 = Store.md5_of(handle.read())
        except OSError:
            abort(404)
        if render_dts(reference_md5, path) is None:
            return (
                "Readable DTS is not available for this reference.",
                503,
                {"content-type": "text/plain"},
            )
        text = read_dts(reference_md5)
        name = os.path.splitext(_download_name(path))[0] + ".dts"
        return (
            text,
            200,
            {
                "content-type": "text/plain; charset=utf-8",
                "content-disposition": f'attachment; filename="{name}"',
            },
        )

    return app


def main():
    app = create_app()
    app.run(host="0.0.0.0", port=8000, debug=False)


if __name__ == "__main__":
    main()

"""Flask application for the RK3326 device identification service."""

import os

from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

from . import config
from .catalog import build_catalog, load_catalog
from .dtsformat import highlight_dts
from .fingerprint import InvalidDtb
from .matching import identify
from .pretty import read_dts, read_meta, render_dts
from .store import Store, UploadTooLarge
from .treecompare import parse_tree
from .vendorrefs import load_manifest


def _catalog():
    try:
        return load_catalog()
    except (FileNotFoundError, ValueError):
        return build_catalog()


def create_app(store=None, catalog=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(config.ROOT, "templates"),
        static_folder=os.path.join(config.ROOT, "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES
    app.store = store or Store()
    app.catalog = catalog or _catalog()

    def _result(md5):
        entry = app.store.get(md5)
        if entry is None:
            return None
        data = app.store.load(md5)
        if data is None:
            return None
        query_tree = parse_tree(data)
        corpus_features = app.store.all_feature_sets()
        result = identify(
            query_tree,
            entry["fingerprint"],
            app.catalog,
            corpus_features=corpus_features,
            top_n=5,
        )
        # Enrich neighbors with their stored filename when they carry no labels.
        for neighbor in result["neighbors"]:
            if not neighbor.get("dtb"):
                stored = app.store.get(neighbor["md5"])
                neighbor["dtb"] = stored["filename"] if stored else None
        return entry, result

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
        return redirect(url_for("result", md5=entry["md5"]))

    @app.get("/r/<md5>")
    def result(md5):
        built = _result(md5)
        if built is None:
            abort(404)
        entry, result = built
        return render_template(
            "result.html",
            entry=entry,
            result=result,
            current_filename=entry["filename"],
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

    @app.get("/r/<md5>/diff.json")
    def result_diff(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        family_id = request.args.get("family")
        family = next((f for f in load_manifest() if f["id"] == family_id), None)
        if family is None:
            abort(404)

        dtb_path = os.path.join(app.store.dtb_dir, md5 + ".dtb")
        if render_dts(md5, dtb_path) is None:
            return jsonify({"error": "unavailable"}), 503
        right_text = read_dts(md5)

        reference_path = family["reference"]
        try:
            with open(reference_path, "rb") as handle:
                reference_md5 = Store.md5_of(handle.read())
        except OSError:
            return jsonify({"error": "unavailable"}), 503
        if render_dts(reference_md5, reference_path) is None:
            return jsonify({"error": "unavailable"}), 503
        left_text = read_dts(reference_md5)

        return jsonify(
            {
                "left": {
                    "label": family["names"][0],
                    "path": os.path.basename(reference_path),
                    "text": left_text,
                },
                "right": {"label": entry["filename"], "text": right_text},
            }
        )

    return app


def main():
    app = create_app()
    app.run(host="0.0.0.0", port=8000, debug=False)


if __name__ == "__main__":
    main()

"""Flask application for the RK3326 device identification service."""

import hashlib
import os
import re
import uuid

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from . import config, kb, knowledge, overlay, results
from .catalog import build_catalog
from .dtsformat import highlight_dts
from .fingerprint import InvalidDtb
from .matching import identify, neighbors
from .pretty import base_report, read_dts, read_meta, render_dts
from .signatures import cached_build_key
from .store import Store, UploadTooLarge
from .treecompare import canonical_tokens, parse_tree
from .vendorrefs import VendorRefError, family_devices, resolve_device

_SESSION_COOKIE = "dtbid_session"
_SESSION_RE = re.compile(r"^[0-9a-f]{32}$")

# Wiki pages that document installing a `mipi-panel.dtbo`; families without an
# entry fall back to the generic install page.
_OVERLAY_WIKI_URLS = {
    "r36s": "https://rocknix.org/devices/unbranded/game-console-r35s-r36s/",
    "eeclone": "https://rocknix.org/devices/unbranded/EE-clones/",
}
_OVERLAY_WIKI_FALLBACK = "https://rocknix.org/play/install/"


def _overlay_wiki_url(family_id):
    """Wiki install page for the matched family, or the generic install page."""
    return _OVERLAY_WIKI_URLS.get(family_id, _OVERLAY_WIKI_FALLBACK)


def _load_catalogs():
    """Every SoC's generated catalog, falling back to a fresh rk3326 build."""
    try:
        catalogs = kb.all_catalogs()
    except (OSError, ValueError):
        catalogs = {}
    if not catalogs:
        try:
            catalogs = {"rk3326": build_catalog("rk3326")}
        except (OSError, ValueError):
            catalogs = {}
    return catalogs


def _manifest_families():
    try:
        return {family["key"]: family for family in kb.all_families()}
    except (OSError, ValueError, VendorRefError):
        return {}


def _download_name(path):
    base = os.path.basename(path)
    if "__" in base:
        base = base.split("__", 1)[1]
    return base


def _relative_to_page(target):
    """Rewrite an app-absolute URL (leading ``/``) relative to the current page.

    The service can then sit behind an nginx location with any prefix without
    knowing that prefix: the browser resolves the returned path against the
    current URL instead of the server root.
    """
    base = request.path
    if not base.endswith("/"):
        base = base.rsplit("/", 1)[0] + "/"
    depth = sum(1 for segment in base.split("/") if segment)
    return ("../" * depth + target.lstrip("/")) or "./"


def _relative_url(endpoint, **values):
    """Template ``url_for`` that emits page-relative URLs.

    External URLs (and ``//`` scheme-relative ones) are returned unchanged.
    """
    target = url_for(endpoint, **values)
    if "://" in target or target.startswith("//"):
        return target
    return _relative_to_page(target)


def create_app(store=None, catalog=None, catalogs=None, results_dir=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(config.ROOT, "templates"),
        static_folder=os.path.join(config.ROOT, "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES
    app.add_template_global(_relative_url, "url_for")
    app.store = store or Store()
    if catalogs is not None:
        app.catalogs = dict(catalogs)
    elif catalog is not None:
        app.catalogs = {catalog.get("soc") or "rk3326": catalog}
    else:
        app.catalogs = _load_catalogs()
    app.catalog = catalog if catalog is not None else kb.merge_catalogs(app.catalogs)
    app.results_dir = results_dir or config.RESULTS_DIR
    result_cache = results.ResultCache(app.results_dir)

    def _query_soc(entry):
        return ((entry.get("fingerprint") or {}).get("root") or {}).get("soc")

    def _query_group(entry):
        return kb.group(_query_soc(entry))

    def _query_families(unit):
        if unit and unit in app.catalogs:
            try:
                return kb.families(unit)
            except (OSError, ValueError, VendorRefError):
                return []
        try:
            return kb.all_families()
        except (OSError, ValueError, VendorRefError):
            return []

    def _live_neighbors(query_features, catalog):
        """Recompute the store-dependent neighbor set and enrich stored names."""
        ranked = neighbors(
            query_features,
            catalog,
            corpus_index=app.store.feature_index(),
            top_n=5,
        )
        for item in ranked:
            if not item.get("dtb"):
                stored = app.store.get(item["md5"])
                item["dtb"] = stored["filename"] if stored else None
        return ranked

    def _result(md5):
        entry = app.store.get(md5)
        if entry is None:
            return None
        data = app.store.load(md5)
        if data is None:
            return None
        unit = _query_group(entry)
        catalog = app.catalogs.get(unit) or app.catalog
        families = _query_families(unit)
        key = results.result_key(md5, catalog, cached_build_key(families))
        store_revision = app.store.count()

        record = result_cache.load(md5, key)
        if record is not None and isinstance(record.get("result"), dict):
            result = record["result"]
            if record.get("store_revision") != store_revision:
                result["neighbors"] = _live_neighbors(
                    set(record.get("query_features") or []), catalog
                )
                record["store_revision"] = store_revision
                result_cache.save(md5, key, record)
            return entry, result

        query_tree = parse_tree(data)
        result = identify(
            query_tree,
            entry["fingerprint"],
            catalog,
            families=families,
            top_n=5,
        )
        # Offer each ranked family's reference and variant DTBs for diffing.
        family_map = {family["key"]: family for family in families}
        for item in result["families"]:
            family = family_map.get(item.get("key"))
            item["devices"] = family_devices(family) if family else []
        query_features = canonical_tokens(query_tree)
        result["neighbors"] = _live_neighbors(set(query_features), catalog)
        result_cache.save(
            md5,
            key,
            {
                "store_revision": store_revision,
                "result": result,
                "query_features": sorted(query_features),
            },
        )
        return entry, result

    def _family_id(md5):
        built = _result(md5)
        if not built:
            return "-"
        return ((built[1].get("family") or {}).get("id")) or "-"

    def _known(md5):
        try:
            families = kb.all_families()
        except (OSError, ValueError, VendorRefError):
            families = []
        return knowledge.is_known(md5, catalog=app.catalog, families=families)

    def _overlay_context(md5, result):
        family_id = (result.get("family") or {}).get("id")
        defaults = overlay.default_features(family_id)
        return {
            "overlay_known": _known(md5),
            "overlay_features": overlay.offered_features(family_id),
            "overlay_feature_labels": overlay.FEATURE_LABELS,
            "overlay_defaults": sorted(defaults),
            "overlay_symptoms": overlay.SYMPTOMS,
            "overlay_wiki_url": _overlay_wiki_url(family_id),
        }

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
        response = redirect(
            _relative_to_page(
                url_for("result", md5=entry["md5"], name=os.path.basename(upload.filename))
            )
        )
        response.set_cookie(_SESSION_COOKIE, uuid.uuid4().hex, httponly=True, samesite="Lax")
        return response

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
            **_overlay_context(md5, result),
        )

    def _dtb_path(md5):
        return os.path.join(app.store.dtb_dir, md5 + ".dtb")

    def _reject_unknown_base(md5, base_id):
        if base_id is None:
            return
        report = base_report(_dtb_path(md5))
        known = {candidate["id"] for candidate in report["candidates"]} if report else set()
        if base_id not in known:
            abort(404)

    @app.get("/r/<md5>/bases.json")
    def result_bases(md5):
        if app.store.get(md5) is None:
            abort(404)
        report = base_report(_dtb_path(md5))
        if report is None:
            return jsonify({"candidates": [], "selected": None, "flat": True})
        return jsonify(report)

    @app.get("/r/<md5>/dts")
    def result_dts(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        base_id = request.args.get("base") or None
        _reject_unknown_base(md5, base_id)
        render_dts(md5, _dtb_path(md5), base_id=base_id)
        text = read_dts(md5, base_id=base_id)
        if text is None:
            return ("Readable DTS is not available for this file.", 503, {"content-type": "text/plain"})
        return (text, 200, {"content-type": "text/plain; charset=utf-8"})

    @app.get("/r/<md5>/dts.json")
    def result_dts_json(md5):
        entry = app.store.get(md5)
        if entry is None:
            abort(404)
        base_id = request.args.get("base") or None
        _reject_unknown_base(md5, base_id)
        if render_dts(md5, _dtb_path(md5), base_id=base_id) is None:
            return jsonify({"error": "unavailable"}), 503
        text = read_dts(md5, base_id=base_id)
        return jsonify(
            {
                "text": text,
                "html": highlight_dts(text),
                "meta": read_meta(md5, base_id=base_id),
            }
        )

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

    @app.post("/r/<md5>/label")
    def result_label(md5):
        if app.store.get(md5) is None:
            abort(404)
        name = (request.form.get("device") or request.form.get("name") or "").strip()
        if not name:
            return jsonify({"error": "a device name is required"}), 400
        knowledge.write_label(md5, name)
        return jsonify({"ok": True, "name": name})

    @app.get("/r/<md5>/overlay.dtbo")
    def result_overlay(md5):
        if app.store.get(md5) is None:
            abort(404)
        session = request.cookies.get(_SESSION_COOKIE, "")
        if not _SESSION_RE.match(session):
            return ("A session cookie is required.", 403, {"content-type": "text/plain"})
        try:
            features = overlay.normalize_features(
                [part for part in request.args.get("features", "").split(",") if part.strip()]
            )
        except ValueError as exc:
            return (str(exc), 400, {"content-type": "text/plain"})
        if not features <= set(overlay.offered_features(_family_id(md5))):
            return ("Feature not available for this device.", 400, {"content-type": "text/plain"})
        flags = [
            flag
            for flag in (part.strip() for part in request.args.get("opts", "").split(","))
            if flag in overlay.FLAGS
        ]
        data = app.store.load(md5)
        if data is None:
            abort(404)

        cache_key = hashlib.md5(
            "|".join([md5, ",".join(sorted(features)), ",".join(sorted(flags))]).encode()
        ).hexdigest()
        cache_path = os.path.join(config.OVERLAY_CACHE_DIR, cache_key + ".dtbo")
        cached = False
        try:
            with open(cache_path, "rb") as handle:
                dtbo = handle.read()
            cached = True
        except OSError:
            try:
                dtbo = overlay.make_dtbo(data, flags, features)
            except Exception as exc:
                app.logger.info(
                    "dtbo session=%s md5=%s family=%s features=%s opts=%s result=fail error=%s",
                    session,
                    md5,
                    _family_id(md5),
                    ",".join(sorted(features)),
                    ",".join(flags),
                    exc,
                )
                return ("Overlay generation failed for this DTB.", 422, {"content-type": "text/plain"})
            os.makedirs(config.OVERLAY_CACHE_DIR, exist_ok=True)
            with open(cache_path, "wb") as handle:
                handle.write(dtbo)

        app.logger.info(
            "dtbo session=%s md5=%s family=%s features=%s opts=%s result=ok cached=%s",
            session,
            md5,
            _family_id(md5),
            ",".join(sorted(features)),
            ",".join(flags),
            cached,
        )
        return (
            dtbo,
            200,
            {
                "content-type": "application/octet-stream",
                "content-disposition": 'attachment; filename="mipi-panel.dtbo"',
            },
        )

    return app


def main():
    from . import signatures

    for unit in kb.groups():
        signatures.load_or_build(kb.families(unit))
    app = create_app()
    app.run(host="0.0.0.0", port=8000, debug=False)


if __name__ == "__main__":
    main()

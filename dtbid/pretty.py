"""Render a human-readable, reference-resolved DTS for an uploaded DTB.

When the DTB matches a registered base, common SoC content is replaced by the
base's ``#include`` directives and only the board delta is emitted. Otherwise
the full tree is rendered flat. Parsing and dereferencing are in-process using
the modules absorbed from ``dtspretty``.
"""

import hashlib
import json
import os

import yaml

from . import config
from .dtbtree import parse_tree
from .dts import (
    dereference_phandles,
    fdt_to_dict,
    generate_restored_dts,
    load_yaml_rules,
)
from .dtsdelta import registry_revision, render_delta, select_base
from .dtsformat import wrap_dts
from .fdt_compat import load_dtb_bytes

# Bump when the rendered text format changes, to invalidate cached renders.
RENDER_VERSION = 6


def _rules_paths(path):
    """Return the rules file plus every ``$extends`` base it pulls in."""
    paths = [path]
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
    except (OSError, ValueError):
        return paths
    for entry in data.get("$extends", []) or []:
        paths.extend(_rules_paths(os.path.join(os.path.dirname(path), entry)))
    return paths


def rules_revision():
    """A stable fingerprint of the dereferencing rules, for cache keys."""
    digest = hashlib.md5()
    for path in sorted(set(_rules_paths(config.RULES_FILE))):
        try:
            with open(path, "rb") as handle:
                digest.update(handle.read())
        except OSError:
            pass
    return digest.hexdigest()[:12]


def _dts_path(md5):
    return os.path.join(config.DTS_DIR, md5 + ".dts")


def _meta_path(md5):
    return os.path.join(config.DTS_DIR, md5 + ".meta.json")


def render_restored_dts(dtb_path):
    """Return a flat, reference-resolved DTS string for a DTB, or None."""
    if not os.path.exists(dtb_path):
        return None
    try:
        with open(dtb_path, "rb") as handle:
            dt = load_dtb_bytes(handle.read())
        dts, path_to_symbol, phandle_to_path = fdt_to_dict(dt)
        rules = load_yaml_rules(config.RULES_FILE)
        restored = dereference_phandles(dts, phandle_to_path, path_to_symbol, rules)
        return wrap_dts(generate_restored_dts(restored, path_to_symbol))
    except Exception:
        return None


def build_readable(dtb_path, registry=None):
    """Return ``(text, meta)`` for a DTB, or ``(None, None)`` on failure."""
    try:
        with open(dtb_path, "rb") as handle:
            data = handle.read()
        query = parse_tree(data)
    except Exception:
        return None, None

    revision = registry_revision(registry)
    selected = select_base(query, registry)
    if selected is not None:
        text = wrap_dts(
            render_delta(
                query,
                selected["entry"],
                selected["tree"],
                candidates=selected.get("candidates"),
            )
        )
        meta = {
            "flat": False,
            "base_id": selected["entry"]["id"],
            "soc": selected["entry"]["soc"],
            "channel": selected["entry"]["channel"],
            "branch": selected["entry"]["revision"],
            "includes": list(selected["entry"]["includes"]),
            "score": round(selected["score"], 4),
            "revision": revision,
            "rules": rules_revision(),
            "renderer": RENDER_VERSION,
        }
        return text, meta

    text = render_restored_dts(dtb_path)
    if not text:
        return None, None
    meta = {
        "flat": True,
        "base_id": None,
        "soc": None,
        "channel": None,
        "branch": None,
        "includes": [],
        "score": None,
        "revision": revision,
        "rules": rules_revision(),
        "renderer": RENDER_VERSION,
    }
    return text, meta


def _cache_current(md5):
    path = _meta_path(md5)
    if not os.path.exists(path):
        return False
    try:
        with open(path, encoding="utf-8") as handle:
            meta = json.load(handle)
    except (OSError, ValueError):
        return False
    return (
        meta.get("revision") == registry_revision(None)
        and meta.get("rules") == rules_revision()
        and meta.get("renderer") == RENDER_VERSION
    )


def render_dts(md5, dtb_path, force=False):
    """Return the path to a cached readable DTS for a DTB, or None on failure."""
    output = _dts_path(md5)
    if os.path.exists(output) and not force and _cache_current(md5):
        return output

    text, meta = build_readable(dtb_path)
    if not text:
        return None

    os.makedirs(config.DTS_DIR, exist_ok=True)
    with open(output, "w", encoding="utf-8") as handle:
        handle.write(text)
    with open(_meta_path(md5), "w", encoding="utf-8") as handle:
        json.dump(meta, handle)
    return output


def read_dts(md5):
    path = _dts_path(md5)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def read_meta(md5):
    path = _meta_path(md5)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)

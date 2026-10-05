"""Vendor reference families: the committed manifest and its resolution.

A reference family pairs a reference vendor DTB with variant DTBs, descriptive
names, and an explicit ``mainline_target``. The manifest is the source of truth
(see design.md); clustering only proposes families.
"""

import json
import os

from . import config
from .treecompare import parse_tree

__all__ = [
    "VendorRefError",
    "family_trees",
    "load_manifest",
    "validate_targets",
]

_REQUIRED_FAMILY = ("id", "names", "reference", "mainline_target")
_TREE_CACHE = {}


class VendorRefError(ValueError):
    """Raised when the vendor reference manifest is malformed."""


def _resolve(base_dir, path):
    if os.path.isabs(path):
        return path
    for candidate in (os.path.join(base_dir, path), os.path.join(config.ROOT, path)):
        if os.path.exists(candidate):
            return candidate
    return os.path.join(config.ROOT, path)


def _require_path(path, kind):
    if not os.path.exists(path):
        raise VendorRefError(f"{kind} DTB not found: {path}")
    return path


def _parse_family(entry, base_dir):
    if not isinstance(entry, dict):
        raise VendorRefError("family entry must be a mapping")
    missing = [key for key in _REQUIRED_FAMILY if not entry.get(key)]
    if missing:
        raise VendorRefError(f"family entry missing keys: {', '.join(missing)}")
    names = entry["names"]
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        raise VendorRefError("family 'names' must be a non-empty list of strings")
    variants = entry.get("variants") or []
    if not isinstance(variants, list):
        raise VendorRefError("family 'variants' must be a list")
    reference = _require_path(_resolve(base_dir, entry["reference"]), "reference")
    resolved_variants = [
        _require_path(_resolve(base_dir, variant), "variant") for variant in variants
    ]
    return {
        "id": entry["id"],
        "names": list(names),
        "reference": reference,
        "variants": resolved_variants,
        "mainline_target": entry["mainline_target"],
        "provenance": list(entry.get("provenance") or []),
    }


def load_manifest(path=None):
    """Load and validate the vendor reference manifest."""
    path = path or config.VENDOR_REFS_MANIFEST
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise VendorRefError(f"vendor reference manifest not found: {path}") from exc
    except ValueError as exc:
        raise VendorRefError(f"vendor reference manifest is not valid JSON: {exc}") from exc

    entries = data.get("families") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise VendorRefError("manifest must contain a non-empty 'families' list")
    base_dir = os.path.dirname(os.path.abspath(path))
    families = [_parse_family(entry, base_dir) for entry in entries]
    ids = [family["id"] for family in families]
    if len(ids) != len(set(ids)):
        raise VendorRefError("family ids must be unique")
    return families


def validate_targets(families, target_ids):
    """Raise when a family names a mainline target that does not exist."""
    known = set(target_ids)
    for family in families:
        if family["mainline_target"] not in known:
            raise VendorRefError(
                f"family {family['id']} has unknown mainline_target "
                f"{family['mainline_target']!r}"
            )
    return families


def _tree(path):
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0
    cached = _TREE_CACHE.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    with open(path, "rb") as handle:
        tree = parse_tree(handle.read())
    _TREE_CACHE[path] = (mtime, tree)
    return tree


def family_trees(family):
    """Return ``(reference_tree, [(variant_path, tree), ...])`` for a family."""
    reference = _tree(family["reference"])
    variants = [(path, _tree(path)) for path in family["variants"]]
    return reference, variants

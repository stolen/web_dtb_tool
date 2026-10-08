"""Vendor reference families: the committed manifest and its resolution.

A reference family pairs a reference vendor DTB with variant DTBs, descriptive
names, and an explicit ``mainline_target``. The manifest is the source of truth
(see design.md); clustering only proposes families.
"""

import json
import os
import re

from . import config
from .treecompare import parse_tree

__all__ = [
    "VendorRefError",
    "family_devices",
    "family_trees",
    "load_manifest",
    "resolve_device",
    "validate_targets",
]

_REQUIRED_FAMILY = ("id", "names", "reference")
_TREE_CACHE = {}
_CATEGORY_ALIAS = re.compile(r"->|\|")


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


def _parse_variant(entry, base_dir):
    if isinstance(entry, str):
        entry = {"path": entry}
    if not isinstance(entry, dict) or not entry.get("path"):
        raise VendorRefError("variant must be a path or a mapping with a 'path'")
    path = _require_path(_resolve(base_dir, entry["path"]), "variant")
    return {
        "name": entry.get("name"),
        "path": path,
        "md5": entry.get("md5"),
        "source": entry.get("source"),
        "aliases": list(entry.get("aliases") or []),
    }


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
    resolved_variants = [_parse_variant(variant, base_dir) for variant in variants]
    return {
        "id": entry["id"],
        "names": list(names),
        "reference": reference,
        "variants": resolved_variants,
        "mainline_target": entry.get("mainline_target"),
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
        target = family["mainline_target"]
        if target is not None and target not in known:
            raise VendorRefError(
                f"family {family['id']} has unknown mainline_target {target!r}"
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
    """Return ``(reference_tree, [(variant, tree), ...])`` for a family.

    Each variant is the normalized mapping from the manifest, so callers can
    report its human name alongside its path.
    """
    reference = _tree(family["reference"])
    variants = [(variant, _tree(variant["path"])) for variant in family["variants"]]
    return reference, variants


def _display_name(name, aliases):
    """The most descriptive alias for a device, falling back to its name.

    Category aliases such as ``A -> B`` or ``X | Y`` are not human names and are
    skipped.
    """
    candidates = [
        alias
        for alias in aliases
        if alias and alias != name and not _CATEGORY_ALIAS.search(alias)
    ]
    if candidates:
        return max(candidates, key=len)
    return name or ""


def _assign_display_names(devices):
    """Give each device a distinct ``display_name`` for the comparison control."""
    for device in devices:
        device["display_name"] = _display_name(
            device.get("name"), device.get("aliases") or []
        )
    counts = {}
    for device in devices:
        counts[device["display_name"]] = counts.get(device["display_name"], 0) + 1
    for device in devices:
        if counts[device["display_name"]] > 1:
            suffix = (device.get("md5") or device["key"])[:6]
            device["display_name"] = f"{device['display_name']} [{suffix}]"


def family_devices(family):
    """Return the selectable devices for a family, reference first.

    The family reference always leads the list; its variant DTBs follow. A
    variant that resolves to the reference path is folded into the reference
    entry (keeping its more descriptive name), so each DTB is listed once. Every
    device carries a distinct ``display_name``. The ``key`` field is the value
    used to select the device on a request.
    """
    reference = os.path.abspath(family["reference"])
    reference_device = {
        "key": "reference",
        "name": family["names"][0],
        "aliases": [],
        "md5": None,
        "source": None,
        "path": family["reference"],
        "is_reference": True,
    }
    devices = [reference_device]
    for variant in family["variants"]:
        path = os.path.abspath(variant["path"])
        aliases = list(variant.get("aliases") or [])
        if path == reference:
            reference_device["name"] = variant.get("name") or reference_device["name"]
            reference_device["md5"] = variant.get("md5")
            reference_device["source"] = variant.get("source")
            reference_device["aliases"] = aliases
            continue
        devices.append(
            {
                "key": variant.get("md5") or variant["path"],
                "name": variant.get("name") or os.path.basename(variant["path"]),
                "aliases": aliases,
                "md5": variant.get("md5"),
                "source": variant.get("source"),
                "path": variant["path"],
                "is_reference": False,
            }
        )
    _assign_display_names(devices)
    return devices


def resolve_device(family, key):
    """Resolve a device selector key to a DTB path.

    An absent or ``"reference"`` key resolves to the family reference; variant
    keys match on md5 or exact path. Unknown keys return ``None``.
    """
    if not key or key == "reference":
        return family["reference"]
    for variant in family["variants"]:
        if key in (variant.get("md5"), variant["path"]):
            return variant["path"]
    return None

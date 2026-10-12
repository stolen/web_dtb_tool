"""Compact vendor-variant signatures, persisted and reused across restarts.

A family signature holds the reference's canonical feature set and identity set
plus, for every variant, only the symmetric difference of its feature set from
the reference (``feature_set(variant) ^ feature_set(reference)``).  The variant's
full feature set, identity set, deviation set, and evidence are all reconstructed
exactly from that delta, so no parsed vendor tree needs to stay resident.

Signatures are deterministic in the committed reference inputs, so they are
cached per group in ``var/signatures/<group>.sqlite3`` and rebuilt only when the
reference manifest, the canonicalization rules, or any referenced DTB changes
(or when :data:`config.SIGNATURES_VERSION` is bumped).  Invalidation is
all-or-nothing within a group, so one group can rebuild without touching another.
"""

import hashlib
import json
import os
import sqlite3

from . import config
from .dtbtree import feature_set, parse_tree
from .treecompare import identity_tokens_from_features

__all__ = [
    "build_key",
    "build_signatures",
    "cached_build_key",
    "clear_cache",
    "get_signatures",
    "load_or_build",
    "read_artifact",
    "reconstruct_features",
    "reconstruct_identity",
    "write_artifact",
]

_CACHE = {"key": None, "signatures": None}
_BUILD_KEY_CACHE = {"inputs": None, "key": None}


def _file_md5(path):
    try:
        with open(path, "rb") as handle:
            return hashlib.md5(handle.read()).hexdigest()
    except OSError:
        return None


def _soc_of(families):
    for family in families:
        soc = family.get("soc")
        if soc:
            return soc
    return None


def _manifest_path(families):
    soc = _soc_of(families)
    return config.manifest_file(soc) if soc else None


def _manifest_key(families):
    """Cheap in-process cache key: stat of the manifest and rules files."""
    paths = []
    manifest = _manifest_path(families)
    if manifest:
        paths.append(manifest)
    paths.append(config.RULES_FILE)
    parts = []
    for path in paths:
        try:
            stat = os.stat(path)
        except OSError:
            parts.append((path, None, None))
        else:
            parts.append((path, stat.st_mtime_ns, stat.st_size))
    return tuple(parts)


def build_key(families):
    """Content hash of every input that determines the signatures."""
    digest = hashlib.md5()
    digest.update(f"v{config.SIGNATURES_VERSION}".encode())
    manifest = _manifest_path(families)
    for path in ([manifest] if manifest else []) + [config.RULES_FILE]:
        digest.update((_file_md5(path) or "").encode())
    for family in sorted(families, key=lambda item: item.get("key", item["id"])):
        digest.update(family.get("key", family["id"]).encode())
        digest.update((_file_md5(family["reference"]) or "").encode())
        for variant in sorted(family["variants"], key=lambda item: item["path"]):
            digest.update(variant["path"].encode())
            digest.update((_file_md5(variant["path"]) or "").encode())
    return digest.hexdigest()


def cached_build_key(families):
    """Return :func:`build_key` memoized on the cheap manifest/rules signature.

    ``build_key`` reads and hashes every referenced DTB, so it is too expensive
    to recompute on every result view.  The memo is keyed like the in-process
    signature cache and is dropped by :func:`clear_cache` or on restart.
    """
    inputs = _cache_key(families)
    if _BUILD_KEY_CACHE["inputs"] == inputs:
        return _BUILD_KEY_CACHE["key"]
    key = build_key(families)
    _BUILD_KEY_CACHE["inputs"] = inputs
    _BUILD_KEY_CACHE["key"] = key
    return key


def build_signatures(families):
    """Build compact signatures, parsing one tree at a time and discarding it."""
    signatures = {}
    for family in families:
        with open(family["reference"], "rb") as handle:
            reference_tree = parse_tree(handle.read())
        reference_features = feature_set(reference_tree)
        reference_identity = identity_tokens_from_features(reference_features)
        variants = []
        for variant in family["variants"]:
            with open(variant["path"], "rb") as handle:
                variant_tree = parse_tree(handle.read())
            variant_features = feature_set(variant_tree)
            variants.append(
                {
                    "path": variant["path"],
                    "name": variant.get("name"),
                    "source": variant.get("source"),
                    "md5": variant.get("md5"),
                    "aliases": list(variant.get("aliases") or []),
                    "delta": frozenset(variant_features ^ reference_features),
                    "identity_delta": frozenset(
                        identity_tokens_from_features(variant_features) ^ reference_identity
                    ),
                }
            )
            del variant_tree
        del reference_tree
        signatures[family.get("key", family["id"])] = {
            "reference": family["reference"],
            "reference_features": frozenset(reference_features),
            "reference_identity": frozenset(reference_identity),
            "variants": variants,
        }
    return signatures


def reconstruct_features(signature, variant):
    """Return the variant's full canonical feature set from reference ^ delta."""
    return signature["reference_features"] ^ variant["delta"]


def reconstruct_identity(signature, variant):
    """Return the variant's board-identity set from reference ^ identity delta.

    The identity delta is persisted so a variant's identity is reconstructed
    rather than re-derived from its full feature set during identification.
    """
    return signature["reference_identity"] ^ variant["identity_delta"]


def _encode(signature):
    reference_blob = {
        "kind": "reference",
        "features": sorted(signature["reference_features"]),
        "identity": sorted(signature["reference_identity"]),
    }
    rows = [(signature["reference"], reference_blob)]
    for variant in signature["variants"]:
        rows.append(
            (
                variant["path"],
                {
                    "kind": "variant",
                    "name": variant.get("name"),
                    "source": variant.get("source"),
                    "md5": variant.get("md5"),
                    "aliases": list(variant.get("aliases") or []),
                    "delta": sorted(variant["delta"]),
                    "identity_delta": sorted(variant["identity_delta"]),
                },
            )
        )
    return rows


def _decode(family_id, path, blob):
    entry = json.loads(blob)
    if entry["kind"] == "reference":
        return {
            "reference": path,
            "reference_features": frozenset(entry["features"]),
            "reference_identity": frozenset(entry["identity"]),
            "variants": [],
        }
    return {
        "path": path,
        "name": entry.get("name"),
        "source": entry.get("source"),
        "md5": entry.get("md5"),
        "aliases": list(entry.get("aliases") or []),
        "delta": frozenset(entry["delta"]),
        "identity_delta": frozenset(entry["identity_delta"]),
    }


def read_artifact(path, key):
    if not os.path.exists(path):
        return None
    conn = None
    try:
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT value FROM meta WHERE key = 'build_key'").fetchone()
        if row is None or row["value"] != key:
            return None
        signatures = {}
        for row in conn.execute(
            "SELECT family_id, path, blob FROM signatures ORDER BY family_id, path"
        ):
            family = signatures.setdefault(row["family_id"], None)
            decoded = _decode(row["family_id"], row["path"], row["blob"])
            if decoded.get("reference"):
                if family is None:
                    family = decoded
                    signatures[row["family_id"]] = family
                else:
                    family["reference"] = decoded["reference"]
                    family["reference_features"] = decoded["reference_features"]
                    family["reference_identity"] = decoded["reference_identity"]
            else:
                if family is None:
                    family = {
                        "reference": None,
                        "reference_features": None,
                        "reference_identity": None,
                        "variants": [],
                    }
                    signatures[row["family_id"]] = family
                family["variants"].append(decoded)
        if not signatures or any(
            signature["reference_features"] is None for signature in signatures.values()
        ):
            return None
        return signatures
    except (sqlite3.Error, ValueError, OSError):
        return None
    finally:
        if conn is not None:
            conn.close()


def write_artifact(path, key, signatures):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp_path = path + ".tmp"
    conn = None
    try:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        conn = sqlite3.connect(tmp_path)
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute(
            "CREATE TABLE signatures ("
            "family_id TEXT NOT NULL, kind TEXT NOT NULL, path TEXT NOT NULL, "
            "blob TEXT NOT NULL, PRIMARY KEY (family_id, kind, path))"
        )
        conn.execute("INSERT INTO meta (key, value) VALUES ('build_key', ?)", (key,))
        for family_id, signature in signatures.items():
            for row_path, blob in _encode(signature):
                conn.execute(
                    "INSERT INTO signatures (family_id, kind, path, blob) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        family_id,
                        blob["kind"],
                        row_path,
                        json.dumps(blob, sort_keys=True),
                    ),
                )
        conn.commit()
        conn.close()
        conn = None
        os.replace(tmp_path, path)
        return True
    except (sqlite3.Error, OSError):
        if conn is not None:
            conn.close()
        return False


def clear_cache():
    """Drop the in-process signature cache (used by tests)."""
    _CACHE["key"] = None
    _CACHE["signatures"] = None
    _BUILD_KEY_CACHE["inputs"] = None
    _BUILD_KEY_CACHE["key"] = None


def _cache_key(families):
    """Identify a signature set by its inputs, not just the manifest file."""
    return (
        _manifest_key(families),
        tuple(
            (family.get("key", family["id"]), family["reference"], len(family["variants"]))
            for family in families
        ),
    )


def _publish(families, signatures):
    _CACHE["key"] = _cache_key(families)
    _CACHE["signatures"] = signatures


def get_signatures(families):
    """Return cached signatures, building them in memory on first use."""
    key = _cache_key(families)
    if _CACHE["signatures"] is not None and _CACHE["key"] == key:
        return _CACHE["signatures"]
    signatures = build_signatures(families)
    _publish(families, signatures)
    return signatures


def load_or_build(families, path=None):
    """Load persisted signatures when valid, otherwise rebuild and persist."""
    if path is None:
        soc = _soc_of(families)
        if soc is None:
            raise ValueError("signatures require a group or an explicit path")
        path = config.signatures_file(soc)
    key = build_key(families)
    signatures = read_artifact(path, key)
    if signatures is None:
        signatures = build_signatures(families)
        write_artifact(path, key, signatures)
    _publish(families, signatures)
    return signatures

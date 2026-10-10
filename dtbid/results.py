"""Persistent, restart-proof cache of identification results.

The identity part of a result (family, ranking, evidence, confidence) depends
only on the query content and the reference inputs, so it is persisted to disk
and survives restarts.  The neighbor set depends on the stored corpus and is
recomputed when the store changes.  The cache is unbounded: one file per content
identity.  Entries are invalidated by a content key built from the result
version, the query md5, the catalog content, and the reference signature build
key.
"""

import hashlib
import json
import os

from . import config

__all__ = ["ResultCache", "catalog_hash", "result_key"]


def catalog_hash(catalog):
    """Content hash of the catalog mapping, independent of file mtime."""
    payload = json.dumps(catalog, sort_keys=True, separators=(",", ":"))
    return hashlib.md5(payload.encode()).hexdigest()[:12]


def result_key(md5, catalog, signatures_key):
    """Cache key: result version + query id + catalog content + reference inputs."""
    return f"v{config.RESULT_VERSION}:{md5}:{catalog_hash(catalog)}:{signatures_key}"


class ResultCache:
    """Unbounded, restart-proof on-disk cache of identification results."""

    def __init__(self, directory=None):
        self.directory = directory or config.RESULTS_DIR

    def _path(self, md5):
        return os.path.join(self.directory, md5 + ".json")

    def load(self, md5, key):
        """Return the persisted record for ``md5`` when its key matches, else None."""
        try:
            with open(self._path(md5), encoding="utf-8") as handle:
                record = json.load(handle)
        except (OSError, ValueError):
            return None
        if not isinstance(record, dict) or record.get("key") != key:
            return None
        return record

    def save(self, md5, key, record):
        """Persist ``record`` atomically under ``key``; return success."""
        try:
            os.makedirs(self.directory, exist_ok=True)
            path = self._path(md5)
            tmp_path = path + ".tmp"
            payload = dict(record)
            payload["key"] = key
            with open(tmp_path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, sort_keys=True)
            os.replace(tmp_path, path)
        except (OSError, ValueError):
            return False
        return True

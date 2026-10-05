"""Content-addressed durable store for uploaded DTBs and their fingerprints.

Connections are opened per operation so the store is safe to use from the
threaded Flask development server.
"""

import hashlib
import json
import os
import sqlite3
from datetime import UTC, datetime

from . import config
from .fingerprint import InvalidDtb, fingerprint_from_dtb_bytes
from .treecompare import canonical_tokens, parse_tree


class UploadTooLarge(ValueError):
    """Raised when an upload exceeds the configured size limit."""


class Store:
    def __init__(self, db_path=None, dtb_dir=None, max_upload_bytes=None):
        self.db_path = db_path or config.INDEX_DB
        self.dtb_dir = dtb_dir or config.DTB_DIR
        self.max_upload_bytes = (
            config.MAX_UPLOAD_BYTES if max_upload_bytes is None else max_upload_bytes
        )
        os.makedirs(self.dtb_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dtbs (
                    md5         TEXT PRIMARY KEY,
                    filename    TEXT NOT NULL,
                    size        INTEGER NOT NULL,
                    stored_at   TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    features    TEXT
                )
                """
            )
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(dtbs)")}
            if "features" not in columns:
                conn.execute("ALTER TABLE dtbs ADD COLUMN features TEXT")
            conn.commit()
        finally:
            conn.close()

    # -- helpers -----------------------------------------------------------
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def md5_of(data):
        return hashlib.md5(data).hexdigest()

    def _row_to_entry(self, row):
        features = row["features"]
        return {
            "md5": row["md5"],
            "filename": row["filename"],
            "size": row["size"],
            "stored_at": row["stored_at"],
            "fingerprint": json.loads(row["fingerprint"]),
            "features": json.loads(features) if features else None,
        }

    def _blob_path(self, md5):
        return os.path.join(self.dtb_dir, md5 + ".dtb")

    # -- API ---------------------------------------------------------------
    def exists(self, md5):
        conn = self._connect()
        try:
            cur = conn.execute("SELECT 1 FROM dtbs WHERE md5 = ?", (md5,))
            return cur.fetchone() is not None
        finally:
            conn.close()

    def get(self, md5):
        conn = self._connect()
        try:
            cur = conn.execute("SELECT * FROM dtbs WHERE md5 = ?", (md5,))
            row = cur.fetchone()
            return self._row_to_entry(row) if row else None
        finally:
            conn.close()

    def load(self, md5):
        path = self._blob_path(md5)
        if not os.path.exists(path):
            return None
        with open(path, "rb") as handle:
            return handle.read()

    def store(self, data, filename):
        """Validate, fingerprint, and persist an upload.

        Validation happens before any write, so invalid or oversized uploads
        never touch disk.  Identical content reuses the existing identity.
        """
        if len(data) > self.max_upload_bytes:
            raise UploadTooLarge(
                f"upload is {len(data)} bytes; limit is {self.max_upload_bytes}"
            )
        md5 = self.md5_of(data)
        existing = self.get(md5)
        if existing is not None:
            return existing

        fingerprint = fingerprint_from_dtb_bytes(data)  # raises InvalidDtb
        features = sorted(canonical_tokens(parse_tree(data)))

        with open(self._blob_path(md5), "wb") as handle:
            handle.write(data)
        conn = self._connect()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO dtbs "
                "(md5, filename, size, stored_at, fingerprint, features) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    md5,
                    filename or f"{md5}.dtb",
                    len(data),
                    datetime.now(UTC).isoformat(),
                    json.dumps(fingerprint),
                    json.dumps(features),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get(md5)

    def all_fingerprints(self):
        conn = self._connect()
        try:
            cur = conn.execute("SELECT md5, fingerprint FROM dtbs")
            return {row["md5"]: json.loads(row["fingerprint"]) for row in cur.fetchall()}
        finally:
            conn.close()

    def all_feature_sets(self):
        conn = self._connect()
        try:
            cur = conn.execute("SELECT md5, features FROM dtbs")
            return {
                row["md5"]: frozenset(json.loads(row["features"]))
                for row in cur.fetchall()
                if row["features"]
            }
        finally:
            conn.close()

    def backfill_features(self):
        """Compute and persist canonical feature sets for stored DTBs missing them."""
        conn = self._connect()
        try:
            missing = [
                row["md5"]
                for row in conn.execute("SELECT md5 FROM dtbs WHERE features IS NULL")
            ]
        finally:
            conn.close()
        updated = 0
        for md5 in missing:
            data = self.load(md5)
            if data is None:
                continue
            try:
                features = sorted(canonical_tokens(parse_tree(data)))
            except Exception:
                continue
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE dtbs SET features = ? WHERE md5 = ?",
                    (json.dumps(features), md5),
                )
                conn.commit()
            finally:
                conn.close()
            updated += 1
        return updated

    def count(self):
        conn = self._connect()
        try:
            cur = conn.execute("SELECT COUNT(*) AS n FROM dtbs")
            return cur.fetchone()["n"]
        finally:
            conn.close()

    def close(self):
        """Kept for API symmetry; connections are per-operation."""
        return None


__all__ = ["Store", "UploadTooLarge", "InvalidDtb"]

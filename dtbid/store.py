"""Content-addressed durable store for uploaded DTBs and their fingerprints.

Connections are opened per operation so the store is safe to use from the
threaded Flask development server.
"""

import hashlib
import json
import os
import sqlite3
import threading
from array import array
from datetime import UTC, datetime

from . import config
from .fingerprint import InvalidDtb, fingerprint_from_dtb_bytes
from .treecompare import canonical_tokens, parse_tree


class UploadTooLarge(ValueError):
    """Raised when an upload exceeds the configured size limit."""


class FeatureIndex:
    """Compact inverted index over stored canonical feature sets.

    Holds one entry per stored DTB (in md5 order) and, for each token, a posting
    list of the entry positions that define it.  Neighbor similarity is computed
    from intersection counts, so no expanded per-entry ``frozenset`` is retained.
    """

    def __init__(self, md5s, token_counts, postings):
        self.md5s = md5s
        self.token_counts = token_counts
        self._postings = postings

    def __len__(self):
        return len(self.md5s)

    def neighbors(self, query_features, top_n):
        """Return the ``top_n`` nearest entries as ``md5``/rounded-score dicts."""
        query_size = len(query_features)
        counts = {}
        for token in query_features:
            slots = self._postings.get(token)
            if slots is None:
                continue
            for position in slots:
                counts[position] = counts.get(position, 0) + 1
        ranked = []
        for position, shared in counts.items():
            denominator = query_size + self.token_counts[position] - shared
            score = shared / denominator if denominator else 1.0
            ranked.append((score, self.md5s[position]))
        if len(ranked) < top_n:
            present = {md5 for _, md5 in ranked}
            for position, md5 in enumerate(self.md5s):
                if md5 in present:
                    continue
                score = 1.0 if query_size == 0 and self.token_counts[position] == 0 else 0.0
                ranked.append((score, md5))
        ranked.sort(key=lambda item: (-round(item[0], 4), item[1]))
        return [{"md5": md5, "score": round(score, 4)} for score, md5 in ranked[:top_n]]


class Store:
    def __init__(self, db_path=None, dtb_dir=None, max_upload_bytes=None):
        self.db_path = db_path or config.INDEX_DB
        self.dtb_dir = dtb_dir or config.DTB_DIR
        self.max_upload_bytes = (
            config.MAX_UPLOAD_BYTES if max_upload_bytes is None else max_upload_bytes
        )
        self.generation = 0
        self._feature_index = None
        self._feature_index_generation = -1
        self._feature_index_lock = threading.Lock()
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
            cur = conn.execute(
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
        if cur.rowcount:
            self._bump_generation()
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

    def _bump_generation(self):
        with self._feature_index_lock:
            self.generation += 1

    def _build_feature_index(self):
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT md5, features FROM dtbs "
                "WHERE features IS NOT NULL ORDER BY md5"
            ).fetchall()
        finally:
            conn.close()
        md5s = []
        token_counts = []
        postings = {}
        for row in rows:
            try:
                tokens = set(json.loads(row["features"]) or [])
            except ValueError:
                continue
            position = len(md5s)
            md5s.append(row["md5"])
            token_counts.append(len(tokens))
            for token in tokens:
                slots = postings.get(token)
                if slots is None:
                    slots = array("i")
                    postings[token] = slots
                slots.append(position)
        return FeatureIndex(md5s, token_counts, postings)

    def feature_index(self):
        """Return the inverted feature index, rebuilding it when the store changed."""
        if (
            self._feature_index is not None
            and self._feature_index_generation == self.generation
        ):
            return self._feature_index
        with self._feature_index_lock:
            if (
                self._feature_index is not None
                and self._feature_index_generation == self.generation
            ):
                return self._feature_index
            index = self._build_feature_index()
            self._feature_index = index
            self._feature_index_generation = self.generation
            return index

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
        if updated:
            self._bump_generation()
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


__all__ = ["FeatureIndex", "Store", "UploadTooLarge", "InvalidDtb"]

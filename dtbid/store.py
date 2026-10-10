"""Content-addressed durable store for uploaded DTBs and their fingerprints.

Connections are opened per operation so the store is safe to use from the
threaded Flask development server.
"""

import array
import contextlib
import hashlib
import json
import os
import sqlite3
import threading
from datetime import UTC, datetime

from . import config
from .fingerprint import InvalidDtb, fingerprint_from_dtb_bytes
from .treecompare import canonical_tokens, parse_tree

# Version of the derived canonical-token schema.  Bump when the token storage
# changes shape; a mismatch rebuilds the compact per-DTB token blobs and drops
# the legacy feature tables and column.
TOKEN_SCHEMA_VERSION = 2


class UploadTooLarge(ValueError):
    """Raised when an upload exceeds the configured size limit."""


def encode_token_ids(ids):
    """Encode token ids as delta-encoded varints, ascending."""
    out = bytearray()
    prev = 0
    for token_id in sorted(ids):
        delta = token_id - prev
        prev = token_id
        while True:
            byte = delta & 0x7F
            delta >>= 7
            if delta:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                break
    return bytes(out)


def iter_token_ids(blob):
    """Yield the token ids encoded in ``blob`` in ascending order."""
    prev = 0
    value = 0
    shift = 0
    for byte in blob:
        value |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
            continue
        prev += value
        yield prev
        value = 0
        shift = 0


def decode_token_ids(blob):
    """Decode a token-id blob into an ascending list."""
    return list(iter_token_ids(blob))


class BlobFeatureIndex:
    """Neighbor index served by intersecting compact per-DTB token-id arrays.

    The token dictionary and each entry's decoded token ids are held in memory
    (a few MB), so a query is pure CPU: intersect the query ids with each entry
    in C and rank by Jaccard similarity.  No expanded feature sets are retained.
    """

    def __init__(self, store):
        self._store = store

    def __len__(self):
        return self._store._feature_entry_count()

    def neighbors(self, query_features, top_n):
        """Return the ``top_n`` nearest entries as ``md5``/rounded-score dicts."""
        query_size = len(query_features)
        query_ids = self._store._query_token_ids(query_features)
        ranked = []
        for md5, token_ids in self._store._token_id_arrays().items():
            token_count = len(token_ids)
            common = len(query_ids.intersection(token_ids))
            denominator = query_size + token_count - common
            score = common / denominator if denominator else 1.0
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
        self._lock = threading.Lock()
        self._token_map = None
        self._token_map_gen = -1
        self._id_array_cache = None
        self._id_array_cache_gen = -1
        os.makedirs(self.dtb_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = self._connect()
        migrated = False
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dtbs (
                    md5         TEXT PRIMARY KEY,
                    filename    TEXT NOT NULL,
                    size        INTEGER NOT NULL,
                    stored_at   TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    token_blob  BLOB
                )
                """
            )
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(dtbs)")}
            if "token_blob" not in columns:
                conn.execute("ALTER TABLE dtbs ADD COLUMN token_blob BLOB")
            has_features = "features" in columns
            conn.execute(
                "CREATE TABLE IF NOT EXISTS store_meta ("
                "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS tokens ("
                "token_id INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE)"
            )
            row = conn.execute(
                "SELECT value FROM store_meta WHERE key = 'token_schema'"
            ).fetchone()
            current = int(row["value"]) if row is not None else None
            migrated = current != TOKEN_SCHEMA_VERSION
            if migrated:
                self._migrate_blobs(conn, has_features)
                conn.execute("DROP TABLE IF EXISTS feature_tokens")
                conn.execute("DROP TABLE IF EXISTS feature_counts")
                if has_features:
                    with contextlib.suppress(sqlite3.Error):
                        conn.execute("ALTER TABLE dtbs DROP COLUMN features")
                conn.execute(
                    "INSERT OR REPLACE INTO store_meta (key, value) "
                    "VALUES ('token_schema', ?)",
                    (str(TOKEN_SCHEMA_VERSION),),
                )
            conn.commit()
            if migrated:
                with contextlib.suppress(sqlite3.Error):
                    conn.execute("VACUUM")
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

    @staticmethod
    def _table_exists(conn, name):
        return (
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (name,),
            ).fetchone()
            is not None
        )

    def _row_to_entry(self, row):
        return {
            "md5": row["md5"],
            "filename": row["filename"],
            "size": row["size"],
            "stored_at": row["stored_at"],
            "fingerprint": json.loads(row["fingerprint"]),
        }

    def _blob_path(self, md5):
        return os.path.join(self.dtb_dir, md5 + ".dtb")

    def _token_id_map(self, conn, tokens):
        tokens = list(tokens)
        if not tokens:
            return {}
        conn.executemany(
            "INSERT OR IGNORE INTO tokens (token) VALUES (?)",
            ((token,) for token in tokens),
        )
        rows = conn.execute(
            "SELECT token, token_id FROM tokens "
            "WHERE token IN (SELECT value FROM json_each(?))",
            (json.dumps(tokens),),
        ).fetchall()
        return {row["token"]: row["token_id"] for row in rows}

    def _encode_features(self, conn, tokens):
        mapping = self._token_id_map(conn, tokens)
        return encode_token_ids(mapping[token] for token in tokens)

    def _migrate_blobs(self, conn, has_features):
        """Build compact token blobs from the legacy feature storage."""
        if has_features:
            rows = conn.execute(
                "SELECT md5, features FROM dtbs WHERE token_blob IS NULL"
            ).fetchall()
            for row in rows:
                if not row["features"]:
                    continue
                try:
                    tokens = sorted(set(json.loads(row["features"])))
                except ValueError:
                    continue
                if not tokens:
                    continue
                blob = self._encode_features(conn, tokens)
                conn.execute(
                    "UPDATE dtbs SET token_blob = ? WHERE md5 = ?",
                    (blob, row["md5"]),
                )
        if self._table_exists(conn, "feature_tokens"):
            missing = [
                row["md5"]
                for row in conn.execute("SELECT md5 FROM dtbs WHERE token_blob IS NULL")
            ]
            for md5 in missing:
                tokens = sorted(
                    {
                        row["token"]
                        for row in conn.execute(
                            "SELECT t.token AS token FROM feature_tokens ft "
                            "JOIN tokens t ON t.token_id = ft.token_id "
                            "WHERE ft.md5 = ?",
                            (md5,),
                        )
                    }
                )
                if not tokens:
                    continue
                blob = self._encode_features(conn, tokens)
                conn.execute(
                    "UPDATE dtbs SET token_blob = ? WHERE md5 = ?", (blob, md5)
                )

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
            blob = self._encode_features(conn, features)
            cur = conn.execute(
                "INSERT OR IGNORE INTO dtbs "
                "(md5, filename, size, stored_at, fingerprint, token_blob) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    md5,
                    filename or f"{md5}.dtb",
                    len(data),
                    datetime.now(UTC).isoformat(),
                    json.dumps(fingerprint),
                    blob,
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
            id_to_token = {
                row["token_id"]: row["token"]
                for row in conn.execute("SELECT token_id, token FROM tokens")
            }
            rows = conn.execute(
                "SELECT md5, token_blob FROM dtbs WHERE token_blob IS NOT NULL"
            ).fetchall()
        finally:
            conn.close()
        return {
            row["md5"]: frozenset(
                id_to_token[token_id] for token_id in iter_token_ids(row["token_blob"])
            )
            for row in rows
        }

    def _bump_generation(self):
        with self._lock:
            self.generation += 1

    def _feature_entry_count(self):
        conn = self._connect()
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM dtbs WHERE token_blob IS NOT NULL"
            ).fetchone()[0]
        finally:
            conn.close()

    def _token_id_arrays(self):
        """Return ``md5 -> array('i')`` of token ids, decoded once per revision.

        Decoding every blob once and intersecting in C avoids a per-query Python
        scan of each blob, while compact ``array`` storage keeps memory bounded.
        """
        with self._lock:
            if (
                self._id_array_cache is None
                or self._id_array_cache_gen != self.generation
            ):
                conn = self._connect()
                try:
                    rows = conn.execute(
                        "SELECT md5, token_blob FROM dtbs WHERE token_blob IS NOT NULL"
                    ).fetchall()
                finally:
                    conn.close()
                self._id_array_cache = {
                    row["md5"]: array.array(
                        "i", iter_token_ids(row["token_blob"])
                    )
                    for row in rows
                }
                self._id_array_cache_gen = self.generation
            return self._id_array_cache

    def _token_dictionary(self):
        with self._lock:
            if self._token_map is None or self._token_map_gen != self.generation:
                conn = self._connect()
                try:
                    self._token_map = {
                        row["token"]: row["token_id"]
                        for row in conn.execute("SELECT token, token_id FROM tokens")
                    }
                finally:
                    conn.close()
                self._token_map_gen = self.generation
            return self._token_map

    def _query_token_ids(self, query_features):
        dictionary = self._token_dictionary()
        return {dictionary[token] for token in query_features if token in dictionary}

    def feature_index(self):
        """Return a blob-backed neighbor index over persisted canonical tokens."""
        self.backfill_blobs()
        return BlobFeatureIndex(self)

    def backfill_blobs(self):
        """Compute and persist token blobs for stored DTBs missing them."""
        conn = self._connect()
        try:
            missing = [
                row["md5"]
                for row in conn.execute("SELECT md5 FROM dtbs WHERE token_blob IS NULL")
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
                blob = self._encode_features(conn, features)
                conn.execute(
                    "UPDATE dtbs SET token_blob = ? WHERE md5 = ?", (blob, md5)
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


__all__ = [
    "BlobFeatureIndex",
    "InvalidDtb",
    "Store",
    "UploadTooLarge",
    "decode_token_ids",
    "encode_token_ids",
]

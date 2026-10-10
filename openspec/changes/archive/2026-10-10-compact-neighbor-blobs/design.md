## Context

See `proposal.md` - Why. The archived `reduce-runtime-memory` change left
`var/index.sqlite3` at ~305 MB, of which the canonical-token postings are
~190 MB and `dtbs.features` is 112 MB. Measured token-store variants for the
same 691 DTBs / 1.88M postings:

| representation | size |
|---|---|
| `feature_tokens(md5 TEXT, token_id)` + PK + token index (today) | 192.5 MB |
| `feature_tokens(md5 BLOB, token_id)` | 109.3 MB |
| `feature_tokens(md5_id INT, token_id)` | 53.8 MB |
| per-DTB delta-varint token blob | 1.80 MB raw / 0.16 MB zlib |

A full scan of the blobs for one query (decode + Jaccard + rank over 691 DTBs)
measured 167 ms. Since the service handles very few requests per second, this
CPU cost is acceptable and the disk saving is worth it.

## Goals / Non-Goals

**Goals:**

- Reduce `var/index.sqlite3` to single-digit MB without changing results.
- Keep neighbor retrieval and `all_feature_sets()` working from the persisted
  store.
- Migrate the existing database automatically and reclaim space.

**Non-Goals:**

- Changing ranking, evidence, confidence, or any HTTP/API behavior.
- Optimizing the neighbor scan for throughput.
- Touching the signatures artifact (`var/signatures.sqlite3`) or the vendor
  reference machinery.

## Decisions

### D1: One compact token blob per stored DTB

Store the canonical token set of each DTB as a `token_blob` column on `dtbs`,
replacing both the `features` JSON column and the `feature_tokens` postings
table. Encoding: map tokens to ids, sort the ids, delta-encode, then varint each
delta (~2.6 bytes/token). The blob length is the token count, so
`feature_counts` is unnecessary.

Rationale: 1.8 MB total for the whole corpus, versus 192 MB for the equivalent
postings. Keeping it on `dtbs` makes the migration a `DROP COLUMN` and keeps one
row per DTB. Alternatives: id-keyed postings (53.8 MB, keeps the SQL join) and
blob-md5 postings (109 MB) were both measured and rejected as larger for no
behavioral gain at this request rate.

### D2: Keep the `tokens` dictionary; cache it and the blobs in memory

`tokens(token_id, token)` remains the dictionary that maps query token strings
to ids and decodes blobs back to strings. The `Store` instance loads the
dictionary and all blobs once (~3 MB + ~1.8 MB) and caches them, invalidated by
the existing store `generation` counter (bumped on new stores). A scan is then
pure CPU with no per-request I/O.

Rationale: ~5 MB resident is well within the memory budget and removes SQL
round-trips from the hot path. Alternative: query `tokens` and read blobs from
SQLite per request; rejected as pointless I/O when the data is tiny.

### D3: Neighbor retrieval scans blobs

`Store.feature_index()` returns a scanner exposing `.neighbors(query_features,
top_n)` and `__len__`, preserving the interface `matching.identify` already
uses. For each stored blob it decodes the ids and counts membership in the query
id set, then ranks by `common / (query_size + blob_len - common)`, sorted by
`(-round(score, 4), md5)` — identical to the current SQL index, including the
fill-to-`top_n` behavior (all DTBs are ranked, zero-overlap ones sort last).
Count `id in query_set` during decoding rather than materializing a set per DTB.

Query tokens that are not in the dictionary contribute to `query_size` but never
match, which is the correct Jaccard union behavior.

### D4: `all_feature_sets()` decodes blobs

Reimplement `all_feature_sets()` as a decode of every blob through the
dictionary, returning `{md5: frozenset(token)}`. Offline callers
(`community.suggest_families`) and the test baseline keep working; the
reconstruction is exact.

### D5: In-place migration, versioned and idempotent

Extend the `store_meta.token_schema` gate. On a version mismatch:

1. Ensure the dictionary exists (from `tokens`, else from the `features` column,
   else by parsing stored DTBs).
2. For every stored DTB, build `token_blob` from the current `feature_tokens`
   postings, else from the `features` column.
3. Drop `feature_tokens`, `feature_counts`, and the `dtbs.features` column.
4. Set the new `token_schema` version and `VACUUM`.

Because the blob ids are only meaningful relative to the dictionary, blobs and
dictionary are rebuilt together under the same version gate. `VACUUM` reclaims
the freed pages; it is wrapped so a failure (e.g., no free disk) leaves a
correct, just-larger database rather than crashing startup.

### D6: `store()` writes the blob directly

On store, compute canonical tokens, map them to ids (inserting new dictionary
entries), encode the blob, and write it on the `dtbs` row. No `features` JSON
and no postings are written. The row's token count is derivable from the blob.

## Risks / Trade-offs

- **Neighbor scan cost grows with corpus size** -> 167 ms at 691 DTBs; linear.
  Acceptable at the expected low request rate; revisit if the corpus grows large.
- **`VACUUM` needs temporary free space** (roughly the database size) -> wrapped
  to fail open; a failure leaves a correct but unshrunk database.
- **`ALTER TABLE ... DROP COLUMN` requires SQLite >= 3.35** -> satisfied by the
  system SQLite (3.53); noted for deployment.
- **Blob ids depend on the dictionary** -> rebuild both together under one
  version gate; bumping `TOKEN_SCHEMA_VERSION` invalidates all blobs.
- **`entry["features"]` disappears** -> verified to have no live consumer
  (templates use md5/filename/size; tests and `community.py` use
  `all_feature_sets()`), so removing the key is safe.

## Migration Plan

- Open store -> version mismatch -> build blobs, drop the redundant tables and
  column, `VACUUM`. One-time; the current 305 MB database lands near ~7 MB.
- Subsequent opens: version matches; only the lazy backfill for any rows missing
  a blob (none after migration).
- Rollback: revert the code; the previous schema is rebuilt by the older code
  from the DTBs on disk (blobs and dictionary are derived).

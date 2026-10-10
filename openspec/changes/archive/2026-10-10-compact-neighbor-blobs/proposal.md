## Why

The previous `reduce-runtime-memory` change removed the in-memory neighbor
index and persisted canonical tokens in `var/index.sqlite3`, but the resulting
token postings are still ~190 MB of that 305 MB database: the
`feature_tokens(md5, token_id)` primary-key index (90 MB) is larger than the
data it indexes because it repeats a 32-character md5 on all 1.88M rows. The
service is expected to handle very few requests per second, so per-request CPU
is cheap while disk is not — a compact per-DTB token encoding removes almost all
of that storage.

## What Changes

- Replace the `feature_tokens` and `feature_counts` tables and the
  `dtbs.features` JSON column with a single compact `token_blob` per stored DTB
  (sorted token ids, delta-encoded varints).
- Keep only the small `tokens(token_id, token)` dictionary, used to map query
  tokens to ids and to decode blobs back to token strings.
- Serve neighbor retrieval by scanning the stored blobs and counting token
  overlap, ranking with the same Jaccard score as today.
- Cache the blobs and the token dictionary in the `Store` instance, invalidated
  on generation change, so a scan is pure CPU (~167 ms for 691 DTBs).
- Migrate the existing database in place: build blobs from the current token
  tables, drop the redundant tables and column, and `VACUUM` to reclaim space.
- Reimplement `Store.all_feature_sets()` by decoding blobs, so offline callers
  (`community.py`) and tests keep working.

### Non-goals

- No change to identification behavior: neighbors, ranking, evidence, and
  confidence are identical; this is a storage/representation swap.
- No optimization for throughput; the slower neighbor scan is acceptable at the
  expected low request rate.
- No change to the HTTP API, templates, or the signatures artifact.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

_None._ This is a pure storage/representation refactor with no observable
behavior change, so the change opts out of specs (`skip_specs: true`). The
existing `dtb-store` "Persisted canonical tokens" and `device-identification`
"Bounded-memory identification" requirements still hold as written.

## Impact

- Code: `dtbid/store.py` (schema, encoding, neighbor scan, `all_feature_sets`),
  `dtbid/bootstrap.py` (backfill rename), tests that exercise the store.
- Data: `var/index.sqlite3` shrinks from ~305 MB to ~7 MB; `dtbs.features`,
  `feature_tokens`, and `feature_counts` are removed; `tokens` is retained.
- Dependencies: none added; SQLite is already used (`ALTER TABLE ... DROP
  COLUMN` and `VACUUM` need SQLite >= 3.35, satisfied by the system SQLite).
- Performance: neighbor retrieval moves from a SQL join to a ~167 ms Python
  scan of the corpus, unchanged at 691 DTBs and linear in corpus size.

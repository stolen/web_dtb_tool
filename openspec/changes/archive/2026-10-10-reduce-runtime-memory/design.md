## Context

See `proposal.md` - Why. The preceding `speed-up-result-page` change traded
resident memory for request latency and left two large, never-evicted caches:

- `dtbid/store.py` builds an in-memory inverted index (`FeatureIndex`) over all
  stored DTBs. Measured at ~126 MB for 691 rows / 1.88M postings.
- `dtbid/matching.py` and `dtbid/vendorrefs.py` retain every parsed vendor
  variant tree plus its canonical token set. Measured at ~180 MB for 121
  variants.

Measured RSS decomposition (fresh process): bare ~10 MB, `create_app` 39 MB,
feature index 165 MB, first `identify` 349 MB, running service ~350 MB.

The derived data is deterministic in the committed reference inputs, so it does
not need to be recomputed on every boot or held as parsed trees.

## Goals / Non-Goals

**Goals:**

- Bring steady-state resident memory to ~120 MB.
- Reuse derived variant data across restarts without a committed artifact.
- Keep identification results bit-identical to today.

**Non-Goals:**

- Cold rebuild speed. A ~9 s synchronous rebuild on cache miss is acceptable.
- Throughput. Very low request rate is assumed; a slower SQL neighbor query is
  fine.
- Changing the matching metric, response shape, or UI.

## Decisions

### D1: Variant signatures are `feature_delta` against the family reference

For each variant store only `feature_set(variant) ^ feature_set(reference)`.
The full variant feature set is reconstructed as `reference_features ^ delta`,
from which identity tokens, deviation attribute names, and the evidence feature
set are all derived exactly:

- `identity = filter(identity rules, full)` (the existing `identity_tokens`)
- `deviation = {attribute_name(t) for t in delta}` (already a delta today)
- evidence = `attribute_diff(query_features, full)`

Rationale: one compact structure reconstructs everything, and variants are close
to their reference (r36s ~4% of tokens differ, eeclone ~22%), so the delta is
small. Delta is never larger than the full set.

Measured steady-state for all 121 variants (includes ~15 MB imports):

| shape | RSS |
|---|---|
| current (trees + sets) | 234.6 MB |
| `deviation` + full identity | 84.9 MB |
| `deviation` + identity delta | 49.6 MB |
| `feature_delta` only | 56.1 MB |
| full feature set | 81.6 MB |

`feature_delta` is chosen over the slightly smaller `deviation` + identity-delta
because it alone yields the evidence feature set without re-parsing a tree.
`sys.intern` on tokens was measured and made things worse (57.9 MB); rejected.

### D2: Persist signatures to `var/signatures.sqlite3`, all-or-nothing

Store reference feature sets and per-variant deltas in a SQLite file under
`var/` (gitignored, survives restarts, never committed). A `meta` row holds the
build key; `signatures(family_id, path, blob)` holds the payload.

Build key = `SIGNATURES_VERSION` + md5(`manifest.json`) + md5(`rk.yaml`) +
md5(content) of every referenced DTB. On startup recompute the key (122 DTBs,
~12 MB, measured ~30-80 ms) and compare. On mismatch or any read error, rebuild
from scratch: parse one variant at a time, derive the delta, discard the tree.

All-or-nothing was chosen over per-family invalidation for robustness: a partial
rebuild cannot leave the artifact in a mixed-version state. `SIGNATURES_VERSION`
is a constant bumped when `feature_set` / `identity_tokens` / `deviation` /
`dtbtree._build` logic changes, since hashing cannot see a code change.

Alternatives considered:

- **stat (`size`, `mtime_ns`) key** (the repo's existing idiom in
  `app._catalog_signature`, `knowledge._manifest_key`, `vendorrefs._tree`):
  ~1 ms but cannot detect a content change that preserves size and mtime.
  Rejected because the whole point is to skip a ~9 s parse; ~50 ms of hashing is
  noise, so pay for correctness.
- **Committed artifact under `data/`** (like `data/bases/`): portable but
  commits a large derived blob and still needs the same runtime staleness check.
  Rejected; `var/` matches "reuse on next run" without a commit.
- **pickle**: fastest to load but version-fragile and a code-execution smell.
  Rejected in favor of SQLite blobs.

Writes use a temporary file plus `os.replace` for atomicity; a crash mid-write
cannot corrupt the artifact. Startup is synchronous before `app.run`, so the
first request never pays the rebuild.

### D3: Neighbor retrieval is served by a persisted token table

Add a normalized token store to `var/index.sqlite3`, populated as DTBs are
stored and backfilled once for existing rows. Neighbor lookup becomes a grouped
SQL query over shared tokens, ranked with the stored token counts; SQLite's
bounded page cache replaces the ~126 MB Python index. This removes the
`FeatureIndex` build entirely.

Tokens are stored by integer id, not as repeated strings:

```
tokens(token_id INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE)
feature_tokens(md5 TEXT, token_id INTEGER, PRIMARY KEY (md5, token_id))
feature_counts(md5 TEXT PRIMARY KEY, token_count INTEGER)
```

Rationale: a first cut that stored `feature_tokens(md5, token)` duplicated each
token string across all 691 DTBs, growing `var/index.sqlite3` from 113 MB to
652 MB (`feature_tokens` 181 MB + its `(md5, token)` primary-key index 213 MB +
the `token` index 146 MB). Normalizing to ~20k token ids collapses that to a
small `tokens` dictionary plus integer postings. The derived token tables are
schema-versioned (`store_meta.token_schema`); a version mismatch drops and
rebuilds them from the `features` column, which is how the first-cut on-disk
schema is migrated.

Alternatives: keep the in-memory index (rejected, the 126 MB); stream every
stored `features` JSON per request (rejected, ~116 MB decoded per request and
CPU-heavy); store repeated token strings (rejected, the disk blow-up above).

### D4: Bound the result cache

`_ResultCache(256)` holds whole results; one result is ~136 KB of JSON (larger as
Python objects), so the cache can reach tens of MB. Reduce `maxsize` to a small
bound and/or cache a compact projection sufficient for repeated views. The
existing generation/catalog-signature invalidation is retained.

### D5: Remove the runtime tree caches

`matching._VARIANT_CACHE`, `matching._IDENTITY_CACHE`, and
`vendorrefs._TREE_CACHE` are no longer populated on the request path; signatures
replace them. Reference feature sets/identities (5 families) stay resident;
variant trees are not retained at all.

## Risks / Trade-offs

- **Canonicalization logic changes without a version bump** -> stale artifact.
  Mitigation: `SIGNATURES_VERSION` documented next to the tokenization code; the
  tests that assert results compare loaded vs rebuilt output.
- **SQL neighbor query slower than the in-memory index** -> acceptable at low
  RPS; the query touches only shared tokens for the query's feature set.
- **`var/index.sqlite3` disk growth** -> bounded by storing integer token ids
  rather than repeated strings (see D3); the token tables are derived and
  rebuildable, and a schema-version mismatch triggers an automatic rebuild.
- **On-disk schema drift** (a first-cut unversioned token table) -> the
  `store_meta.token_schema` version mismatch drops and rebuilds the derived
  tables on startup.
- **Rebuild failure at startup** (missing/corrupt vendor DTB) -> log and fail
  open to a rebuild of the remaining families; never crash the server.
- **Delta worst case** (a structurally distant variant) -> delta equals the full
  set; no worse than today.

## Migration Plan

- First run after deploy: no artifact -> synchronous rebuild (~9 s), then write
  `var/signatures.sqlite3`; backfill the token tables once. A schema-version
  mismatch drops and rebuilds the derived token tables.
- Subsequent runs: hash inputs (~50 ms), load, serve.
- Rollback: delete `var/signatures.sqlite3`; drop the derived token tables
  (`tokens`, `feature_tokens`, `feature_counts`); the previous in-memory behavior
  is restored by reverting the code.

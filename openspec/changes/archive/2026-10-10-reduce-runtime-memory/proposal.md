## Why

The service idles at ~350 MB RSS, which is too heavy for a low-throughput
tool that is expected to handle very few requests per second. Almost all of it
is retained derived data: a ~126 MB in-memory inverted index over every stored
DTB's canonical tokens, and ~180 MB of parsed vendor variant trees plus their
token sets, neither of which is ever evicted. The work done by the preceding
`speed-up-result-page` change made repeated requests fast at the cost of this
resident memory; that trade is no longer acceptable.

## What Changes

- Replace the in-memory corpus feature index with a persisted canonical-token
  table in SQLite and answer neighbor retrieval with a bounded SQL query.
- Replace retained vendor variant trees with compact per-variant signatures
  stored as a `feature_delta` against the family reference; reconstruct the
  variant's identity set, deviation set, and evidence feature set as
  `reference ^ delta`.
- Persist those signatures to `var/signatures.sqlite3` and reuse them across
  restarts, with all-or-nothing invalidation keyed on a content hash of the
  manifest, the canonicalization rules, and every referenced DTB, plus an
  algorithm-version constant.
- Bound the in-process result cache so repeated views cannot grow unbounded.
- Keep identification results identical: ranking, evidence, neighbors, and
  confidence must not change, and must not depend on whether signatures were
  loaded from the artifact or rebuilt.

### Non-goals

- No change to the matching metric, feature weights, thresholds, or the
  similarity-not-verdict product stance.
- No change to the HTTP API, response shape, or templates.
- No new external service or dependency; persistence stays local SQLite files.
- No optimization for throughput; a slower cold rebuild is acceptable.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `device-identification`: Neighbor retrieval is served from persisted canonical
  tokens instead of an in-memory index, and variant signatures are persisted and
  reused across restarts with results that are identical either way.
- `dtb-store`: The store persists canonical feature tokens for neighbor
  retrieval and keeps resident memory bounded.

## Impact

- Code: `dtbid/matching.py` (variant signatures, evidence reconstruction),
  `dtbid/store.py` (token table, neighbor query, result of index removal),
  `dtbid/vendorrefs.py` (signature construction), `dtbid/app.py` (signature
  artifact load/rebuild at startup, result cache bound), `dtbid/config.py`
  (signature file path, cache bound, version constant).
- Data: new runtime artifact `var/signatures.sqlite3`; a new `feature_tokens`
  table in `var/index.sqlite3`.
- Dependencies: none added; SQLite is already used.
- Memory: target ~120 MB resident, down from ~350 MB.

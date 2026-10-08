## Why

Repeated views of a stored result (`GET /r/<md5>`) take about 2 seconds on the
user's machine and measure ~1.2 s warm here. The work is dominated by redundant
recomputation on every request: the query tree's canonical feature set is
rebuilt dozens of times, all 686 stored feature sets are re-decoded from 115 MB
of JSON, and every family/variant deviation is recomputed even though variants
are static. Revisiting a shared result should feel instant; today it re-does the
whole identification.

## What Changes

- Memoize the canonical feature set per parsed tree so a tree is tokenized once
  and reused for deviation, coverage, and precise scoring.
- Cache the corpus feature sets in-process and replace the per-request full-set
  Jaccard scan in neighbor lookup with an inverted token index (token -> stored
  identities), keeping resident memory small rather than caching every expanded
  feature set.
- Cache static per-family variant data (deviation set against the family
  reference and identity tokens) so variant comparison is not recomputed.
- Serve repeated result views for the same stored identity from a per-identity
  result cache, invalidated when a new DTB is stored or the catalog changes.
- Keep results identical to the uncached computation; caching must not change
  ranking, evidence, neighbors, or confidence.

### Non-goals

- Cold-start latency (first request after a restart, currently ~11 s parsing
  reference/variant trees) is out of scope and remains tolerable.
- No change to the matching metric, feature weights, thresholds, or the
  similarity-not-verdict product stance.
- No external cache, service, or database migration; caches are in-process.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `device-lookup-web`: Add a requirement that repeated views of a stored result
  are fast and remain consistent with the current store and catalog.

## Impact

- Code: `dtbid/app.py` (result path), `dtbid/matching.py` (neighbor lookup,
  variant caches), `dtbid/treecompare.py` / `dtbid/dtbtree.py` (feature-set
  memoization), `dtbid/store.py` (corpus feature index and invalidation),
  `dtbid/vendorrefs.py` (per-family static variant data).
- No API, template, schema, or dependency changes; response shape is unchanged.
- Memory: bounded by the inverted token index (postings), not by a full
  expanded feature-set cache.

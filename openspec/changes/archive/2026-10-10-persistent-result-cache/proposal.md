## Why

The service runs on a single-vCPU host where request latency equals the work done
inside the request, and about 80% of traffic is revisiting an already-seen DTB.
The result cache added by `speed-up-result-page` is in-process and keyed partly on
the store generation, so every new upload and every restart (there are daily
development deploys) discards it and forces the 80% of re-views to recompute the
whole ~1 s identification. That change explicitly deferred restart latency; this
change picks it up. Separately, `reduce-runtime-memory` replaced retained variant
trees with `feature_delta` signatures and, in doing so, dropped the precomputed
variant identity sets, so `identify` now re-derives each variant's identity tokens
per request.

## What Changes

- Persist the identification result for a stored identity to disk so a re-view is
  a file read, not a corpus-wide recomputation. The persisted cache is unbounded
  and survives process restarts and deploys.
- Split the result by what it depends on: the store-invariant *identity* part
  (family, families, variant, evidence, confidence) is persisted; the
  store-dependent *neighbor* part is recomputed live, so a newly stored DTB still
  appears in neighbors and the catalog-change rule still holds.
- Replace the generation-based cache key with a content-identity key:
  `RESULT_VERSION` + the DTB md5 + a content hash of the catalog + the signature
  build key (manifest, canonicalization rules, every referenced DTB). Identical
  daily deploys keep the cache; only real data or logic changes invalidate it.
- Restore the lost per-variant identity precompute: store each variant's identity
  delta against the family reference in the signature artifact and reconstruct the
  variant identity as `reference_identity ^ identity_delta`, so identification no
  longer re-derives identity tokens per variant per request.
- Keep results identical to the uncached computation and keep the
  similarity-not-verdict product stance.

### Non-goals

- No change to the matching metric, feature weights, thresholds, catalog, or
  product stance.
- No change to the HTTP API, response shape, or templates.
- No new external service or dependency; persistence stays local files.
- No optimization of the cold first-identification of a never-seen DTB beyond
  restoring the variant-identity precompute; cold rebuild of the signature
  artifact itself is unchanged.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `device-lookup-web`: Repeated result retrieval is served from a persistent,
  restart-proof, unbounded cache; the cached identity is store-invariant while
  the neighbor set continues to track the current store.
- `device-identification`: The persisted variant signatures carry each variant's
  identity delta against the family reference so variant identity is
  reconstructed rather than re-derived per request, with identical results.

## Impact

- Code: `dtbid/app.py` (persistent result layer and cache key),
  `dtbid/config.py` (results directory and `RESULT_VERSION`),
  `dtbid/matching.py` (split identity from neighbors; use reconstructed variant
  identity), `dtbid/signatures.py` (persist and reconstruct the identity delta).
- Data: new runtime artifact directory `var/results/`; `var/signatures.sqlite3`
  gains the per-variant identity delta (invalidated by the existing build key,
  with `SIGNATURES_VERSION` bumped).
- No API, template, schema, or dependency changes; response shape is unchanged.
- Memory: identity is persisted rather than retained in a bounded in-process LRU;
  resident memory does not grow with the number of re-viewed identities.

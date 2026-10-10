## Context

See `proposal.md` - Why and `specs/` for the behavior contract. The constraints
that shape the approach:

- The host is single-vCPU, so request latency equals the work done inside the
  request; there is no concurrent core to hide recomputation.
- About 80% of views are repeats of an already-seen DTB. Development deploys
  happen daily, so any in-process cache is effectively cold once a day.
- Measured on a faster box, cold `GET /r/<md5>` is ~2.0 s and warm ~0.95 s:

  | Cost | Per request | Depends on |
  |---|---|---|
  | `identity_tokens_from_features` over 121 variants | ~1.0 s | reference inputs |
  | reference fingerprints (5, once per process) | ~0.4 s | reference inputs |
  | neighbor blob scan (691 entries) | ~0.2 s | stored DTBs |
  | `parse_tree(query)` | ~0.07 s | the query DTB |
  | `build_readable` (DTS, disk-cached) | 0.07-0.14 s | the query DTB |

The current result cache holds `identify()` output in a bounded in-process LRU
(`dtbid/app.py`) keyed by `(store.generation, catalog signature)`, so every
successful `store()` and every restart discards the 80% of re-views. The
`speed-up-result-page` change deferred restart latency; `reduce-runtime-memory`
replaced retained variant trees with `feature_delta` signatures and dropped the
precomputed variant identity sets, reintroducing the ~1.0 s per-request variant
identity derivation.

## Goals / Non-Goals

**Goals:**

- A repeated view is served from a persistent cache that survives restarts and is
  not evicted under a fixed bound.
- Uploads do not invalidate cached identities; the expensive variant/reference
  work is not redone for a re-view.
- Neighbor results still reflect the current store, and catalog/reference changes
  still invalidate.
- Restore the variant-identity precompute so the 20% of requests that do identify
  are cheap, without changing any ranking, evidence, neighbors, or confidence.

**Non-Goals:**

- Changing the matching metric, weights, thresholds, or product stance.
- Changing the HTTP API, response shape, or templates.
- Rebuilding the signature artifact faster on a genuine input change.
- Tuning the neighbor index beyond what the cache needs.

## Decisions

### 1. Persist the store-invariant identity result to `var/results/<md5>.json`

The identify result splits by dependency:

```
                       identify(query)
                             |
        +--------------------+--------------------+
        |                                         |
  IDENTITY (invariant)                    NEIGHBORS (store-dependent)
  family / families / variant             ranking + community labels +
  evidence / confidence                   stored filename
        |                                         |
  persisted, unbounded                    persisted with a store revision,
  var/results/<md5>.json                   recomputed when the store changed
```

The file holds the identity result, the query's canonical feature tokens, the
last neighbor set, and the store revision at which the neighbors were computed.

- Alternative: a SQLite table. Rejected: one file per md5 mirrors the existing
  `var/dts/<md5>.dts` + `.meta.json` cache pattern and is simpler to invalidate
  and debug.
- Alternative: persist neighbors as permanent (never recompute). Rejected: would
  violate "cached results track the current store".

### 2. Content-identity key, not store generation

The persisted entry is valid only while its key matches:

```
  key = RESULT_VERSION
      + md5(dtb)
      + content_hash(catalog.json)                 # target/names
      + signatures.build_key(families)             # SIGNATURES_VERSION + md5(manifest)
                                                   # + md5(rules) + md5(every ref/variant)
```

`signatures.build_key` already exists and is content-based. Hashing catalog.json
content (rather than mtime) means a daily deploy that rewrites identical catalog
bytes does not invalidate anything. `RESULT_VERSION` is a new constant bumped when
the identity computation changes, mirroring `SIGNATURES_VERSION` /
`RENDER_VERSION`.

- Alternative: keep the store generation in the key. Rejected: it is the cause of
  the upload-triggered invalidation.
- Alternative: mtime-based catalog signature. Rejected: daily deploys rewrite the
  file and would needlessly invalidate on every deploy.

### 3. Store revision gates neighbor staleness, not identity

The store is append-only, so the entry count is a monotonic revision. On a cache
hit whose `RESULT_VERSION`/catalog/signature key matches:

- if the persisted store revision equals the current entry count, serve the
  persisted result verbatim (a pure file read);
- otherwise recompute only the neighbor set from the persisted query tokens and
  the blob index, then update the stored neighbors and revision.

This keeps re-views near-free between uploads while guaranteeing a newly stored
DTB appears in the neighbor set. The identity fields are never recomputed on a
hit.

- Alternative: recompute neighbors on every view. Rejected: pays the scan cost
  (~0.2 s here, more on the target) on every repeat.
- Alternative: re-parse the query DTB to get neighbor tokens. Rejected: the
  persisted query tokens avoid a per-view parse and are covered by the key.

### 4. Restore variant identity as a persisted delta

`reduce-runtime-memory` stores each variant's `feature_delta` against the family
reference; identity is then re-derived per request. Extend the signature row with

```
  identity_delta = identity(variant_features) ^ reference_identity
```

and reconstruct during identification as `reference_identity ^ identity_delta`.
Because symmetric difference is exact, this reproduces the variant identity
precisely regardless of how the identity map buckets regulator voltages, so
results are unchanged. `SIGNATURES_VERSION` is bumped so the artifact rebuilds.

- Alternative: memoize per-token identity classification in-process (measured to
  cut identify ~0.95 s -> ~0.36 s). Rejected as the primary fix: it is cold after
  every restart and leaves the delta round-trip; the persisted delta is
  restart-proof and removes the derivation entirely. The memoization may still be
  applied as a local micro-optimization for the query side.

### 5. Independent, atomic persistence

Result files are written to a temp path and `os.replace`d in, matching
`signatures.write_artifact` and `pretty.render_dts`. Reads tolerate a missing or
malformed file by recomputing. The threaded dev server is assumed, so no cache
relies on single-threaded access.

## Risks / Trade-offs

- [Disk growth] -> unbounded is intentional; each file is a few KB and one exists
  per distinct viewed identity. Acceptable for the stated low volume.
- [Stale identity after a logic change] -> `RESULT_VERSION` must be bumped when
  the identity computation changes; document it next to `SIGNATURES_VERSION`.
- [Neighbor staleness window] -> a view between an upload and its revision
  catching up could show the previous neighbors; because the revision is read at
  request time, the same request that observes the changed store recomputes.
- [Malformed/partial result file] -> temp-file + atomic replace on write, and
  recompute on any read failure.
- [Signature delta correctness] -> the golden equivalence test asserts cached and
  uncached results, and rebuilt and loaded signatures, produce identical ranking,
  evidence, neighbors, and confidence.

## Migration Plan

Deploy by restart. A new `var/results/` directory is created on demand; no schema
or data migration. Bump `SIGNATURES_VERSION`, which rebuilds
`var/signatures.sqlite3` on first startup. Roll back by reverting the code and
deleting `var/results/`.

## Open Questions

- None that affect the specs or approach; the neighbor fast-path micro-tuning and
  the optional in-process identity memoization can be decided during
  implementation by measuring.

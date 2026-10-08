## Context

See `proposal.md` - Why. Measured warm cost of `GET /r/<md5>` here is ~1.2 s:

| Cost | Warm/req | Cause |
|---|---|---|
| `feature_set(tree)` | ~0.5 s | recomputed ~280x/request, never memoized |
| `store.all_feature_sets()` | ~0.34 s | re-decodes 115 MB of stored feature JSON |
| `_neighbors` Jaccard | ~0.24 s | full set union against 686 corpus sets |
| `parse_tree(query)` | ~0.06 s | fresh per view |
| render + manifest | ~0.1 s | minor |

Module-level caches already exist for reference trees (`vendorrefs._TREE_CACHE`),
reference fingerprints, and reference identity tokens (`matching._IDENTITY_CACHE`),
so reference parsing is already warm after first use. The redundant work is all
per-request and per-query.

Two constraints shape the approach:

- Resident memory is tight: caching every expanded corpus feature set
  (~686 x ~2715 tokens) is rejected against the user's memory budget.
- Cached and uncached paths must return byte-identical results; the product is
  similarity + evidence and determinism is a spec requirement.

## Goals / Non-Goals

**Goals:**

- Cut warm repeated-view latency by roughly 3-4x (target ~0.3 s or less).
- No result drift: cached output equals uncached output for every stored identity.
- Keep added resident memory bounded and modest (an index, not expanded sets).

**Non-Goals:**

- Cold-start (~11 s first request after restart) - explicitly deferred.
- Matching semantics, weights, thresholds, catalog, or templates.
- Any external cache, queue, or persistence change.

## Decisions

### 1. Memoize the canonical feature set on the `Tree` instance

`feature_set()` is pure over a `Tree`. Compute it once and hold it on the tree
(e.g. a private attribute populated lazily), so `deviation_set`, `coverage`,
`identity_tokens`, and `attribute_diff` all reuse one tokenization. Reference
and variant trees are already retained by `_TREE_CACHE`; query trees are
per-request and freed with their cache entry.

- Alternative: `functools.lru_cache` keyed by `Tree`. Rejected: query trees
  would be kept alive to exhaustion and identity-keyed caches are fragile.
- Alternative: cache keyed by `id(tree)`. Rejected: `id()` is reused after GC
  and would silently return another tree's tokens.

### 2. Precompute static per-variant data per family

For each family, the variant deviation sets (`deviation_set(variant, reference)`)
and variant identity tokens depend only on committed DTBs. Compute them once per
family (lazily, keyed like `_TREE_CACHE` by path + mtime) and reuse across
requests. Per request only the query-side deviation/identity against each family
reference remains.

### 3. Inverted token index for neighbor lookup, not a feature-set cache

Replace `store.all_feature_sets()` + full Jaccard in `_neighbors` with an
inverted index built once from the `features` column:

```
token --> posting list of corpus entry positions
corpus  --> [md5, token_count] indexed by position
```

Neighbor Jaccard for a query token set is computed by accumulating intersection
counts over query-token posting lists, then `|A n B| / (|A| + |B| - |A n B|)`.
Ranking and the md5 tie-break stay exactly as today.

Storage uses compact arrays (`array` of ints plus an offset table) so ~1.9 M
postings cost single-digit MB instead of holding hundreds of MB of expanded
Python sets. The raw DB rows are streamed, interned, and discarded; no
`frozenset` per corpus entry is retained.

- Alternative: cache `all_feature_sets()` in-process. Rejected: ~100+ MB and
  still pays full set-union cost.
- Alternative: approximate prefilter (minhash). Rejected: would break the
  determinism/top-5 exactness requirement.

### 4. Per-identity result cache with generation-based invalidation

Cache the `identify()` output in the result path keyed by content identity, an
LRU of modest size (e.g. `maxsize=256`). A process-local generation counter is
bumped whenever a DTB is stored; catalog changes are detected by the catalog
file signature (path + mtime/size). A cached entry is valid only while its
generation and catalog signature match.

- Alternative: cache rendered HTML. Rejected: would freeze the cheap
  neighbor-filename enrichment and couple the cache to template changes.
- Alternative: cache only `_neighbors`. Insufficient: identify still dominates.

### 5. Invalidation and thread safety

`Store.store()` bumps the generation after a successful insert. The inverted
index and result cache check the generation; the index rebuilds lazily under a
lock (double-checked) and the new index is swapped in atomically. Dict reads are
GIL-atomic; writes are guarded. The dev server is threaded, so no cache may
assume single-threaded access.

## Risks / Trade-offs

- [Cache staleness after upload] -> generation counter invalidates result and
  neighbor state on every successful store.
- [Nondeterminism between cached and uncached paths] -> golden test computes
  both and asserts equality of ranking, evidence, neighbors, and confidence
  across a sample of stored identities.
- [Model objects used as cache keys] -> avoid `id()`; key by path+mtime or hold
  the cache on the instance.
- [Thread races during index swap] -> build off to the side and swap a single
  reference under a lock.
- [Index build cost on first neighbor request] -> build once, stream DB rows,
  and keep it out of the request's critical path only insofar as a lazy rebuild
  is acceptable; first request after an upload may pay it again.

## Migration Plan

In-process only: no schema, API, template, or dependency change. Deploy by
restart; roll back by reverting the code. No data migration.

## Open Questions

- Exact LRU size and index layout tuning can be settled during implementation
  by measuring; they do not change the approach or specs.

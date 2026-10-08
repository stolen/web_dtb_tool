## 1. Baseline and guardrails

- [x] 1.1 Record the baseline warm latency of `GET /r/<md5>` (e.g. a short timing script or `flask` test-client loop) against a known stored identity and capture the per-step breakdown from `cProfile`; verification: baseline numbers are written into the change notes or a scratch comment and reproduce the ~1.2 s warm figure.
- [x] 1.2 Add a golden equivalence test that computes a result twice for a sampled set of stored identities and asserts identical `family`, `families`, `variant`, `evidence`, `neighbors`, and `confidence`; verification: the test passes against the current implementation before any optimization.

## 2. Memoize canonical feature sets

- [x] 2.1 Cache the canonical feature set on the `Tree` instance (lazy private attribute or weak-keyed cache) and route `dtbtree.feature_set` through it; verification: `python -m pytest tests/test_treecompare.py tests/test_dtsdelta.py` passes and a spot timing shows `feature_set` called at most once per tree.
- [x] 2.2 Confirm no `id()`-keyed global cache is introduced and query trees remain garbage-collectable; verification: repeated requests do not grow process memory unboundedly (observe RSS across many requests) and tests still pass.

## 3. Precompute static per-family variant data

- [x] 3.1 Compute and cache each family's variant deviation sets and variant identity tokens once per family (keyed like the existing tree cache: path + mtime); verification: a warm request parses/derives variants only once, and ranking/evidence are unchanged by the golden test.
- [x] 3.2 Keep query-side work as the only per-request deviation/identity computation; verification: `cProfile` of a warm request shows no `deviation_set(variant, reference)` recomputation across repeated requests.

## 4. Inverted token index for neighbors

- [x] 4.1 Build a compact inverted index (token -> posting positions) plus per-entry token counts and the md5 table, built from the `features` column without retaining expanded `frozenset`s; verification: index memory is measured to stay modest (single-digit to low double-digit MB) and equals the neighbor ranking from `all_feature_sets()` on a sample of queries.
- [x] 4.2 Rewrite `_neighbors` to use the index while preserving the existing ranking and md5 tie-break; verification: `python -m pytest tests/test_matching.py` passes and the golden test's neighbor lists are identical.
- [x] 4.3 Bump a store generation on every successful `store()` and rebuild the index lazily under a lock, swapping a single reference atomically; verification: after storing a new DTB, the next result view includes it in neighbors (new test).

## 5. Per-identity result cache

- [x] 5.1 Add a bounded LRU result cache keyed by content identity with the store generation and catalog signature; verification: a second request for the same identity is served from cache in a small fraction of the first request's time.
- [x] 5.2 Invalidate the cache on store generation change and catalog change; verification: tests cover a new upload being reflected and a changed catalog forcing recomputation.
- [x] 5.3 Ensure the cached path returns the same enriched result (family devices, neighbor filenames) as the uncached path; verification: golden test passes with the cache enabled and disabled.

## 6. Verification

- [x] 6.1 Run the full suite and linters; verification: `python -m pytest` and `ruff check dtbid tests` are clean.
- [x] 6.2 Re-measure warm repeated-view latency; verification: warm `GET /r/<md5>` is substantially faster than baseline (target ~0.3 s or less) with identical response content.
- [x] 6.3 Confirm cold-start is unchanged/deferred and documented as out of scope; verification: no new startup pre-warming code is present and the proposal's non-goal holds.

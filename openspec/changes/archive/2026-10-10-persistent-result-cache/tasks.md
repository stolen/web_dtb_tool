## 1. Baseline and guardrails

- [x] 1.1 Record baseline cold and warm `GET /r/<md5>` latency and a `cProfile` per-step breakdown against a known stored identity; verification: the numbers are captured and reproduce roughly ~2.0 s cold and ~0.95 s warm with per-variant identity derivation as the largest warm cost.
- [x] 1.2 Extend the result equivalence test to assert identical `family`, `families`, `variant`, `evidence`, `neighbors`, and `confidence` across (a) cache enabled vs disabled and (b) signatures loaded from the artifact vs rebuilt; verification: `.venv/bin/python -m pytest` passes against the current implementation before any optimization.

## 2. Restore variant identity precompute

- [x] 2.1 Compute each variant's `identity_delta = identity(variant_features) ^ reference_identity` when building signatures and bump `config.SIGNATURES_VERSION`; verification: `.venv/bin/python -m pytest tests/` passes and `var/signatures.sqlite3` is rebuilt on next startup.
- [x] 2.2 Persist `identity_delta` through `signatures._encode`/`_decode`/`write_artifact`/`read_artifact`; verification: a round-trip test confirms a written-then-read signature reconstructs the same variant identity as a freshly built one.
- [x] 2.3 In `matching.identify`, reconstruct each candidate's identity as `reference_identity ^ identity_delta` instead of calling `identity_tokens_from_features` per variant; verification: the equivalence test is unchanged and a warm-request `cProfile` shows no per-variant identity derivation.

## 3. Persistent result cache

- [x] 3.1 Add `config.RESULTS_DIR` (`var/results`) and a `RESULT_VERSION` constant; verification: importing `dtbid.config` succeeds and the directory is created on demand.
- [x] 3.2 Implement a module for reading/writing a persisted result keyed by `RESULT_VERSION` + DTB md5 + content hash of `catalog.json` + `signatures.build_key(families)`, using temp-file + `os.replace` and recomputing on any read failure; verification: unit tests cover a key change forcing recompute, a malformed file being ignored, and a matching key being served.
- [x] 3.3 In `dtbid/app.py`, serve the store-invariant identity result from the persisted cache on a key hit and compute it on a miss; verification: a second view, and a view after a simulated process restart, are served without re-running identification and return the identical identity fields.
- [x] 3.4 Drop the store generation from the identity cache key; verification: storing a new DTB leaves the cached family, ranking, evidence, and confidence unchanged while the neighbor set updates.

## 4. Neighbor revision gating

- [x] 4.1 Persist the neighbor set, the query's canonical feature tokens, and the store entry count with the result; on a key hit, serve the persisted neighbors verbatim when the entry count is unchanged; verification: a repeated view performs no neighbor scan when the store is unchanged.
- [x] 4.2 On an entry-count mismatch, recompute only the neighbor set from the persisted query tokens and the blob index, then persist the refreshed neighbors and revision; verification: a newly stored DTB appears in the neighbors of an already-cached identity.
- [x] 4.3 Speed the neighbor recompute by decoding each stored token blob to a reusable id set once per store revision instead of per query; verification: the neighbor ranking is identical to the current implementation on a sample of queries and the recompute is faster.

## 5. Verification

- [x] 5.1 Run the static and test checks; verification: `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid` are clean.
- [x] 5.2 Re-measure re-view latency, including a re-view after a restart with unchanged reference inputs; verification: the re-view is a small fraction of the baseline warm time and the response is identical.
- [x] 5.3 Confirm invalidation semantics; verification: changing `catalog.json` content or a referenced DTB forces recomputation, while an identical-content deploy keeps the persisted result.

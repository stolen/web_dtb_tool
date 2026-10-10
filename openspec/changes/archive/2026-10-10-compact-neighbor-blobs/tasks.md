## 1. Blob codec

- [x] 1.1 Add encode/decode helpers for a canonical token set (map to ids, sort, delta-encode, varint) with a unit test that round-trips a set and returns the same ids in sorted order.
- [x] 1.2 Verify the codec against the live corpus by encoding every stored DTB and decoding it back to the original token set.

## 2. Store schema and write path

- [x] 2.1 Add a `token_blob` column to `dtbs`, keep the `tokens` dictionary, and bump `TOKEN_SCHEMA_VERSION`; verify a newly stored DTB persists a blob and `store.get()` no longer exposes `features`.
- [x] 2.2 Rewrite `store()` to compute tokens, map them to ids (inserting new dictionary entries), and write the blob; verify a store/get round-trip reproduces the canonical token set.
- [x] 2.3 Reimplement `Store.all_feature_sets()` by decoding blobs through the dictionary; verify `tests/test_store.py` and `tests/test_community.py` pass unchanged.

## 3. Neighbor scan

- [x] 3.1 Replace the SQL `SqlFeatureIndex` with a blob scanner that caches the dictionary and blobs (invalidated on generation change) and counts overlap while decoding; verify `tests/test_matching.py::test_neighbor_index_matches_feature_dict` and `tests/test_store.py::test_feature_index_rebuilds_after_store` pass unchanged.
- [x] 3.2 Verify a neighbor scan over the live corpus returns the same top-n neighbors and scores as the current SQL index for a sample of stored DTBs.

## 4. Migration

- [x] 4.1 Migrate an existing database in place: build blobs from the current `feature_tokens`/`features`, drop `feature_tokens`, `feature_counts`, and the `dtbs.features` column, then `VACUUM`; verify the database shrinks to single-digit MB and identification results are unchanged.
- [x] 4.2 Rework the bootstrap backfill (renamed for blobs) so a corpus with rows missing a blob gets one by parsing the stored DTB; verify `python -m dtbid.bootstrap --skip-store` and a full bootstrap run complete.

## 5. Verification

- [x] 5.1 Measure `var/index.sqlite3` size, steady-state RSS, and per-request neighbor scan time on the live corpus; verify the database is single-digit MB, memory stays within budget, and the scan is within the expected ~hundreds of ms.
- [x] 5.2 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass.
- [x] 5.3 Update `AGENTS.md` to describe the compact token blob, the retained dictionary, and the scan-based neighbor retrieval.

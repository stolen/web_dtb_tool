## 1. Compact variant signatures

- [x] 1.1 Add a signature builder that, for a family, returns the reference feature set/identity and each variant's `feature_set ^ reference` delta, parsing one variant at a time and discarding trees; verify a unit test reconstructs each variant's identity, deviation, and evidence feature set from the delta and matches the tree-based result.
- [x] 1.2 Refactor `dtbid/matching.py` to score and select variants from signatures instead of retained trees; verify `tests/test_matching.py` and `tests/test_vendorrefs.py` pass unchanged.
- [x] 1.3 Remove the runtime tree caches (`matching._VARIANT_CACHE`, `matching._IDENTITY_CACHE`, `vendorrefs._TREE_CACHE`) from the request path; verify no vendor trees are retained after an identification (inspect cache/`gc` in a test).

## 2. Persisted signature artifact

- [x] 2.1 Add `config.SIGNATURES_FILE` (`var/signatures.sqlite3`) and a `SIGNATURES_VERSION` constant; verify the path resolves under `config.VAR_DIR`.
- [x] 2.2 Implement the build key (version + md5 of `manifest.json`, `rk.yaml`, and every referenced DTB) and read/write of `meta` + `signatures` tables with a temp-file plus `os.replace`; verify a test writes, reloads, and detects an input change.
- [x] 2.3 Load or synchronously rebuild signatures before `app.run` in `dtbid/app.py`, failing open to rebuild on any read error; verify the server serves with the artifact present and that loaded vs rebuilt results are identical.

## 3. SQLite-backed neighbor retrieval

- [x] 3.1 Add a `feature_tokens(md5, token)` table to `dtbid/store.py` with backfill for existing rows and incremental insert on `store()`; verify tokens are persisted for a newly stored DTB and for pre-existing rows.
- [x] 3.2 Replace `FeatureIndex` neighbor lookup with a grouped SQL query over shared tokens ranked by stored token counts; verify the neighbor test in `tests/test_matching.py` passes and no in-memory full index is built.
- [x] 3.3 Normalize the token store to integer ids (`tokens(token_id, token)`, `feature_tokens(md5, token_id)`) with a `store_meta` schema version that drops and rebuilds the derived tables on mismatch; verify neighbor results are unchanged and token-table disk usage drops substantially versus the string-keyed table.

## 4. Bound the result cache

- [x] 4.1 Reduce/rework `_ResultCache` in `dtbid/app.py` to a bounded footprint; verify repeated result views stay consistent and the cache does not grow past its bound.

## 5. Verification

- [x] 5.1 Measure steady-state RSS with the corpus loaded; verify it is at or below the ~120 MB target.
- [x] 5.2 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass.
- [x] 5.3 Update `AGENTS.md` (and any affected docs) to describe the signature artifact, its invalidation, and the SQLite token index.

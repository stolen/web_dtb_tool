## 1. Identity metric

- [x] 1.1 Add `identity_tokens`, `identity_similarity`, and `identity_coverage` to `dtbid/treecompare.py` with panel/audio/battery dropped, regulator presence dropped and voltages bucketed, and button/storage/wireless down-weighted
- [x] 1.2 Add `IDENTITY_LOW_WEIGHT`, `REGULATOR_VOLTAGE_BUCKET_UV`, and `FAMILY_MERGE_THRESHOLD` to `dtbid/config.py` (environment overridable)

## 2. Board-level families

- [x] 2.1 Merge curated families whose reference identity similarity reaches the threshold, claiming shared-content variants by fixed priority
- [x] 2.2 Assign explicit ids, names, and mainline targets to the merged groups and rewrite `data/vendor_refs/curated.json` (9 families)
- [x] 2.3 Regenerate `data/vendor_refs/manifest.json` and `data/catalog.json`

## 3. Matching

- [x] 3.1 Use identity coverage for family confirmation and identity similarity for the precise score
- [x] 3.2 Break equal precise scores by query coverage
- [x] 3.3 Evaluate every family reference self-matches and sample community DTBs resolve to sensible families/variants

## 4. Verification and docs

- [x] 4.1 Update tests for the merged family ids and verify `pytest`, `ruff check dtbid tests`, and `compileall` pass
- [x] 4.2 Refresh `var/community_suggestions.json` with the merged catalog
- [x] 4.3 Update `README.md` and `AGENTS.md` for the identity metric and board-level families

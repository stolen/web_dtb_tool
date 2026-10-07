## 1. Curated knowledge base

- [x] 1.1 Define the curated crosswalk (`data/vendor_refs/curated.json`) with 52 families, 124 named variants, sources, and references
- [x] 1.2 Vendor the curated DTBs from `AeolusUX/R36S-DTB`, `Vi-K36/EE-Clones-DTB`, and `lcdyk0517.github.io` under `data/vendor_refs/<source>/`
- [x] 1.3 Add `dtbid/curated.py` to fetch missing DTBs and expand the crosswalk into `manifest.json`, and verify `build`/`verify` are offline
- [x] 1.4 Choose each family's reference as a structurally central variant whose content is not shared with another family

## 2. Manifest v2 and matching

- [x] 2.1 Extend `dtbid/vendorrefs.py` to accept named variant objects and an optional `mainline_target`, and verify `validate_targets` skips absent targets
- [x] 2.2 Report the matched variant's name from `dtbid/matching.py` and render it in `templates/result.html`
- [x] 2.3 Regenerate `data/catalog.json` from the curated manifest and verify counts (52 families, 124 variants)

## 3. Community corpus

- [x] 3.1 Add `dtbid/community.py` with `clean_filename` stripping stacked md5 prefixes and `import_corpus` storing unique content under cleaned names
- [x] 3.2 Import `user_dtbs/` into the store and verify every unique RK3326 DTB is stored with a cleaned filename
- [x] 3.3 Implement `suggest_families` clustering DTBs below the coverage floor and blending feedback and filename names, and write `var/community_suggestions.json`
- [x] 3.4 Wire the import and suggestions into `dtbid/bootstrap.py` with `--skip-suggest`

## 4. Verification

- [x] 4.1 Add tests for the curated builder, filename cleaning, corpus import, and suggestions
- [x] 4.2 Update existing tests to the v2 manifest and verify `pytest`, `ruff check dtbid tests`, and `compileall` pass
- [x] 4.3 Smoke-test the web result and diff endpoints against the rebuilt catalog
- [x] 4.4 Update `README.md` and `AGENTS.md` for the new knowledge base and commands

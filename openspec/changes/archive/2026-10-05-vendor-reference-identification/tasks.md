## 1. Canonical tree comparison core

- [x] 1.1 Canonicalize unresolved phandles (`native-mode`, `gpio`, `supply`, `pinctrl`) to stable target references or exclude them, and verify two DTBs that differ only in phandle allocation compare equal
- [x] 1.2 Add a tree-comparison module exposing canonical feature sets, deviation sets, and a deterministic similarity score built on `dtbtree.parse_tree` / `feature_set`, and verify unit tests for empty deviation on identical trees and high score on shared structure
- [x] 1.3 Add cross-source regression fixtures (vendor R36S vs ArkOS R36S, K36 vs its variants) and verify same-device scores stay `>= 0.80` while different-device scores stay `<= 0.65`

## 2. Vendor reference catalog and manifest

- [x] 2.1 Define and document the `data/vendor_refs/manifest.json` schema (family id, names, reference DTB, variants, provenance, `mainline_target`) and verify it parses and rejects missing required fields
- [x] 2.2 Implement a manifest loader that resolves reference/variant DTBs, canonical trees, and mainline targets, and verify loading the seeded manifest yields the expected families
- [x] 2.3 Seed the manifest from the corpus and `mainline_profiles.yaml` (K36 pinned as the clone reference, R36S family, mainline targets mapped), and verify every referenced DTB exists and every target resolves
- [x] 2.4 Implement an offline clustering helper that proposes families/medoids over corpus + vendored DTBs, and verify it recovers known clusters (K36, R36S, MyMini, R36 Ultra) without writing to the manifest

## 3. Vendored external references

- [x] 3.1 Vendor the selected external DTBs (AeolusUX R36S panels, ArkOS variants) under `data/vendor_refs/` with provenance, and verify the build succeeds with no network access
- [x] 3.2 Add the vendored DTBs as variants of their families in the manifest, and verify each external DTB matches its intended family above the family floor

## 4. Matching cascade

- [x] 4.1 Implement coarse prefilter → structural family confirmation, and verify a `play-joystick` K36 clone selects the K36/clone family and not an R36S family
- [x] 4.2 Implement deviation-set computation and candidate retrieval against stored entries, and verify MyMini retrieves MyMini candidates and K36s retrieves K36s candidates before any precise score
- [x] 4.3 Implement the precise full-tree score over candidates with evidence (differing canonical attributes), and verify K36 / R36 Pro / MyMini report near-ceiling scores against the clone reference while R36S falls to the other family
- [x] 4.4 Remove the mainline weighted-feature pass and `MAINLINE_FEATURES`/`MAINLINE_WEIGHTS` from the matching path, and verify `ruff` and `compileall` pass and no matching code references them

## 5. Result contract and web

- [x] 5.1 Rework the identify result to reference family + `mainline_target` + precise score + ranked families + attribute diff, and verify the JSON contract fields in tests
- [x] 5.2 Update `app.py` and templates to the new contract (descriptive family, actionable mainline target, evidence), and verify an end-to-end upload renders a result without the removed fields
- [x] 5.3 Update `dtbid/config.py` thresholds for family coverage, prefilter size, and confidence bands, and verify tuning constants are environment-overridable

## 6. Build, storage, and backfill

- [x] 6.1 Update `bootstrap.py` to build the catalog from the manifest and store canonical feature sets / deviation sets per upload, and verify counts report families, DTBs, and labels
- [x] 6.2 Backfill canonical feature sets and deviation sets for already-stored DTBs, and verify a rebuild over `var/index.sqlite3` yields the same family assignments
- [x] 6.3 Run the full checks (`pytest`, `ruff check dtbid tests`, `compileall -q dtbid`) and verify they pass with the new corpus-dependent tests enabled

## 7. Web evidence diff

- [x] 7.1 Return the reference and uploaded decoded DTS texts from the diff endpoint, and verify the endpoint test covers both texts
- [x] 7.2 Render the evidence as a side-by-side DTS diff with vendored jsdiff + diff2html, loaded lazily when a family is expanded, and verify the page test loads the vendored assets
- [x] 7.3 Remove the hand-rolled diff table and its tests, and verify `pytest`, `ruff`, and `compileall` pass

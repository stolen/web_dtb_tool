## 1. Seed file and inventory schema

- [x] 1.1 Add `data/vendor_refs/families.yaml` with one entry per current family (name + reference md5), pointing `EE-Clone` at `44a2d5ff435eadee4df36f1a4417ad45`; verify it parses with the system PyYAML and every reference md5 is a member of its intended family
- [x] 1.2 Add a loader that reads and validates `families.yaml` (known md5, unique names, unique references) and verify with unit tests covering each rejection case
- [x] 1.3 Rewrite `data/vendor_refs/curated.json` to inventory schema v3 (flat `dtbs` list of `{md5, name, source, source_path, aliases}`, no family objects) and verify `curated verify` still reports all curated DTBs vendored

## 2. Seeded construction

- [x] 2.1 Add `FAMILY_ASSIGN_FLOOR` and `FAMILY_CLUSTER_FLOOR` to `dtbid/config.py` and verify they are env-overridable
- [x] 2.2 Implement `dtbid/families.py`: assign each DTB to the nearest declared reference by `identity_similarity` at/above the assign floor, single-linkage the far pool with `feature_similarity` at the cluster floor, and emit new families with a structural medoid reference and a generated name; verify with unit tests for assignment, far-family formation, one-family-per-DTB tie-break, and deterministic ordering
- [x] 2.3 Rewire `dtbid.curated build` to construct families from the inventory plus `families.yaml` and write `manifest.json`; verify the generated manifest has one family per seed, each reference present in its members, and declared families never merged
- [x] 2.4 Write a construction report (new families with size and medoid, per-family member counts) and verify `curated build` emits it and fails cleanly on an unknown/duplicate reference
- [x] 2.5 Run `python -m dtbid.curated build`, review the construction report, tune the two floors, and commit `manifest.json`; verify `python -m dtbid.curated verify` and the full `pytest` suite pass

## 3. Matching and cache

- [x] 3.1 Extend `_catalog_signature` in `dtbid/app.py` to include the manifest mtime/size so a reference change invalidates cached results; verify a test changes the manifest and observes recomputation
- [x] 3.2 Verify `tests/test_matching.py` and `tests/test_e2e.py` pass with the constructed manifest and the new `eeclone` reference

## 4. Comparison control

- [x] 4.1 Add a `display_name` to `vendorrefs.family_devices` (longest non-category alias, fallback to name, then source, then short md5) and verify with a test that no two options within a family read identically
- [x] 4.2 Render the comparison control in `templates/result.html` as `Reference` and `Variants` optgroups with the reference selected by default and the trailing source kept; verify with an app test that the rendered markup contains both groups and defaults to the reference
- [x] 4.3 Verify expanding a family loads the reference diff by default and switching the select still resolves the chosen variant

## 5. Specs and docs

- [x] 5.1 Update `AGENTS.md` and `README.md` to describe `families.yaml`, seeded construction, and the inventory schema; verify the descriptions match the built manifest
- [x] 5.2 Run `openspec validate "seeded-family-construction" --type change --strict`, `ruff check dtbid tests`, and `python -m compileall -q dtbid`; verify all pass

## 1. Paths and SoC resolution

- [x] 1.1 Replace the single-instance artifact paths in `dtbid/config.py` with per-SoC helpers (`vendor_refs_dir(soc)`, `families_file(soc)`, `manifest_file(soc)`, `catalog_file(soc)`, `profiles_file(soc)`, `bases_dir(soc)`, `bases_manifest(soc)`), keeping env overrides; verify `python -c "from dtbid import config; print(config.families_file('rk3326'))"` resolves under `data/vendor_refs/rk3326/`
- [x] 1.2 Add `dtbid/kb.py` resolving `<soc> -> paths` per concern by listing `data/vendor_refs/*/` (with `manifest.json`), `data/bases/*/`, and `data/profiles/*.yaml`, exposing `families(soc)`, `catalog(soc)`, `base_registry(soc)`, `all_families()`, `all_catalogs()`, `all_base_registries()`, plus `clear_cache()`; verify with unit tests for a known SoC, an unknown SoC union, and cache invalidation on file mtime change

## 2. Migrate the data layout

- [x] 2.1 Move rk3326 vendored DTBs under `data/vendor_refs/rk3326/` and update `vendored_relpath()` + the committed `curated.json`/`manifest.json` paths; verify `python -m dtbid.curated verify` reports no missing DTBs
- [x] 2.2 Move `mainline_profiles.yaml` to `data/profiles/rk3326.yaml` and `catalog.json` to `data/catalogs/rk3326.json`; regenerate the rk3326 catalog; verify `build_catalog('rk3326')` equals the migrated catalog content
- [x] 2.3 Regroup base output by SoC so `build_bases` writes `data/bases/<soc>/manifest.json` plus its DTBs, and move the existing 16 bases into `data/bases/{rk3326,rk3566,rk3568}/`; verify `kb.base_registry(soc)` loads each SoC's entries

## 3. Scope the loaders and callers

- [x] 3.1 Make `vendorrefs.load_manifest`, `catalog.load_catalog`, and `bases.load_registry` accept an explicit path (no single-path default) and move default resolution to `kb`; verify existing temp-path tests still pass
- [x] 3.2 Update `signatures`, `knowledge`, `matching`, and `bootstrap` to resolve families/registries via `kb` for a given SoC; verify `bootstrap --skip-store` builds every SoC's catalog
- [x] 3.3 Update `community.suggest_families` to resolve each stored DTB's SoC to that SoC's families and catalog and cluster per SoC; verify a non-rk3326 stored DTB is no longer skipped

## 4. Namespacing and per-SoC signatures

- [x] 4.1 Namespace family identity as `<soc>/<family-id>` in signature keys, the app family lookup, and target resolution; verify two SoCs with the same human family id both rank and report without collision
- [x] 4.2 Persist signatures at `var/signatures/<soc>.sqlite3` with a per-SoC `build_key`; verify changing one SoC's inputs rebuilds only that SoC's artifact

## 5. Application integration

- [x] 5.1 Resolve the query SoC in `app._result` from `fingerprint["root"]["soc"]` and pass that SoC's families/catalog to `identify`; key `results.result_key` on that SoC's catalog hash and signature key; verify an rk3326 upload ranks exactly as before
- [x] 5.2 Make `_catalog()`/`_manifest_families()` load and merge all SoCs (namespaced) for index stats and family routes; verify the index shows aggregated family/target counts

## 6. Tests, docs, and checks

- [x] 6.1 Add tests for `kb` resolution, unknown-SoC union ranking unchanged, per-SoC signature isolation, and per-SoC base selection; verify `.venv/bin/python -m pytest` passes
- [x] 6.2 Update `AGENTS.md` layout/domain notes to describe the per-SoC directories and resolution; verify the described paths match the repo
- [x] 6.3 Run `.venv/bin/ruff check dtbid tests` and `.venv/bin/python -m compileall -q dtbid`; verify both are clean

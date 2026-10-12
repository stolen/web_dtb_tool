## 1. SoC group model and resolution

- [x] 1.1 Add `data/soc_groups.yaml` declaring `rk356x: [rk3566, rk3568]` and a loader that treats any unlisted SoC as its own singleton group; verify the loader returns `rk356x -> {rk3566, rk3568}` and `rk3326 -> {rk3326}`
- [x] 1.2 Add `config.soc_groups_file` and group resolution to `kb` (`group(soc)`, `groups()`), resolving a detected SoC to its group and falling back to all groups for an unknown SoC; verify `kb.group("rk3566") == "rk356x"` and `kb.group("rk3326") == "rk3326"`
- [x] 1.3 Enforce membership in `families.construct` (or the curated build): reject a curated DTB whose detected root SoC is not a member of the group being built; verify a unit test asserts a non-member device is rejected and absent from the manifest

## 2. rk356x curated knowledge

- [x] 2.1 Create `data/vendor_refs/rk356x/` with the `local` source descriptor and a `curated.json` listing `cb408` (`a1f6726bb59fcd0d1960e7f506520304`), `rg503` (`e933d8d50b667bb7ef3355f7add42bca`), and the RG DS (`44be16a2686c865d931a1a8fc4db5ff2`); verify `load_curated("rk356x")` parses
- [x] 2.2 Relocate the vendored `cb-408` and `rk3566-rg503-4.19.172` DTBs from `data/vendor_refs/rk3326/local/` into `data/vendor_refs/rk356x/local/`, and copy `user_dtbs/rk3568-rg-ds.dtb` to `data/vendor_refs/rk356x/local/44be16a2686c865d931a1a8fc4db5ff2__rk3568-rg-ds.dtb`; verify `md5sum` matches and `python -m dtbid.curated verify` reports no missing DTBs
- [x] 2.3 Remove the `cb408` and `rg503` entries from `data/vendor_refs/rk3326/curated.json`; verify the rk3326 inventory is 121 entries, all rk3326, and `dtbid.curated verify` passes
- [x] 2.4 Write `data/vendor_refs/rk356x/families.yaml` seeding `cb408` ("CB-408"), `rg503` ("Anbernic RG503"), and `rgds` ("Anbernic RG DS"), each with one reference and no target; verify `load_families` returns three families with the declared references
- [x] 2.5 Remove the `cb408` and `rg503` families from `data/vendor_refs/rk3326/families.yaml`; verify the rk3326 seeds are only `d007`, `eeclone`, `g30`, `r36s`, `xu10`
- [x] 2.6 Run `python -m dtbid.curated build` (offline); verify the rk356x manifest has three families with the declared canonical references, the rk3326 manifest drops `cb408`/`rg503` (inventory 121, `moved` unchanged in kind), and no device appears in two groups
- [x] 2.7 Build the catalogs; verify `data/catalogs/rk356x.json` lists all three family ids and `data/catalogs/rk3326.json` no longer lists `cb408`/`rg503`

## 3. Reference bases grouped by rk356x

- [x] 3.1 Extend `build_bases` rows with a `group` (rk356x for rk3566/rk3568) and emit manifests per group into `data/bases/<group>/`; verify `tests/test_build_bases.py` asserts 10 rk356x rows and that stubs are unchanged (rk3326/rk3562 still stub-free)
- [x] 3.2 Regroup the committed bases by moving the `rk3566` and `rk3568` DTBs plus a merged manifest into `data/bases/rk356x/` (or regenerate with `python -m dtbid.build_bases` when the kernel trees are present); verify `kb.base_registry("rk356x")` loads 10 entries and `data/bases/rk3566|rk3568/` are gone
- [x] 3.3 Resolve base registries by group in `kb.base_registry`/`base_socs`/`all_base_registries`; verify `kb.base_registry(kb.group("rk3566"))` returns the rk356x entries
- [x] 3.4 Update `dtsdelta.select_base` to pool the group registry and add the `BASE_GROUP_SOC_MARGIN` tie-break toward the detected SoC; verify tests select `rk3568-bsp-6.1` for the RG DS and `rk3566-bsp-4.19` for `cb408`/`rg503`
- [x] 3.5 Update `dtsdelta.registry_revision` to hash the group registry; verify the rendered-DTS cache key changes after the regroup

## 4. Group-scoped identification, catalog, and stores

- [x] 4.1 Resolve query scope by group in `matching._families_for` and `app._query_soc`/`_query_families`; verify a query whose detected SoC is `rk3566` ranks the rk356x families including `rgds`
- [x] 4.2 Persist signatures per group (`var/signatures/rk356x.sqlite3`); verify rebuilding one group leaves another group's artifact valid
- [x] 4.3 Move result keying and the catalog `soc` field to the group name; verify a repeated view is served from `var/results/` and a fresh build invalidates it
- [x] 4.4 Iterate groups in `community.suggest_families` and the bootstrap suggest report; verify suggestions are grouped under `rk356x` and the RG DS corpus entry is covered
- [x] 4.5 Update `pretty.py` and any other direct base-registry/mostly-SoC caller to the group API; verify `python -m compileall -q dtbid` and a pretty render succeed

## 5. Tests, docs, and checks

- [x] 5.1 Update per-SoC path/scope assumptions in `tests/test_kb.py`, `tests/test_curated.py`, `tests/test_catalog.py`, `tests/test_community.py`, `tests/test_dtsdelta.py`, `tests/test_build_bases.py`, `tests/test_app.py`; verify `.venv/bin/python -m pytest` passes
- [x] 5.2 Add a curated build test asserting the rk3326 group holds only rk3326 devices and that group membership is enforced; verify it fails when a non-member device is injected
- [x] 5.3 Add dtsdelta tests for group pooling and the SoC tie-break using `tests/fixtures/rk3566_evb.dtb` and the RG DS; verify the tie-break keeps rk3566 and the RG DS selects rk3568
- [x] 5.4 Update `AGENTS.md` domain notes (per-group knowledge units, `rk356x = {rk3566, rk3568}`, the RG DS family, base tie-break); verify the described groups match `data/soc_groups.yaml`
- [x] 5.5 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass

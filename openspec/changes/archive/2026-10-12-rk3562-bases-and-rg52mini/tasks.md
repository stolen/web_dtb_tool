## 1. rk3562 reference bases

- [x] 1.1 Add an `_RK3562_BRANCHES` tuple (`develop-5.10`, `6.1`, `6.6`, `6.12`) and `rk3562` rows to `build_bases.BRANCHES` with includes `rk3562.dtsi` + `rk3562-linux.dtsi` and no stubs; verify a unit test asserts the rk3562 rows carry no stubs and the branch matrix includes exactly the four generations
- [x] 1.2 Build the rk3562 bases into `data/bases/rk3562/` (manifest + 4 DTBs) using the `kernel/<branch>/` clones; verify no `BuildError` and that `kb.base_registry('rk3562')` loads four entries
- [x] 1.3 Add a test asserting `select_base` returns an `rk3562-bsp-*` base above `BASE_MATCH_FLOOR` for the `3ac199…` RG52 mini fixture; verify it passes

## 2. rk3562 curated knowledge and the RG52 mini family

- [x] 2.1 Vendor both rk3562 RG52 mini DTBs (`3ac1997245a2697f9cedf93000689fa4`, `2cc3cda39805483d2c213573e98a35fb`) into `data/vendor_refs/rk3562/local/`; verify `dtbid.curated verify` reports no missing DTBs
- [x] 2.2 Add the rk3562 `curated.json` (both DTBs, `source: local`) and a `families.yaml` seeding family `rg52mini` named "RG52 mini" with `3ac199…` first and `2cc3cd…` second, no `target`; verify `load_families` returns the family with two references
- [x] 2.3 Run `dtbid.curated build` for rk3562; verify the constructed `rg52mini` family contains both DTBs, the reference is `3ac199…`, and the construction report's `moved` list is empty
- [x] 2.4 Build the rk3562 catalog; verify `data/catalogs/rk3562.json` lists `rg52mini` in `family_ids` and reports the family count

## 3. Integration verification

- [x] 3.1 Verify the RG52 mini upload renders base-stripped against `rk3562-bsp-*` and identifies as the `rg52mini` family with no mainline target
- [x] 3.2 Verify the sibling `2cc3cd…` DTB identifies into the same `rg52mini` family

## 4. Tests, docs, and checks

- [x] 4.1 Update `AGENTS.md` domain notes to list the rk3562 BSP matrix and the RG52 mini family; verify the described branches match `build_bases`
- [x] 4.2 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass

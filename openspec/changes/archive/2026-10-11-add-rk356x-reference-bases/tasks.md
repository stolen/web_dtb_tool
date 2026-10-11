## 1. Generalize the base builder

- [x] 1.1 In `dtbid/build_bases.py` make `_synthetic_board(fields)` read the SoC `compatible` and emit one stub node per `fields["stubs"]` label; verify with a focused test asserting the generated source contains the row's compatible and each stub label
- [x] 1.2 Add `rk3566`/`rk3568` `BRANCHES` rows for `develop-4.19`, `5.10`, `6.1`, `6.6`, `6.12` with the correct includes (`<soc>.dtsi` plus `rk3568-linux.dtsi` except `develop-4.19`, which is SoC-dtsi-only), a `vdd_logic` stub on every rk356x row, and a shared `DTBID_TREE_RK356X_<branch>` `tree_env`, and point every row's `tree_default` at `kernel/<branch>/`; verify `build(...)` reports 16 rows total

## 2. Rebuild and commit all bases from `kernel/`

- [x] 2.1 Clone `develop-4.4` into `kernel/` (for `rk3326-bsp-4.4`) and run `python -m dtbid.build_bases`; verify no `BuildError` and that `data/bases/` holds all 16 rebuilt `.dtb` files
- [ ] 2.2 Verify the rebuilt registry loads (`load_registry`) with all 16 entries, then commit the rebuilt DTBs plus `manifest.json`

## 3. SoC-scoped base selection

- [x] 3.1 In `dtbid/dtsdelta.py` derive the query SoC from the parsed root `compatible`, filter candidates by `entry["soc"]`, and fall back to all bases when the SoC is unknown or no same-SoC base exists; add an optional `soc=` override; verify with unit tests covering a matching SoC, a sibling SoC, and unknown SoC
- [x] 3.2 Confirm `dtbid/pretty.py` needs no call-site change (selection stays internal to `select_base`); verify an rk3326 fixture still selects its `develop-*` base and clears/render meta is unchanged for rk3326
- [x] 3.3 Confirm `registry_revision()` changes when the rk356x bases are added so cached flat renders are invalidated; verify a previously-flat rk356x render now emits the base `#include`

## 4. Tests and fixtures

- [x] 4.1 Add an rk356x DTB fixture under `tests/fixtures/` (from `user_dtbs/sjgam-r43-pro.dtb`) and a test asserting `select_base` returns the rk3566 base above `BASE_MATCH_FLOOR`
- [x] 4.2 Add a test asserting an rk3566 query does not select an rk3568 base (and vice versa) and that an SoC-less tree still selects by coverage

## 5. Documentation and checks

- [x] 5.1 Update the AGENTS.md reference-bases bullet to list the rk3566/rk3568 BSP matrix and remove the "not yet registered" note
- [x] 5.2 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass

## 6. Base channel naming

- [x] 6.1 Rename base ids/files to `<soc>-<channel>-<version>` (channel `bsp`), keeping the source branch in `revision`; regenerate `data/bases/` and delete the old `*-develop-*` DTBs; verify `load_registry` loads 16 entries and the rk3326/rk356x fixtures still select a base
- [x] 6.2 Update the `bases.py` schema (`channel` required, `revision`), `pretty` meta (`channel`/`branch`), the result.html label, and the base tests; verify pytest/ruff/compileall

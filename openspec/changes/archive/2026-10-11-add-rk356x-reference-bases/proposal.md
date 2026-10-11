## Why

The readable-DTS path base-strips only rk3326 uploads; an rk3566/rk3568 DTB falls
below `BASE_MATCH_FLOOR` against every committed base and renders flat, so a
reviewer sees Boilerplate SoC content instead of the board delta. The service
already extracts `root.soc` for these chips, so the gap is the reference-base
registry and its SoC scoping, not the fingerprint.

## What Changes

- Register rk3566 and rk3568 reference bases for the BSP branches that ship
  rk356x device trees: `develop-4.19`, `develop-5.10`, `develop-6.1`,
  `develop-6.6`, `develop-6.12` (rk356x is absent from `develop-4.4`). One
  cloned tree per branch serves both SoCs.
- Generalize `build_bases` synthetic construction: take the SoC `compatible`
  from the branch row instead of hardcoding rk3326, and synthesize the stub
  board labels a SoC dtsi references but does not define (`vdd_logic` on
  4.19/5.10). Point every row at the authoritative `kernel/<branch>/` clones.
- Rebuild and commit all 16 `data/bases/*.dtb` plus `manifest.json` from
  `kernel/` (the rk3326 bases are regenerated too; their `.dtb` bytes change).
- Rename base ids/files to `<soc>-<channel>-<version>` so the source channel is
  explicit (`bsp` now, `mainline` later); the manifest keeps the real source
  branch in `revision` (e.g. `rk3326-bsp-5.10` → `revision: develop-5.10`).
- Make base selection SoC-scoped in `select_base`: when the query's root SoC is
  known, only consider bases for that SoC; fall back to coverage-only selection
  when the SoC is unknown or no same-SoC base exists.
- **BREAKING** (registry contents only): every base `.dtb` is regenerated, so
  `registry_revision` changes and all cached renders under `var/dts/` are
  invalidated.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `dtb-dts-rendering`: the BSP-generation classification requirement gains
  SoC-scoped selection and the registry now covers rk3566/rk3568 generations.

## Impact

- `dtbid/build_bases.py` (branch matrix, per-row `compatible`, stub labels),
  `dtbid/dtsdelta.py` (`select_base` SoC scope), `dtbid/pretty.py` (pass query
  SoC), `dtbid/bases.py` (unchanged; `soc` already required).
- `data/bases/manifest.json` + new committed `.dtb` files (~10).
- `AGENTS.md` already documents the gitignored `kernel/` trees.
- Out of scope: fingerprint vocabulary, catalog, families, matching, overlay
  generation for rk356x; only the readable-DTS/base-stripping path changes.
- New tests: rk356x base selection, sibling-SoC gating, stub-label compile.

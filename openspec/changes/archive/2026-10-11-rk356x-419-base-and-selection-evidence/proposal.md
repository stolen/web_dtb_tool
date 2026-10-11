## Why

The rk3566/rk3568 `develop-4.19` reference base is built SoC-dtsi-only, so it omits
the shared `rk3568-linux.dtsi` content (chosen, fiq-debugger, debug, cspmu) that a
real 4.19 board actually carries. A `cspmu@fd90c000` node therefore looks like a
"5.10+" signature when it is present in 4.19's own source, sending a user to the
wrong conclusion about base selection. Separately, the rendered DTS names a base
but gives no reason, so a close call cannot be audited.

## What Changes

- Complete the rk356x `develop-4.19` base by compiling it against
  `rk3566.dtsi`/`rk3568.dtsi` **plus** `rk3568-linux.dtsi`, with the board labels
  that file references stubbed before the include.
- Regenerate the two committed 4.19 base DTBs and their manifest `includes`.
- Surface base-selection evidence: emit a compact ranked coverage block in the
  reconstructed DTS header, listing the same-SoC candidate bases and scores that
  drove the selection.
- **BREAKING** (cache only): bump `pretty.RENDER_VERSION`; previously cached
  renderings and their evidence are invalidated and regenerated.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `dtb-dts-rendering`: classify each DTB against candidate bases that are
  scope-matched per BSP generation, and record the ranked candidate coverage that
  justifies the selected base in the rendered output.

## Impact

- `dtbid/build_bases.py`: remove the `develop-4.19` SoC-only special case; add the
  required `dt-bindings` include and board-label stubs, ordered before the linux
  include.
- `data/bases/rk3566-bsp-4.19.dtb`, `data/bases/rk3568-bsp-4.19.dtb`,
  `data/bases/manifest.json`: regenerated.
- `dtbid/dtsdelta.py`: `select_base` exposes ranked same-SoC candidate scores;
  `render_delta` renders the evidence block.
- `dtbid/pretty.py`: plumb candidates through `build_readable`; bump
  `RENDER_VERSION`.
- `tests/`: base-selection and rendering coverage.
- No change to family matching, the store, or the catalog.

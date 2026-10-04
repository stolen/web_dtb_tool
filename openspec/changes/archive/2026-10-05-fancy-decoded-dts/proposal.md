# Fancy decoded DTS

## Why

The decoded device tree is the "explore the technology" payoff, but today it is a
raw, un-stripped `text/plain` dump opened as a separate document via
`/r/<md5>/dts`. Most of a stock RK3326 tree is common SoC boilerplate — 405 of 471
nodes in a sampled stock DTB match a compiled vendor base — and phandles are
unresolved integers, so the board-specific differences that matter drown. The
pipeline also shells out to an external sibling checkout (`dtspretty`), which the
project intends to absorb.

## What Changes

- Decode a DTB into a readable DTS, then **strip common SoC content** by diffing
  it against committed reference base DTBs and emit `#include "rk3326.dtsi"`
  (plus the companion linux layer) with a comment naming the matched BSP
  generation.
- Add a **candidate base registry** keyed by `(SoC, BSP branch)` covering the two
  generations present in the corpus — rockchip `develop-4.4` and `develop-5.10` —
  select the best by canonical node/property coverage, and fall back to the
  current flat render when no candidate matches.
- **Canonicalize phandles** to labels/paths before comparison so equal hardware
  with different phandle allocation still compares equal.
- Render the decoded DTS **inline on the result page** in a scrollable component
  (lazy-loaded) instead of opening a new document.
- **Absorb dtspretty and the in-tree `fdt` parser** into this repo, removing the
  subprocess and external checkout dependency.
- **Non-goal**: `.dtbo` overlay generation (overlay_server's `rocknix_dtbo.py`) is
  deferred to a separate change.

## Capabilities

### New Capabilities
- `dtb-dts-rendering`: decode a DTB into a human-readable, reference-resolved DTS;
  classify its BSP generation; strip SoC-common content against a base registry;
  and emit `#include` directives plus a board delta.

### Modified Capabilities
- `device-lookup-web`: the "Readable device tree" requirement changes from
  "available" to rendering the decoded tree inline in a scrollable component on
  the result page.

## Impact

- `dtbid/pretty.py` becomes an in-process renderer; new modules for base
  registry, phandle canonicalization, and tree diffing; absorbed dtspretty
  modules and the `fdt` parser.
- `dtbid/config.py` gains base-registry and rendering paths, replacing the
  `DTSPRETTY_DIR` dependency.
- `dtbid/app.py`, `templates/result.html`, `static/style.css` (reuse existing
  `pre.dts`) for the inline viewer.
- New committed reference bases under `data/bases/` with an offline regeneration
  script; `openspec/specs/` gains `dtb-dts-rendering` and updates
  `device-lookup-web`.
- New tests for canonicalization, base selection, stripping, and the viewer.

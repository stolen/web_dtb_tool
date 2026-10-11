## Context

See `proposal.md` for motivation.

- `dtbid/build_bases.py` compiles one synthetic base DTB per `(SoC, BSP branch)`
  from a list of `#include`s plus optional stub labels, then writes
  `data/bases/manifest.json`. `_SOC_ONLY_BRANCHES = ("develop-4.19",)` makes the
  rk356x 4.19 rows include only the SoC dtsi; every other rk356x row also
  includes `rk3568-linux.dtsi`.
- dtc resolves label **references**: a top-level `&label { }` node reference
  must have its label defined earlier in the translation unit, while a property
  phandle reference (`<&label>`) is deferred and may appear before its
  definition. The existing order (stubs after all includes) works only because
  `vdd_logic` is used as a property reference.
- `select_base` (`dtbid/dtsdelta.py`) already computes per-candidate coverage but
  discards everything except the winner; `render_delta` emits the header.
- Rendering is cached on disk under `pretty.RENDER_VERSION` + `registry_revision()`
  + rules revision. `registry_revision()` hashes every base DTB, so changing a
  base invalidates affected renders even without a version bump.
- Blast radius is small: the base registry feeds `dtbid/pretty.py` only; family
  matching, the store, and the catalog are untouched.

## Goals / Non-Goals

**Goals:**
- The rk356x `develop-4.19` base accounts for the shared `rk3568-linux.dtsi`
  content its boards carry, so that content is stripped rather than reported as
  board-specific.
- A produced readable tree records why a base was selected.

**Non-Goals:**
- Changing the coverage metric or selection rule; selection behavior is expected
  to be unchanged for existing corpus boards.
- Removing the board-coupling that exists in 4.19's `rk3568-linux.dtsi`.
- Making reconstructed DTS byte-identical to the source board (the tool is
  similarity + evidence, not exact reconstruction).

## Decisions

**Include `rk3568-linux.dtsi` for rk356x 4.19 with board-label stubs.**
Compiling `rk3566.dtsi`/`rk3568.dtsi` + `rk3568-linux.dtsi` and stubbing the
labels that file references raises RG503 coverage `0.6874 -> 0.6956` and strips
`fiq-debugger`, `debug`, and `cspmu` from the delta, which is the observable
behavior the proposal asks for.
_Alternatives:_ keep the SoC-only base (the bug being fixed); or synthesize only
the common linux nodes and skip the file (the base DTB would then no longer match
the `#include` it advertises).

**Emit stubs before the linux include and add the missing dt-bindings include.**
Because dtc needs top-level `&label { }` targets defined earlier, the 4.19 board
labels (`hdmi_sound`, `hp_det`, `rk809_codec`, `rk_headset`) must be declared
ahead of `#include "rk3568-linux.dtsi"`; `vdd_logic` is a deferred property
reference and can stay anywhere. The file also uses `GPIO_ACTIVE_HIGH`, so the
rk356x synthetic board needs `#include <dt-bindings/gpio/gpio.h>` (the SoC dtsi
already pulls `arm-gic.h`, `irq.h`, and `pinctrl/rockchip.h`).
_Alternative:_ post-process the compiled base to drop board nodes - rejected as
extra machinery for no behavioral gain.

**Accept the board-coupled nodes in the base.** 4.19's `rk3568-linux.dtsi`
defines `rk809-sound`/`rk809_codec`/`rk_headset`, so they enter the base. For a
board without them the delta gains two `status = "disabled"` refs and the
compiled base grows by ~12 nodes. This is the price of using the branch's real
source file; it keeps the base faithful and consistent with the other branches.

**Surface evidence inline, not behind a request.** Measured on the RG503:
`parse_tree` (decode+deref) `64.1 ms`, base selection `0.67 ms`, full evidence
(ranked scores) `1.18 ms` - about 1.8% of decoding, under the 30% bar, so the
block is written into the DTS header rather than fetched separately.

**Show ranked coverage, not the winner/runner-up feature diff.** The diff is
dominated by node-rename artifacts (5.10 renames `gpio@` -> `gpio0@`), so it
would imply the selection rested on node naming. A candidate/score table is
accurate and compact.

**Plumb candidates from `select_base` and bump `RENDER_VERSION`.** `select_base`
returns the ranked same-SoC `(entry, score)` list alongside the winner;
`build_readable` passes it to `render_delta`, which renders the block after the
`#include`s when a base was selected. `RENDER_VERSION` is bumped for the format
change; `registry_revision()` independently invalidates renders when base bytes
change.

## Risks / Trade-offs

- [A stronger 4.19 base could flip a borderline 5.10/6.x board to 4.19] -> Only
  two rk356x boards exist in the corpus and neither flips; add a regression test
  for the rk3566 fixture and the RG503 case.
- [Board-coupled stub nodes pollute the base and add delete refs] -> Documented;
  the delta cost is two refs, and the base only feeds rendering.
- [Base regeneration needs `kernel/` trees plus `cpp`/`dtc`, which CI lacks] ->
  Regenerate the two committed DTBs offline and commit them with the manifest;
  tests read the committed artifacts.
- [Evidence text is baked into cached and downloadable DTS] -> Intended; cache
  invalidation is explicit via `RENDER_VERSION` and `registry_revision()`.

## Migration Plan

1. Update `build_bases.py` (drop the SoC-only case, add the include and stubs).
2. Regenerate `rk3566-bsp-4.19.dtb`, `rk3568-bsp-4.19.dtb`, and `manifest.json`.
3. Add candidate evidence to `select_base`/`render_delta`/`build_readable`; bump
   `RENDER_VERSION`.
4. Run `pytest`, `ruff check dtbid tests`, and `compileall`.
Rollback: revert the committed bases, the manifest, and `RENDER_VERSION`; the
registry revision returns to its prior value and renders regenerate.

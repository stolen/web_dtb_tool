## 1. Complete the rk356x develop-4.19 base

- [x] 1.1 In `dtbid/build_bases.py`, drop the `_SOC_ONLY_BRANCHES` special case so rk356x `develop-4.19` includes `rk3568-linux.dtsi`; add `#include <dt-bindings/gpio/gpio.h>` to the rk356x synthetic board; add the 4.19 board-label stubs (`hdmi_sound`, `hp_det`, `rk809_codec`, `rk_headset`) and emit all stubs before the last `#include`. Verify `ruff check dtbid` and `.venv/bin/python -m compileall -q dtbid` are clean.
- [x] 1.2 Regenerate the bases with the checked-out kernel trees and confirm only `rk3566-bsp-4.19.dtb` and `rk3568-bsp-4.19.dtb` change (all other committed DTBs byte-identical). Verify each new base parses and contains a `cspmu@fd90c000` node; note that `build --only` rewrites the manifest with a single entry, so use a full build (or repair the manifest) and confirm it lists both `rk3566.dtsi` and `rk3568-linux.dtsi` for the two 4.19 rk356x entries.
- [x] 1.3 Confirm the reconstructed delta for `user_dtbs/rk3566-rg503-4.19.172.dtb` selects `rk3566-bsp-4.19` and no longer emits `fiq-debugger`, `debug@fd904000`, or `cspmu@fd90c000` as board content.

## 2. Surface base-selection evidence

- [x] 2.1 Have `select_base` return the ranked `(entry, score)` candidates for the chosen SoC scope alongside the selected base, without changing which base wins. Verify with a unit test that the selected base is the top candidate.
- [x] 2.2 In `render_delta`, render a ranked candidate/score block after the `#include`s when a base was selected, marking the selected base; thread the candidates through `build_readable`. Bump `pretty.RENDER_VERSION`. Verify the rendered DTS for a matched DTB contains the block and the score table.
- [x] 2.3 Verify a flat render (no base above the floor) contains no base-selection evidence, and that re-rendering is deterministic and cached under the new `RENDER_VERSION`.

## 3. Tests and checks

- [x] 3.1 Add a base-selection test asserting the RG503 DTB selects `rk3566-bsp-4.19` and that its rendered delta omits the shared SoC-linux nodes.
- [x] 3.2 Add a regression test that the `rk3566_evb` fixture still selects an rk3566 base and that no existing corpus board changes selection.
- [x] 3.3 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; all pass.

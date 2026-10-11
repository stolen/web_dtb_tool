## Context

See proposal.md - Why. Current constraints that shape the approach:

- `data/bases/manifest.json` already carries a per-entry `soc` field, required by
  `bases._parse_base`, but `dtsdelta.select_base` ignores it and picks the
  highest `coverage()` across every base.
- `build_bases._synthetic_board` hardcodes `compatible = "rockchip,rk3326"` and
  the `BRANCHES` rows hardcode rk3326 includes.
- Verified measurements (see exploration): the sjgam rk3566 EVB reaches coverage
  0.80 against an rk356x synthetic base and 0.10 against every rk3326 base;
  rk3566 vs rk3568 bases differ by only ~0.003.
- The rk356x SoC dtsi is not self-contained: `develop-4.19`/`develop-5.10`
  `rk3568.dtsi` `rkvdec` references the board-supplied `vdd_logic` label, so a
  synthetic SoC-only base fails to compile without it.

## Goals / Non-Goals

**Goals:**
- Commit base-originated rk3566/rk3568 readable-DTS support for the 5 branches
  that ship rk356x trees.
- Rebuild every reference base from the authoritative `kernel/<branch>/` clones
  (rk3326 and rk356x alike).
- Make base selection deterministic between sibling SoCs.

**Non-Goals:**
- Any rk356x fingerprinting, catalog, family, matching, or overlay work.
- Basing rk356x generations on a specific vendor board (EVB) rather than the SoC.

## Decisions

### SoC-scoped selection keyed on the root compatible
`select_base` derives the query SoC from the parsed root `compatible` (same
`rk[0-9]+` rule as `fingerprint._root`), filters candidates to matching `soc`,
and falls back to all bases when the SoC is unknown or no same-SoC base exists.
An optional `soc=` argument overrides derivation for tests. Alternatives:
coverage-only (rejected - rk3566 base is a near-superset of rk3568 and the margin
is noise); passing SoC from `pretty` (rejected - `select_base` already receives
the tree, so deriving internally avoids touching every call site).

### Synthetic SoC base plus declared stub labels
`BRANCHES` rows gain an `soc` compatible and a per-branch `stubs` mapping;
`_synthetic_board` emits one placeholder node per stub label so the SoC dtsi's
unresolved references compile. Every rk356x branch needs `vdd_logic` (in
`rk3568.dtsi` on 4.19/5.10 and `rk356x.dtsi` on 6.x). The stub node is a
base-only artifact: its path is never emitted in a delta, and because the stub
uses the same label name the query uses, `rkvdec.vdec-supply` resolves to the
same `&vdd_logic` token and is omitted from the diff. Alternatives: include the
EVB board dtsi (rejected - injects board content into the "SoC" base and
misrepresents the `#include` set); `dtc -f` (rejected - leaves dangling phandles
that corrupt canonical tokens).

### develop-4.19 bases are SoC-dtsi-only
`develop-4.19`'s `rk3568-linux.dtsi` is board-coupled: it uses `GPIO_ACTIVE_HIGH`
and merges board nodes (`hdmi_sound`, `rk809_codec`, `rk_headset`, `hp_det`)
that a real board defines. Including it would require a cascade of stub labels;
because those labels carry `status = "okay"` and are merged with `&label {}`,
the stubs would make `render_delta` emit a spurious `&label { status =
"disabled"; }` for real 4.19 boards. So the 4.19 base includes only the SoC dtsi
and its `rk3568-linux.dtsi` glue renders as delta content. The other four
branches are clean and include `rk3568-linux.dtsi`. Verified: all 10 rk356x bases
compile.

### One tree per branch, two rows
Each `(soc, bsp)` pair is a row, but both rk3566 and rk3568 rows for a branch
share one cloned tree via `DTBID_TREE_RK356X_<branch>`. Includes are
`<soc>.dtsi` plus `rk3568-linux.dtsi` (there is no `rk3566-linux.dtsi`), except
`develop-4.19`, which is SoC-dtsi-only per the decision above.

### Base id encodes the source channel
Base ids and file names are `<soc>-<channel>-<version>`, where `channel` is
`bsp` now and `mainline` once mainline bases exist. The manifest keeps the true
source branch separately in `revision`, so `rk3326-bsp-5.10` still records
`revision: develop-5.10`. Selection and coverage key on `id`/`soc` and are
unaffected; `pretty` meta exposes `channel` and `branch` (the existing `revision`
meta key stays the registry revision used by the render cache).

### `kernel/` clones are the authoritative base sources
The committed `data/bases/*.dtb` are regenerated from the `kernel/<branch>/`
shallow clones, and every row's `tree_default` is `kernel/<branch>/`, so one
`build_bases` run rebuilds all 16 bases with no env vars. This supersedes the
older per-host `linux-rockchip` default. Consequence: the rk3326 base bytes also
change because the clones sit at branch tips, but `registry_revision` covers
that automatically.

### Cache invalidation is automatic
`registry_revision()` hashes every base DTB, so rebuilding bases changes
`src/render` meta and re-renders previously-flat uploads, including rk356x. No
`RENDER_VERSION` bump is required.

## Risks / Trade-offs

- [Future BSP branches expose other dangling board labels] -> `build` fails
  loudly per branch; add the label to that row's `stubs` and rebuild.
- [Committed base DTBs depend on the exact BSP tree revision] -> record the
  branch in the manifest row (already present) and regenerate only on demand.
- [Deriving SoC internally makes `select_base` less pure] -> covered by an
  explicit `soc=` override and unit tests for the unknown-SoC fallback.
- [10 new committed `.dtb` files grow the repo ~1.2 MB] -> acceptable; mirrors
  the existing rk3326 bases.

## Migration Plan

1. Generalize `build_bases`; add the rk3566/rk3568 rows and stub support.
2. Wire the `DTBID_TREE_RK356X_*` env vars to `kernel/<branch>/`.
3. Build bases into `data/bases/`, review, commit DTBs + manifest.
4. Add the SoC scope to `select_base` and pass it through `pretty`.
5. Verify an rk356x upload (sjgam EVB) renders base-stripped; rollback is
   reverting the committed bases and the `select_base` change together.

## Open Questions

None blocking.

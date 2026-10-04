## Context

See proposal.md — Why. Relevant current state:

- `dtbid/pretty.py` shells out to `../dtspretty/dtspretty.py` (`pretty.py:25`),
  which decompiles the DTB with the in-tree `fdt` parser and then runs
  `parse_dts_content` → `parse_dts_symbols` → `dereference_phandles` →
  `generate_restored_dts`. `generate_restored_dts.py:59-64` already emits
  `$includes` as `#include` lines; today only `$mapping-*` bindings populate it.
- The result page links to a `text/plain` response (`app.py:96-106`,
  `result.html:114`). `static/style.css:120` already defines `pre.dts` but
  nothing uses it.
- A Rockchip `5.10.160` vendor tree is available at
  `/home/stolen/soft/linux-rockchip`; `cpp` and `dtc` (1.8.1) are installed.
- Measured against a corpus sample: 405/471 nodes of a stock DTB match a
  compiled vendor base. The corpus splits into two BSP generations by the root
  bus node: `/bus` (rockchip `develop-5.10`) and `/amba` with
  `hevc_service@ff440000` (rockchip `develop-4.4`). Both branches ship
  `rk3326.dtsi` (which includes `px30.dtsi`) and `rk3326-linux.dtsi`.

## Goals / Non-Goals

**Goals:**
- Replace SoC-common content with `#include` directives naming the matched BSP.
- Select the correct generation automatically for both corpus generations.
- Compare properties independently of phandle allocation.
- Render the tree inline, lazily, in a scrollable component.
- Run the pipeline in-process with no external checkout dependency.

**Non-Goals:**
- Byte-perfect recompilable DTS; the output is a best-effort reconstruction.
- SoCs other than RK3326.
- `.dtbo` overlay generation.

## Decisions

### Base registry: precompiled, committed, with provenance
Build one base DTB per `(SoC, BSP branch)` and commit it under `data/bases/`
alongside a manifest recording the branch, the include list, and the source
revision. A dev-only regeneration script compiles each base with `cpp` + `dtc -@`
(so `__symbols__` is present for canonicalization). Runtime is fully offline and
needs no kernel tree or toolchain.

- Alternatives: compile at bootstrap from a local checkout (runtime/toolchain
  coupling, and the 4.4 tree is absent); diff against corpus EVB DTBs (weaker,
  and the emitted include would be inferred rather than derived).

### Base unit = include list + its compiled DTB
Each base is compiled from a minimal synthetic board DTS that includes exactly
the files the output will `#include`. This keeps the diff base and the emitted
include list identical, so a stripped node is always covered by an include. The
initial include set per branch is `rk3326.dtsi` (transitively `px30.dtsi`) and
`rk3326-linux.dtsi`; the linux layer is included because stock DTBs carry its
`chosen`/`bootargs`/`fiq-debugger`/mmc-alias nodes.

- Alternative: compile the vendor `rk3326-evb-lp3-v12-linux.dts` directly and
  emit whatever it includes. Simpler, but drags EVB board nodes into the base
  and couples the include list to a board file we do not otherwise need.

### Selection by canonical coverage
Select the candidate maximizing `|canonical(query) ∩ canonical(base)| /
|canonical(query)|`, computed over node paths and property values. Emit an
include only above a coverage floor; below it, fall back to the current flat
render with no include. Store the score in the result so the UI can disclose it.

- Alternative: match on root `compatible` only — unreliable, since clones reuse
  `rockchip,rk3326-evb-lp3-v12-linux` and `rockchip,rk3326-odroidgo3-linux`.

### Canonicalize phandles for comparison
For each tree, build `phandle → path` and `path → label` from `__symbols__`.
Normalize every cell that is a known phandle to `&label` (or `&{/path}` when no
label exists) on both sides, then compare. Unresolvable cells fall back to
numeric comparison and are marked as low-confidence differences. dtspretty's
rule-driven dereference is retained for display formatting, but equality relies
on canonicalization rather than the rule set.

- Alternative: rely on dtspretty rules alone; their coverage is incomplete and a
  missing rule turns an equal property into a false difference.

### Delta rendering anchored on labels
For nodes present in the base, emit label-anchored overrides (`&label { ... };`)
containing only changed or added properties. Emit full subtrees for nodes absent
from the base. Nodes present in the base but absent from the input are emitted as
`status = "disabled"` only when the base node had `status`, otherwise omitted.

- Alternatives: re-emit whole changed nodes (noisy, defeats the goal); or emit
  `/delete-node/` (risky, can break compilation).

### In-process absorption
Move the dtspretty modules (`dts_parser`, `parse_dts_symbols`,
`dereference_phandles`, `generate_restored_dts`) and the `fdt` parser into
`dtbid/`; `pretty.py` calls them directly. Remove the subprocess and the
`DTSPRETTY_DIR` config, replacing it with base-registry paths.

- Alternative: keep the subprocess; rejected because the repo intends to absorb
  these tools and in-process is simpler to test.

### Inline viewer
Replace the out-link with a lazy-loaded scrollable `pre.dts` panel on the result
page, fed by a JSON/plain endpoint; keep `/r/<md5>/dts` as a downloadable
plain-text endpoint. Highlighting, if added, uses a small in-repo tokenizer with
no new dependency.

## Risks / Trade-offs

- [Phandle canonicalization misses an unresolved reference] → Fall back to path
  comparison and flag the property as a low-confidence difference rather than a
  hard miss.
- [Wrong generation selected for an unknown or mixed BSP] → Coverage floor plus
  a per-base score; below the floor, emit no include and render flat.
- [Committed base DTBs drift from their manifest/source] → Regeneration script
  writes the manifest (branch, revision, includes) in the same run; treat bases
  as generated artifacts.
- [Repo size / licensing of committed bases] → Keep to a small fixed set of small
  base DTBs; record upstream provenance and regenerate rather than hand-edit.
- [Reconstruction is not always directly recompilable] → Best-effort output; the
  BSP comment makes clear it is a reconstruction, and the flat render remains
  available as a fallback.

## Migration Plan

1. Add the base registry (`data/bases/`), its manifest, and the regeneration
   script; no change to stored DTBs.
2. Switch `pretty.py` to the in-process pipeline and delete the `DTSPRETTY_DIR`
   dependency once absorbed.
3. Update the result view and styles for the inline panel.
4. Rendered DTS caches are regenerated on demand; no data migration. Rollback is
   reverting the change; stored DTBs are unaffected.

## Open Questions

- Whether to expose the base-match score in the UI (planned) or keep it
  internal.

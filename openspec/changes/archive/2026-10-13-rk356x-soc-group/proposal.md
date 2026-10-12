## Why

rk3566 and rk3568 are near-identical SoCs that share one vendor kernel tree and
are easily confused in practice. The service scopes its families, catalog, and
reference bases by the SoC detected from a DTB's root `compatible`, so a
mislabeled board becomes structurally unreachable and mis-rendered. This is
already true in the tree: `user_dtbs/rk3568-rg-ds.dtb` ("Anbernic RG DS")
declares `rockchip,rk3566` / `rockchip,rk3566-rk817-tablet` yet carries the
rk3568 peripheral set (three PCIe controllers, three SATA controllers) and
scores 0.8048 against `rk3568-bsp-6.1` versus 0.7573 against `rk3566-bsp-6.1`.
The rk3326 knowledge base also currently carries two rk3566 families (`cb408`,
`rg503`), so the contamination is present today and will recur for every future
rk356x board.

## What Changes

- Introduce a **SoC group**: a named set of sibling SoCs that share one knowledge
  unit across reference bases, curated families, and the catalog. Define
  `rk356x = {rk3566, rk3568}`; every other SoC remains its own singleton group.
- Move the rk3566 families `cb408` (CB-408) and `rg503` (Anbernic RG503) out of
  `data/vendor_refs/rk3326/` and into the `rk356x` knowledge unit, so
  `data/vendor_refs/rk3326/families.yaml` holds only rk3326 devices.
- Add an "Anbernic RG DS" family, sourced from
  `user_dtbs/rk3568-rg-ds.dtb`, to the same `rk356x` unit.
- Group the reference bases: keep one row per `(SoC, BSP generation)` but place
  the rk3566 and rk3568 rows in a single `rk356x` registry, so base selection
  pools them and chooses by coverage. Resolve thin margins by preferring the
  base whose SoC matches the DTB's detected SoC, so near-identical genuine
  rk3566 boards keep an `rk3566` base while the RG DS's larger margin selects
  `rk3568`.
- Scope family matching and the generated catalog by SoC group rather than by
  SoC.
- **BREAKING** (data layout and cache keys only): the knowledge-unit directory
  name for rk3566/rk3568 changes and manifest/base/catalog paths change, so the
  signature build key, `registry_revision`, and result keys change and existing
  cached signatures, rendered DTS, and results are invalidated automatically.

## Capabilities

### New Capabilities
- `soc-group`: a named set of sibling SoCs that share one knowledge unit (bases,
  curated families, catalog); defines the `rk356x = {rk3566, rk3568}` membership
  and the singleton default for ungrouped SoCs, and how a detected SoC resolves
  to its group.

### Modified Capabilities
- `curated-knowledge-base`: the crosswalk, family seeds, and vendored DTBs are
  addressed by SoC group instead of SoC; a group's `families.yaml` is the source
  of truth for the group, and no group may carry a device of a SoC outside it.
- `device-catalog`: a catalog is built and loaded per SoC group, and a query's
  detected SoC resolves to its group's catalog.
- `device-identification`: family matching is scoped to the query's SoC group
  rather than its SoC, with the all-groups fallback for an unknown SoC.
- `dtb-dts-rendering`: reference bases are organized per SoC group, base
  selection considers the group's bases, and the sibling-SoC restriction is
  replaced by group pooling with a detected-SoC tie-break.

## Impact

- Code: `dtbid/config.py`, `dtbid/kb.py`, `dtbid/bases.py`,
  `dtbid/build_bases.py`, `dtbid/dtsdelta.py`, `dtbid/app.py`,
  `dtbid/matching.py`, `dtbid/catalog.py`, `dtbid/curated.py`,
  `dtbid/families.py`, `dtbid/signatures.py`, `dtbid/results.py`,
  `dtbid/community.py`, `dtbid/pretty.py`.
- Data: `data/vendor_refs/rk3566/` + `data/vendor_refs/rk3568/` → a single
  `rk356x/` unit (hosting `cb408`, `rg503`, and the new RG DS family); the two
  cross-SoC entries removed from `data/vendor_refs/rk3326/curated.json` and
  `families.yaml`, with `manifest.json`/`construction_report.json` regenerated;
  the two vendored DTBs relocated; `data/bases/rk3566/` + `data/bases/rk3568/`
  regrouped; `data/catalogs/rk356x.json`.
- Tests: `tests/test_dtsdelta.py` (sibling-scope scenario), `tests/test_kb.py`,
  `tests/test_curated.py`, `tests/test_catalog.py`, `tests/test_community.py`,
  `tests/test_build_bases.py`, `tests/test_app.py`.
- Docs: `AGENTS.md` domain notes (per-SoC → per-group knowledge, rk356x
  membership, RG DS family).

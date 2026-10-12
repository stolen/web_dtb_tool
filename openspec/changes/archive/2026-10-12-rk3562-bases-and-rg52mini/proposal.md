## Why

The service recognizes neither the rk3562 SoC's BSP generations nor any rk3562
device: there is no rk3562 reference base, so an rk3562 upload (for example the
AISLPC RG52 Mini, `compatible = "aislpc,rg52mini", "rockchip,rk3562"`) renders
flat, and there is no rk3562 family catalog, so it cannot be named. rk3562 ships
in four of the cloned BSP branches and its RG52 Mini boards are already present
in the corpus, so the missing pieces are the reference bases and the curated
family, not the fingerprint.

This change assumes the per-SoC layout from `per-soc-knowledge-base` and must
land after it.

## What Changes

- Register rk3562 reference bases for the BSP branches that ship rk3562 device
  trees: `develop-5.10`, `develop-6.1`, `develop-6.6`, `develop-6.12`
  (rk3562 is absent from `develop-4.19` and `develop-4.4`). Each base is the
  synthetic SoC base (`rk3562.dtsi` + `rk3562-linux.dtsi`); unlike rk356x, no
  stub board labels are required and all four compile cleanly.
- Build and commit `data/bases/rk3562/{manifest.json,<soc>-bsp-<version>.dtb}`.
- Add the rk3562 knowledge directory `data/vendor_refs/rk3562/` with a
  `curated.json` and `families.yaml`, and vendor **both** rk3562 RG52 Mini DTBs
  from `user_dtbs/` under `data/vendor_refs/rk3562/local/`.
- Seed a family named **"RG52 mini"** (id `rg52mini`) whose canonical reference
  is `3ac1997245a2697f9cedf93000689fa4`; the sibling DTB
  `2cc3cda39805483d2c213573e98a35fb` becomes a variant (identity similarity
  0.9994, differing only in panel rotation and an i2s pinctrl group).
- Build the rk3562 manifest and catalog. The family declares no `mainline_target`
  because no rk3562 mainline profiles exist; it identifies without an actionable
  target.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `dtb-dts-rendering`: the reference-base registry gains rk3562 BSP generations,
  so an rk3562 upload is base-stripped against its own SoC's base.
- `curated-knowledge-base`: the rk3562 curated inventory and a seeded "RG52 mini"
  family are added, sourced from two locally vendored corpus DTBs.

The rk3562 catalog is produced by the per-SoC catalog behavior introduced in
`per-soc-knowledge-base`; it instantiates that capability rather than changing
it, so `device-catalog` has no delta here.

## Impact

- `dtbid/build_bases.py` (rk3562 branch rows; `_tree_env` for `rk3562`),
  `data/bases/rk3562/` (manifest + 4 DTBs).
- `data/vendor_refs/rk3562/{curated.json,families.yaml,manifest.json,
  construction_report.json,local/…}`.
- `data/catalogs/rk3562.json`; `data/profiles/rk3562.yaml` is not added.
- Tests for rk3562 base selection and family assignment; `AGENTS.md` domain notes.
- Out of scope: rk3562 fingerprint vocabulary, overlay generation, and a
  mainline target; only base-stripping and family identification are added.

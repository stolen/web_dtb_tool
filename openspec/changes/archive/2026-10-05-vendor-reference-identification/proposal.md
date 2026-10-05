## Why

The service compares a vendor BSP device tree directly against mainline `.dts` fingerprints, but those are two different languages (compatible strings, joypad driver names, node shapes). Measured on the corpus, this under-scores known clones — Kinhank K36 scores `0.5714` against its own logical target `eeclone` and ties with `xu10` — while a vendor-to-vendor, full-tree comparison cleanly separates families (same device across sources `>= 0.80`, different device `<= 0.57`). Comparing against reference vendor DTBs, each mapped to a mainline target, removes the mismatch instead of tuning around it.

## What Changes

- Introduce a curated **vendor reference catalog**: each family carries a reference DTB, a set of variant DTBs (vendor stock, ArkOS, corpus picks), and an explicit `mainline_target`.
- Vendor external sources (AeolusUX `R36S-DTB`, ArkOS DTBs) as **committed** DTBs under `data/vendor_refs/`, described by a committed manifest; corpus clustering *proposes* families, the manifest is the source of truth (C3).
- Add **canonical device-tree comparison**: symbolic dereference to a canonical tree, flat feature sets, deviation sets against a family reference, and Jaccard similarity.
- Replace the matching pipeline with a cascade: coarse prefilter → structural family confirmation → deviation-set candidate retrieval → precise full-tree score → reference family plus mapped mainline target.
- **BREAKING** result contract: `closest_supported` / `mainline` ranking / `community` are replaced by reference family, mapped mainline target, precise score, and tree-diff evidence.

## Capabilities

### New Capabilities
- `dtb-tree-comparison`: canonical symbolic tree feature sets, deviation sets against a family reference, and similarity scoring that powers family selection, candidate retrieval, and the precise score.

### Modified Capabilities
- `device-catalog`: the reference set changes from mainline profiles to vendor reference families (reference + variants + `mainline_target`) built from a committed manifest and vendored DTBs; community feedback becomes names/provenance attached to references rather than a separate comparison tier.
- `device-identification`: matching changes from cross-tier weighted features to the family → deviation → precise cascade, with the reference family as the descriptive answer and the mapped mainline target as the actionable answer.
- `device-lookup-web`: the result view presents the matched reference family, its mapped mainline target, and a side-by-side device-tree diff as evidence, rendered from vendored client-side assets.

## Impact

- **Code**: `dtbid/catalog.py`, `dtbid/matching.py`, `dtbid/bootstrap.py`, `dtbid/app.py`, `dtbid/config.py`; a new tree-comparison module; result templates.
- **Data**: new committed `data/vendor_refs/` (vendored DTBs + manifest); `data/mainline_profiles.yaml` narrowed to target metadata; `var/index.sqlite3` gains canonical tree feature sets / deviation sets for stored uploads.
- **Specs**: `device-catalog` and `device-identification` requirements change; new `dtb-tree-comparison` capability.
- **Unaffected**: `overlay_server`, `dtspretty`, and the coarse `dtb-fingerprint` schema (retained as the prefilter and for evidence).

## Why

The reference catalog was a hand-seeded seven-family manifest pointing at
`user_dtbs/` picks, while three curated community collections
(`AeolusUX/R36S-DTB`, `Vi-K36/EE-Clones-DTB`, `lcdyk0517.github.io`) carry
labelled RK3326 DTBs for dozens of devices. Treating the upload tray as the
catalog conflated "previously seen files" with "known devices". The knowledge
base should be built from the curated collections, with `user_dtbs/` only
seeding the community corpus.

## What Changes

- Replace the seeded manifest with a curated knowledge base:
  `data/vendor_refs/curated.json` records each family's named variants, source,
  and reference; `dtbid.curated` vendors the DTBs and expands the crosswalk into
  `manifest.json`.
- Vendor the three external collections under `data/vendor_refs/<source>/`;
  builds stay offline.
- **BREAKING** manifest schema v2: variants become named objects, and
  `mainline_target` becomes optional (community families may have none).
- Report the matched variant's name in results.
- Import `user_dtbs/` into the community store under md5-stripped names and
  cluster community DTBs not covered by a curated family into a new-family
  suggestions report.

## Capabilities

### New Capabilities
- `curated-knowledge-base`: the curated crosswalk, its vendoring, and the
  generated manifest that defines reference families and named variants.

### Modified Capabilities
- `device-catalog`: the source of truth becomes the curated crosswalk; families
  carry named variants and an optional mainline target; the community corpus is
  imported with cleaned names and clustered for new-family suggestions.
- `device-identification`: the matched variant's name is reported.
- `dtb-store`: corpus import stores the original filename with md5 prefixes
  stripped.

## Impact

- **Code**: `dtbid/curated.py` (new), `dtbid/community.py` (new),
  `dtbid/vendorrefs.py`, `dtbid/matching.py`, `dtbid/catalog.py`,
  `dtbid/bootstrap.py`, `templates/result.html`.
- **Data**: `data/vendor_refs/curated.json`, `data/vendor_refs/manifest.json`,
  `data/vendor_refs/<source>/*.dtb`, `data/catalog.json`.
- **Removed**: `dtbid/vendor_seed.py` (superseded by the curated crosswalk).

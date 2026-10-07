## Why

The curated crosswalk grouped one family per product label, producing 52
families whose members often differ only in panel, audio, battery, button
mapping, storage, or wireless — configuration variants, not distinct boards.
Grouping and matching should use a board-identity metric that ignores those
dimensions, so curated lists collapse into far fewer families.

## What Changes

- Add a weighted **identity metric** in `dtbid/treecompare.py`: panel, audio, and
  battery features are ignored; regulator presence is ignored and only bucketed
  voltage values survive (so 1.8V vs 1.95V match, 1.8V vs 3.0V do not);
  button/joystick, storage, and wireless features are down-weighted.
- Re-derive the curated crosswalk into 9 board-level families by merging
  reference families whose identity similarity reaches `FAMILY_MERGE_THRESHOLD`.
- Use the identity metric for family coverage and the precise score in
  `dtbid/matching.py`; break equal scores by query coverage.

## Capabilities

### Modified Capabilities
- `curated-knowledge-base`: families are board-level; curated labels that differ
  only in configuration dimensions merge into one family.
- `device-identification`: the precise score and family coverage use the
  weighted identity metric; equal scores are broken by coverage.

## Impact

- **Code**: `dtbid/treecompare.py`, `dtbid/matching.py`, `dtbid/config.py`,
  `dtbid/curated.py`, `dtbid/community.py`.
- **Data**: `data/vendor_refs/curated.json` (9 families), `manifest.json`,
  `data/catalog.json`.

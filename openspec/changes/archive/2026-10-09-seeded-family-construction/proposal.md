## Why

Family names and reference DTBs are buried in the large hand-authored
`data/vendor_refs/curated.json`, and each reference is an opaque structural
medoid. That produces unstable references — `eeclone` currently points at a
stock DTB marked *shared by taizou* — and a comparison dropdown that shows ten
identical `R36S EE-Clone` rows. A short, readable YAML that declares each family
name and reference DTB, and that drives family construction, makes the family
structure explicit, reviewable, and stable.

## What Changes

- Add `data/vendor_refs/families.yaml`: one entry per family with a human name
  and a reference DTB md5. Each entry defines a **distinct** family.
- Family construction becomes **seeded**: every curated vendor DTB is assigned
  to the nearest declared reference by identity similarity; devices far from
  every reference form new families (single-linkage cluster, medoid reference,
  generated name).
- `curated.json` shrinks to an **inventory** (md5, vendored path, source,
  aliases); family names, reference selection, and membership become derived.
- Add configuration for the seed-assignment and far-pool clustering floors.
- Correct the `eeclone` reference to the `K36 Stock (Panel1)` DTB
  (`44a2d5ff435eadee4df36f1a4417ad45`).
- Present the comparison dropdown as `Reference` and `Variants` groups, give
  every variant a distinct label, and keep the reference as the default diff
  target.
- **BREAKING** family definitions are no longer authored by hand in
  `curated.json`; they are produced by YAML-seeded construction.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `curated-knowledge-base`: the YAML is the source of truth for family names
  and references; `curated.json` becomes inventory; construction assigns
  members and forms new families.
- `device-catalog`: families are defined by seeded construction (no longer
  "clustering may propose but not define"); new families are reported for
  review.
- `device-lookup-web`: the per-family comparison control groups the reference
  separately from variants, labels each option distinctly, and defaults to the
  reference.

## Impact

- Data: `data/vendor_refs/curated.json` (schema/role), new
  `data/vendor_refs/families.yaml`, regenerated `data/vendor_refs/manifest.json`.
- Code: `dtbid/curated.py` (new construction), a new construction module,
  `dtbid/config.py` (floors), `dtbid/vendorrefs.py` (`family_devices` labels),
  `templates/result.html` (grouped select).
- Product stance: construction runs over curated vendor DTBs only; `user_dtbs/`
  remains a matching corpus and never defines families.
- Matching results shift for `eeclone` because deviations are computed against
  the new reference.

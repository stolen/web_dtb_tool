## Context

The three curated collections overlap and disagree: the same DTB content can
appear under several product names, and some stock DTBs are byte-identical across
brands (e.g. `AeolusUX/RGB20S/rk3326-rgb20s-linux.dtb` equals its bundled
`rk3326-rg351mp-linux.dtb`). Structural clustering cannot separate these boards:
all curated RK3326 clone DTBs score `>= 0.85` Jaccard against each other, so a
threshold yields one supercluster. Curated labels must therefore drive family
membership.

## Decisions

### Curated crosswalk, not the upload tray
`data/vendor_refs/curated.json` is committed and hand-reviewed. A generator
derives each curated DTB's family and variant name from the source-native label
(lcdyk alias, Vi-K36 folder, AeolusUX folder), then a small rule table groups
variants into families. `dtbid.curated build` expands it into `manifest.json`.
- Why: labels are the only reliable family signal; the upload tray is a biased
  sample of failing/clone devices and must not define families.

### Vendored DTBs, offline builds
Curated DTBs are copied to `data/vendor_refs/<source>/<md5>__<basename>` and
committed; `fetch` re-downloads only missing files.
- Why: reproducible offline builds, matching the existing `data/bases/` pattern.

### Reference avoids shared content
The reference variant is the structural medoid among variants whose content is
unique to the family; shared stock DTBs are only used when a family has no unique
member.
- Why: a reference shared with another family makes matching tie and hides the
  actionable target (RGB20S vs RG351MP).

### Manifest schema v2
Variants become objects with `name`, `path`, `md5`, `source`, `aliases`; the
reference is one variant path; `mainline_target` is optional and validated only
when present.
- Why: variant names are user-visible; community families have no mainline
  equivalent.

### Community import and suggestions
`user_dtbs/` is imported under md5-stripped names; DTBs whose best curated-family
similarity is below `0.85` are clustered at `0.90` and proposed with names
blended from feedback labels and cleaned filenames.
- Why: `0.85` is where genuinely different families sit against clone
  references; below it, everything is a variant of an existing family.

## Risks / Trade-offs

- [Curated labels are noisy and many-to-many] -> a single source-native label
  picks one family per file; other labels are retained as aliases.
- [Shared stock DTBs appear in several families] -> accepted; references avoid
  them where possible.
- [Suggestion clustering single-linkage chains] -> the report is advisory and
  human-reviewed; the manifest only changes by hand.

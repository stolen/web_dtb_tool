## Context

Curated RK3326 DTBs share ~90% of their canonical tokens (the SoC substrate), so
raw Jaccard scores cluster every clone at `>= 0.85` and the small board-specific
deviations are lost in the noise. The previous crosswalk side-stepped this by
trusting product labels, which over-split boards that differ only in a panel or
amp. This change defines what a family difference *is* and lets the curated
labels merge accordingly.

## Decisions

### Weighted identity metric
`identity_tokens` transforms a tree's canonical feature set before comparison:
panel, audio, and battery tokens are dropped; regulator tokens are dropped
except bucketed `microvolt` values; button/joystick, storage, and wireless
tokens survive at `config.IDENTITY_LOW_WEIGHT`. `identity_similarity` is a
weighted Jaccard over the transformed sets.
- Why: it encodes exactly the dimensions the product owner called irrelevant for
  identity, and keeps the comparison explainable set logic.

### Voltage bucketing
Regulator min/max/suspend voltages are rounded to
`config.REGULATOR_VOLTAGE_BUCKET_UV` (0.5V) so `1.8V` and `1.95V` collapse while
`1.8V` and `3.0V` do not.
- Why: added/removed rails are noise, but a genuinely different rail voltage is
  a board difference.

### Merge threshold and family naming
Curated family references whose identity similarity reaches
`config.FAMILY_MERGE_THRESHOLD` (0.97) merge into one family. Merged families
take an explicit id, names, and mainline target from an anchor (e.g. the
`play_joystick` clone group is `eeclone`). Shared-content variants are claimed
by the first family in a fixed priority order so a DTB belongs to one family.
- Why: reference-level merging is stable where per-DTB single-linkage chains;
  explicit anchors keep names meaningful.

### Matching uses the same metric
Family coverage and the precise score use identity similarity/coverage; the raw
deviation set still retrieves variants (panel/audio differences distinguish
variants). Equal precise scores are broken by query coverage.
- Why: results should reflect how families were formed.

## Risks / Trade-offs

- [Coarse families reduce mainline-target precision] e.g. `r36s` merges R46H and
  RG351MP, so their queries recommend the `r36s` target. Mitigated by reporting
  the matched variant name and evidence, and by keeping the target optional.
- [Community filenames are noisy and identity scores are close] a mislabeled
  community DTB can land in a neighbouring family; the confidence level and
  ranked families surface the ambiguity rather than asserting a verdict.
- [Threshold is a tuning knob] `FAMILY_MERGE_THRESHOLD` is environment
  overridable; lowering it merges more, raising it splits more.

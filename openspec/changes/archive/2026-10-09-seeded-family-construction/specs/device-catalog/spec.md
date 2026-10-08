## ADDED Requirements

### Requirement: New-family construction report
When seeded construction forms new families from curated DTBs that are far from
every declared reference, the build SHALL report each new family with its
generated name, member count, and medoid reference so a reviewer can promote it
into `families.yaml`.

#### Scenario: Far families reported
- **WHEN** construction forms new families
- **THEN** the build reports each new family's name, size, and reference for review

#### Scenario: Promotion is explicit
- **WHEN** a reviewer accepts a reported family
- **THEN** adding it to `families.yaml` fixes its name and reference on the next build

## MODIFIED Requirements

### Requirement: Manifest is source of truth
The system SHALL treat the generated manifest as the authoritative definition of
reference families, their named variants, and their optional mainline targets.
The manifest SHALL be produced by YAML-seeded construction over curated vendored
DTBs, so construction defines the families rather than only proposing them.

#### Scenario: Manifest governs the catalog
- **WHEN** the catalog is built
- **THEN** its families and variants are exactly those produced by the build from `families.yaml` and the curated inventory

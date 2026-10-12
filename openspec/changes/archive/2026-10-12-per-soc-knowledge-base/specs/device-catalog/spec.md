## ADDED Requirements

### Requirement: SoC-scoped catalog
The system SHALL build and load a separate catalog per SoC, each carrying that
SoC's reference families, mainline targets, and community labels, and SHALL
resolve a query's SoC to its catalog. When a query's SoC is unknown, the system
SHALL present the union of all SoCs' families and targets so matching still
succeeds.

#### Scenario: Catalog selected by SoC
- **WHEN** a catalog is requested for an identified SoC
- **THEN** it contains only that SoC's families, targets, and labels

#### Scenario: Unknown SoC sees all catalogs
- **WHEN** a query's SoC cannot be identified
- **THEN** the system considers the union of all SoCs' families and targets

#### Scenario: Aggregated reporting
- **WHEN** catalog statistics are reported for the whole service
- **THEN** they aggregate every SoC's catalog without double-counting shared labels

## MODIFIED Requirements

### Requirement: Manifest is source of truth
The system SHALL treat each SoC's generated manifest as the authoritative
definition of that SoC's reference families, their named variants, and their
optional mainline targets. Each manifest SHALL be produced by YAML-seeded
construction over that SoC's curated vendored DTBs, so construction defines the
families rather than only proposing them.

#### Scenario: Manifest governs the catalog
- **WHEN** an SoC's catalog is built
- **THEN** its families and variants are exactly those produced by the build from that SoC's `families.yaml` and curated inventory

### Requirement: New-family suggestions
The system SHALL cluster community DTBs of a given SoC whose similarity to every
curated family reference of that SoC is below a floor and SHALL propose, for
each cluster, candidate family names blended from community feedback labels and
cleaned filenames. Suggestions SHALL be produced per SoC against that SoC's
families, so a corpus is never skipped solely because its SoC differs from the
service's original SoC.

#### Scenario: Uncovered DTBs proposed
- **WHEN** a group of community DTBs is dissimilar to all curated families
- **THEN** the system reports a proposed family with suggested names for review

#### Scenario: Covered DTBs not proposed
- **WHEN** a community DTB is close to a curated family reference
- **THEN** it is not proposed as a new family

#### Scenario: Non-primary SoC corpus considered
- **WHEN** a community DTB's SoC has a curated catalog
- **THEN** it is clustered against that SoC's families rather than skipped

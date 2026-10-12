## RENAMED Requirements

- FROM: `### Requirement: SoC-scoped catalog`
- TO: `### Requirement: Group-scoped catalog`

## MODIFIED Requirements

### Requirement: Group-scoped catalog
The system SHALL build and load a separate catalog per SoC group, each carrying
that group's reference families, mainline targets, and community labels, and
SHALL resolve a query's detected SoC to its group's catalog. When a query's SoC
is unknown, the system SHALL present the union of all groups' families and
targets so matching still succeeds.

#### Scenario: Catalog selected by SoC
- **WHEN** a catalog is requested for an identified SoC that resolves to a group
- **THEN** it contains only that group's families, targets, and labels

#### Scenario: Sibling SoCs share one catalog
- **WHEN** two devices identify as different member SoCs of one group
- **THEN** both are served by the same group catalog

#### Scenario: Unknown SoC sees all catalogs
- **WHEN** a query's SoC cannot be identified
- **THEN** the system considers the union of all groups' families and targets

#### Scenario: Aggregated reporting
- **WHEN** catalog statistics are reported for the whole service
- **THEN** they aggregate every group's catalog without double-counting shared labels

### Requirement: Manifest is source of truth
The system SHALL treat each group's generated manifest as the authoritative
definition of that group's reference families, their named variants, and their
optional mainline targets. Each manifest SHALL be produced by YAML-seeded
construction over that group's curated vendored DTBs, so construction defines
the families rather than only proposing them.

#### Scenario: Manifest governs the catalog
- **WHEN** a group's catalog is built
- **THEN** its families and variants are exactly those produced by the build from that group's `families.yaml` and curated inventory

### Requirement: New-family suggestions
The system SHALL cluster community DTBs of a given SoC group whose similarity to
every curated family reference of that group is below a floor and SHALL propose,
for each cluster, candidate family names blended from community feedback labels
and cleaned filenames. Suggestions SHALL be produced per group against that
group's families, so a corpus is never skipped solely because its SoC differs
from the service's original SoC.

#### Scenario: Uncovered DTBs proposed
- **WHEN** a group of community DTBs is dissimilar to all curated families
- **THEN** the system reports a proposed family with suggested names for review

#### Scenario: Covered DTBs not proposed
- **WHEN** a community DTB is close to a curated family reference
- **THEN** it is not proposed as a new family

#### Scenario: Non-primary SoC corpus considered
- **WHEN** a community DTB's SoC has a curated group
- **THEN** it is clustered against that group's families rather than skipped

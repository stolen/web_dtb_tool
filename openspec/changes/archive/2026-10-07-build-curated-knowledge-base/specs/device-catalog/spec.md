## MODIFIED Requirements

### Requirement: Vendor reference families
The system SHALL maintain a catalog of reference families, each with one
reference DTB and zero or more named variant DTBs, so that a query is matched to
a family and variant rather than to a mainline source.

#### Scenario: Family with variants
- **WHEN** the catalog is built
- **THEN** each family exposes its reference DTB and each variant's name, source,
  and path

#### Scenario: Clone variants grouped
- **WHEN** several vendor DTBs describe the same clone design
- **THEN** they are represented as variants of one family

### Requirement: Mainline target mapping
Each reference family MAY declare the mainline device tree that is the actionable
Rocknix target for that family; families without a mainline equivalent SHALL
declare none.

#### Scenario: Actionable target available
- **WHEN** a query matches a family that declares a mainline target
- **THEN** the declared target is available for recommendation

#### Scenario: No mainline target
- **WHEN** a query matches a family with no mainline equivalent
- **THEN** the result reports the family without a target and does not fail

### Requirement: Manifest is source of truth
The system SHALL treat the generated manifest as the authoritative definition of
reference families, their named variants, and their optional mainline targets;
automated clustering MAY propose families but SHALL NOT define them.

#### Scenario: Manifest governs the catalog
- **WHEN** the catalog is built
- **THEN** its families and variants are exactly those declared in the manifest

## ADDED Requirements

### Requirement: Community corpus import
The system SHALL import every unique DTB from `user_dtbs/` into the community
store under its original filename with all stacked md5 prefixes stripped, so the
corpus records previously seen files rather than defining families.

#### Scenario: Stacked md5 prefixes stripped
- **WHEN** a corpus filename carries one or more md5 prefixes
- **THEN** the stored filename is the original name without the prefixes

#### Scenario: Duplicate content reused
- **WHEN** two corpus files share the same content
- **THEN** only one entry is stored

### Requirement: New-family suggestions
The system SHALL cluster community DTBs whose similarity to every curated family
reference is below a floor and SHALL propose, for each cluster, candidate family
names blended from community feedback labels and cleaned filenames.

#### Scenario: Uncovered DTBs proposed
- **WHEN** a group of community DTBs is dissimilar to all curated families
- **THEN** the system reports a proposed family with suggested names for review

#### Scenario: Covered DTBs not proposed
- **WHEN** a community DTB is close to a curated family reference
- **THEN** it is not proposed as a new family

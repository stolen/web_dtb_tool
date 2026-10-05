# device-catalog Specification

## Purpose

Build and maintain the set of vendor reference families and community device-name labels so that a device tree can be matched to a named family and its actionable mainline target.

## Requirements

### Requirement: Community vocabulary from feedback
The system SHALL read `dtb_feedback`, link each report to a DTB by the md5 prefix in the report filename, and extract the user-provided device name. Community labels SHALL be treated as vocabulary attached to a reference family, not authoritative truth.

#### Scenario: Feedback linked to a DTB
- **WHEN** a feedback file's prefix matches a DTB identity
- **THEN** the report's device name is associated with that DTB and the reference family it belongs to

#### Scenario: Multiple names per device
- **WHEN** one DTB identity has reports with different device names
- **THEN** all names are retained as a multiset with their occurrence counts

### Requirement: Unusable labels are tolerated
The system SHALL ignore or flag labels that are empty or evidently not device names, without failing the catalog build.

#### Scenario: Junk label skipped
- **WHEN** a feedback report contains a non-device label such as a placeholder string
- **THEN** the build continues and the label is excluded or flagged

### Requirement: Reproducible catalog build
The catalog build SHALL be reproducible from committed repository inputs and SHALL report how many reference families, reference and variant DTBs, and community labels it produced.

#### Scenario: Build reports counts
- **WHEN** the catalog build completes
- **THEN** it reports the number of reference families, DTBs, and distinct community names

#### Scenario: Offline matching
- **WHEN** matching runs with the built catalog
- **THEN** it requires no network access

### Requirement: Provenance on every entry
Every catalog entry SHALL record its origin as a vendored external source, a corpus DTB, or community feedback.

#### Scenario: Provenance available
- **WHEN** a catalog entry is presented
- **THEN** its origin and source are available to the caller

### Requirement: Vendor reference families
The system SHALL maintain a catalog of reference families, each with one reference DTB and zero or more variant DTBs, so that a query is matched to a family rather than to a mainline source.

#### Scenario: Family with variants
- **WHEN** the catalog is built
- **THEN** each family exposes its reference DTB, its variant DTBs, and its descriptive names

#### Scenario: Clone variants grouped
- **WHEN** several vendor DTBs describe the same clone design
- **THEN** they are represented as variants of one family

### Requirement: Mainline target mapping
Each reference family SHALL declare the mainline device tree that is the actionable Rocknix target for that family.

#### Scenario: Actionable target available
- **WHEN** a query matches a reference family
- **THEN** the family's declared mainline target is available for recommendation

### Requirement: Vendored external references
The catalog build SHALL use only reference and variant DTBs committed under the repository, including vendored copies of external sources, and SHALL NOT require network access.

#### Scenario: External DTB vendored
- **WHEN** an external reference such as an ArkOS or vendor tree is included
- **THEN** a copy of its DTB is committed in the repository and described by the manifest

### Requirement: Manifest is source of truth
The system SHALL treat a committed manifest as the authoritative definition of reference families, their reference and variant DTBs, and their mainline targets; automated clustering MAY propose families but SHALL NOT define them.

#### Scenario: Manifest governs the catalog
- **WHEN** the catalog is built
- **THEN** its families, variants, and mainline targets are exactly those declared in the manifest

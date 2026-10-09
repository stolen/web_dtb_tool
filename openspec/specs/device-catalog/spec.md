# device-catalog Specification

## Purpose

Build and maintain the set of vendor reference families and community device-name labels so that a device tree can be matched to a named family and its actionable mainline target.

## Requirements

### Requirement: Community vocabulary from feedback
The system SHALL read `dtb_feedback`, link each report to a DTB by the md5 prefix in the report filename, and extract the user-provided device name. It SHALL also read a runtime label source written by the web service for devices named during an unknown-DTB prompt, using the same report format and md5-prefix link. Community labels SHALL be treated as vocabulary attached to a reference family, not authoritative truth.

#### Scenario: Feedback linked to a DTB
- **WHEN** a feedback file's prefix matches a DTB identity
- **THEN** the report's device name is associated with that DTB and the reference family it belongs to

#### Scenario: Multiple names per device
- **WHEN** one DTB identity has reports with different device names
- **THEN** all names are retained as a multiset with their occurrence counts

#### Scenario: Runtime label linked
- **WHEN** a device was named during an unknown-DTB prompt
- **THEN** the catalog build reads that name from the runtime label source in the same way as a committed feedback report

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

### Requirement: Vendored external references
The catalog build SHALL use only reference and variant DTBs committed under the repository, including vendored copies of external sources, and SHALL NOT require network access.

#### Scenario: External DTB vendored
- **WHEN** an external reference such as an ArkOS or vendor tree is included
- **THEN** a copy of its DTB is committed in the repository and described by the manifest

### Requirement: Manifest is source of truth
The system SHALL treat the generated manifest as the authoritative definition of
reference families, their named variants, and their optional mainline targets.
The manifest SHALL be produced by YAML-seeded construction over curated vendored
DTBs, so construction defines the families rather than only proposing them.

#### Scenario: Manifest governs the catalog
- **WHEN** the catalog is built
- **THEN** its families and variants are exactly those produced by the build from `families.yaml` and the curated inventory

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

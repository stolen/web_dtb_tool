## ADDED Requirements

### Requirement: Seeded family construction
The system SHALL construct families by assigning each curated vendored DTB to
the declared family whose reference is nearest, using identity similarity when
it reaches a configured floor, and SHALL form new families by clustering the
DTBs that do not reach the floor for any declared reference. A family MAY
declare more than one reference so that all of its boards stay together.
Construction SHALL consider only curated vendored DTBs and SHALL NOT use the
upload tray.

#### Scenario: Device assigned to nearest reference
- **WHEN** a curated DTB is at or above the assignment floor relative to a declared reference
- **THEN** it becomes a variant of that reference's family

#### Scenario: Multi-reference family stays intact
- **WHEN** a family declares several references
- **THEN** each DTB nearest to any of them belongs to that family

#### Scenario: Far device forms a new family
- **WHEN** a curated DTB is below the assignment floor relative to every declared reference
- **THEN** it is grouped with other far devices into a new family with a medoid reference and a generated name

#### Scenario: One family per DTB
- **WHEN** a curated DTB is close to references in two families
- **THEN** it is assigned to exactly one, the nearest, by a deterministic tie-break

#### Scenario: Upload tray excluded
- **WHEN** a DTB exists only in `user_dtbs/`
- **THEN** construction neither assigns it to a family nor forms a family from it

## MODIFIED Requirements

### Requirement: Curated crosswalk is the source of truth
The system SHALL maintain a committed `data/vendor_refs/families.yaml` in which
each entry declares a family name and one or more reference DTB md5s, the first
being the canonical reference, and each entry SHALL define exactly one distinct
family. The system SHALL treat this file as the source of truth for family names
and references, SHALL derive family membership from seeded construction over the
curated inventory, and SHALL NOT take family definitions from the upload tray.

#### Scenario: Crosswalk defines families
- **WHEN** the manifest is built
- **THEN** every YAML entry yields exactly one family with the declared name and canonical reference

#### Scenario: Declared families stay distinct
- **WHEN** two YAML entries have structurally similar references
- **THEN** they remain two separate families

#### Scenario: Upload tray does not define families
- **WHEN** a DTB exists only in `user_dtbs/`
- **THEN** it does not create or name a reference family

### Requirement: Reference variant is a stable representative
Each family's canonical reference SHALL be the first reference md5 declared in
`families.yaml`, and every declared reference SHALL be a member of the family it
belongs to. The system SHALL NOT select a reference by an implicit structural
medoid. A canonical reference SHALL be stable across builds and SHALL not be
shared between families.

#### Scenario: Shared stock DTB not chosen
- **WHEN** two families declare the same canonical reference md5
- **THEN** the build rejects the duplicate and requires distinct references

#### Scenario: Declared reference used
- **WHEN** a family is constructed
- **THEN** its reference is the first declared reference and is present in the family's membership

#### Scenario: Unknown reference rejected
- **WHEN** a YAML entry names an md5 that belongs to no curated vendored DTB
- **THEN** the build fails with a clear error

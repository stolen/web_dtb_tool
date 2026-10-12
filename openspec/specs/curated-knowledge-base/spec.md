# curated-knowledge-base Specification

## Purpose

Define and maintain the curated device-tree knowledge base: a committed
crosswalk of vendored external DTBs grouped into named families and variants,
from which the reference manifest the service matches against is generated.

## Requirements

### Requirement: Curated crosswalk is the source of truth
The system SHALL maintain committed per-SoC curated knowledge under
`data/vendor_refs/<soc>/`, where each SoC directory holds its own
`families.yaml` and curated inventory and the directory name identifies the
SoC. Each `families.yaml` entry SHALL declare a family name and one or more
reference DTB md5s, the first being the canonical reference, and SHALL define
exactly one distinct family within that SoC. The system SHALL treat each SoC's
`families.yaml` as the source of truth for that SoC's family names and
references, SHALL derive family membership from seeded construction over that
SoC's curated inventory, and SHALL NOT take family definitions from the upload
tray.

#### Scenario: Crosswalk defines families
- **WHEN** an SoC's manifest is built
- **THEN** every YAML entry yields exactly one family with the declared name and canonical reference

#### Scenario: Declared families stay distinct
- **WHEN** two YAML entries have structurally similar references
- **THEN** they remain two separate families

#### Scenario: Upload tray does not define families
- **WHEN** a DTB exists only in `user_dtbs/`
- **THEN** it does not create or name a reference family

#### Scenario: SoCs are independent
- **WHEN** two SoCs each declare a family
- **THEN** each family is addressed by its SoC and one SoC's entries do not appear in another SoC's manifest

### Requirement: Seeded family construction
The system SHALL construct each SoC's families by assigning every DTB curated
for that SoC to the declared family whose reference is nearest, using identity
similarity when it reaches a configured floor, and SHALL form new families by
clustering that SoC's DTBs that do not reach the floor for any declared
reference. A family MAY declare more than one reference so that all of its
boards stay together. Construction SHALL consider only curated vendored DTBs of
the SoC being built and SHALL NOT use the upload tray.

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

#### Scenario: Cross-SoC DTBs do not mix
- **WHEN** an SoC's families are constructed
- **THEN** only DTBs curated for that SoC are considered, and another SoC's DTBs never become variants

### Requirement: Curated external DTBs are vendored
The system SHALL vendor curated DTBs from external collections under
`data/vendor_refs/<soc>/<source>/` and SHALL record each variant's upstream
source and path, so that the manifest build requires no network access. Each
SoC's vendored DTBs SHALL be addressed relative to that SoC's directory.

#### Scenario: Offline build
- **WHEN** an SoC's manifest is built with no network access
- **THEN** it succeeds using only committed DTBs

#### Scenario: Fetch vendors missing DTBs
- **WHEN** a curated DTB is not yet committed
- **THEN** the fetch command downloads it from its recorded source

#### Scenario: Per-SoC vendoring
- **WHEN** a curated DTB is vendored
- **THEN** it is placed under its SoC's directory and the manifest records the SoC-relative path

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

### Requirement: Board-level family grouping
Curated families SHALL be grouped by board identity, not by product label.
Features that describe a configuration variant — panel, audio, battery,
button/joystick mapping, storage, and wireless — SHALL NOT split a family.
Regulator node presence and small voltage deviations SHALL NOT split a family;
only significant regulator voltage differences MAY.

#### Scenario: Configuration variants share a family
- **WHEN** two curated labels differ only in panel, audio, battery, button
  mapping, storage, or wireless features
- **THEN** they are variants of one family

#### Scenario: Significant voltage difference splits families
- **WHEN** two curated boards differ in a significant regulator voltage
- **THEN** they may be separate families

### Requirement: Locally sourced curated families
The system SHALL support curated families whose DTBs originate in the
repository's own corpus rather than an external collection, by vendoring each
such DTB into its SoC's `local/` source and recording it in that SoC's
`curated.json` and `families.yaml`. A locally sourced family SHALL be
constructed from its declared references like any other family, and its
canonical reference SHALL be the first declared reference.

#### Scenario: Corpus DTB vendored locally
- **WHEN** a family is seeded from a DTB that exists in the upload tray
- **THEN** a copy of that DTB is committed under the SoC's `local/` source before the family is constructed

#### Scenario: Sibling DTBs collapse into one family
- **WHEN** two locally vendored DTBs describe the same board
- **THEN** they form one family with the first declared reference canonical and the other as a variant

#### Scenario: Locally sourced family without a mainline target
- **WHEN** a locally sourced family declares no mainline target
- **THEN** the family is still constructed and identified, and reports no actionable target

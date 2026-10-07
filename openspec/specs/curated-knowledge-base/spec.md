# curated-knowledge-base Specification

## Purpose

Define and maintain the curated device-tree knowledge base: a committed
crosswalk of vendored external DTBs grouped into named families and variants,
from which the reference manifest the service matches against is generated.

## Requirements

### Requirement: Curated crosswalk is the source of truth
The system SHALL maintain a committed crosswalk (`data/vendor_refs/curated.json`)
that assigns every curated DTB to a family and a human-readable variant name,
and SHALL generate the reference manifest from it rather than from the upload
tray.

#### Scenario: Crosswalk defines families
- **WHEN** the manifest is built
- **THEN** its families and variants are exactly those in the crosswalk

#### Scenario: Upload tray does not define families
- **WHEN** a DTB exists only in `user_dtbs/`
- **THEN** it does not create a reference family

### Requirement: Curated external DTBs are vendored
The system SHALL vendor curated DTBs from external collections under
`data/vendor_refs/<source>/` and SHALL record each variant's upstream source and
path, so that the manifest build requires no network access.

#### Scenario: Offline build
- **WHEN** the manifest is built with no network access
- **THEN** it succeeds using only committed DTBs

#### Scenario: Fetch vendors missing DTBs
- **WHEN** a curated DTB is not yet committed
- **THEN** the fetch command downloads it from its recorded source

### Requirement: Reference variant is a stable representative
Each family SHALL designate one of its variants as the reference, preferring a
variant whose content is not shared with another family.

#### Scenario: Shared stock DTB not chosen
- **WHEN** a family contains a DTB that is byte-identical to one in another family
- **THEN** the family prefers a different variant as its reference when one exists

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

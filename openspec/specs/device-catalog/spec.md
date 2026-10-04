# device-catalog Specification

## Purpose

Build and maintain the reference set of mainline device profiles and community device-name labels so that a fingerprint can be matched to named, actionable devices.

## Requirements

### Requirement: Mainline device profiles
The system SHALL derive one reference profile per mainline RK3326 device tree in `rocknix-devices/RK3326/linux/dts/rockchip/`, each carrying the device name, its source path, and the fingerprint features the tree defines. Mainline profiles SHALL be the authoritative, actionable reference.

#### Scenario: Profiles derived from mainline trees
- **WHEN** the catalog is built from the repository
- **THEN** each mainline device tree contributes a profile with a device name and feature subset

#### Scenario: Source provenance retained
- **WHEN** a profile is used in a result
- **THEN** its mainline source path is available for reference

### Requirement: Community vocabulary from feedback
The system SHALL read `dtb_feedback`, link each report to a DTB by the md5 prefix in the report filename, and extract the user-provided device name. Community labels SHALL be treated as vocabulary, not authoritative truth.

#### Scenario: Feedback linked to a DTB
- **WHEN** a feedback file's prefix matches a DTB identity
- **THEN** the report's device name is associated with that DTB and its fingerprint

#### Scenario: Multiple names per device
- **WHEN** one DTB identity has reports with different device names
- **THEN** all names are retained as a multiset with their occurrence counts

### Requirement: Unusable labels are tolerated
The system SHALL ignore or flag labels that are empty or evidently not device names, without failing the catalog build.

#### Scenario: Junk label skipped
- **WHEN** a feedback report contains a non-device label such as a placeholder string
- **THEN** the build continues and the label is excluded or flagged

### Requirement: Reproducible catalog build
The catalog build SHALL be reproducible from repository inputs and SHALL report how many mainline profiles, DTB identities, and community labels it produced.

#### Scenario: Build reports counts
- **WHEN** the catalog build completes
- **THEN** it reports the number of mainline profiles, labeled DTBs, and distinct community names

#### Scenario: Offline matching
- **WHEN** matching runs with the built catalog
- **THEN** it requires no network access

### Requirement: Provenance on every entry
Every catalog entry SHALL record whether it originates from a mainline profile or from community feedback.

#### Scenario: Provenance available
- **WHEN** a catalog entry is presented
- **THEN** its origin (mainline or community) is available to the caller

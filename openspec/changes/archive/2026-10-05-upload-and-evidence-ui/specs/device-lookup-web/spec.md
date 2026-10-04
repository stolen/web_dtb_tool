## MODIFIED Requirements

### Requirement: DTB upload
The web interface SHALL identify a DTB as soon as a file is selected, without a separate submit action.

#### Scenario: Upload submitted
- **WHEN** a user selects a DTB file
- **THEN** the file is sent for fingerprinting and identification without a separate submit step

#### Scenario: Missing file
- **WHEN** no file is selected
- **THEN** the interface explains that a file is required and does not submit

### Requirement: Result presentation
The result view SHALL show the closest device(s), the closest supported mainline target, and the matching and differing features as evidence, and SHALL make evidence available for each ranked mainline device.

#### Scenario: Result shown
- **WHEN** identification succeeds
- **THEN** the interface shows the closest device, the closest supported target, and the evidence diff

#### Scenario: Evidence for each ranked device
- **WHEN** the result lists multiple mainline devices
- **THEN** each listed mainline device has an evidence section showing its matching and differing features

#### Scenario: Evidence collapsed by default
- **WHEN** a result page is shown
- **THEN** each per-device evidence section is collapsed until the user expands it

#### Scenario: Low confidence shown
- **WHEN** no close match exists
- **THEN** the interface shows the nearest neighbors and indicates low confidence

## ADDED Requirements

### Requirement: Persistent upload control
The interface SHALL keep the upload control visible at the top of the viewport on both the index and result views, and SHALL display the name of the currently selected file next to the upload control.

#### Scenario: Upload control visible on index
- **WHEN** the index page is shown
- **THEN** the upload control is present at the top and remains visible while the page scrolls

#### Scenario: Upload control visible on result
- **WHEN** a result page is shown
- **THEN** the upload control is present at the top and remains visible while the page scrolls

#### Scenario: Selected file name shown
- **WHEN** a user selects a file
- **THEN** the interface displays that file's name next to the upload control

# device-lookup-web Specification

## Purpose

Let a user upload a device tree blob and see the closest known device and the evidence behind the match, in a readable web experience.

## Requirements

### Requirement: DTB upload
The web interface SHALL identify a DTB as soon as a file is selected, without a separate submit action.

#### Scenario: Upload submitted
- **WHEN** a user selects a DTB file
- **THEN** the file is sent for fingerprinting and identification without a separate submit step

#### Scenario: Missing file
- **WHEN** no file is selected
- **THEN** the interface explains that a file is required and does not submit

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

### Requirement: Readable device tree
The result view SHALL render a human-readable decoded device tree inline in a
scrollable component on the result page, and SHALL indicate when common SoC
content has been replaced by base-dtsi includes.

#### Scenario: Decoded tree available
- **WHEN** a user views a result
- **THEN** the readable, reference-resolved device tree is shown in a scrollable component on the same page

#### Scenario: Base resolution indicated
- **WHEN** the decoded tree was produced against a selected base
- **THEN** the view shows the `#include` directive(s) and the BSP generation they reference

#### Scenario: Tree unavailable
- **WHEN** a readable tree cannot be produced
- **THEN** the view indicates that it is unavailable without breaking the rest of the result

### Requirement: Clear error reporting
The interface SHALL report invalid or failed uploads clearly without exposing internal details.

#### Scenario: Invalid file reported
- **WHEN** an uploaded file cannot be parsed
- **THEN** the interface shows a clear message that the file is not a valid DTB

### Requirement: Stable retrievable results
The system SHALL make a result retrievable by the DTB's content identity so a result can be shared or revisited.

#### Scenario: Revisit by identity
- **WHEN** a stored identity is opened
- **THEN** the interface shows the same result without requiring a new upload

#### Scenario: No account required
- **WHEN** a user uploads and views a result
- **THEN** no login or account is required

### Requirement: Upload disclosure
The interface SHALL disclose that uploaded DTBs are stored.

#### Scenario: Storage disclosed
- **WHEN** a user is about to upload
- **THEN** the interface states that the uploaded DTB will be stored

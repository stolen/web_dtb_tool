# device-lookup-web Specification

## Purpose

Let a user upload a device tree blob and see the closest known device and the evidence behind the match, in a readable web experience.

## Requirements

### Requirement: DTB upload
The web interface SHALL provide a form to upload a stock DTB and submit it for identification.

#### Scenario: Upload submitted
- **WHEN** a user selects a DTB file and submits the form
- **THEN** the file is sent for fingerprinting and identification

#### Scenario: Missing file
- **WHEN** a user submits without selecting a file
- **THEN** the interface explains that a file is required and does not submit

### Requirement: Result presentation
The result view SHALL show the closest device(s), the closest supported mainline target, and the matching and differing features as evidence.

#### Scenario: Result shown
- **WHEN** identification succeeds
- **THEN** the interface shows the closest device, the closest supported target, and the evidence diff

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

# dtb-fingerprint Specification

## Purpose

Extract a normalized, comparable hardware fingerprint from a stock device tree blob so that distinct boards can be compared, clustered, and matched to known devices.

## Requirements

### Requirement: Fingerprint extraction from a DTB
The system SHALL accept a device tree blob and produce a normalized fingerprint. The system SHALL reject input that is not a valid DTB with a clear, actionable error.

#### Scenario: Valid DTB produces a fingerprint
- **WHEN** a valid stock RK3326 DTB is submitted
- **THEN** the system returns a fingerprint containing the panel, joypad, audio, key-handling, memory, and wireless fields

#### Scenario: Invalid input is rejected
- **WHEN** a file that is not a valid DTB is submitted
- **THEN** the system reports an invalid-DTB error and produces no fingerprint

### Requirement: Panel features
The fingerprint SHALL capture the DSI panel features that distinguish these boards: panel controller compatible, reset GPIO controller and pin and polarity, DSI lane count, DSI format, display timing parameters, and an identity of the panel init-sequence when present.

#### Scenario: Panel captured
- **WHEN** the DTB contains a DSI panel node with a reset GPIO and lanes
- **THEN** the fingerprint records the controller, reset controller/pin/polarity, lane count, and format

#### Scenario: Absent init-sequence is explicit
- **WHEN** the panel relies on an in-tree driver and has no init-sequence
- **THEN** the fingerprint records the absence explicitly rather than omitting the field

### Requirement: Joypad topology
The fingerprint SHALL capture joypad topology: the joypad driver compatible, whether the ADC mux is single or multiple, the number of ADC channels in use, stick inversion flags, and whether keys are handled through ADC keys or GPIO keys.

#### Scenario: Joypad topology captured
- **WHEN** the DTB contains a joypad node
- **THEN** the fingerprint records its driver compatible and ADC topology

#### Scenario: Key handling captured
- **WHEN** the DTB contains ADC keys or GPIO volume keys
- **THEN** the fingerprint records which key-handling mechanism is present

### Requirement: Audio and wireless features
The fingerprint SHALL capture audio wiring (codec, speaker amplifier control, headphone-detection presence and polarity) and wireless hardware (wifi/bluetooth chip) when present.

#### Scenario: Amplifier wiring captured
- **WHEN** the DTB defines a speaker amplifier control GPIO
- **THEN** the fingerprint records the presence of the amplifier and its control

#### Scenario: Headphone detection captured
- **WHEN** the DTB defines headphone detection
- **THEN** the fingerprint records its presence and polarity

### Requirement: Root identity retained as low-weight display data
The fingerprint SHALL retain the root compatible strings and model string for display, and SHALL mark them as low-confidence identity data because vendors reuse generic strings.

#### Scenario: Generic compatible retained but de-emphasized
- **WHEN** a DTB uses a generic eval-board compatible string
- **THEN** the fingerprint retains the string for display but does not rely on it as a primary identity signal

### Requirement: Deterministic and comparable output
The fingerprint SHALL be deterministic for identical input and use stable field names so fingerprints from different DTBs can be compared field by field.

#### Scenario: Same DTB yields the same fingerprint
- **WHEN** the same DTB is fingerprinted twice
- **THEN** both fingerprints are identical

#### Scenario: Missing fields are explicit
- **WHEN** a feature is not present in the DTB
- **THEN** the fingerprint marks it explicitly so that "not present" is distinguishable from "not extracted"

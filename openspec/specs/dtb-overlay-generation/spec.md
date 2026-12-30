# dtb-overlay-generation Specification

## Purpose

Generate a Rocknix compatibility overlay (`mipi-panel.dtbo`) from a stock DTB,
with per-family feature defaults and symptom-guided tuning, so a user can turn a
recognized-but-imperfect device into a working Rocknix installation.

## Requirements

### Requirement: Overlay generation from a stock DTB
The system SHALL generate a Rocknix `.dtbo` overlay from a stored stock DTB
without modifying the stored DTB, and SHALL offer the result as a download named
`mipi-panel.dtbo`.

#### Scenario: Overlay produced
- **WHEN** a generation request is made for a stored DTB
- **THEN** the response contains a valid `.dtbo` binary for that DTB

#### Scenario: Stored DTB unchanged
- **WHEN** an overlay is generated
- **THEN** the stored DTB content and its identity are unchanged

#### Scenario: Unparseable input refused
- **WHEN** a generation request targets content that is not a parseable DTB
- **THEN** the request fails with a clear error and no overlay is produced

### Requirement: Legacy output compatibility
For the legacy option vocabulary, the generated overlay SHALL be byte-identical
to the output of the reference generator the service was derived from for every
input and option set whose reference output is already canonically encoded, and
SHALL otherwise be the canonical encoding of the same overlay. Canonical encoding
derives fragments and the `__symbols__`, `__fixups__`, and `__local_fixups__`
metadata from the constructed overlay model, and may therefore include metadata
the reference generator omitted, such as `__symbols__` for an internally
referenced label.

#### Scenario: Byte-identical output
- **WHEN** the generator is run on a reference DTB and legacy option set whose pinned reference output is canonically encoded
- **THEN** its bytes equal the pinned reference output for that same input and option set

#### Scenario: Canonical fallback
- **WHEN** the generator produces an overlay whose reference output is not canonically encoded
- **THEN** the result is the canonical encoding of the same overlay and is accepted as equivalent to the reference output

#### Scenario: Internal references carry symbol metadata
- **WHEN** the generator produces an overlay containing an internally referenced label
- **THEN** the result carries the canonical `__symbols__` and `__local_fixups__` metadata for that label

### Requirement: Feature toggles
The generator SHALL accept independent feature toggles for `display`, `gamepad`,
and `sound`, SHALL require at least one feature to be enabled, and SHALL reject a
request with none enabled.

#### Scenario: Single feature
- **WHEN** generation is requested with only `display` enabled
- **THEN** the overlay contains only the display-related fragments

#### Scenario: Combined features
- **WHEN** generation is requested with several features enabled
- **THEN** the overlay contains the fragments of every enabled feature

#### Scenario: No feature rejected
- **WHEN** generation is requested with every feature disabled
- **THEN** the request is rejected and no overlay is produced

### Requirement: Per-family feature defaults
The system SHALL derive the initially-selected feature set from the matched
family, SHALL default to `display` only for families without a declared default,
SHALL default to `display` only for the `r36s` family, and SHALL default to all
features for the `eeclone` family. Defaults SHALL be changeable as data without
code changes.

#### Scenario: Default family
- **WHEN** a DTB matches a family with no declared feature default
- **THEN** only `display` is selected initially

#### Scenario: R36s default
- **WHEN** a DTB matches the `r36s` family
- **THEN** only `display` is selected initially

#### Scenario: EE-Clone default
- **WHEN** a DTB matches the `eeclone` family
- **THEN** every feature is selected initially

#### Scenario: Defaults are data-driven
- **WHEN** a family's declared feature default is changed in configuration
- **THEN** the initially-selected feature set changes without a code change

### Requirement: Optional frequency features
The system SHALL offer the `gpu` and `cpu` frequency features only for families
that declare them as optional, SHALL NOT select them initially, and SHALL reject
a request that names one for any other family.

#### Scenario: Listed family
- **WHEN** a DTB matches a family that declares `gpu` and `cpu` as optional
- **THEN** both are offered, unselected, next to the common features

#### Scenario: Other family
- **WHEN** generation with `gpu` or `cpu` is requested for a family that does not declare it
- **THEN** the request is rejected and no overlay is produced

### Requirement: Device-knowledge gate
The system SHALL consider a DTB known only when its md5 is a curated manifest
md5 or carries a community label from `dtb_feedback`, and SHALL NOT offer overlay
generation for an unknown DTB until the user names the device.

#### Scenario: Known DTB offered
- **WHEN** a DTB's md5 is a curated manifest md5 or has a `dtb_feedback` label
- **THEN** overlay generation is offered

#### Scenario: Unknown DTB prompts for a name
- **WHEN** a DTB's md5 is neither a curated manifest md5 nor labelled
- **THEN** the interface asks the user to name the device and withholds overlay generation

#### Scenario: Naming unlocks generation
- **WHEN** the user provides a device name for an unknown DTB
- **THEN** the name is persisted as a feedback-compatible label and overlay generation is offered

#### Scenario: Label available to the catalog
- **WHEN** the catalog is next built after a device was named
- **THEN** the provided name appears among that DTB's community labels

### Requirement: Symptom-guided tuning
The system SHALL expose a set of common symptoms as selectable controls, each
associated with the feature and the tuning option that addresses it. A symptom
with more than one possible fix SHALL offer its options and the chosen option
SHALL determine the tuning. Selecting a symptom SHALL update the constructed
tuning but SHALL NOT by itself generate or download an overlay; an overlay SHALL
be produced only when the user triggers the generate control.

#### Scenario: Symptom selection updates tuning
- **WHEN** the user selects a symptom
- **THEN** the constructed tuning is updated and no overlay is downloaded

#### Scenario: Symptom with options
- **WHEN** the user selects a symptom that offers several options
- **THEN** its options are shown and the chosen option determines the tuning

#### Scenario: Rotation symptom
- **WHEN** the user reports the image is rotated or flipped
- **THEN** the rotation options (90, 180, 270) are offered and the chosen rotation is applied

#### Scenario: Headphone-detection symptom
- **WHEN** the user reports the speaker works only when headphones are plugged
- **THEN** the headphone-detection inversion option is applied

#### Scenario: Audio-routing symptom
- **WHEN** the user reports headphones work but the speaker does not
- **THEN** the simple-audio-routing option is applied

#### Scenario: Joystick-variant symptom
- **WHEN** the user reports the joysticks are completely broken
- **THEN** a single-choice list offers "Single joystick" and "K36 joysticks" and the chosen variant determines the tuning

#### Scenario: Axis-inversion symptom
- **WHEN** the user reports some joystick axis is inverted
- **THEN** separate choices for each stick's horizontal and vertical axis are offered and the chosen axes determine the tuning

#### Scenario: Combined inversion aliases preserved
- **WHEN** the legacy combined left/right inversion flags are used
- **THEN** they produce the same output as the two corresponding per-axis flags together

### Requirement: Tuning options in the URL
Every tuning option SHALL be carried in the request URL query string so a given
overlay request is reproducible from its URL alone.

#### Scenario: Reproducible request
- **WHEN** a generation or download URL includes its tuning options
- **THEN** replaying that URL regenerates the same overlay

### Requirement: Generation session
The system SHALL issue a new session identity in a cookie on every upload
submission and SHALL require a valid session on every overlay generation
request.

#### Scenario: Session issued on upload
- **WHEN** a user submits a DTB for identification
- **THEN** the response sets a session cookie for that user

#### Scenario: Session regenerated
- **WHEN** a user submits another DTB
- **THEN** a new session cookie replaces the previous one

#### Scenario: Generation requires the session
- **WHEN** an overlay generation request arrives without a valid session
- **THEN** the request is rejected

### Requirement: Generation logging
The system SHALL write one structured log entry for every overlay generation,
including the session identity, the DTB md5, the matched family, the enabled
features, the tuning options, and the outcome, so the last option set attempted
per session is recoverable.

#### Scenario: Entry per generation
- **WHEN** an overlay is generated
- **THEN** one structured entry records its session, md5, family, features, options, and outcome

#### Scenario: Last attempt recoverable
- **WHEN** several generations share a session
- **THEN** the most recent entry for that session identifies the option set most recently attempted

## ADDED Requirements

### Requirement: Overlay generation panel
The result view SHALL present, for a known DTB, a generate-overlay control with a
checkbox per feature (`display`, `gamepad`, `sound`), the family's default
features pre-selected, and SHALL prevent generating with every feature disabled.

#### Scenario: Panel shown for a known DTB
- **WHEN** a result for a known DTB is shown
- **THEN** the overlay panel is present with the family's default features selected

#### Scenario: At least one feature required
- **WHEN** the user clears every feature checkbox
- **THEN** generation is prevented and the interface explains that at least one feature is required

### Requirement: Unknown-device prompt
The result view SHALL replace the overlay panel with a device-naming prompt for
an unknown DTB, and SHALL show the overlay panel once a name is accepted.

#### Scenario: Unknown DTB prompts
- **WHEN** a result for an unknown DTB is shown
- **THEN** the interface asks for the device name and does not show the overlay panel

#### Scenario: Prompt resolved
- **WHEN** the user submits a device name for the unknown DTB
- **THEN** the overlay panel becomes available

### Requirement: Symptom tuning controls
The result view SHALL present common symptoms as checkboxes, SHALL reveal options
for a symptom that has more than one possible fix, and SHALL place the generate
control below the symptom list. Selecting a symptom SHALL only update the
constructed tuning; the `.dtbo` SHALL be downloaded only when the user triggers
the generate control.

#### Scenario: Symptoms are checkboxes
- **WHEN** the tuning controls are shown
- **THEN** each symptom is a checkbox rather than an action that downloads

#### Scenario: Options revealed for a symptom
- **WHEN** a symptom has more than one possible fix
- **THEN** selecting it reveals its options and the chosen option sets the tuning

#### Scenario: No download on symptom selection
- **WHEN** the user selects a symptom
- **THEN** no overlay is downloaded until the generate control is triggered

#### Scenario: Generate control below the symptom list
- **WHEN** the tuning controls are shown
- **THEN** the generate control appears below the symptom list

### Requirement: Constructed tuning is visible
The result view SHALL display the constructed tuning string next to the generate
control so the pending request can be inspected before generating.

#### Scenario: Tuning string reflects the selection
- **WHEN** features or symptoms are changed
- **THEN** the tuning string next to the generate control reflects the change

#### Scenario: Options reflected in the URL
- **WHEN** the generate control is triggered
- **THEN** the request URL carries the constructed tuning options

### Requirement: Generation errors are reported
The result view SHALL report a failed overlay generation clearly without
exposing internal details, and SHALL leave the rest of the result usable.

#### Scenario: Generation failure reported
- **WHEN** overlay generation fails
- **THEN** the interface shows a clear message and the result page remains usable

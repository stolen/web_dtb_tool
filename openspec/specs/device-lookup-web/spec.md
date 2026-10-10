# device-lookup-web Specification

## Purpose

Let a user upload a device tree blob and see the matched reference family, its mapped mainline target, and the evidence behind the match as a side-by-side tree diff, in a readable web experience.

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
The result view SHALL show the matched reference family, its mapped mainline target, and a side-by-side device-tree diff as evidence, and SHALL make the diff available for each ranked family.

#### Scenario: Result shown
- **WHEN** identification succeeds
- **THEN** the interface shows the matched family, the mapped mainline target, and the side-by-side diff

#### Scenario: Evidence for each ranked device
- **WHEN** the result lists multiple reference families
- **THEN** each listed family has an evidence section showing a side-by-side diff of its reference tree against the upload

#### Scenario: Evidence collapsed by default
- **WHEN** a result page is shown
- **THEN** each per-family evidence section is collapsed until the user expands it

#### Scenario: Low confidence shown
- **WHEN** no close match exists
- **THEN** the interface shows the nearest families and indicates low confidence

### Requirement: Side-by-side device-tree diff
The result view SHALL render family evidence as a side-by-side device-tree diff with the reference tree on the left and the uploaded tree on the right, using assets served by the application so the view works without external network access.

#### Scenario: Diff rendered side by side
- **WHEN** a user expands a family's evidence
- **THEN** the reference decoded tree is shown on the left and the uploaded decoded tree on the right

#### Scenario: Diff assets served locally
- **WHEN** a result page is served
- **THEN** the diff rendering assets are served from the application's own static files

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

### Requirement: Repeated result retrieval is cached
The system SHALL serve a repeated view of a result for the same content identity
from a persistent cache that survives process restarts, without re-running
corpus-wide identification, and SHALL return a result identical to the initial
computation. The persistent cache SHALL retain results for an unbounded number
of content identities rather than evicting them under a fixed bound.

#### Scenario: Revisit is fast
- **WHEN** a stored identity is opened a second time in the same running service
- **THEN** the view is returned without recomputing the corpus-wide matches and is
  returned in a small fraction of the first computation's time

#### Scenario: Cached result is identical
- **WHEN** a result is served from cache
- **THEN** the matched family, ranking, evidence, neighbors, and confidence are
  identical to the result computed without a cache

#### Scenario: Revisit survives restart
- **WHEN** a stored identity was identified and the service restarts with
  unchanged reference inputs and catalog
- **THEN** a subsequent view of that identity is served without recomputing the
  corpus-wide matches

#### Scenario: Many identities retained
- **WHEN** many distinct identities have been identified
- **THEN** each remains retrievable from the persistent cache without being
  evicted to make room for another

### Requirement: Cached results track the current store
The system SHALL keep the store-dependent part of a cached result consistent with
the store. The matched family, ranking, evidence, and confidence SHALL be
independent of the set of stored DTBs; the neighbor set SHALL reflect the current
store and catalog. When the store changes, a later view SHALL recompute the
neighbor set for the cached family result, and when the catalog or reference
inputs change, the cached result SHALL be recomputed rather than served stale.

#### Scenario: New upload appears in neighbors
- **WHEN** a new DTB is stored and the same result is opened again
- **THEN** the neighbor set is recomputed to include the newly stored DTB

#### Scenario: Cached identity keeps current neighbors
- **WHEN** a result is served from the persistent cache and the store has changed
  since that result was cached
- **THEN** the neighbor set is recomputed against the current store while the
  matched family, ranking, evidence, and confidence are unchanged

#### Scenario: Cache is dropped when the catalog changes
- **WHEN** the reference catalog or reference inputs change
- **THEN** result views are recomputed against the new catalog rather than served
  from stale cache entries

### Requirement: Comparison reference control
The result view SHALL present a per-family comparison control that groups the
family reference separately from its variants, SHALL label every option with a
distinct name, and SHALL default the comparison to the family reference.

#### Scenario: Reference grouped and distinct
- **WHEN** a family's evidence section is shown
- **THEN** its reference appears in a group separate from its variants

#### Scenario: Every option named distinctly
- **WHEN** several variants share a curated base name
- **THEN** each option is labelled so no two options in the same control read identically

#### Scenario: Reference is the default
- **WHEN** the comparison control is first shown
- **THEN** the family reference is selected and used for the diff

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

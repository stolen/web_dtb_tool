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

### Requirement: Overlay installation guidance
The result view SHALL present an installation-guidance panel inside the overlay
section for a known DTB, available before an overlay is generated, collapsed by
default, and opened by a visually distinct trigger positioned at the top-right
of the overlay section. The guidance SHALL be static and SHALL NOT vary by the
user's operating system. It SHALL lead with a plain-language path that requires
no knowledge of partitions or shells, SHALL state the exact destination
`ROCKNIX/overlays/mipi-panel.dtbo`, and SHALL state that the bootloader loads
only `overlays/mipi-panel.dtbo` under that fixed name. It SHALL render the
destination as an ASCII folder tree rather than a raster screenshot, SHALL hide
the alternate transfer methods behind disclosures, and SHALL deep-link to the
wiki page for the matched family.

#### Scenario: Panel is always present and collapsed
- **WHEN** a result for a known DTB is shown
- **THEN** the installation-guidance panel is present, collapsed, and its
  trigger sits at the top-right of the overlay section, before any generation

#### Scenario: Panel expands to the plain-language steps
- **WHEN** the user opens the installation-guidance panel
- **THEN** it shows the ordered steps to power the device off, move the SD card
  to a computer, open the `ROCKNIX` drive, place the file in `overlays`, eject,
  and boot, and no step assumes a specific operating system

#### Scenario: Exact destination and fixed filename stated
- **WHEN** the guidance panel is shown
- **THEN** it states the full destination `ROCKNIX/overlays/mipi-panel.dtbo`,
  shows that layout as an ASCII folder tree, and says the bootloader loads only
  `overlays/mipi-panel.dtbo`

#### Scenario: Alternate transfer methods are disclosed
- **WHEN** the guidance panel is shown
- **THEN** the recovery-mode/USB method, an advanced USB-Ethernet + SSH method,
  and a troubleshooting summary of common failure modes are available but
  collapsed behind disclosures rather than shown inline

#### Scenario: Wiki link selected by family
- **WHEN** the guidance panel is shown for a DTB matched to a family with a
  known wiki page
- **THEN** the guidance deep-links to that family's wiki page

#### Scenario: Distinct pages for R36S and clones
- **WHEN** the guidance panel is shown for a DTB matched to the R36S family
  versus a matched K36/EE-clone family
- **THEN** the links point to the respective R35S/R36S page and the K36/EE-clone
  page, which are different pages

### Requirement: Decoded tree section
The result view SHALL present the decoded device tree in a section titled
"Device tree", with a control to toggle the tree, a control to choose the
reference base, and a download control for the decoded tree.

#### Scenario: Section titled
- **WHEN** a result page is shown
- **THEN** the decoded device tree section is titled "Device tree"

#### Scenario: Toggle and download present
- **WHEN** a result page is shown
- **THEN** the section offers a control to show or hide the tree and a control to download the decoded tree

### Requirement: Base selection control
The decoded tree section SHALL present a base selector that defaults to an
automatic choice, labelled with the base the automatic choice resolves to (or an
indication that the full tree is shown when no base applies). The selector SHALL
list every considered candidate base in descending coverage order, each labelled
with its base identifier and coverage. Choosing a base SHALL render the decoded
tree against that base and SHALL make the download control serve that base's
render. When the DTB has no considered candidates, the selector SHALL offer only
the automatic choice.

#### Scenario: Automatic default
- **WHEN** the decoded tree section is first shown
- **THEN** the selector shows the automatic choice, labelled with the resolved base identifier, and that choice is selected

#### Scenario: Candidates listed with coverage
- **WHEN** the selector is opened
- **THEN** each considered candidate base appears in descending coverage order, labelled with its identifier and coverage

#### Scenario: Choosing a base re-renders
- **WHEN** the user chooses a candidate base other than the automatic choice
- **THEN** the decoded tree is rendered against the chosen base and the download control serves the chosen base's render

#### Scenario: No candidates
- **WHEN** the DTB has no considered candidate bases
- **THEN** the selector offers only the automatic choice

### Requirement: Decoded tree loading indicator
The decoded tree section SHALL show a loading indicator in the space where the
decoded tree will appear while the tree is being fetched, and SHALL replace it
with the tree when the fetch completes.

#### Scenario: Loading indicator shown
- **WHEN** the decoded tree is requested and the response has not arrived
- **THEN** a loading indicator is shown in the tree's place

#### Scenario: Indicator replaced by the tree
- **WHEN** the decoded tree response arrives
- **THEN** the loading indicator is removed and the decoded tree is shown

### Requirement: Decoded tree statistics
The decoded tree section SHALL show a one-line statistics summary below the
decoded tree, reporting the total number of lines and, when a base is resolved,
the nodes added/removed and properties added/removed against the displayed base.
When no base applies, the summary SHALL show only the line count together with an
indication that no reference base was used. The summary SHALL correspond to the
base currently displayed and SHALL update when the base changes.

#### Scenario: Summary shown below the tree
- **WHEN** the decoded tree is shown
- **THEN** a one-line summary below it reports the line count and, for a base-resolved tree, the node and property additions and removals

#### Scenario: Summary follows the displayed base
- **WHEN** the user chooses a different base and the tree is re-rendered
- **THEN** the summary reflects the newly displayed base

#### Scenario: Flat tree summary
- **WHEN** the decoded tree is rendered without a reference base
- **THEN** the summary shows only the line count and indicates no reference base was used

### Requirement: Decoded tree download affordance
The decoded tree download control SHALL be presented as an icon control with an
accessible label, distinct from the toggle control.

#### Scenario: Download is an accessible icon control
- **WHEN** a result page is shown
- **THEN** the decoded tree download is an icon control carrying an accessible label

### Requirement: Upload progress indication
The web interface SHALL indicate that an upload is being processed after a file
is selected and until the resulting view is shown, by obscuring the page and
showing a loading indicator.

#### Scenario: Progress shown during identify
- **WHEN** a user selects a DTB file
- **THEN** the interface obscures the page and shows a loading indicator until the result view is shown

#### Scenario: Progress cleared on error
- **WHEN** identification fails and the page is re-rendered with an error
- **THEN** the obscuring layer and loading indicator are no longer shown

## ADDED Requirements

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

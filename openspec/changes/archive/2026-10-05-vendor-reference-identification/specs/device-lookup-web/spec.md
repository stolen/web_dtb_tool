## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Side-by-side device-tree diff
The result view SHALL render family evidence as a side-by-side device-tree diff with the reference tree on the left and the uploaded tree on the right, using assets served by the application so the view works without external network access.

#### Scenario: Diff rendered side by side
- **WHEN** a user expands a family's evidence
- **THEN** the reference decoded tree is shown on the left and the uploaded decoded tree on the right

#### Scenario: Diff assets served locally
- **WHEN** a result page is served
- **THEN** the diff rendering assets are served from the application's own static files

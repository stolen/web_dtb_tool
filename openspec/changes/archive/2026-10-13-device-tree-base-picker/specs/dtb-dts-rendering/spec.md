## ADDED Requirements

### Requirement: Candidate base exposure
The system SHALL expose, for a stored DTB, the reference bases considered for
that DTB's SoC group as a ranked list ordered by descending coverage, and SHALL
identify which candidate the automatic selection resolves to. The exposed list
SHALL be independent of the minimum match threshold, so every considered base is
available to the caller even when the automatic selection yields no base. When
no base is registered for the DTB's group, the exposed list SHALL be empty.

#### Scenario: Candidates ranked and tagged
- **WHEN** the considered bases for a stored DTB are requested
- **THEN** the response lists each considered base with its coverage in descending coverage order and marks the automatically selected base

#### Scenario: Candidates exposed below the threshold
- **WHEN** no considered base reaches the minimum match threshold
- **THEN** the ranked candidate list is still exposed, with no candidate marked as automatically selected

#### Scenario: No registered bases
- **WHEN** no reference base is registered for the DTB's SoC group
- **THEN** the exposed candidate list is empty

### Requirement: Explicit base rendering
The system SHALL render a readable DTS against an explicitly requested base from
the DTB's considered candidates, even when that base's coverage is below the
minimum match threshold. The rendered tree SHALL use the requested base's source
includes and SHALL mark that base as selected in the base-selection evidence.
When no base is requested, the system SHALL keep its automatic selection
behavior unchanged. A requested base that is not among the considered candidates
SHALL be reported as unavailable rather than silently substituted.

#### Scenario: Forced base below the floor
- **WHEN** a readable DTS is requested against a candidate base whose coverage is below the minimum match threshold
- **THEN** the tree is emitted with that base's `#include` directives and that base is marked selected in the evidence

#### Scenario: Omitted base keeps automatic selection
- **WHEN** a readable DTS is requested without a base
- **THEN** the system selects a base automatically exactly as when no explicit selection is offered

#### Scenario: Unknown base rejected
- **WHEN** a readable DTS is requested against a base that is not a considered candidate
- **THEN** the system reports the rendered tree as unavailable

#### Scenario: Forced render does not disturb automatic selection
- **WHEN** a readable DTS is rendered against an explicitly requested base and the automatic render is subsequently requested
- **THEN** the automatic render is identical to the automatic render produced before the forced request

### Requirement: Decoded delta statistics
When a readable tree is rendered against a selected base, the system SHALL report
statistics describing the emitted delta: the total number of lines in the
rendered DTS, the number of nodes added and removed relative to the base, and the
number of properties added and removed relative to the base. The counts SHALL
describe what the rendered delta actually emits: node additions are every
non-base node emitted; node removals are the base nodes the renderer disables;
property additions are properties absent from the base, including every property
of a new node; property removals are base properties absent from a node the query
also has. When no base is selected, the system SHALL report only the line count
and SHALL omit the node and property counts. The statistics SHALL be served
together with the rendered tree and SHALL correspond to the base that was
rendered.

#### Scenario: Statistics reported for a base render
- **WHEN** a readable tree is rendered against a selected base
- **THEN** the reported statistics include the line count, the node additions and removals, and the property additions and removals

#### Scenario: Removals match the emitted delta
- **WHEN** the base holds nodes the query does not, but only some are status-bearing
- **THEN** the reported node removals count only the base nodes the renderer disables, not every absent base node

#### Scenario: New-node properties counted as additions
- **WHEN** the query adds a node with properties absent from the base
- **THEN** those properties are included in the reported property additions

#### Scenario: Flat render reports lines only
- **WHEN** no base is selected and the tree is rendered flat
- **THEN** the reported statistics contain only the line count and no node or property counts

#### Scenario: Statistics accompany the rendered base
- **WHEN** a readable tree is rendered against a base and its statistics are served
- **THEN** the statistics correspond to that same base

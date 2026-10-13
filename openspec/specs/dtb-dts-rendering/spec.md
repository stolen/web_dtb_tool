# dtb-dts-rendering Specification

## Purpose

Turn an uploaded device tree blob into a human-readable, reference-resolved DTS in which common SoC content is replaced by base-dtsi `#include` directives, so a reviewer sees the board-specific differences rather than boilerplate.

## Requirements

### Requirement: Readable DTS output
The system SHALL produce a readable DTS from a stored DTB that resolves device tree phandles to symbolic references, expands multi-string properties into their separate quoted strings, and renders byte-valued properties as byte-array literals.

#### Scenario: Readable tree produced
- **WHEN** a stored DTB is valid and its tree can be decoded
- **THEN** the system produces a DTS in which phandle references appear as symbolic references

#### Scenario: Multi-string property expanded
- **WHEN** a property in the stored DTB holds several strings
- **THEN** the readable DTS renders them as separate quoted strings

#### Scenario: Byte-valued property rendered
- **WHEN** a property in the stored DTB holds a byte sequence
- **THEN** the readable DTS renders it as a byte-array literal

#### Scenario: Decoding failure is not fatal
- **WHEN** a readable tree cannot be produced for a stored DTB
- **THEN** the system reports that the readable tree is unavailable and does not fail the surrounding result

### Requirement: Group base classification
The system SHALL classify each DTB against reference bases organized per SoC
group under a per-group registry, each base identified by its member SoC and BSP
generation. When the DTB's root SoC is identified, the system SHALL consider the
bases in that SoC's group registry, and SHALL select the highest-coverage
candidate above a minimum threshold. When the leading candidate belongs to a
different member SoC of the group and a candidate whose SoC matches the DTB's
detected SoC is within a configured margin of the leader, the system SHALL
prefer the matching-SoC candidate. When the SoC cannot be identified, the system
SHALL consider the union of every group's bases. When no same-group candidate
exists, the system SHALL fall back to considering all groups' bases. Every
candidate base SHALL reflect the same source files a board of its BSP generation
includes, so that content shared across a generation is accounted for
consistently whether it lives in the SoC dtsi or in a shared SoC-linux dtsi.

#### Scenario: Best candidate selected
- **WHEN** a DTB matches a registered reference base above the threshold
- **THEN** the system selects the matching base and records its SoC and BSP generation

#### Scenario: No candidate matches
- **WHEN** no registered base matches a DTB above the threshold
- **THEN** the system produces the readable tree without a selected base

#### Scenario: rk356x device base-stripped
- **WHEN** an rk3566 or rk3568 DTB matches a registered rk356x base above the threshold
- **THEN** the readable tree is emitted with that base's `#include` directives

#### Scenario: Shared SoC-linux content is base content
- **WHEN** an rk356x DTB matches the develop-4.19 BSP generation and carries content defined by that generation's shared SoC-linux dtsi, such as a `cspmu` node
- **THEN** that content is treated as base content and omitted from the board differences rather than reported as board-specific

#### Scenario: Group siblings pool bases with an SoC tie-break
- **WHEN** a DTB identifies as one member SoC of a group and the group registry holds bases for that member and a sibling member
- **THEN** the system selects the highest-coverage base, unless a sibling base leads by less than the margin, in which case it selects the base whose SoC matches the DTB's detected SoC

#### Scenario: Sibling base preferred on a wide margin
- **WHEN** a mislabeled board declares one member SoC but a sibling member's base leads by more than the margin
- **THEN** the system selects the sibling member's base, so the hardware's true SoC is rendered

#### Scenario: Unknown SoC falls back to coverage
- **WHEN** a DTB's root SoC cannot be identified
- **THEN** the system selects the highest-coverage base across every group's registry

#### Scenario: Base registry selected by group
- **WHEN** a DTB's root SoC is identified
- **THEN** the system loads that SoC's group base registry to select the base

### Requirement: Base selection evidence
When a readable tree is produced against a selected base, the system SHALL record
the candidate bases considered for the DTB's SoC and their coverage scores, and
SHALL include a ranked list of those candidates, identifying the selected base,
in the rendered DTS.

#### Scenario: Evidence names the selected base and candidates
- **WHEN** a readable tree is produced against a selected base
- **THEN** the rendered DTS contains a ranked list of the considered bases with their coverage scores and marks which one was selected

#### Scenario: No base selected produces no evidence
- **WHEN** no registered base matches a DTB above the threshold
- **THEN** the rendered DTS contains no base-selection evidence

### Requirement: Common-part stripping and includes
When a reference base is selected, the system SHALL omit node content equivalent
to that base and SHALL emit one or more `#include` directives naming the base's
source file(s) together with a comment identifying the BSP generation.

#### Scenario: Includes emitted for a matched base
- **WHEN** a readable tree is produced against a selected base
- **THEN** the output contains an `#include` directive for the base source file and a comment naming its BSP generation

#### Scenario: Board differences retained
- **WHEN** the DTB contains nodes or properties that differ from the selected base
- **THEN** those differences remain present in the output tree

### Requirement: Phandle-independent equivalence
Comparison against a reference base SHALL treat two properties as equal when
they resolve to the same referenced nodes, regardless of differing phandle
numbering between the input and the base.

#### Scenario: Same reference, different phandle number
- **WHEN** an input property and a base property reference the same node but use different phandle numbers
- **THEN** the system considers the properties equal and omits them from the differences

### Requirement: Deterministic rendering
Rendering SHALL be deterministic for a given DTB content identity and base
registry so repeated requests produce identical output.

#### Scenario: Repeat render is identical
- **WHEN** the same stored DTB is rendered twice against an unchanged registry
- **THEN** the two readable trees are byte-identical

### Requirement: rk3562 base coverage
The system SHALL register reference bases for the rk3562 BSP generations that
ship rk3562 device trees, so that an rk3562 upload is classified against a base
of its own SoC. A BSP branch that ships no rk3562 device trees SHALL have no
rk3562 base registered.

#### Scenario: rk3562 device base-stripped
- **WHEN** an rk3562 DTB matches a registered rk3562 base above the threshold
- **THEN** the readable tree is emitted with that base's `#include` directives

#### Scenario: rk3562 generation selected
- **WHEN** an rk3562 DTB is rendered
- **THEN** the selected base is one of the registered rk3562 BSP generations

#### Scenario: Branch without rk3562 trees has no base
- **WHEN** a BSP branch ships no rk3562 device trees
- **THEN** no rk3562 base is registered for that branch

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

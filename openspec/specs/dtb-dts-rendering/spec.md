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

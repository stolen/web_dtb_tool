# dtb-dts-rendering Specification

## Purpose

Turn an uploaded device tree blob into a human-readable, reference-resolved DTS
in which common SoC content is replaced by base-dtsi `#include` directives, so a
reviewer sees the board-specific differences rather than boilerplate.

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

### Requirement: BSP generation classification
The system SHALL classify each DTB against a registry of candidate reference
bases, each identified by SoC and BSP generation, and SHALL select the
highest-coverage candidate above a minimum threshold.

#### Scenario: Best candidate selected
- **WHEN** a DTB matches a registered reference base above the threshold
- **THEN** the system selects the matching base and records its SoC and BSP generation

#### Scenario: No candidate matches
- **WHEN** no registered base matches a DTB above the threshold
- **THEN** the system produces the readable tree without a selected base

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

## MODIFIED Requirements

### Requirement: BSP generation classification
The system SHALL classify each DTB against a registry of candidate reference
bases, each identified by SoC and BSP generation. When the DTB's root SoC is
identified, the system SHALL consider only candidate bases whose SoC matches,
and SHALL select the highest-coverage candidate above a minimum threshold. When
the SoC cannot be identified, the system SHALL consider all candidate bases.
When no same-SoC candidate exists, the system SHALL fall back to considering all
candidate bases. Every candidate base SHALL reflect the same source files a
board of its BSP generation includes, so that content shared across a generation
is accounted for consistently whether it lives in the SoC dtsi or in a shared
SoC-linux dtsi.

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

#### Scenario: Sibling SoCs do not cross-select
- **WHEN** a DTB identifies as one SoC and the registry holds bases for that SoC and a sibling SoC
- **THEN** the system selects a base whose SoC matches the DTB's SoC

#### Scenario: Unknown SoC falls back to coverage
- **WHEN** a DTB's root SoC cannot be identified
- **THEN** the system selects the highest-coverage base across all SoCs

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: BSP generation classification
The system SHALL classify each DTB against reference bases organized per SoC
under a per-SoC registry, each base identified by SoC and BSP generation. When
the DTB's root SoC is identified, the system SHALL consider only bases in that
SoC's registry, and SHALL select the highest-coverage candidate above a minimum
threshold. When the SoC cannot be identified, the system SHALL consider the
union of every SoC's bases. When no same-SoC candidate exists, the system SHALL
fall back to considering all SoCs' bases. Every candidate base SHALL reflect the
same source files a board of its BSP generation includes, so that content shared
across a generation is accounted for consistently whether it lives in the SoC
dtsi or in a shared SoC-linux dtsi.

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
- **THEN** the system selects the highest-coverage base across every SoC's registry

#### Scenario: Base registry selected by SoC
- **WHEN** a DTB's root SoC is identified
- **THEN** the system loads only that SoC's base registry to select the base

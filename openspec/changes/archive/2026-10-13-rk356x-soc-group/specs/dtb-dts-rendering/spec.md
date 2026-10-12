## REMOVED Requirements

### Requirement: BSP generation classification
**Reason**: Replaced by per-group base classification. The requirement scoped
base selection strictly to the DTB's detected SoC, which loses a board whose
`compatible` names a sibling SoC (for example rk3566 vs rk3568) and mis-renders
it against the wrong base.
**Migration**: See the ADDED requirement "Group base classification"; base
selection now pools an SoC group's registry and prefers the DTB's detected SoC
only when the sibling base does not lead by more than the configured margin.

## ADDED Requirements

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

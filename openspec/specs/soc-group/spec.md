# soc-group Specification

## Purpose

Define a SoC group: a named set of sibling SoCs whose reference bases, curated
families, and generated catalog are shared as one knowledge unit, so that
near-identical SoCs such as rk3566 and rk3568 do not fragment knowledge or
misclassify boards that declare a sibling's SoC string.

## Requirements

### Requirement: SoC groups share one knowledge unit
The system SHALL organize curated knowledge, reference bases, and the generated
catalog by SoC group, where a group is a named set of one or more sibling SoCs.
The system SHALL declare the group `rk356x` containing exactly `rk3566` and
`rk3568`. A SoC that is not a member of any declared multi-SoC group SHALL form
its own singleton group named after that SoC.

#### Scenario: rk356x membership declared
- **WHEN** the configured SoC groups are loaded
- **THEN** `rk356x` contains `rk3566` and `rk3568` and no other SoC

#### Scenario: Ungrouped SoC is a singleton group
- **WHEN** a SoC is not a member of any declared multi-SoC group
- **THEN** its group is that SoC alone

#### Scenario: Group knowledge is shared
- **WHEN** the rk356x group is resolved
- **THEN** its curated families, reference bases, and catalog are the rk356x artifacts and cover both member SoCs

### Requirement: Detected SoC resolves to its group
The system SHALL resolve a query's group from its detected root SoC using the
declared membership, and SHALL use that group for family matching, catalog
selection, and reference-base selection. When the root SoC cannot be detected,
the system SHALL fall back to considering every group.

#### Scenario: Member SoC resolves to the shared group
- **WHEN** a query's detected root SoC is a member of a multi-SoC group
- **THEN** the query is served by that group's families, catalog, and bases

#### Scenario: Mislabeled board reaches its group's knowledge
- **WHEN** a board declares a member SoC of a group but structurally belongs to a sibling member, so detection yields a member SoC
- **THEN** the group's families and bases are all considered, so the sibling's families are not hidden

#### Scenario: Undetectable SoC spans every group
- **WHEN** a query's root SoC cannot be detected
- **THEN** every group's families and bases are considered

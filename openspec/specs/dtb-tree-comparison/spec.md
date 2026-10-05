# dtb-tree-comparison Specification

## Purpose

Normalize a device tree blob into a canonical, symbolically-dereferenced form so that two vendor device trees can be compared structurally, yielding deviation sets and similarity scores that drive device identification.

## Requirements

### Requirement: Canonical symbolic tree normalization
The system SHALL parse a device tree blob into a canonical node tree in which phandle references are replaced with stable symbolic targets and rule-mapped numeric values are restored, so that phandle allocation order and raw numbering do not affect comparison.

#### Scenario: Phandles resolved to symbols
- **WHEN** a device tree contains phandle references
- **THEN** the canonical tree represents them as stable symbolic targets rather than allocated phandle numbers

#### Scenario: Unresolvable phandles are normalized
- **WHEN** a phandle reference cannot be resolved to a symbol
- **THEN** it is canonicalized to a stable target reference or excluded, so the comparison does not depend on phandle numbering

### Requirement: Flat feature set
The system SHALL derive a flat set of canonical feature tokens from a tree, where each token identifies a node path or a node property with its canonical value.

#### Scenario: Feature set derived
- **WHEN** a canonical tree is produced
- **THEN** a set of node and property tokens is available for comparison

### Requirement: Deviation set against a family reference
The system SHALL compute a deviation set between a query tree and a selected family reference tree as the set of canonical attribute names that are present on only one side or whose canonical value differs.

#### Scenario: Deviation set computed
- **WHEN** a query tree is compared against a family reference tree
- **THEN** the system produces the set of differing attribute names

#### Scenario: Identical trees have empty deviation
- **WHEN** two trees are structurally identical after canonicalization
- **THEN** their deviation set is empty

### Requirement: Tree similarity score
The system SHALL compute a similarity score between two canonical trees as the overlap of their feature sets, producing a value between zero and one, identical for the same inputs.

#### Scenario: Score is deterministic
- **WHEN** the same two trees are compared twice
- **THEN** the similarity score is identical

#### Scenario: Score reflects structural overlap
- **WHEN** two trees share most of their canonical features
- **THEN** their similarity score is high

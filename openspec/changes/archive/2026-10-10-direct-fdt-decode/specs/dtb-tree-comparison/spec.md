## MODIFIED Requirements

### Requirement: Canonical symbolic tree normalization
The system SHALL parse a device tree blob into a canonical node tree in which phandle references are replaced with stable symbolic targets and rule-mapped numeric values are restored, so that phandle allocation order and raw numbering do not affect comparison. The canonical tree SHALL be derived directly from the parsed blob and SHALL preserve the structure of property values: a multi-string property SHALL become an ordered list of strings and a byte-valued property SHALL become a sequence of bytes, without synthetic quoting, joining, or re-decoding through source text.

#### Scenario: Phandles resolved to symbols
- **WHEN** a device tree contains phandle references
- **THEN** the canonical tree represents them as stable symbolic targets rather than allocated phandle numbers

#### Scenario: Unresolvable phandles are normalized
- **WHEN** a phandle reference cannot be resolved to a symbol
- **THEN** it is canonicalized to a stable target reference or excluded, so the comparison does not depend on phandle numbering

#### Scenario: Multi-string structure preserved
- **WHEN** a property holds several strings
- **THEN** the canonical tree represents it as an ordered list of those strings

#### Scenario: Byte-valued structure preserved
- **WHEN** a property holds a byte sequence
- **THEN** the canonical tree represents it as that byte sequence

### Requirement: Flat feature set
The system SHALL derive a flat set of canonical feature tokens from a tree, where each token identifies a node path or a node property with its canonical value. Each token's canonical value SHALL reflect the structure of the property it comes from, so that a multi-string property contributes an ordered string list and a byte-valued property contributes a byte sequence.

#### Scenario: Feature set derived
- **WHEN** a canonical tree is produced
- **THEN** a set of node and property tokens is available for comparison

#### Scenario: Token value reflects property structure
- **WHEN** a node has a multi-string or byte-valued property
- **THEN** the corresponding token carries that property's structured value rather than a joined or quoted text form

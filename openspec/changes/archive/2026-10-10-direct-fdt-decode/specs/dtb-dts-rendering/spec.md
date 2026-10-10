## MODIFIED Requirements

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

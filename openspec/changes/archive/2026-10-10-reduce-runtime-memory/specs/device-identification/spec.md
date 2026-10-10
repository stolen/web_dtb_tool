## ADDED Requirements

### Requirement: Persisted variant signatures

The system SHALL persist the derived per-variant comparison data used for
identification and reuse it across process restarts, rebuilding it when the
reference manifest, the canonicalization rules, or any referenced DTB changes.
The identification result SHALL be identical whether the persisted data is
loaded or rebuilt.

#### Scenario: Reuse across restart
- **WHEN** the service restarts with unchanged reference inputs
- **THEN** it reuses the previously persisted variant signatures instead of recomputing them

#### Scenario: Rebuild on change
- **WHEN** the reference manifest, the canonicalization rules, or a referenced DTB changes
- **THEN** the persisted variant signatures are rebuilt before identification is served

#### Scenario: Identical results either way
- **WHEN** the same query is identified with freshly rebuilt signatures and with signatures loaded from the persisted artifact
- **THEN** the ranking, evidence, neighbors, and confidence are identical

### Requirement: Bounded-memory identification

The system SHALL compute family ranking, variant selection, evidence, and
neighbor retrieval while keeping resident memory bounded, without retaining
every parsed vendor variant tree or every stored feature set in memory.

#### Scenario: Identification without retained trees
- **WHEN** an identification request is served
- **THEN** the result is produced without holding all parsed vendor variant trees resident

#### Scenario: Neighbor retrieval without all feature sets
- **WHEN** neighbors are retrieved for a query
- **THEN** the system does not hold the canonical feature sets of all stored DTBs resident in memory

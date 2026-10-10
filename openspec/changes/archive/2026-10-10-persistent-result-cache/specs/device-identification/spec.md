## MODIFIED Requirements

### Requirement: Persisted variant signatures

The system SHALL persist the derived per-variant comparison data used for
identification and reuse it across process restarts, rebuilding it when the
reference manifest, the canonicalization rules, or any referenced DTB changes.
The persisted data SHALL include each variant's board-identity set as a delta
against the family reference's identity set, so a variant's identity is
reconstructed from the persisted data rather than re-derived from its full
feature set during identification. The identification result SHALL be identical
whether the persisted data is loaded or rebuilt.

#### Scenario: Reuse across restart
- **WHEN** the service restarts with unchanged reference inputs
- **THEN** it reuses the previously persisted variant signatures instead of recomputing them

#### Scenario: Rebuild on change
- **WHEN** the reference manifest, the canonicalization rules, or a referenced DTB changes
- **THEN** the persisted variant signatures are rebuilt before identification is served

#### Scenario: Identical results either way
- **WHEN** the same query is identified with freshly rebuilt signatures and with signatures loaded from the persisted artifact
- **THEN** the ranking, evidence, neighbors, and confidence are identical

#### Scenario: Variant identity reconstructed
- **WHEN** a variant is compared against a query during identification
- **THEN** the variant's identity set is reconstructed from the persisted identity delta and the family reference identity, without re-deriving it from the variant's full feature set

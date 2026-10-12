## ADDED Requirements

### Requirement: SoC-scoped family matching
The system SHALL scope family matching to the query's SoC: when the query's root
SoC is identified, only families of that SoC SHALL be ranked; when the SoC is
unknown, families from every SoC SHALL be ranked. Family identity SHALL be
namespaced by SoC so that two SoCs may use the same family id without collision.

#### Scenario: Matching scoped to the query SoC
- **WHEN** a query identifies as a known SoC
- **THEN** only that SoC's families are ranked

#### Scenario: Unknown SoC spans all families
- **WHEN** a query's SoC cannot be identified
- **THEN** families from every SoC are ranked together

#### Scenario: Family ids do not collide across SoCs
- **WHEN** two SoCs each define a family with the same human id
- **THEN** each is ranked and reported under its own SoC, and one does not shadow the other

## MODIFIED Requirements

### Requirement: Persisted variant signatures

The system SHALL persist the derived per-variant comparison data used for
identification and reuse it across process restarts, rebuilding it when the
reference manifest, the canonicalization rules, or any referenced DTB changes.
Persisted data SHALL be maintained per SoC so that one SoC's reference inputs
can change and rebuild without rebuilding another SoC's data. The persisted data
SHALL include each variant's board-identity set as a delta against the family
reference's identity set, so a variant's identity is reconstructed from the
persisted data rather than re-derived from its full feature set during
identification. The identification result SHALL be identical whether the
persisted data is loaded or rebuilt.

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

#### Scenario: Per-SoC rebuild isolation
- **WHEN** one SoC's reference inputs change
- **THEN** only that SoC's persisted signatures are rebuilt, and another SoC's persisted signatures remain valid

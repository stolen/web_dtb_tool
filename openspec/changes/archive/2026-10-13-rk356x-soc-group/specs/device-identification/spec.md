## RENAMED Requirements

- FROM: `### Requirement: SoC-scoped family matching`
- TO: `### Requirement: Group-scoped family matching`

## MODIFIED Requirements

### Requirement: Group-scoped family matching
The system SHALL scope family matching to the query's SoC group: when the
query's root SoC is identified, only families of that SoC's group SHALL be
ranked; when the SoC is unknown, families from every group SHALL be ranked.
Family identity SHALL be namespaced by group so that two groups may use the same
family id without collision.

#### Scenario: Matching scoped to the query SoC
- **WHEN** a query identifies as a known SoC
- **THEN** only that SoC's group families are ranked

#### Scenario: Sibling SoC families remain reachable
- **WHEN** a query identifies as one member SoC of a multi-member group
- **THEN** families declared for every member of that group are ranked

#### Scenario: Unknown SoC spans all families
- **WHEN** a query's SoC cannot be identified
- **THEN** families from every group are ranked together

#### Scenario: Family ids do not collide across SoCs
- **WHEN** two groups each define a family with the same human id
- **THEN** each is ranked and reported under its own group, and one does not shadow the other

### Requirement: Persisted variant signatures
The system SHALL persist the derived per-variant comparison data used for
identification and reuse it across process restarts, rebuilding it when the
reference manifest, the canonicalization rules, or any referenced DTB changes.
Persisted data SHALL be maintained per group so that one group's reference
inputs can change and rebuild without rebuilding another group's data. The
persisted data SHALL include each variant's board-identity set as a delta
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

#### Scenario: Per-SoC rebuild isolation
- **WHEN** one group's reference inputs change
- **THEN** only that group's persisted signatures are rebuilt, and another group's persisted signatures remain valid

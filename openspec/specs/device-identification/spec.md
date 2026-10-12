# device-identification Specification

## Purpose

Given a canonical device tree, match it to a vendor reference family and explain the result as the matched family, its mapped mainline target, and a tree diff, so users can guide their initial Rocknix configuration instead of guessing.

## Requirements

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

### Requirement: Ranked similarity matches
The system SHALL rank reference families against a query device tree and return the matches in descending order of precise tree similarity.

#### Scenario: Ranked list returned
- **WHEN** a query device tree is matched against the catalog
- **THEN** the system returns an ordered list of reference families from most to least similar

### Requirement: Separate actionable and descriptive answers
The system SHALL report the matched reference family as the descriptive answer and that family's declared mainline target as the actionable answer, and SHALL present them distinctly.

#### Scenario: Closest supported target reported
- **WHEN** a query matches a reference family
- **THEN** the family's mainline target is reported as the recommended Rocknix target

#### Scenario: Community name reported
- **WHEN** a query matches a reference family
- **THEN** the family's descriptive names are shown as the identity

### Requirement: Evidence diff
The system SHALL provide evidence for the matched reference family as the explicit set of canonical device-tree attributes that differ between the query and the family reference.

#### Scenario: Matches and differences listed
- **WHEN** a match is returned
- **THEN** the system lists the canonical attributes that differ from the family reference

#### Scenario: Top match included
- **WHEN** a top match is selected
- **THEN** the system lists the canonical attributes that differ from the family reference

### Requirement: No binary verdict
The system SHALL NOT assert a definitive clone/original classification. It SHALL express the result as similarity, the closest device, and evidence, with a confidence indication.

#### Scenario: Uncertainty expressed
- **WHEN** a query matches several devices with similar scores
- **THEN** the system presents multiple close matches rather than one certain verdict

### Requirement: Unknown input still yields neighbors
The system SHALL return the nearest reference families with a low-confidence indication even when no family matches closely, and SHALL be deterministic for the same query and catalog.

#### Scenario: No close match
- **WHEN** a query device tree is dissimilar to all reference families
- **THEN** the system still returns the nearest families and flags low confidence

#### Scenario: Determinism
- **WHEN** the same query is matched twice against the same catalog
- **THEN** the ranking and evidence are identical

### Requirement: Family identification
The system SHALL select the reference family for a query by first shortlisting
candidates with the coarse fingerprint and then confirming the selection with
weighted identity coverage, so coarse features alone do not decide the family.

#### Scenario: Structural confirmation
- **WHEN** a query's coarse fingerprint is ambiguous between families
- **THEN** the system uses weighted identity coverage to choose the family

### Requirement: Deviation-set candidate retrieval
The system SHALL retrieve candidate devices from the catalog by comparing the query's deviation set, computed against the selected family reference, with the deviation sets stored for catalog entries.

#### Scenario: Candidates retrieved by deviation
- **WHEN** a family has been selected
- **THEN** the system returns catalog entries whose deviation sets are closest to the query's

### Requirement: Precise similarity score
The system SHALL compute the final similarity score with a weighted identity
metric over canonical tree features, where panel, audio, and battery features
are ignored, regulator presence and small voltage deviations are ignored, and
button/joystick, storage, and wireless features are down-weighted; not by the
deviation set or the coarse fingerprint.

#### Scenario: Final score from full comparison
- **WHEN** candidates have been retrieved
- **THEN** the reported score is computed from the weighted identity comparison against each candidate

### Requirement: Variant name reported
The system SHALL report the matched family's closest variant by its curated name,
alongside the family's descriptive names and its optional mainline target.

#### Scenario: Closest variant named
- **WHEN** a query matches a family
- **THEN** the result identifies the closest variant by its curated name

#### Scenario: Family without target
- **WHEN** the matched family declares no mainline target
- **THEN** the result still reports the family and variant and omits the target

### Requirement: Coverage tie-break
The system SHALL break a tie between families with equal precise scores by their
structural coverage of the query.

#### Scenario: Equal scores
- **WHEN** two families score equally against a query
- **THEN** the family with greater query coverage is ranked first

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

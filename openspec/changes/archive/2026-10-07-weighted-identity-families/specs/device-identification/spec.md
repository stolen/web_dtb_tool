## MODIFIED Requirements

### Requirement: Family identification
The system SHALL select the reference family for a query by first shortlisting
candidates with the coarse fingerprint and then confirming the selection with
weighted identity coverage, so coarse features alone do not decide the family.

#### Scenario: Structural confirmation
- **WHEN** a query's coarse fingerprint is ambiguous between families
- **THEN** the system uses weighted identity coverage to choose the family

### Requirement: Precise similarity score
The system SHALL compute the final similarity score with a weighted identity
metric over canonical tree features, where panel, audio, and battery features
are ignored, regulator presence and small voltage deviations are ignored, and
button/joystick, storage, and wireless features are down-weighted; not by the
deviation set or the coarse fingerprint.

#### Scenario: Final score from full comparison
- **WHEN** candidates have been retrieved
- **THEN** the reported score is computed from the weighted identity comparison against each candidate

## ADDED Requirements

### Requirement: Coverage tie-break
The system SHALL break a tie between families with equal precise scores by their
structural coverage of the query.

#### Scenario: Equal scores
- **WHEN** two families score equally against a query
- **THEN** the family with greater query coverage is ranked first

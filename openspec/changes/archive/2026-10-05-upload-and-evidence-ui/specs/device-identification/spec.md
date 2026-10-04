## MODIFIED Requirements

### Requirement: Evidence diff
The system SHALL provide evidence for each ranked mainline match, not only the top match, as an explicit list of matching and differing fingerprint features.

#### Scenario: Matches and differences listed
- **WHEN** ranked matches are returned
- **THEN** each ranked mainline match lists which features match the query and which differ

#### Scenario: Top match included
- **WHEN** a top match is selected
- **THEN** the system lists which features match the query and which differ

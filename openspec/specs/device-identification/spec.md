# device-identification Specification

## Purpose

Given a fingerprint, rank known devices by similarity and explain the result as closest device plus evidence, so users can guide their initial Rocknix configuration instead of guessing.

## Requirements

### Requirement: Ranked similarity matches
The system SHALL rank reference devices against a query fingerprint and return the matches in descending order of similarity.

#### Scenario: Ranked list returned
- **WHEN** a query fingerprint is matched against the catalog
- **THEN** the system returns an ordered list of devices from most to least similar

### Requirement: Separate actionable and descriptive answers
The system SHALL report the closest supported mainline target as the actionable answer and the closest community-labeled match as the descriptive answer, and SHALL present them distinctly.

#### Scenario: Closest supported target reported
- **WHEN** a query is matched
- **THEN** the closest mainline device is reported as the recommended Rocknix target

#### Scenario: Community name reported
- **WHEN** the closest matches carry community labels
- **THEN** those names are shown as the descriptive identity

### Requirement: Evidence diff
The system SHALL provide evidence for each ranked mainline match, not only the top match, as an explicit list of matching and differing fingerprint features.

#### Scenario: Matches and differences listed
- **WHEN** ranked matches are returned
- **THEN** each ranked mainline match lists which features match the query and which differ

#### Scenario: Top match included
- **WHEN** a top match is selected
- **THEN** the system lists which features match the query and which differ

### Requirement: No binary verdict
The system SHALL NOT assert a definitive clone/original classification. It SHALL express the result as similarity, the closest device, and evidence, with a confidence indication.

#### Scenario: Uncertainty expressed
- **WHEN** a query matches several devices with similar scores
- **THEN** the system presents multiple close matches rather than one certain verdict

### Requirement: Unknown input still yields neighbors
The system SHALL return nearest neighbors with a low-confidence indication even when no catalog device matches closely.

#### Scenario: No close match
- **WHEN** a query fingerprint is dissimilar to all catalog entries
- **THEN** the system still returns the nearest neighbors and flags low confidence

#### Scenario: Determinism
- **WHEN** the same query is matched twice against the same catalog
- **THEN** the ranking and evidence are identical

### Requirement: Weighted features
The system SHALL weigh discriminating hardware features (panel, joypad topology, audio) more strongly than root identity strings when computing similarity.

#### Scenario: Root strings do not dominate
- **WHEN** two DTBs share a generic root compatible but differ in panel or joypad
- **THEN** they are not ranked as a close match

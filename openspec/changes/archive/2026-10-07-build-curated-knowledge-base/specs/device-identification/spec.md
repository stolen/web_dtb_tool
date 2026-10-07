## ADDED Requirements

### Requirement: Variant name reported
The system SHALL report the matched family's closest variant by its curated name,
alongside the family's descriptive names and its optional mainline target.

#### Scenario: Closest variant named
- **WHEN** a query matches a family
- **THEN** the result identifies the closest variant by its curated name

#### Scenario: Family without target
- **WHEN** the matched family declares no mainline target
- **THEN** the result still reports the family and variant and omits the target

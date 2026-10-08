## ADDED Requirements

### Requirement: Comparison reference control
The result view SHALL present a per-family comparison control that groups the
family reference separately from its variants, SHALL label every option with a
distinct name, and SHALL default the comparison to the family reference.

#### Scenario: Reference grouped and distinct
- **WHEN** a family's evidence section is shown
- **THEN** its reference appears in a group separate from its variants

#### Scenario: Every option named distinctly
- **WHEN** several variants share a curated base name
- **THEN** each option is labelled so no two options in the same control read identically

#### Scenario: Reference is the default
- **WHEN** the comparison control is first shown
- **THEN** the family reference is selected and used for the diff

## ADDED Requirements

### Requirement: Board-level family grouping
Curated families SHALL be grouped by board identity, not by product label.
Features that describe a configuration variant — panel, audio, battery,
button/joystick mapping, storage, and wireless — SHALL NOT split a family.
Regulator node presence and small voltage deviations SHALL NOT split a family;
only significant regulator voltage differences MAY.

#### Scenario: Configuration variants share a family
- **WHEN** two curated labels differ only in panel, audio, battery, button
  mapping, storage, or wireless features
- **THEN** they are variants of one family

#### Scenario: Significant voltage difference splits families
- **WHEN** two curated boards differ in a significant regulator voltage
- **THEN** they may be separate families

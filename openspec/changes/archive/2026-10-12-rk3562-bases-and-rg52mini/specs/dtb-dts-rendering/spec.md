## ADDED Requirements

### Requirement: rk3562 base coverage
The system SHALL register reference bases for the rk3562 BSP generations that
ship rk3562 device trees, so that an rk3562 upload is classified against a base
of its own SoC. A BSP branch that ships no rk3562 device trees SHALL have no
rk3562 base registered.

#### Scenario: rk3562 device base-stripped
- **WHEN** an rk3562 DTB matches a registered rk3562 base above the threshold
- **THEN** the readable tree is emitted with that base's `#include` directives

#### Scenario: rk3562 generation selected
- **WHEN** an rk3562 DTB is rendered
- **THEN** the selected base is one of the registered rk3562 BSP generations

#### Scenario: Branch without rk3562 trees has no base
- **WHEN** a BSP branch ships no rk3562 device trees
- **THEN** no rk3562 base is registered for that branch

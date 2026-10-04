## MODIFIED Requirements

### Requirement: Readable device tree
The result view SHALL render a human-readable decoded device tree inline in a
scrollable component on the result page, and SHALL indicate when common SoC
content has been replaced by base-dtsi includes.

#### Scenario: Decoded tree available
- **WHEN** a user views a result
- **THEN** the readable, reference-resolved device tree is shown in a scrollable component on the same page

#### Scenario: Base resolution indicated
- **WHEN** the decoded tree was produced against a selected base
- **THEN** the view shows the `#include` directive(s) and the BSP generation they reference

#### Scenario: Tree unavailable
- **WHEN** a readable tree cannot be produced
- **THEN** the view indicates that it is unavailable without breaking the rest of the result

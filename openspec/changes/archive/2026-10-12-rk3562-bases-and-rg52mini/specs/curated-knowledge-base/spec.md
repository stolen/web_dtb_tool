## ADDED Requirements

### Requirement: Locally sourced curated families
The system SHALL support curated families whose DTBs originate in the
repository's own corpus rather than an external collection, by vendoring each
such DTB into its SoC's `local/` source and recording it in that SoC's
`curated.json` and `families.yaml`. A locally sourced family SHALL be
constructed from its declared references like any other family, and its
canonical reference SHALL be the first declared reference.

#### Scenario: Corpus DTB vendored locally
- **WHEN** a family is seeded from a DTB that exists in the upload tray
- **THEN** a copy of that DTB is committed under the SoC's `local/` source before the family is constructed

#### Scenario: Sibling DTBs collapse into one family
- **WHEN** two locally vendored DTBs describe the same board
- **THEN** they form one family with the first declared reference canonical and the other as a variant

#### Scenario: Locally sourced family without a mainline target
- **WHEN** a locally sourced family declares no mainline target
- **THEN** the family is still constructed and identified, and reports no actionable target

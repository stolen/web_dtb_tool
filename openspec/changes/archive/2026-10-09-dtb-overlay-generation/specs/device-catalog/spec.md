## MODIFIED Requirements

### Requirement: Community vocabulary from feedback
The system SHALL read `dtb_feedback`, link each report to a DTB by the md5 prefix in the report filename, and extract the user-provided device name. It SHALL also read a runtime label source written by the web service for devices named during an unknown-DTB prompt, using the same report format and md5-prefix link. Community labels SHALL be treated as vocabulary attached to a reference family, not authoritative truth.

#### Scenario: Feedback linked to a DTB
- **WHEN** a feedback file's prefix matches a DTB identity
- **THEN** the report's device name is associated with that DTB and the reference family it belongs to

#### Scenario: Multiple names per device
- **WHEN** one DTB identity has reports with different device names
- **THEN** all names are retained as a multiset with their occurrence counts

#### Scenario: Runtime label linked
- **WHEN** a device was named during an unknown-DTB prompt
- **THEN** the catalog build reads that name from the runtime label source in the same way as a committed feedback report

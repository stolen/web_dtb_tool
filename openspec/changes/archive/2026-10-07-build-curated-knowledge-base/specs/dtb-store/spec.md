## MODIFIED Requirements

### Requirement: Content-addressed ingest
The system SHALL identify each uploaded DTB by the md5 of its content and SHALL
store it durably along with its original filename and computed fingerprint.
Corpus import SHALL store the original filename with any stacked md5 prefixes
stripped.

#### Scenario: Upload stored
- **WHEN** a valid DTB is uploaded
- **THEN** it is stored and retrievable by its content identity

#### Scenario: Duplicate upload
- **WHEN** a DTB whose content is already stored is uploaded again
- **THEN** the system reuses the existing identity instead of storing a duplicate

#### Scenario: Corpus filename cleaned
- **WHEN** a corpus file named with one or more md5 prefixes is imported
- **THEN** the stored filename is the original name with the prefixes removed

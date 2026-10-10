# dtb-store Specification

## Purpose

Durably accept and keep every uploaded DTB and its fingerprint so the corpus grows with use and past uploads can be re-analyzed.

## Requirements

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

### Requirement: Store only after validation
The system SHALL validate an upload before persisting it, so that invalid or oversized uploads do not consume storage.

#### Scenario: Invalid upload not persisted
- **WHEN** an uploaded file is not a valid DTB or exceeds the size limit
- **THEN** the system rejects it and stores nothing

#### Scenario: Valid upload persisted
- **WHEN** an uploaded file is a valid DTB within the size limit
- **THEN** the system persists the DTB and its fingerprint

### Requirement: Durability across restarts
Stored DTBs and fingerprints SHALL survive process restarts.

#### Scenario: Retrieval after restart
- **WHEN** the service restarts and a stored identity is requested
- **THEN** the previously stored DTB and fingerprint are returned

### Requirement: Retrieval by identity
The system SHALL expose a way to retrieve a stored DTB and its fingerprint by content identity.

#### Scenario: Fetch stored entry
- **WHEN** a stored identity is requested
- **THEN** the system returns the DTB and its fingerprint

#### Scenario: Unknown identity
- **WHEN** a request references an identity that is not stored
- **THEN** the system reports that it is not found

### Requirement: Persisted canonical tokens

The store SHALL persist the canonical feature tokens of each stored DTB so that
neighbor retrieval can be answered from the persisted store without loading all
stored feature sets into memory.

#### Scenario: Tokens persisted with the DTB
- **WHEN** a DTB is stored
- **THEN** its canonical feature tokens are persisted alongside its fingerprint

#### Scenario: Neighbor retrieval from persisted tokens
- **WHEN** neighbor retrieval is requested
- **THEN** the store answers it from persisted tokens without materializing every stored feature set

#### Scenario: Tokens survive restart
- **WHEN** the service restarts
- **THEN** the persisted canonical tokens remain available for neighbor retrieval

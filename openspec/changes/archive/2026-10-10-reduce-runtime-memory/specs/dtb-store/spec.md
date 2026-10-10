## ADDED Requirements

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

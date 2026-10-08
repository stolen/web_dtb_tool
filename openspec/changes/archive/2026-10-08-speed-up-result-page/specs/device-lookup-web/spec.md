## ADDED Requirements

### Requirement: Repeated result retrieval is cached
The system SHALL serve a repeated view of a result for the same content identity
from an in-process cache, without re-running corpus-wide identification, and
SHALL return a result identical to the initial computation.

#### Scenario: Revisit is fast
- **WHEN** a stored identity is opened a second time in the same running service
- **THEN** the view is returned without recomputing the corpus-wide matches and is
  returned in a small fraction of the first computation's time

#### Scenario: Cached result is identical
- **WHEN** a result is served from cache
- **THEN** the matched family, ranking, evidence, neighbors, and confidence are
  identical to the result computed without a cache

### Requirement: Cached results track the current store
The system SHALL keep cached result state consistent with the store: when a new
DTB is stored, subsequent result views SHALL reflect it in the neighbor set.

#### Scenario: New upload appears in neighbors
- **WHEN** a new DTB is stored and the same result is opened again
- **THEN** the neighbor set is recomputed to include the newly stored DTB

#### Scenario: Cache is dropped when the catalog changes
- **WHEN** the reference catalog changes
- **THEN** result views are recomputed against the new catalog rather than served
  from stale cache entries

## MODIFIED Requirements

### Requirement: Repeated result retrieval is cached
The system SHALL serve a repeated view of a result for the same content identity
from a persistent cache that survives process restarts, without re-running
corpus-wide identification, and SHALL return a result identical to the initial
computation. The persistent cache SHALL retain results for an unbounded number
of content identities rather than evicting them under a fixed bound.

#### Scenario: Revisit is fast
- **WHEN** a stored identity is opened a second time in the same running service
- **THEN** the view is returned without recomputing the corpus-wide matches and is
  returned in a small fraction of the first computation's time

#### Scenario: Cached result is identical
- **WHEN** a result is served from cache
- **THEN** the matched family, ranking, evidence, neighbors, and confidence are
  identical to the result computed without a cache

#### Scenario: Revisit survives restart
- **WHEN** a stored identity was identified and the service restarts with
  unchanged reference inputs and catalog
- **THEN** a subsequent view of that identity is served without recomputing the
  corpus-wide matches

#### Scenario: Many identities retained
- **WHEN** many distinct identities have been identified
- **THEN** each remains retrievable from the persistent cache without being
  evicted to make room for another

### Requirement: Cached results track the current store
The system SHALL keep the store-dependent part of a cached result consistent with
the store. The matched family, ranking, evidence, and confidence SHALL be
independent of the set of stored DTBs; the neighbor set SHALL reflect the current
store and catalog. When the store changes, a later view SHALL recompute the
neighbor set for the cached family result, and when the catalog or reference
inputs change, the cached result SHALL be recomputed rather than served stale.

#### Scenario: New upload appears in neighbors
- **WHEN** a new DTB is stored and the same result is opened again
- **THEN** the neighbor set is recomputed to include the newly stored DTB

#### Scenario: Cached identity keeps current neighbors
- **WHEN** a result is served from the persistent cache and the store has changed
  since that result was cached
- **THEN** the neighbor set is recomputed against the current store while the
  matched family, ranking, evidence, and confidence are unchanged

#### Scenario: Cache is dropped when the catalog changes
- **WHEN** the reference catalog or reference inputs change
- **THEN** result views are recomputed against the new catalog rather than served
  from stale cache entries

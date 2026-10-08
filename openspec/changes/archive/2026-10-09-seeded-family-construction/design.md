## Context

See proposal.md for motivation. Current state that shapes the approach:

- `data/vendor_refs/curated.json` is both the DTB inventory (md5, source,
  source_path, variant name, aliases) and the family definition (`id`, `names`,
  `reference_md5`, `merge_threshold` per file). `dtbid.curated.build_manifest`
  expands it into `manifest.json` verbatim.
- References today are a structural medoid chosen by hand during the
  `weighted-identity-families` merge; there is no seed file.
- The identity metric already exists: `identity_similarity` (weighted Jaccard
  that ignores panel/audio/battery, buckets regulator voltages, down-weights
  button/storage/wireless) and `feature_similarity`/`tree_similarity` (raw
  canonical-token Jaccard).
- Advisory clustering already exists and is reusable: single-linkage
  `community._cluster` and `vendor_cluster.propose_families` (structural medoid).
- `dtbid/families` storage is md5-keyed and unique, so shared-content DTBs
  appear once.
- `data/mainline_profiles.yaml` is loaded with the system PyYAML, so a YAML
  dependency is already available.

## Goals / Non-Goals

**Goals:**
- A short `families.yaml` that names each family and pins its reference DTB.
- Deterministic, offline, reproducible construction over curated vendored DTBs.
- A committed `manifest.json` whose family names, references, and membership are
  produced by construction, not hand-edited.
- A stable, distinct reference per family and a readable comparison control.

**Non-Goals:**
- Changing the matching/ranking algorithm or the mainline target vocabulary.
- Constructing families from `user_dtbs/`; the community suggestion pipeline
  stays advisory and unchanged.
- Auto-promoting new families into `families.yaml`; promotion stays a manual
  review step.

## Decisions

### `families.yaml` is the family source of truth
A committed, ordered list, one entry per family. An entry declares a name, one
or more reference DTBs, and optionally a stable id and a mainline target:

```yaml
- id: eeclone
  name: EE-Clone
  references:
    - 44a2d5ff435eadee4df36f1a4417ad45   # canonical (first)
    - 7adcdce431dedc7f9665c2fff50decc2   # XiFan U8, same family
  target: eeclone
- id: r36s
  name: R36s
  references:
    - a5d6f30491abac29423d0c1334ad88d3   # canonical (first)
    - 9e344bdd0d8c3928fbdd5223393ab627   # SingleADC R36H, same family
  target: r36s
```

The **first** reference is the family's canonical reference: it is what the
comparison defaults to and what labels the `Reference` group. Every further
reference is an anchor that claims its own boards for the same family. Every
reference md5 must exist in the inventory and is a member of its family. `name`
becomes the family's primary display name (`names[0]`); the curated aliases of
its members remain descriptive names after it. `id` defaults to a slug of
`name` and is kept explicit so family URLs stay stable. Each entry yields exactly
one family; declared families are never merged with each other. YAML order is
the deterministic tie-break, and the canonical reference is the family's
`reference` in the manifest.

Multiple references are required because a board-level family spans sub-types
whose boards are not mutually close (e.g. the EE-Clone family contains both the
`K36 Stock (Panel1)` board and the XiFan `U8` board). One anchor per board keeps
the family intact under distance-based assignment.

*Alternative considered:* keep family definitions in `curated.json` and use the
YAML only as an override. Rejected — it leaves two sources of truth for
membership and keeps reference selection implicit.

### `curated.json` becomes inventory only
`schema v3`: drop the per-file `merge_threshold` and each family's `id`,
`names`, `reference_md5`, and `variants` grouping; keep a flat `dtbs` list of
`{md5, name, source, source_path, aliases}`. `build_manifest` no longer passes
families through; it feeds the inventory plus `families.yaml` to construction.

*Alternative considered:* keep the current family objects and overlay the YAML.
Rejected — membership would still be hand-authored, contradicting the request.

### Seeded construction
New module `dtbid/families.py`, invoked by `dtbid.curated build`:

1. Load inventory (unique by md5) and YAML families with their reference lists.
2. For each DTB, compute `identity_similarity` to every declared reference and
   take the maximum per family; `best` is the family holding the globally
   nearest reference.
3. If `best >= FAMILY_ASSIGN_FLOOR` (new config), assign the DTB to that family;
   otherwise add it to the far pool. One family per DTB, tie-broken by YAML
   order. A family's own references are naturally assigned to it.
4. Cluster the far pool with single-linkage at `FAMILY_CLUSTER_FLOOR` (new
   config) using `feature_similarity`; each cluster becomes a new family with a
   structural medoid reference and a generated name (most frequent curated
   member name, disambiguated by source folder, slugged).
5. Emit manifest families in YAML order, then new families by descending size,
   then slug — fully deterministic. The construction report lists every
   cross-family assignment (a DTB whose nearest reference is not in the family
   it was curated under) so a reviewer can add an anchor or accept the move.

Why identity metric for assignment: it is the metric that already defines what a
family *is*. Why raw feature similarity for the far pool: the far devices are
unseeded, so board-level identity grouping is the best available signal, and
`community._cluster` already does exactly this.

*Alternative considered:* k-means/centroid refinement of references. Rejected —
references are declared, not learned, and refinement reintroduces implicit
references.

### Config
Add `FAMILY_ASSIGN_FLOOR` and `FAMILY_CLUSTER_FLOOR` as environment-overridable
values in `config.py`, alongside `FAMILY_MERGE_THRESHOLD` (removed from
`curated.json`, no longer used for declared families). Initial values are set
during evaluation; the mechanical defaults after the first run are seed-assign
`0.85` (today's coverage floor) and far-cluster `0.90` (today's cluster
threshold), adjusted from the construction report.

### Validation
The build fails when: a YAML `reference` md5 is not in the inventory; two
entries share a name or reference; or a declared reference is claimed as a
member of another family. The build writes a construction report (new families
and per-family member counts) next to the manifest for review.

### eeclone reference swap
The `families.yaml` `EE-Clone` entry sets the reference to the `K36 Stock
(Panel1)` DTB (`44a2d5ff…`), replacing the current medoid `ANS11` (`bd2e29ab…`).
This changes `eeclone` deviations because `identity_coverage` and
`deviation_set` are computed against the reference.

### Distinct variant labels and grouped control
`vendorrefs.family_devices` gains `display_name` computed per variant: the
longest alias that is neither the variant `name` nor a category path (contains
`->` or `|`), falling back to `name`; ties within a family fall back to
`source`, then a short md5. The reference device keeps its own name and
`is_reference`. `result.html` renders two `<optgroup>`s — `Reference` and
`Variants` — keeps the trailing `· source`, and leaves the reference selected so
the diff defaults to it. `resolve_device`/keys are unchanged.

### Cache correctness
`_catalog_signature` currently folds in only `catalog.json` mtime, which a
reference-only manifest change would not touch. Extend it to include the
manifest's mtime/size so a reference change invalidates cached results.

## Risks / Trade-offs

- [Assignment floor mis-tunes and reshuffles membership] -> the construction
  report shows per-family counts; floors are env-overridable; the manifest is
  committed and reviewed before release.
- [New families get weak auto-generated names] -> new families are reported,
  not promoted; a reviewer names them via `families.yaml`.
- [eeclone matching scores shift after the reference swap] -> expected; covered
  by tests asserting the family still matches its own reference and by the
  construction report.
- [Identity similarity costs O(DTB x seeds) pairwise tree comparisons] ->
  trees are small (~100K DTBs) and cached by path/mtime as today; the build is
  offline.
- [Two sources of names (YAML primary + curated aliases) can drift] ->
  validation keeps names unique; aliases stay descriptive only.

## Migration Plan

1. Land inventory schema v3 and the `families.yaml` seed (all current families
   as entries, eeclone pointed at `K36 Stock (Panel1)`).
2. Add `dtbid/families.py` and rewire `dtbid.curated build`; run it, review the
   construction report, tune floors, commit `manifest.json`.
3. Update `vendorrefs.family_devices` and `result.html`.
4. Rollback is a revert of the commit; the previous `curated.json` and
   `manifest.json` restore the prior structure.

## Open Questions

- Exact `FAMILY_ASSIGN_FLOOR` / `FAMILY_CLUSTER_FLOOR` values. Deferrable: they
  are env-overridable and chosen from the first construction report without
  changing specs, approach, or tasks.

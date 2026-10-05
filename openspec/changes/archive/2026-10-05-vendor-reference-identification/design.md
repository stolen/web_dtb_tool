## Context

See `proposal.md` — Why. The measurements that drive this design were taken against the bootstrapped corpus (`var/index.sqlite3`, 692 fingerprinted DTBs) using the existing canonical tree machinery:

- Comparing a vendor DTB to mainline profile fingerprints put Kinhank K36 at `0.5714` against `eeclone`, tied with `xu10` (margin `0.0`), because the mainline profile is a port with different driver names and omitted fields.
- Canonical full-tree comparison (`parse_tree` → `feature_set`) is cleanly bimodal: same device across sources scores `0.80–0.99` (ArkOS R36S vs vendor R36S = `0.83`), different device families score `0.52–0.57`. A threshold near `0.65` separates them with no weighting.
- Deviation-set nearest neighbours resolve variants: MyMini → other MyMini DTBs (`0.97`), K36s → other K36s (`0.98`), while cross-family neighbours fall to `~0.5`.
- Existing primitives: `dtbid/dtbtree.py:49` (`parse_tree`, symbolic dereference), `:95` (`feature_set`), `:109` (`coverage`); `dtbid/dtsdelta.py:56` (`select_base`); `dtbid/fingerprint.py` (coarse fingerprint).

## Goals / Non-Goals

**Goals:**
- Compare like with like: vendor/ArkOS/clone DTBs against reference vendor DTBs, never against mainline sources directly.
- Resolve both family and variant, with a precise score and attribute-level evidence.
- Keep the catalog reproducible from committed inputs (manifest + vendored DTBs).
- Reuse the existing canonical tree + dereference machinery rather than add a second parser.

**Non-Goals:**
- No change to `overlay_server` or `dtspretty`.
- No ML/embedding classifier; the comparison stays explainable set logic.
- No definitive clone/original verdict (unchanged intent).
- No support beyond RK3326 in this change.

## Decisions

### Vendor reference families are the comparison space
A catalog entry is a family: one reference DTB plus zero or more variant DTBs, plus descriptive names and a `mainline_target`.
- Why: vendor DTBs share a large common substrate, so full-tree overlap separates them cleanly (measured); cross-tier comparison does not. The `mainline_target` is metadata, so it is exact rather than a fuzzy match.
- Alternative rejected: keep the mainline fingerprint pass and add weighting — the mismatch is structural, not a tuning problem.

### Manifest is the source of truth; clustering only proposes (C3)
A committed `data/vendor_refs/manifest.json` defines families, reference/variant DTBs, names, provenance, and `mainline_target`. An offline clustering step over corpus + vendored DTBs proposes candidate families/medoids for a human to accept into the manifest.
- Why: auto-clustering recovers the families (measured bimodality) but must not silently redefine the catalog; a committed manifest keeps builds reproducible and lets K36 be pinned as the clone reference.
- Alternative rejected: hand-only curation (misses families), fully automatic catalog (unreproducible, no place to record intent).

### External references are vendored
AeolusUX `R36S-DTB`, ArkOS, and similar sources are copied into `data/vendor_refs/` as committed DTBs, recorded with provenance; the build never fetches.
- Why: reproducible, offline builds; matches the existing `data/bases/` pattern.
- Trade-off: repository size and a manual refresh when upstream changes.

### Family selection: coarse prefilter, structural confirmation
Step 1 shortlists families with the coarse fingerprint (`panel`, `joypad`, `audio`, `root`), step 2 confirms with structural coverage over the reference trees.
- Why: the coarse fingerprint is cheap but was demonstrably insufficient to separate the clone family on its own; structural coverage is robust but should not scan everything first.
- Alternative rejected: fingerprint-only selection (known to mis-assign), structural-only selection (fine, but a prefilter keeps per-upload cost low).

### One comparison kernel: feature-set Jaccard
Family confirmation, deviation retrieval, and the precise score all use canonical `feature_set` overlap. Family uses coverage/overlap against the reference; candidates use Jaccard over deviation sets; the final score uses Jaccard over full feature sets.
- Why: one tested primitive, one place to reason about canonicalization; the deviation set is just an index over the same tokens.
- Alternative rejected: separate weighted-field scoring (fragile, required the naming workarounds this change removes).

### Deviation set is attribute names; values are for precision
The deviation set is the set of canonical attribute names that differ from the family reference (present on one side only, or value differs). It is stored per upload as the secondary index key. The final precise score uses full `name=value` tokens.
- Why: names are a compact, stable retrieval key; values are needed for an exact score and evidence.
- Trade-off: name-only retrieval can collide for attributes that differ in value but not name, so the precise re-rank is mandatory.

### Deterministic phandle canonicalization
Unresolved phandles (`native-mode`, `gpio`, `supply`, `pinctrl`) currently leak allocated phandle numbers, which vary with allocation order. They are canonicalized to a stable target reference (or excluded) before any comparison.
- Why: the precise score must be deterministic and source-independent; measured leakage is the main known noise source.
- Alternative rejected: ignore — cross-BSP scores already land at `0.83`, but the noise budget is too large to leave for threshold tuning.

### Result contract
The match reports: the reference family (names, descriptive), its `mainline_target` (actionable), the precise score, ranked family matches, and the attribute diff versus the family reference as evidence.
- Why: satisfies the existing "actionable vs descriptive" intent with an exact mapping, and evidence is now same-space and meaningful.
- Consequence: `closest_supported` / `mainline` ranking / `community` in the current contract are replaced.

### Web evidence is a side-by-side DTS diff (jsdiff + diff2html)
Each family's evidence is rendered as a side-by-side decoded-DTS diff: the family reference tree on the left, the upload on the right. The diff endpoint returns the two rendered DTS texts; the browser builds a unified patch with jsdiff and renders it with diff2html, from assets vendored under `static/vendor/` (`diff` 5.2.0, `diff2html` 3.4.48).
- Why: a DTS diff is same-space and far more legible than an attribute-name list; diff2html gives a familiar GitHub-style view with correct line-number gutters and a dark scheme; vendoring keeps the UI offline and reproducible.
- Alternative rejected: a hand-rolled diff table (line-number gutter bugs, no standard markup) and stdlib `difflib.HtmlDiff` (dated markup, no client-side interaction).

## Risks / Trade-offs

- [Clustering can split a family across two medoids (e.g. panels, keys variants)] → treat the manifest as truth and allow many variants per family; a variant is a DTB, not a family.
- [The `0.65` separation gap could narrow on unseen devices] → keep the threshold in `config.py`, surface the score and margin, and never assert a binary verdict on a single match.
- [Cross-BSP (ArkOS) canonicalization drift] → measured at `0.83` for R36S; add cross-source fixtures and revisit phandle canonicalization if it drops.
- [Storage grows: full feature sets per upload] → store a compact sorted token set or a content hash plus the deviation set; trees are re-derivable from the stored DTB.
- [Curation effort: naming families and pinning `mainline_target`] → seed from `dtb_feedback` names and the existing `mainline_profiles.yaml`, then review once.
- [Manifest drift from upstream vendor DTBs] → provenance fields and a documented refresh procedure.

## Migration Plan

1. Add `data/vendor_refs/` with vendored DTBs and a manifest; seed families from the corpus + `mainline_profiles.yaml` targets.
2. Add the canonicalization fix and the tree-comparison module; validate separation against cross-source fixtures.
3. Rework `catalog.py` (manifest loader) and `matching.py` (cascade); keep `fingerprint.py` as the prefilter and for coarse evidence.
4. Update `app.py` and templates to the new result contract.
5. Backfill canonical feature sets / deviation sets for existing stored DTBs during bootstrap.
- Rollback: the manifest and the comparison module are additive; the previous matching path can be retained behind a config flag until the new contract is verified.

## Open Questions

- Exact prefilter size, family-coverage floor, and precise-score confidence bands: tune against labeled feedback after the first manifest build; these do not change the specs.
- Clustering algorithm and parameters used to *propose* families: implementation detail, not observable behavior.
- Whether the raw `user_dtbs/` corpus remains as an input or is superseded by the curated manifest: does not change the design.

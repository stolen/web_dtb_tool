## Context

See proposal.md - Why. The current service scopes three concerns by a DTB's
detected root SoC (`fingerprint["root"]["soc"]`, read from the root `compatible`
by `fingerprint._root` and `dtsdelta.query_soc`):

- curated families (`kb.families(soc)`, `matching._families_for`),
- the generated catalog (`kb.catalog(soc)`, `app._query_soc`/`_query_families`),
- reference bases (`kb.base_registry(soc)`, `dtsdelta.select_base`).

`build_bases` already knows rk3566 and rk3568 share one `RK356X` kernel tree per
branch (`_tree_env`, `_RK356X_BRANCHES`) but still emits per-SoC base manifests.
The RG DS DTB shows the weakness: its compatible declares rk3566, so the service
would scope it to rk3566 families and bases, even though it carries the rk3568
peripheral set and matches an rk3568 base better (0.8048 vs 0.7573).

## Goals / Non-Goals

**Goals:**
- Make rk3566 and rk3568 one knowledge unit so a board cannot be lost by a
  compatible-string mismatch.
- Purge the two rk3566 families currently sitting in rk3326, and add the
  "Anbernic RG DS" family.
- Keep base renders honest: choose the base by coverage, with a tie-break that
  keeps near-identical genuine rk3566 boards on an `rk3566` base.

**Non-Goals:**
- Improving SoC detection from a mislabeled `compatible` (the group makes it
  unnecessary; detection stays as-is).
- Any new fingerprint vocabulary.
- Authoring mainline profiles for rk356x (no `mainline_target` is added here).
- Reworking the rk3326 or rk3562 knowledge beyond removing the two stray
  families.

## Decisions

### Decision: model grouping as data, resolved by a small alias layer

Add a committed `data/soc_groups.yaml` declaring groups (`rk356x: [rk3566,
rk3568]`); any SoC not listed is its own singleton group. `kb` exposes
`group(soc)` and `groups()`, and the knowledge/base/catalog directories are
named by *group* (`data/vendor_refs/rk356x/`, `data/bases/rk356x/`,
`data/catalogs/rk356x.json`). `profiles/<group>.yaml` is the convention, though
rk356x ships none yet.

Alternatives considered: (a) a hardcoded constant in `config.py` - rejected so
grouping is data a reviewer can extend without code; (b) a purely virtual alias
that keeps per-SoC directories and pools them at query time - rejected because
it leaves "the directory identifies the SoC" true on disk and would require the
same scoping changes anyway while adding a second way to express knowledge.

### Decision: base selection pools the group and prefers the detected SoC on a thin margin

`select_base` loads the group registry and ranks by coverage. If the leader's
`soc` differs from the query's detected SoC and the best candidate whose SoC
matches is within `BASE_GROUP_SOC_MARGIN` (default `0.01`), it selects the
matching-SoC base. Measured margins separate cleanly:

```
rg-ds  -> rk3568 leads by 0.0475   (selects rk3568)
cb408  -> rk3566 leads by 0.0005   (tie-break keeps rk3566)
rg503  -> rk3566 leads by 0.0021   (tie-break keeps rk3566)
```

Alternatives: pure highest-coverage (no tie-break) - rejected because genuine
rk3566 boards lead by as little as 0.0005 and a future base edit could flip
them to `#include "rk3568.dtsi"`; hard scoping to the detected SoC - rejected
because that is exactly the RG DS failure.

### Decision: knowledge, catalog, signatures, and results key by group

The knowledge unit, catalog `soc` field, signature artifact, and result key all
use the group name. Family keys become `<group>:<family-id>`. Because the
manifest/base/catalog inputs change, `registry_revision`, the signature build
key, and result keys change and all caches invalidate automatically - no manual
migration of `var/`.

### Decision: enforce membership at construction

`construct` already parses every curated tree; from the parsed root it can
derive each DTB's SoC and reject a device that is not a member of the group
being built. This turns "rk3326 holds only rk3326" from a convention into a
checked invariant, and a test asserts it.

## Risks / Trade-offs

- [Weak genuine-rk3566 base margins] → the detected-SoC tie-break plus the
  membership check; revisit `BASE_GROUP_SOC_MARGIN` if bases change.
- [Physical directory moves churn paths hardcoded in tests] → grep and update
  `rk3566`/`rk3568` path assumptions in `tests/` alongside the move.
- [Detection still reports the mislabeled SoC in the UI] → acceptable for now;
  group resolution is internal. Surfacing the group is deferred (see Open
  Questions).
- [The RG DS compatible string remains wrong] → the group makes the family and
  base correct regardless; no DTB rewrite.

## Migration Plan

1. Add `data/soc_groups.yaml` and `kb` group resolution.
2. Relocate `data/vendor_refs/rk3566/` and `data/vendor_refs/rk3568/` knowledge
   into `data/vendor_refs/rk356x/`: move `cb408`/`rg503` vendored DTBs out of
   `rk3326/local/`, drop their entries from rk3326 `curated.json`/`families.yaml`,
   vendor the RG DS DTB into `rk356x/local/`, and write the `rk356x` inventory +
   seeds. Rebuild the rk3326 and rk356x manifests.
3. Regroup bases into `data/bases/rk356x/` and extend `build_bases` to emit by
   group (rows keep `soc` for the include and evidence, gain `group`).
4. Update scoping in `kb`, `app`, `matching`, `dtsdelta`, `catalog`,
   `signatures`, `results`, `community`, `pretty` to use groups.
5. Regenerate catalogs; caches rebuild lazily. Update tests and `AGENTS.md`.
6. Rollback: revert the commit; `var/` caches are regenerated from committed
   inputs, so no manual cleanup is required.

## Open Questions

- Should the resolved group be surfaced in the result UI alongside the detected
  SoC, so a reviewer sees that rk3566 and rk3568 share a unit?
- Should an rk356x mainline profile be authored (aggregating member-SoC targets)
  or should profiles stay per member SoC?

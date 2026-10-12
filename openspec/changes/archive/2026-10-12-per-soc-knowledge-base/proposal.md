## Why

The curated knowledge base, the reference-base registry, and the generated
catalog are all single-instance and implicitly rk3326: `config` hardcodes one
`manifest.json`/`families.yaml`/`catalog.json`/`bases/manifest.json`, every
`load_manifest()`/`load_catalog()` call is unscoped, and `community.suggest`
skips any stored DTB whose root SoC differs from `catalog["soc"]`. Adding a
second SoC (rk3562) would force it into an rk3326-tagged manifest and leave its
community corpus invisible to family suggestions. The service needs to treat
each SoC's knowledge as a first-class, independently loadable unit before any
new chip ships.

## What Changes

- Reorganize committed knowledge per SoC: `data/vendor_refs/<soc>/{curated.json,
  families.yaml, manifest.json, construction_report.json, <source>/…}`,
  `data/profiles/<soc>.yaml`, `data/catalogs/<soc>.json`, and
  `data/bases/<soc>/{manifest.json,<soc>-<channel>-<version>.dtb}`. The
  per-SoC directory encodes the SoC, so the redundant top-level `soc` field in
  `curated.json`/`manifest.json` is dropped.
- Add a small SoC-resolution module that maps a SoC to its paths per concern
  (knowledge, profiles, catalogs, bases) and caches the loaded artifacts. SoC
  sets are discovered per concern (directories under `vendor_refs/` and
  `bases/`, files under `profiles/`), because rk3566/rk3568 have bases but no
  families, profiles, or catalog.
- Resolve a query's SoC from `fingerprint["root"]["soc"]` and use that SoC's
  families, catalog, and base registry for identification, rendering, and
  result caching. When the SoC is unknown, fall back to the union of all SoCs'
  families and base registries, preserving today's coverage-only behavior.
- Namespace family identity internally by SoC (`<soc>/<family-id>`) in signature
  keys, the app's family lookup, and target resolution, so ids may repeat across
  SoCs. The human-facing family id is unchanged.
- Persist compact signatures per SoC (`var/signatures/<soc>.sqlite3`) so one
  SoC can rebuild without touching another; results key on the query SoC's
  catalog hash and signature key.
- Run community new-family clustering per SoC against that SoC's families and
  catalog, so a non-rk3326 corpus is considered.
- Migrate the existing rk3326 knowledge and all 16 reference bases into the new
  layout; the rk3566/rk3568 bases move under their own SoC directories.
- **BREAKING** (data layout + cache keys only): manifest/base paths change, so
  `registry_revision`, the signature build key, and result keys all change and
  existing cached renders, signatures, and results are invalidated automatically.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `curated-knowledge-base`: the crosswalk, family seeds, and vendored DTBs become
  per-SoC, addressed by SoC rather than a single root.
- `device-catalog`: a catalog is built and loaded per SoC instead of once.
- `device-identification`: family selection and family identity are scoped and
  namespaced by the query's SoC, with an all-SoC fallback.
- `dtb-dts-rendering`: the reference-base registry is per SoC, and base
  selection loads the query SoC's registry (falling back to all registries).

## Impact

- `dtbid/config.py` (per-SoC paths), new `dtbid/kb.py` (SoC→paths resolution and
  caching), `dtbid/curated.py`, `dtbid/families.py`, `dtbid/vendorrefs.py`,
  `dtbid/catalog.py`, `dtbid/signatures.py`, `dtbid/knowledge.py`,
  `dtbid/community.py`, `dtbid/matching.py`, `dtbid/app.py`,
  `dtbid/bootstrap.py`, `dtbid/bases.py`, `dtbid/dtsdelta.py`,
  `dtbid/build_bases.py`.
- `data/` layout: move ~123 vendored DTBs under `rk3326/`, split catalogs and
  profiles, move all base DTBs under `data/bases/<soc>/`.
- `var/signatures.sqlite3` → `var/signatures/<soc>.sqlite3`.
- Tests that load the manifest/catalog/registry by default, and `AGENTS.md`
  domain notes.
- Out of scope: any new SoC content (rk3562 bases/family) and fingerprint
  vocabulary changes; this change only restructures and scopes what exists.

## Context

See proposal.md - Why. Constraints that shape the approach:

- `config` exposes one path per artifact (`VENDOR_REFS_MANIFEST`, `FAMILIES_FILE`,
  `CATALOG_FILE`, `MAINLINE_PROFILES_FILE`, `BASES_MANIFEST`), and
  `vendorrefs.load_manifest()`, `catalog.load_catalog()`,
  `bases.load_registry()`, `signatures.load_or_build()`, and
  `knowledge.curated_md5s()` all default to those single paths. Eight modules
  call them unscoped.
- `fingerprint["root"]["soc"]` is already populated for every stored DTB, and
  `dtsdelta.query_soc()` already derives SoC from the root `compatible` with the
  `rk[0-9]+` rule. SoC resolution is a solved problem; only the knowledge
  plumbing is single-instance.
- The SoC coverage is asymmetric: rk3326 has families, profiles, and bases;
  rk3566/rk3568 have bases only; rk3562 will have bases and one family. Any
  single flat SoC list would have to carry half-empty entries.
- Family ids are assumed globally unique today: they key `signatures` and the
  app's `_manifest_families()` map, and `mainline_target` ids come from a single
  profiles file.

## Goals / Non-Goals

**Goals:**
- Make every knowledge artifact addressable by SoC, with a single resolution
  point, so a second SoC can be added without touching rk3326's files.
- Preserve today's identification behavior for rk3326 and for unknown-SoC
  uploads (union fallback).
- Keep per-SoC rebuilds independent (signatures, catalog) where practical.

**Non-Goals:**
- Adding rk3562 content, new fingerprint vocabulary, or new overlay behavior.
- Changing the on-disk schema of a per-SoC manifest/catalog beyond relocation.
- Reworking matching's algorithm; only its input scope changes.

## Decisions

### Per-SoC directories, discovered per concern
Layout is `data/vendor_refs/<soc>/`, `data/profiles/<soc>.yaml`,
`data/catalogs/<soc>.json`, and `data/bases/<soc>/manifest.json`. Because the
SoC sets differ per concern, each concern discovers its own SoCs by listing its
directory (`vendor_refs/*/` that contain a `manifest.json`, `bases/*/`,
`profiles/*.yaml`) rather than reading one central `socs.json`. Alternative: a
central `data/socs.json` (rejected - it would list SoCs with no families or no
profiles and become a second source of truth to keep in sync).

### A single SoC-resolution module
A new `dtbid/kb.py` resolves `<soc> -> {families_path, curated_path,
manifest_path, profiles_path, catalog_path, bases_manifest}` and exposes
`families(soc)`, `catalog(soc)`, `base_registry(soc)`, plus `all_families()`,
`all_catalogs()`, and `all_base_registries()` for the unknown-SoC union. It
caches loaded artifacts keyed on file mtime, mirroring the existing per-module
caches. The path-defaulting loaders (`load_manifest`, `load_catalog`,
`load_registry`) keep their explicit-path signatures so tests can pass temp
files; callers move to `kb`.

### Query SoC drives scope; unknown falls back to union
The app resolves the query SoC from the stored fingerprint's `root.soc`
(falling back to `dtsdelta.query_soc` on the parsed tree). Identification,
signatures, results, and base selection all use that SoC; when the SoC is
unknown, `kb` returns the union of families, catalogs, and base registries,
which reproduces today's single-manifest behavior. Alternative: match against
all SoCs always (rejected - cross-SoC families would compete and slow the
prefilter).

### Family identity is namespaced by SoC
Internal keys become `<soc>:<family-id>` (a URL-safe separator, since the key is
also a Flask path segment) in signature maps, the app's family lookup, and
result target resolution; the human-facing `id` stays `rg52mini`.
Signature storage keys rows by the namespaced id. Alternative: require globally
unique family ids (rejected - couples SoCs and makes "the R36S family" ambiguous
once a second chip reuses a name).

### Per-SoC signature artifacts
Signatures persist at `var/signatures/<soc>.sqlite3`, each with its own
`build_key` over that SoC's manifest and DTBs. Alternative: one file with
namespaced keys and one combined key (rejected - any SoC's input change would
rebuild every SoC's signatures, contradicting rebuild independence).

### Per-SoC results and catalog hash
`result_key` uses the query SoC's `catalog_hash` and that SoC's signature
`build_key`. The store-dependent neighbor part is unchanged.

### Per-SoC community suggestions
`suggest_families` iterates stored DTBs, resolves each to its SoC's families and
catalog, and clusters per SoC. The report records per-SoC sections. This removes
the `catalog["soc"]` skip that currently hides non-rk3326 corpora.

### Base registries are per SoC; selection is registry-scoped
`bases.load_registry(path)` stays path-based; `kb.base_registry(soc)` returns the
SoC's entries. `dtsdelta.select_base` loads the query SoC's registry and falls
back to the union when the SoC is unknown or has no registry. `build_bases`
groups its output by `soc` and writes one manifest per `data/bases/<soc>/`.

### No forced version bumps
Caches self-invalidate: `registry_revision` hashes base DTB bytes, the signature
`build_key` hashes manifest+DTB bytes, and `result_key` embeds the catalog hash.
Moving paths changes all of these. `RESULT_VERSION`/`SIGNATURES_VERSION` are left
unchanged; the `soc` field is dropped from per-SoC `curated.json`/`manifest.json`
since the directory encodes it.

## Risks / Trade-offs

- [Moving ~123 vendored DTBs churns every manifest path] -> generated and
  mechanical; verify with `curated verify` + a manifest round-trip test.
- [`kb` becomes a hub every module depends on] -> keep it a thin path resolver +
  cache with explicit-path escape hatches; unit-test it in isolation.
- [Union fallback could regress unknown-SoC ranking if a new SoC's families
  dominate] -> the union preserves the existing algorithm; covered by an
  unknown-SoC test asserting rk3326 ranking is unchanged.
- [Per-SoC signature files multiply small artifacts] -> acceptable; each is
  keyed and independently rebuildable.
- [App-level aggregate stats could double-count labels] -> aggregate by union of
  md5 keys and sum family/target counts per SoC.

## Migration Plan

1. Add `kb` + per-SoC `config` paths; make all loaders path-explicit.
2. Move rk3326 knowledge, profiles, catalog, and all bases into per-SoC dirs;
   regenerate `manifest.json`/catalog.
3. Switch callers (signatures, knowledge, community, matching, app, bootstrap)
   to `kb`; namespace family keys.
4. Repoint `build_bases` output per SoC; rebuild bases into `data/bases/<soc>/`.
5. Run pytest/ruff/compileall; delete stale `var/` caches.
   Rollback is reverting the data move and the module changes together.

## Open Questions

None blocking.

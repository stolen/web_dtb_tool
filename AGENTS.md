# AGENTS.md

Guidance for AI agents working in this repository. Keep it up to date when
conventions, commands, or domain assumptions change.

## What this repo is

A server-side web service ("DTB Detective") that identifies Rockchip **RK3326**
handhelds from their stock device tree blob (DTB). A user uploads a DTB; the
service extracts a hardware fingerprint, matches it against a curated reference
catalog of vendored device families plus community labels, and reports the
closest family/variant with an evidence diff.

The product stance matters: results are **similarity + evidence**, never a
binary clone/original verdict. Device names and fingerprints map many-to-many.

## Commands

Run everything from the repo root with the project venv.

```bash
# setup (once)
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt

# curated knowledge base: vendor external DTBs (network), then construct
# manifest.json from families.yaml + curated.json inventory (offline)
.venv/bin/python -m dtbid.curated fetch
.venv/bin/python -m dtbid.curated build
.venv/bin/python -m dtbid.curated verify

# build catalog + import the community corpus into var/ (offline)
.venv/bin/python -m dtbid.bootstrap
.venv/bin/python -m dtbid.bootstrap --skip-store   # catalog only
.venv/bin/python -m dtbid.bootstrap --skip-suggest # skip new-family report
.venv/bin/python -m dtbid.community suggest        # new-family suggestions only

# rebuild reference bases (offline; needs cpp, dtc, vendor trees)
for v in 4_4 4_19 5_10 6_1 6_6 6_12; do
  export DTBID_TREE_RK3326_$v=/path/to/kernel-$v
done
.venv/bin/python -m dtbid.build_bases

# run the service
.venv/bin/python -m dtbid.app                      # http://127.0.0.1:8000

# checks
.venv/bin/python -m pytest
.venv/bin/ruff check dtbid tests
.venv/bin/python -m compileall -q dtbid
```

There is **no type checker** configured; `ruff` + `compileall` are the static
checks. Tests that need the bootstrapped corpus (`tests/test_e2e.py`) skip when
`var/index.sqlite3` is absent.

## Environment gotchas

- System Python is 3.14; the project venv is created with
  `--system-site-packages` to reuse the system PyYAML.
- Sibling venvs (`../overlay_server/*venv`, `../dtspretty/.venv`) are **broken**
  (built for python3.13, which no longer exists). Do not reuse them.
- The DTB parser is the external `stolen/pyFDT` fork (`feat-overlay-plugin-support`)
  pinned in `requirements.txt`; it is imported as `fdt` and re-exported through
  `dtbid/fdt_compat.py`. The DTS rules (`dtbid/dts/rules/`) are still vendored
  in-repo; there is no `DTSPRETTY_DIR` dependency and `pretty.py` does not shell
  out. The fork implements device-tree overlay (`/plugin/`) syntax via an
  explicit `FDT.overlay` model (`Fragment`/`Overlay`, `fdt.Ref` cells):
  `parse_dts`/`parse_dtb` build the model, `to_dts` renders root-level reference
  sugar (`&label { ... }`), and `to_dtb` projects the `fragment@N` /
  `__symbols__` / `__fixups__` / `__local_fixups__` node form. A base DTB
  round-trips byte-identically; a dtc-compiled overlay DTB round-trips through
  `to_dts`/`to_dtb` and recompiles with `dtc -@`.
- Reference bases live per SoC group in `data/bases/<group>/` (`manifest.json` +
  a compiled `.dtb` per `(member SoC, BSP generation)`; each entry keeps its
  `soc` and adds a `group`). They are committed; regenerate with
  `python -m dtbid.build_bases` only when the bases need to change.
- rockchip-linux BSP kernel sources are checked out under the gitignored
  `kernel/` directory as shallow single-branch clones, one tree per BSP branch
  (`develop-4.4`, `develop-4.19`, `develop-5.10`, `develop-6.1`,
  `develop-6.6`, `develop-6.12`). Each tree serves the SoCs that branch ships;
  every rk356x branch ships `rk3566.dtsi`, `rk3568.dtsi`, and
  `rk3568-linux.dtsi` (there is no `rk3566-linux.dtsi`), and rk356x does not
  exist in `develop-4.4`. These are the authoritative sources for every
  reference base, and each `build_bases` row's `tree_default` points at
  `kernel/<branch>/`. Unlike rk3326, the rk356x SoC dtsi is not self-contained:
  `rkvdec` references the board-defined `vdd_logic` label (in `rk3568.dtsi` on
  4.19/5.10 and `rk356x.dtsi` on 6.x), so every rk3566/rk3568 row declares a
  `vdd_logic` stub label. `develop-4.19`'s `rk3568-linux.dtsi` is board-coupled
  (board labels plus dt-bindings macros), so its rk356x base includes only the
  SoC dtsi; the other branches also include `rk3568-linux.dtsi`. rk3562 ships in
  `develop-5.10`/`6.1`/`6.6`/`6.12` (absent from `4.19`/`4.4`); its SoC dtsi is
  self-contained (`rk3562.dtsi` + `rk3562-linux.dtsi`, no stub labels).
- Runtime storage (`var/`) and `.venv/` are gitignored. `data/catalogs/<soc>.json`
  is generated (by bootstrap) and is not ignored.
- Knowledge is organized per SoC group: `data/vendor_refs/<group>/` (curated
  inventory, family seeds, generated manifest), `data/profiles/<group>.yaml`,
  and `data/catalogs/<group>.json`, alongside `data/bases/<group>/`. Membership
  is committed in `data/soc_groups.yaml`: `rk356x = {rk3566, rk3568}`; any SoC
  not listed is its own singleton group. `dtbid/kb.py` resolves a detected SoC
  to its group (`kb.group`, `kb.groups`) and exposes the union across groups for
  an unknown-SoC query. Family identity is namespaced `<group>:<family-id>`; the
  group set is discovered per concern (a group may have bases but no families).

## Layout

```
dtbid/            service package
  config.py       paths + feature weights + thresholds (env-overridable)
  fdt_compat.py   import shim for the external fdt parser (pyFDT fork)
  dts/            FDT->dict decode + dereference/render + rules (from dtspretty)
  fingerprint.py  DTB -> normalized hardware fingerprint
  curated.py      curated inventory + construct manifest (via families.py)
  families.py     families.yaml seeds -> seeded family construction
  vendorrefs.py   manifest loader (families, named variants, targets)
  treecompare.py  canonical feature/deviation sets + similarity kernel
  vendor_cluster.py  offline clustering that proposes families
  catalog.py      per-group curated manifest + profiles + labels -> catalog
  signatures.py   compact per-variant signatures + var/signatures/<group>.sqlite3
  kb.py           group -> knowledge/profiles/catalog/bases resolution + cache
  socgroups.py    SoC-group membership (data/soc_groups.yaml) + resolution
  matching.py     family -> deviation -> precise similarity, evidence, confidence
  results.py      persistent, restart-proof identification result cache
  overlay.py      Rocknix .dtbo overlay generation (ported from overlay_server)
  knowledge.py    known-md5 gate + runtime device labels (feedback format)
  community.py    corpus import (md5-stripped names) + new-family suggestions
  store.py        content-addressed SQLite + blobs + canonical-token neighbor index
  dtbtree.py      parsed, canonically-dereferenced tree
  dtsdelta.py     base selection + board delta rendering
  dtsformat.py    DTS line wrapping + syntax highlighting
  bases.py        reference base manifest loader
  build_bases.py  offline base regeneration
  pretty.py       readable DTS (base-stripped or flat)
  app.py          Flask app (create_app factory)
  bootstrap.py    corpus import + catalog build + new-family report
data/             vendor_refs/<group>/ (curated.json + families.yaml + manifest
                  + vendored DTBs), profiles/<group>.yaml, catalogs/<group>.json,
                  soc_groups.yaml, overlay_defaults.yaml, bases/<group>/
templates/ static/ web UI
tests/            pytest suite + DTB fixtures
var/              runtime storage (gitignored)
```

## Domain knowledge

- The 895-file `user_dtbs/` corpus is the overlay server's upload tray. It is
  **biased toward failing/clone devices** — do not present corpus stats as a
  market sample.
- `dtb_feedback/` holds 141 reports named `<md5>-<timestamp>` with a
  human-provided device name (`dev:` or `device:` line). Labels are noisy
  vocabulary, not ground truth. The same md5 can carry conflicting names, and
  the same name can span fingerprints.
- Root `compatible`/`model` strings are near-useless for identity (385/895 share
  `rockchip,rk3326-evb-lp3-v12-linux`). The discriminating features are panel,
  joypad topology, and audio.
- Reference bases are per `(SoC, BSP branch)`; the registry covers rk3326
  (`develop-4.4` with `/amba`, `hevc_service`; `4.19`; `5.10` with `/bus`;
  `6.1`; `6.6`; `6.12`), rk3566/rk3568 (`4.19`, `5.10`, `6.1`, `6.6`, `6.12`),
  and rk3562 (`5.10`, `6.1`, `6.6`, `6.12`), grouped so rk3566/rk3568 share the
  `rk356x` registry. Selection is by canonical node/property coverage within the
  query's SoC group, so sibling members pool their bases; a base matching the
  detected SoC is preferred when the leader's margin is below
  `config.BASE_GROUP_SOC_MARGIN`, while a sibling base that leads by more wins
  (so a board that mislabels its `compatible`, such as the RG DS, renders against
  its true SoC's base). Unknown SoC or no same-group base falls back to the whole
  registry; below
  `config.BASE_MATCH_FLOOR` the DTS renders flat without an `#include`. Base ids
  and file names are `<soc>-<channel>-<version>`; `channel` is `bsp` today
  (mainline bases will use `mainline`), while the manifest keeps the real source
  branch in `revision` (e.g. `rk3326-bsp-5.10` has `revision: develop-5.10`).
  Canonicalization decodes the parsed FDT directly into a dict
  (`dtbid/dts/fdt_to_dict.py`, no DTS-text round-trip) and dereferences phandles
  with the `dtbid/dts/rules` set so phandle numbering does not create false
  differences. Decoded values preserve structure: multi-string properties are
  ordered string lists, byte properties are `bytes`, and only integer cell
  arrays enter rule matching (`dereference_phandles._is_cell_array`). Changing
  that value contract changes canonical tokens, so bump `SIGNATURES_VERSION`
  (signatures), `RESULT_VERSION` (`var/results/`), `RENDER_VERSION` (`var/dts/`),
  and `store.TOKEN_SCHEMA_VERSION` (`var/index.sqlite3` blobs) together.
- Panel controller and joypad driver names differ between vendor BSP trees and
  mainline. `fingerprint.py` normalizes joypad driver names into families
  (`singleadc`, `odroidgo2`, `xu10`, `legacy-rocknix`, `play-joystick`).
- The curated knowledge base is organized per SoC group under
  `data/vendor_refs/<group>/` with two committed inputs: `families.yaml` (source
  of truth for family names and references — each entry names a family and lists
  one or more reference DTB md5s, the first being canonical) and `curated.json`
  (flat inventory of the vendored DTBs built from `AeolusUX/R36S-DTB`,
  `Vi-K36/EE-Clones-DTB`, and `lcdyk0517/lcdyk0517.github.io`, plus a `local`
  source for hand-curated DTBs with no upstream). DTBs are vendored under
  `data/vendor_refs/<group>/<source>/`. `dtbid.curated build`
  (via `dtbid/families.py`) assigns each inventory DTB to the declared family
  whose nearest reference it is and clusters the rest into new families, writing
  the group's `manifest.json` plus `construction_report.json`. Construction
  rejects any curated DTB whose detected root SoC is not a member of the group,
  so a group cannot hold another group's devices. `user_dtbs/` only
  seeds the community store, never the family catalog; a family may be seeded
  from a tray DTB only after it is vendored under
  `data/vendor_refs/<group>/local/` and recorded in that group's `curated.json`.
  The rk3562 catalog seeds one such locally sourced family, `rg52mini`
  ("RG52 mini"), from two vendored RG52 Mini corpus DTBs (the rotated sibling is
  a variant); it declares no `mainline_target`. The `rk356x` group seeds three
  locally sourced, targetless families: `cb408` (CB-408) and `rg503`
  (Anbernic RG503), moved out of rk3326 so it holds only rk3326 devices, and
  `rgds` ("Anbernic RG DS") from `user_dtbs/rk3568-rg-ds.dtb` — an rk3568 board
  whose root `compatible` wrongly declares rk3566.
- Families are board-level: panel, audio, and battery features are ignored;
  regulator presence is ignored and only bucketed voltage values survive;
  button/joystick, storage, and wireless features are down-weighted
  (`config.IDENTITY_LOW_WEIGHT`). Because structurally distant sub-types can
  belong to one board-level family, a `families.yaml` entry may list several
  references; if the identity metric still moves boards across families, the
  `construction_report.json` "moved" list flags it for review. See the identity
  metric in `dtbid/treecompare.py` and `dtbid/families.py`.
- Matching uses the weighted identity metric for family coverage and the precise
  score, and the raw deviation set for variant retrieval. The actionable answer
  is the selected family's `mainline_target` (optional — community families may
  have none).
- Vendor variants are held as compact signatures (`dtbid/signatures.py`): per
  family, the reference canonical feature set and identity, plus a
  `feature_set ^ reference` delta and an `identity ^ reference_identity` delta
  per variant. A variant's identity, deviation, and evidence are reconstructed as
  `reference ^ delta`, so no parsed vendor tree is retained and identity is not
  re-derived per request. Signatures persist per group in
  `var/signatures/<group>.sqlite3` and are reused across restarts, so one group
  can rebuild without touching another. Invalidation is all-or-nothing per
  group: the build key is `SIGNATURES_VERSION` + md5 of that group's
  `manifest.json`, `rk.yaml`, and every referenced DTB. Bump
  `SIGNATURES_VERSION` when the feature-set/identity/deviation logic changes.
- Identification results are persisted per content identity under `var/results/`
  (`dtbid/results.py`), so a repeated view is a file read and survives restarts
  and deploys. The store-invariant identity (family, ranking, evidence,
  confidence) is keyed by `RESULT_VERSION` + query md5 + a content hash of the
  catalog + the signature build key; the store-dependent neighbor set is
  persisted with the store entry count and recomputed only when the store
  changes. Uploads therefore do not invalidate a cached identity. Bump
  `RESULT_VERSION` when the identity computation changes. Neighbor retrieval is served from `var/index.sqlite3`: the small
  `tokens(token_id, token)` dictionary plus one compact `token_blob` per DTB
  (sorted token ids, delta-encoded varints). `Store.feature_index()` returns a
  `BlobFeatureIndex` that caches the dictionary and every blob in memory
  (invalidated on the store `generation` counter) and scans them per query,
  counting token overlap without expanding feature sets. The blob schema is
  versioned (`store_meta.token_schema`); a version mismatch rebuilds blobs from
  the legacy `feature_tokens`/`features` storage, drops those, and `VACUUM`s.
  Blob ids are only meaningful relative to the dictionary, so the two are always
  rebuilt together; `Store.all_feature_sets()` decodes blobs on demand.
- Overlay generation (`dtbid/overlay.py`) ports the sibling `overlay_server`
  generator onto the external `fdt` parser (byte-identical to the pyfdt it
  used); the legacy flag vocabulary is preserved. `display`/`gamepad`/`sound`/
  `keys` are feature-gated; defaults live in `data/overlay_defaults.yaml` (r36s
  display-only, eeclone all, otherwise display-only). `gpu`/`cpu` add frequency
  steps; they carry board-tested constants instead of values read from the stock
  DTB, so they are offered (never preselected) only to the families listed under
  `optional` in the same file. Generation is offered only
  for known md5s (curated manifest or a `dtb_feedback` label); an unknown device
  is named by the user (`POST /r/<md5>/label`), which writes a feedback-format
  report under `var/labels/` (`config.LABELS_DIR`).
  Every generation leaves a structured `dtbo session=... md5=... opts=...` log line.
- Community DTBs whose identity similarity to every family reference of their
  SoC group is below the suggestion floor are clustered per group into a
  new-family report (`var/community_suggestions.json`); see `dtbid/community.py`.
- `data/profiles/<group>.yaml` profiles are intentionally partial and remain the
  actionable-target vocabulary; only `mainline_target`s that exist there are
  valid in the manifest. A group without a profile file contributes no targets.
- `dtb_feedback` names are attached to community DTBs and blended with cleaned
  filenames when proposing new-family names.

## Conventions

- Python, 4-space indent, docstrings on modules/functions, type-light (no
  annotations required).
- `ruff.toml` selects `E,F,I,UP,B,SIM` with `E501` ignored. Keep `ruff` clean.
- Do **not add code comments** unless they explain non-obvious constraints;
  prefer clear names and docstrings.
- Prefer editing existing files over creating new ones.
- Never commit secrets. Do not commit unless explicitly asked.

## OpenSpec workflow

This repo is an OpenSpec root (`openspec/`). Planning artifacts live in
`openspec/changes/<change>/`; archived changes move to
`openspec/changes/archive/YYYY-MM-DD-<change>/`; main specs live in
`openspec/specs/<capability>/spec.md`.

```bash
openspec list --json
openspec status --change "<name>" --json
openspec instructions <artifact-id> --change "<name>" --json
openspec validate "<name>" --type change --strict
```

The `device-identification-service` change is archived and its five
capabilities (`dtb-fingerprint`, `device-catalog`, `device-identification`,
`dtb-store`, `device-lookup-web`) are the source of truth for behavior.

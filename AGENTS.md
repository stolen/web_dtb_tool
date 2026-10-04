# AGENTS.md

Guidance for AI agents working in this repository. Keep it up to date when
conventions, commands, or domain assumptions change.

## What this repo is

A server-side web service ("DTB Detective") that identifies Rockchip **RK3326**
handhelds from their stock device tree blob (DTB). A user uploads a DTB; the
service extracts a hardware fingerprint, matches it against a reference catalog
of mainline device profiles plus community labels, and reports the closest
device with an evidence diff.

The product stance matters: results are **similarity + evidence**, never a
binary clone/original verdict. Device names and fingerprints map many-to-many.

## Commands

Run everything from the repo root with the project venv.

```bash
# setup (once)
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt

# build catalog + fingerprint the corpus into var/ (offline)
.venv/bin/python -m dtbid.bootstrap
.venv/bin/python -m dtbid.bootstrap --skip-store   # catalog only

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
- The DTB parser (`dtbid/fdt/`) and the DTS rules (`dtbid/dts/rules/`) are
  vendored in-repo; there is no `DTSPRETTY_DIR` dependency and `pretty.py` does
  not shell out. `dtbid/fdt/` is excluded from `ruff` as byte-faithful vendored
  code (see `ruff.toml`).
- Reference bases live in `data/bases/` (`manifest.json` + a compiled `.dtb`
  per BSP generation). They are committed; regenerate with
  `python -m dtbid.build_bases` only when the bases need to change.
- Runtime storage (`var/`) and `.venv/` are gitignored. `data/catalog.json` is
  generated (by bootstrap) and is not ignored.

## Layout

```
dtbid/            service package
  config.py       paths + feature weights + thresholds (env-overridable)
  fdt/            vendored FDT parser (from dtspretty)
  fdt_compat.py   import shim for the vendored fdt parser
  dts/            DTS parse/dereference/render + rules (from dtspretty)
  fingerprint.py  DTB -> normalized hardware fingerprint
  catalog.py      mainline profiles + community labels -> catalog.json
  matching.py     weighted similarity, two passes, evidence, confidence
  store.py        content-addressed SQLite + blobs (per-op connections)
  dtbtree.py      parsed, canonically-dereferenced tree
  dtsdelta.py     base selection + board delta rendering
  dtsformat.py    DTS line wrapping + syntax highlighting
  bases.py        reference base manifest loader
  build_bases.py  offline base regeneration
  pretty.py       readable DTS (base-stripped or flat)
  app.py          Flask app (create_app factory)
  bootstrap.py    corpus fingerprinting + catalog build
data/             mainline_profiles.yaml + catalog.json + bases/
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
- Reference bases are per `(SoC, BSP branch)`; the registry covers rockchip
  `develop-4.4` (`/amba`, `hevc_service`), `4.19`, `5.10` (`/bus`), `6.1`,
  `6.6`, and `6.12`. Selection is by canonical node/property coverage; below
  `config.BASE_MATCH_FLOOR` the DTS renders flat without an `#include`.
  Canonicalization dereferences phandles with the `dtbid/dts/rules` set so
  phandle numbering does not create false differences.
- Panel controller and joypad driver names differ between vendor BSP trees and
  mainline. `fingerprint.py` normalizes joypad driver names into families
  (`singleadc`, `odroidgo2`, `xu10`, `legacy-rocknix`, `play-joystick`).
- Matching uses a **query-anchored denominator** (every feature the query
  exhibits counts; a reference that omits it is a miss) so sparse profiles
  cannot win. The mainline pass compares only `config.MAINLINE_FEATURES`.
- `data/mainline_profiles.yaml` profiles are intentionally partial. Add fields
  only when confident; matching compares only fields present on both sides.
- Many feedback names (RX6H, D28S, U8, R36 Pro…) are not mainline devices. The
  community name is the descriptive answer; the closest mainline profile is the
  actionable target.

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

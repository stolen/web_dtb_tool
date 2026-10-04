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
- The DTB parser is the in-tree `fdt` package from the sibling `dtspretty`
  checkout, not a pip package. `dtbid/fdt_compat.py` appends `DTSPRETTY_DIR` to
  `sys.path`. Override with `DTSPRETTY_DIR` / `DTBID_RULES_FILE` if the checkout
  moves.
- `pretty.py` shells out to `dtspretty.py -r rk.yaml` using the project venv
  interpreter, with `cwd=DTSPRETTY_DIR`.
- Runtime storage (`var/`) and `.venv/` are gitignored. `data/catalog.json` is
  generated (by bootstrap) and is not ignored.

## Layout

```
dtbid/            service package
  config.py       paths + feature weights + thresholds (env-overridable)
  fdt_compat.py   imports the in-tree fdt parser
  fingerprint.py  DTB -> normalized hardware fingerprint
  catalog.py      mainline profiles + community labels -> catalog.json
  matching.py     weighted similarity, two passes, evidence, confidence
  store.py        content-addressed SQLite + blobs (per-op connections)
  pretty.py       readable DTS via dtspretty
  app.py          Flask app (create_app factory)
  bootstrap.py    corpus fingerprinting + catalog build
data/             mainline_profiles.yaml (authored) + catalog.json (generated)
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

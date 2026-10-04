# DTB Detective

A server-side web service that identifies Rockchip **RK3326** handhelds from
their stock device tree blob (DTB). Upload a DTB and it reports the closest
known device plus the evidence behind the match, to guide initial Rocknix
configuration.

The result is a similarity ranking with a feature diff, never a definitive
clone/original verdict: in this corpus, device names and hardware fingerprints
map many-to-many.

## How it works

1. **Fingerprint** (`dtbid/fingerprint.py`) - parses a stock DTB and extracts
   the features that actually discriminate these boards: DSI panel (controller,
   reset GPIO, lanes, format, init-sequence identity, timings), joypad topology,
   audio wiring, key handling, memory, and wireless. Absent features are
   explicit (`present: false`), so "not present" never looks like "not
   extracted".
2. **Reference catalog** (`dtbid/catalog.py`, `data/mainline_profiles.yaml`) -
   reviewed mainline device profiles (actionable names) plus a per-DTB multiset
   of community names harvested from `dtb_feedback` (descriptive only).
3. **Matching** (`dtbid/matching.py`) - weighted feature similarity. The corpus
   pass uses the full fingerprint (including stock-only fields); the mainline
   pass uses only features a mainline device tree can express.
4. **Storage** (`dtbid/store.py`) - every uploaded DTB is stored
   content-addressed by md5, with its fingerprint, so results are retrievable
   and the reference set grows with use.
5. **Web** (`dtbid/app.py`, `templates/`) - upload, result, and a readable,
   reference-resolved device tree rendered by `dtspretty`.

## Setup

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
```

The parser is reused from a sibling `dtspretty` checkout. Point at it if it is
not at the default location:

```bash
export DTSPRETTY_DIR=/path/to/dtspretty
export DTBID_RULES_FILE=/path/to/dtspretty/rk.yaml
```

## Build the catalog and corpus

```bash
.venv/bin/python -m dtbid.bootstrap
```

This fingerprints every file in `user_dtbs/` into `var/` (reporting parse
failures), builds the catalog from `data/mainline_profiles.yaml` and
`dtb_feedback/`, and writes `data/catalog.json`. It needs no network access.

Use `--skip-store` to rebuild only the catalog.

## Run

```bash
.venv/bin/python -m dtbid.app
# http://127.0.0.1:8000
```

Upload a stock DTB; results are served at `/r/<md5>` and the readable device
tree at `/r/<md5>/dts`.

## Tests

```bash
.venv/bin/python -m pytest
.venv/bin/python -m compileall dtbid
```

There is no configured linter or type checker; keep contributions `ruff`-clean
and fully annotated where practical.

## Add a device profile

Add an entry to `data/mainline_profiles.yaml`:

```yaml
  - id: mydevice
    name: "My Device"
    source: rk3326-myvendor-mydevice.dts   # must exist under rocknix-devices/RK3326/...
    model: "My Device"
    compatible: ["vendor,mydevice", "rockchip,rk3326"]
    fingerprint:
      panel:
        present: true
        controller: ["sitronix,st7703"]     # may be a list of accepted variants
        reset: {controller: gpio3, pin: 16, polarity: active-low}
      joypad: {present: true, family: singleadc}
      keys: {present: true, adc_keys: false, gpio_keys_vol: true}
```

Only list features you are confident about; matching compares only fields
present on the profile. Then rerun the catalog build. Values for
`joypad.family` are `singleadc`, `odroidgo2`, `xu10`, `legacy-rocknix`,
`play-joystick`.

## Configuration

All paths and tuning values live in `dtbid/config.py` and can be overridden by
environment variables (`DTSPRETTY_DIR`, `DTBID_USER_DTBS`, `DTBID_FEEDBACK`,
`DTBID_MAINLINE_DTS`, `DTBID_VAR`, `DTBID_RULES_FILE`,
`DTBID_MAX_UPLOAD_BYTES`).

## Layout

```
dtbid/            service package
  fingerprint.py  DTB -> normalized hardware fingerprint
  catalog.py      reference catalog build/load
  matching.py     weighted similarity + evidence
  store.py        content-addressed storage + index
  pretty.py       readable DTS via dtspretty
  app.py          Flask app
data/             reviewed mainline profiles + generated catalog
templates/ static/ web UI
tests/            pytest suite and DTB fixtures
var/              runtime storage (gitignored)
```

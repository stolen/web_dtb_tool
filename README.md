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
2. **Reference catalog** (`dtbid/catalog.py`, `data/vendor_refs/`) - a curated
   knowledge base of vendored external DTBs grouped into named families and
   variants, plus reviewed mainline profiles (actionable names) and a per-DTB
   multiset of community names harvested from `dtb_feedback` (descriptive only).
3. **Matching** (`dtbid/matching.py`) - a cascade: coarse fingerprint prefilter,
   structural family confirmation, deviation-set candidate retrieval, then a
   precise full canonical-tree score. The score uses a weighted **identity
   metric** (`dtbid/treecompare.py`) that ignores panel, audio, and battery,
   ignores regulator presence and small voltage deviations, and down-weights
   button/joystick, storage, and wireless features, so families stay
   board-level. The result is the matched family and variant with
   attribute-level evidence.
4. **Storage** (`dtbid/store.py`) - every uploaded DTB is stored
   content-addressed by md5, with its fingerprint, so results are retrievable
   and the reference set grows with use.
5. **Web** (`dtbid/app.py`, `templates/`) - upload, result, and a readable,
   reference-resolved device tree shown inline, syntax-highlighted and wrapped at
   100 columns. When the DTB matches a reference base, common SoC content is
   replaced by `#include` directives and only the board delta is shown.

## Setup

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
```

The DTS parser is the `stolen/pyFDT` fork pinned in `requirements.txt` (with
device-tree overlay support); the dereferencing rules are vendored in this repo.
Reference bases are committed under `data/bases/`.

## Curated knowledge base

`data/vendor_refs/families.yaml` is the source of truth for the reference
families. Each entry names a family and lists one or more reference DTB md5s;
the first is the canonical reference used for the tree diff and labelled
`Reference` in the UI, and any further references anchor other boards of the same
family. `data/vendor_refs/curated.json` is the flat inventory of curated DTBs
(md5, human name, upstream source and path, aliases).

`python -m dtbid.curated build` constructs the families: each inventory DTB joins
the declared family whose nearest reference it is (weighted identity metric), and
DTBs far from every reference are clustered into new families. It writes
`data/vendor_refs/manifest.json` and a review report
(`data/vendor_refs/construction_report.json`). Families are board-level; when one
family spans structurally distant sub-types, list an anchor reference per
sub-type so its boards stay together.

```bash
# one-off (network): vendor any curated DTBs that are not committed yet
.venv/bin/python -m dtbid.curated fetch

# offline: construct manifest.json from families.yaml + curated.json
.venv/bin/python -m dtbid.curated build
.venv/bin/python -m dtbid.curated verify
```

The three upstream collections are `AeolusUX/R36S-DTB`,
`Vi-K36/EE-Clones-DTB`, and `lcdyk0517/lcdyk0517.github.io`.

## Build the catalog and community corpus

```bash
.venv/bin/python -m dtbid.bootstrap
```

This fingerprints every file in `user_dtbs/` into `var/` under its original name
with any stacked md5 prefixes stripped (reporting parse failures), builds the
catalog from the curated manifest, `data/mainline_profiles.yaml`, and
`dtb_feedback/`, writes `data/catalog.json`, and clusters community DTBs not
covered by a curated family into `var/community_suggestions.json`. It needs no
network access.

Use `--skip-store` to rebuild only the catalog and `--skip-suggest` to skip the
new-family report.

```bash
# import only, then look for new families separately
.venv/bin/python -m dtbid.community import
.venv/bin/python -m dtbid.community suggest
```

## Rebuild the reference bases

Reference bases pair a compiled SoC DTB with the source files a reconstructed
board DTS should `#include`. One base is built per vendor generation:
`develop-4.4` (`/amba`, `hevc_service`), `develop-4.19`, `develop-5.10`
(`/bus`), `develop-6.1`, `develop-6.6`, and `develop-6.12`. Selection picks the
closest by canonical coverage.

Bases are committed and used offline; rebuilding needs `cpp`, `dtc`, and a
checkout of each vendor tree:

```bash
DTBID_TREE_RK3326_4_4=/path/to/kernel-4.4 \
DTBID_TREE_RK3326_4_19=/path/to/kernel-4.19 \
DTBID_TREE_RK3326_5_10=/path/to/kernel-5.10 \
DTBID_TREE_RK3326_6_1=/path/to/kernel-6.1 \
DTBID_TREE_RK3326_6_6=/path/to/kernel-6.6 \
DTBID_TREE_RK3326_6_12=/path/to/kernel-6.12 \
  .venv/bin/python -m dtbid.build_bases
```

Tree paths can also be passed as `--tree rk3326-develop-5.10=/path`. This
writes `data/bases/<id>.dtb` and `data/bases/manifest.json`.

## Run

```bash
.venv/bin/python -m dtbid.app
# http://127.0.0.1:8000
```

Upload a stock DTB; results are served at `/r/<md5>`. The decoded device tree is
shown inline on the result page and is also available as plain text at
`/r/<md5>/dts`.

## Generate a compatibility overlay

For a recognized device the result page offers a **Generate compatibility
overlay** panel that builds a Rocknix `mipi-panel.dtbo` from the stock DTB
(`dtbid/overlay.py`, ported from the sibling `overlay_server`). Features
(`display`, `gamepad`, `sound`, `keys`) are toggled independently, at least one
is required, and the initial set comes from the matched family via
`data/overlay_defaults.yaml` (R36s defaults to `display` only, EE-Clone to all,
other families to `display`). Families listed under `optional` there also offer
`gpu` and `cpu`, which add frequency steps and are never selected by default.
The overlay is generated by
`GET /r/<md5>/overlay.dtbo?features=<csv>&opts=<csv>`, which requires the
`dtbid_session` cookie issued on upload; tuning options travel in the query
string so a request is reproducible from its URL. After generating, the page
lists common symptoms (rotated image, speaker only with headphones, inverted
stick, ...) that each map to the option that fixes them and regenerates.

A DTB whose md5 is neither a curated manifest md5 nor a `dtb_feedback` label is
treated as unknown: the panel is replaced by a prompt for the device name
(`POST /r/<md5>/label`), which is written as a feedback-format report under
`var/labels/` (`config.LABELS_DIR`) and picked up by the next catalog build. Every generation logs one structured line
(`dtbo session=... md5=... family=... features=... opts=... result=...`), so the
last option set tried per session is recoverable from the server log.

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
environment variables (`DTBID_USER_DTBS`, `DTBID_FEEDBACK`,
`DTBID_MAINLINE_DTS`, `DTBID_VAR`, `DTBID_DATA`, `DTBID_BASES`,
`DTBID_OVERLAY_DEFAULTS`, `DTBID_LABELS`, `DTBID_OVERLAY_CACHE`,
`DTBID_BASE_MATCH_FLOOR`, `DTBID_RULES_FILE`, `DTBID_MAX_UPLOAD_BYTES`).

## Layout

```
dtbid/            service package
  fingerprint.py  DTB -> normalized hardware fingerprint
  curated.py      curated inventory + seeded family construction -> manifest
  families.py     families.yaml seeds -> constructed families
  catalog.py      reference catalog build/load
  matching.py     family -> deviation -> precise similarity + evidence
  overlay.py      Rocknix .dtbo overlay generation (from overlay_server)
  knowledge.py    known-md5 gate + runtime device labels
  community.py    corpus import (md5-stripped names) + new-family suggestions
  store.py        content-addressed storage + index
  fdt_compat.py   import shim for the external FDT parser (pyFDT fork)
  dts/            DTS parse/dereference/render + rules (from dtspretty)
  dtbtree.py      parsed, canonically-dereferenced tree
  dtsdelta.py     base selection + board delta rendering
  bases.py        reference base manifest loader
  build_bases.py  offline base regeneration
  pretty.py       readable DTS (base-stripped or flat)
  app.py          Flask app
data/             curated crosswalk + vendored DTBs, mainline profiles,
                  overlay defaults, catalog, bases
templates/ static/ web UI
tests/            pytest suite and DTB fixtures
var/              runtime storage (gitignored)
```

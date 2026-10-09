## Why

Identifying a DTB tells a user which device they have, but not how to make
Rocknix actually boot and behave on it. The sibling `overlay_server` already
generates a `mipi-panel.dtbo` from a stock DTB, but it is a separate service
with a raw option form, no identification, and no guidance. Folding that
generation into DTB Detective lets the matched family drive sensible defaults
and lets the service guide users from a visible symptom to the one option that
fixes it.

## What Changes

- Port the sibling `overlay_server` DTB-overlay generator into `dtbid/`, reusing
  the vendored `dtbid/fdt` parser (byte-identical to the pyfdt 0.3.3 the legacy
  server used), and preserve byte-for-byte output for the legacy option
  vocabulary.
- Add three feature toggles around a **Generate dtbo** action: `display`,
  `gamepad`, and `sound` (plus reserved `keys`), with at least one enabled,
  defaulting to `display` only; the `eeclone` family defaults to all features.
- Gate the action on device knowledge: a DTB whose md5 is neither a curated
  manifest md5 nor a `dtb_feedback` label md5 is "unknown" and must be named by
  the user before the generator is offered.
- Replace the raw option soup with an **Issues** section that maps symptoms
  ("image is flipped/rotated", "speaker works only when headphones are
  plugged", ...) to the specific tuning option that fixes them, regenerating on
  each selection.
- Pass all tuning options in the request URL query string.
- Start a server-issued session cookie on upload (regenerated on every
  `/identify`) and require it for overlay generation; emit one structured log
  line per generation so the last option set per session is recoverable.
- Persist unknown-device labels so the catalog can pick them up on the next
  build.

## Capabilities

### New Capabilities
- `dtb-overlay-generation`: generate a Rocknix compatibility `.dtbo` from a
  stock DTB with feature toggles and tuning options, derive per-family
  defaults, gate on device knowledge, guide users by symptom, issue a
  generation session, and log each generation.

### Modified Capabilities
- `device-lookup-web`: the result view gains the overlay panel, the
  unknown-device prompt, and the post-generation Issues guidance.
- `device-catalog`: label ingestion reads the runtime label source in addition
  to the committed `dtb_feedback/` corpus.

## Impact

- New module `dtbid/overlay.py` (ported generator + feature gating) and
  `dtbid/overlay_defaults.yaml`-backed defaults loader.
- `dtbid/app.py`: new `POST /r/<md5>/label` and overlay generation/download
  routes, session cookie on `/identify`.
- `templates/result.html`, `static/`: overlay panel, prompt, issues section.
- `dtbid/catalog.py`: additional label directory.
- `tests/`: byte-parity tests against committed golden `.dtbo` fixtures plus
  generation/UX tests.
- No new runtime dependency: `dtbid/fdt` already provides the needed writer.

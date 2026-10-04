## Why

Uploading a DTB is a two-step chore (choose file, then press "Identify device"),
the upload control scrolls away, and the user cannot see which file they picked.
Meanwhile the evidence diff is only shown for the single closest supported device,
so the other close matches in the ranking stay unexplained and the user cannot
see why a runner-up was not chosen. This change tightens the upload flow and makes
the evidence available for every similar device.

## What Changes

- Uploading a selected file immediately starts identification; the separate
  "Identify device" submit button is removed.
- The upload control stays visible (sticky) at the top on both the index page and
  the result page, so a new DTB can be uploaded without scrolling or navigating
  back.
- The currently selected file name is shown next to the upload control.
- The evidence section (matches / differs) is produced and rendered for every
  ranked mainline device, not only the closest supported one, and each device's
  evidence is collapsed by default.
- The existing closest-supported evidence summary remains the primary answer, but
  is no longer the only place evidence is shown.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `device-lookup-web`: the upload interaction changes to immediate-upload with a
  persistent upload control and selected-file name; the result view must expose a
  collapsible evidence section for each ranked mainline device.
- `device-identification`: evidence is provided for each ranked mainline match,
  not only the top match.

## Impact

- `templates/index.html`, `templates/result.html` (and possibly a shared partial
  for the upload control): immediate upload, sticky upload, file-name display,
  per-device collapsible evidence.
- `static/style.css`: styles for the sticky upload bar, file-name label, and the
  collapsible evidence panels.
- `dtbid/app.py`: pass the selected file name/upload context to the templates.
- `dtbid/matching.py`: include per-mainline-device evidence in the identification
  result instead of only `closest_supported` evidence.
- `tests/test_app.py`, `tests/test_matching.py`: update assertions for the upload
  flow, sticky/name markup, and per-device evidence.
- No new dependencies; no storage or data migration.

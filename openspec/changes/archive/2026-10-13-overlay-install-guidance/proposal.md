## Why

The overlay panel downloads `mipi-panel.dtbo` and then says nothing about what
to do with it. A user who does not know what a boot partition or an `overlays`
directory is has no path from "file downloaded" to "device boots correctly",
even though the actual steps are short and identical on every OS. The
information exists, but it lives in scattered rocknix.org wiki pages, not where
the user is when the file lands in their Downloads folder.

## What Changes

- Add an always-present, collapsed **How to install** panel to the overlay
  section, opened by a yellow trigger at the top-right of the
  **Generate compatibility overlay** card.
- Lead with a static, plain-language six-step path (power off, pull the SD card,
  open the `ROCKNIX` drive, put the file in `overlays/`, eject, boot) that works
  identically on Windows, macOS, and Linux. No OS sniffing.
- Show the exact target as an ASCII folder tree
  (`ROCKNIX/overlays/mipi-panel.dtbo`) and state that the bootloader loads only
  `overlays/mipi-panel.dtbo` under that fixed name.
- Hide the non-default routes behind disclosures: the no-card-reader /
  recovery-mode USB path, an advanced USB-Ethernet + SSH route for users who
  know embedded Linux, and a "still not working?" list of concrete failure
  modes. WiFi-browse transfers (SMB/HTTP) are omitted, because configuring them
  needs the working display and controls the overlay is meant to supply.
- Deep-link the guidance to the matched family's wiki page, because R36S and
  K36/EE-clone devices use different pages.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `device-lookup-web`: the result view gains an always-present, collapsed
  installation-guidance panel inside the overlay section, with family-selected
  wiki deep links.

## Impact

- `templates/result.html`: new collapsible guidance panel markup and the
  family→wiki link map, inside `#overlay-card`.
- `static/style.css`: styling for the yellow trigger and disclosures.
- `dtbid/app.py`: pass a family-derived wiki URL into the result context
  (reuses the matched family already available there).
- `tests/`: a template/UX test for panel presence, the fixed target string, and
  per-family link selection.
- No new runtime dependency and no change to overlay generation itself.

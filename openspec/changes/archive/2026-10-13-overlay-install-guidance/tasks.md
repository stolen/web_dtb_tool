## 1. Result context wiring

- [x] 1.1 Add a family-keyed wiki-URL map (`r36s`, `eeclone`, generic install fallback) and expose the selected URL from `_overlay_context` in `dtbid/app.py`; verify by rendering a known r36s result and checking the context value is the R35S/R36S page
- [x] 1.2 Verify a matched `eeclone` result resolves to the K36/EE-clone page and a family with no page resolves to the generic install URL, via the context value

## 2. Guidance panel markup

- [x] 2.1 Add the always-present, collapsed installation-guidance panel inside `#overlay-card` in `templates/result.html`, with a distinct trigger at the top-right of the overlay section, verified by the panel being present and collapsed on a known-DTB result before any generation
- [x] 2.2 Add the six plain-language steps (power off, move SD card to computer, open `ROCKNIX` drive, place file in `overlays`, eject, boot) with no OS-specific wording, verified by inspecting the rendered panel
- [x] 2.3 Add the ASCII destination tree for `ROCKNIX/overlays/mipi-panel.dtbo` and the fixed-name statement that the bootloader loads only `overlays/mipi-panel.dtbo`, verified by the exact strings appearing in the output
- [x] 2.4 Add the three collapsed disclosures (no-card-reader/recovery USB with the RK3326-OTG vs other-DC port note, advanced USB-Ethernet + SSH with the `/flash` shell commands, and the troubleshooting failure-mode list), verified by each being collapsed by default and expanding on demand
- [x] 2.5 Add the family-selected wiki deep link into the panel using the context URL, verified by the link differing between an r36s and an eeclone result

## 3. Styling

- [x] 3.1 Add `static/style.css` rules for the yellow trigger, the disclosure layout, and a monospace, horizontally scrollable container for the ASCII tree; verify the panel is usable at a narrow viewport and the tree does not wrap

## 4. Tests

- [x] 4.1 Add a test asserting the guidance panel and trigger are present and collapsed on a known-DTB result, and absent when no result is available
- [x] 4.2 Add a test asserting the exact target string `overlays/mipi-panel.dtbo`, the fixed-name statement, and the ASCII tree are rendered
- [x] 4.3 Add a test asserting the wiki URL differs between an `r36s` and an `eeclone` result and that a family without a page falls back to the generic install URL
- [x] 4.4 Run `.venv/bin/python -m pytest` and `.venv/bin/ruff check dtbid tests` and confirm both pass

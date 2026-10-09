## 1. Generator port

- [x] 1.1 Create `dtbid/overlay.py` by porting `overlay_server/rocknix_dtbo.py` and importing the vendored parser (`from . import fdt`) instead of pyfdt; verify `python -c "from dtbid import overlay"` succeeds and `ruff` stays clean
- [x] 1.2 Add the `features` parameter to `make_dtbo(dtb_data, flags, features)` and guard the display, gamepad, sound, and keys fragment groups behind it; verify a test that a single-feature generation omits the other groups' nodes
- [x] 1.3 Preserve the legacy `odroidgo3` early return and legacy flags (`DR*`, `HPi`, `SRs`, `LSi`, `RSi`, `JPmm`, `JPk36`, `Dno`), and add per-axis inversion flags (`LSxi`/`LSyi`/`RSxi`/`RSyi`) with `LSi`/`RSi` kept as combined aliases; verify tests that each flag changes output and the aliases match their per-axis pairs
- [x] 1.4 Add a `SYMPTOMS` table of `{id, label, feature, flag?, options?}` where a symptom may offer several options (e.g. rotation 90/180/270); verify a test that every referenced flag exists in the generator vocabulary
- [x] 1.5 Reject an empty feature set in the generator entry point; verify a test that `make_dtbo(..., features=())` raises

## 2. Legacy parity

- [x] 2.1 Generate golden `.dtbo` fixtures from the legacy generator for the curated `eeclone` DTBs across three all-features option sets, committed under `tests/fixtures/overlay/`; verify the fixture files exist and are non-empty
- [x] 2.2 Add a parity test asserting byte equality between `overlay.make_dtbo` (all features) and each golden fixture; verify `pytest` passes for the parity test
- [x] 2.3 Document in the test module how fixtures are regenerated from the legacy generator; verify the instructions run offline

## 3. Feature defaults

- [x] 3.1 Add `data/overlay_defaults.yaml` with `default: [display]` and per-family overrides (`r36s: [display]`, `eeclone: [display, gamepad, sound, keys]`); verify the file parses as YAML
- [x] 3.2 Add a defaults loader returning the feature list for a family id, falling back to `default`; verify unit tests for `r36s`, `eeclone`, and an undeclared family
- [x] 3.3 Ensure defaults are data-only (no family ids hard-coded in logic); verify a test that adding a family override changes the returned set

## 4. Knowledge gate and labels

- [x] 4.1 Implement the known-md5 set as curated manifest md5s (computed from committed reference content plus recorded variant md5s) union `community_labels` keys; verify unit tests for known, unknown, and label-only md5s
- [x] 4.2 Add `config.LABELS_DIR` (under `var/`) and extend `catalog.parse_feedback_labels` to read it alongside `FEEDBACK_DIR`; verify a catalog test that includes a label from `LABELS_DIR`
- [x] 4.3 Add `POST /r/<md5>/label` that writes a feedback-format file (`dev:` line) under `LABELS_DIR`; verify a test that the file is created and a subsequent catalog build lists the name
- [x] 4.4 Gate the result view: show the naming prompt for unknown DTBs and the overlay panel for known ones; verify via a rendered-result test for both cases

## 5. Session and routes

- [x] 5.1 Set and regenerate a `dtbid_session` cookie on every successful `/identify`; verify a test asserts a fresh `Set-Cookie` on each upload
- [x] 5.2 Add `GET /r/<md5>/overlay.dtbo?features=<csv>&opts=<csv>` requiring a session; verify tests for a valid download (`mipi-panel.dtbo` attachment), a missing session, an empty feature set, and an unparseable DTB
- [x] 5.3 Emit one structured log line per generation (`session`, `md5`, `family`, `features`, `opts`, `result`); verify `caplog` captures the fields and that the last line per session is the newest option set
- [x] 5.4 Cache generated overlays under `var/overlays/` keyed by md5 plus normalized options; verify a repeated request returns identical bytes and hits the cache

## 6. Web UI

- [x] 6.1 Add the overlay panel to `templates/result.html` with a checkbox per feature, defaults pre-selected, and a generate control; verify the panel renders with the family's defaults
- [x] 6.2 Prevent generation when no feature is selected and explain why; verify the control is disabled with all boxes cleared
- [x] 6.3 Present symptoms as checkboxes driven by `SYMPTOMS`, revealing options for symptoms with several fixes, and place the generate control below the symptom list; selecting a symptom updates the tuning without downloading; verify a render test that symptoms are checkboxes, options are present, and the generate control follows the symptom list
- [x] 6.4 Report a failed generation clearly while leaving the rest of the result usable; verify an error-state render test
- [x] 6.5 Display the constructed tuning string next to the generate control; verify a render test that the tuning element is present and the JS rebuilds it from the selection

## 7. Checks and documentation

- [x] 7.1 Update `AGENTS.md` and `README.md` with the new module, endpoints, `overlay_defaults.yaml`, and `LABELS_DIR`; verify the docs mention each
- [x] 7.2 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass

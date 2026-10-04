## 1. Shared upload control

- [x] 1.1 Create a shared upload partial with the file input, a selected-file-name label, and the `POST /identify` form; include it in `base.html` below the site header; verify both `/` and a result page contain the upload control
- [x] 1.2 Remove the duplicated upload form from `index.html` and keep the missing-file/invalid-file error rendering on the index view; verify `tests/test_app.py::test_missing_file_is_reported` and `test_invalid_file_is_reported` still pass

## 2. Immediate upload and file name

- [x] 2.1 Remove the visible "Identify device" button and submit the form from the file input's `change` event; verify a multipart `POST /identify` still redirects to `/r/<md5>` and the index page no longer contains an "Identify device" button
- [x] 2.2 Display the selected file name next to the control on `change`; verify the rendered page includes the file-name element and the JS updates it
- [x] 2.3 Add sticky positioning for the upload bar (offset below the sticky site header) and a compact small-screen style; verify the CSS rules exist and pages render the bar above main content

## 3. Per-device evidence

- [x] 3.1 Add evidence to each `mainline` entry in `matching.identify` while keeping the existing top-level `evidence` for the closest match; verify `tests/test_matching.py::test_evidence_lists_matches_and_diffs` still passes and every returned mainline item has non-empty/defined `evidence`
- [x] 3.2 Add a test asserting each ranked mainline match carries its own matches/differs; verify it fails before 3.1 and passes after
- [x] 3.3 Confirm identification output stays deterministic; verify `tests/test_matching.py::test_matching_deterministic` passes

## 4. Result rendering

- [x] 4.1 Render the ranked mainline devices as stacked entries each containing a native `<details>` evidence panel (collapsed by default); verify the result page contains a `<details>` per mainline device and none carry the `open` attribute
- [x] 4.2 Keep the closest-supported evidence summary as the primary answer and add styles for the collapsible panels; verify `tests/test_app.py::test_valid_upload_reaches_result` and `test_result_retrievable_without_reupload` pass

## 5. Verification

- [x] 5.1 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass
- [x] 5.2 Update `tests/test_app.py` markup assertions for the shared upload control and per-device evidence; verify the suite is green

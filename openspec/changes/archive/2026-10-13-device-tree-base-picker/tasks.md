## 1. Candidate ranking helper

- [x] 1.1 In `dtbid/dtsdelta.py`, extract a helper returning `(ranked, loaded)` — all scored candidates sorted by descending coverage without applying the floor or margin tie-break — and verify `tests/test_dtsdelta.py` still passes with `select_base` refactored to call it
- [x] 1.2 Expose the helper (and the resolved Auto base id) through a small public function for the selector data, and verify with a new unit test that a below-floor query still yields a ranked list (spec: Candidate base exposure)

## 2. Forced-base rendering and caching

- [x] 2.1 Extend `build_readable`/`render_dts` in `dtbid/pretty.py` with an optional `base_id`; when set, resolve it among the DTB's considered candidates, render the delta against it below the floor, and mark it selected in the evidence (spec: Explicit base rendering)
- [x] 2.2 Key forced renders at `var/dts/<md5>.<base_id>.dts` (+ meta), keep Auto at `<md5>.dts`, and have `_cache_current` verify `requested_base`; verify with a test that a forced render does not change a later Auto render (spec: Forced render does not disturb automatic selection)
- [x] 2.3 Return "unavailable" when a requested base is not among the considered candidates, and verify with a test (spec: Unknown base rejected)

## 3. HTTP endpoints

- [x] 3.1 Add `GET /r/<md5>/bases.json` in `dtbid/app.py` returning candidate id/soc/channel/revision/coverage, the resolved Auto base id (or null), and a flat flag; verify with an app test asserting descending coverage and `404` for an unknown md5 (spec: Candidate base exposure)
- [x] 3.2 Accept `?base=<id>` on `/r/<md5>/dts.json` and `/r/<md5>/dts`; verify the JSON `meta.base_id` and `#include` reflect the forced base and that an unknown base id returns `404` (spec: Explicit base rendering)

## 4. Result-page markup

- [x] 4.1 Rename the section heading to "Device tree" and add the base selector to the left of the toggle; verify with an app test that the page contains the heading and selector (spec: Decoded tree section, Base selection control)
- [x] 4.2 Replace the toolbar "Download .dts" link with an icon anchor carrying an inline down-arrow SVG and an accessible label; verify the markup is present and the diff-section text links are untouched (spec: Decoded tree download affordance)

## 5. Result-page behavior

- [x] 5.1 Fetch `/r/<md5>/bases.json` on load, populate the selector (`Auto (<resolved id>)` or `Auto (full tree)` plus ranked entries labelled `id · coverage%`), and disable it with only `Auto` when there are no candidates (spec: Base selection control)
- [x] 5.2 Re-fetch the tree against the chosen base (immediately when visible, lazily when hidden), keep the download `href` in sync with the displayed base, and verify in the browser plus an app test for the download URL (spec: Choosing a base re-renders)
- [x] 5.3 Show a spinner in the tree's place while loading and replace it on completion or failure; verify visually and that the unavailable message still appears (spec: Decoded tree loading indicator)

## 6. Upload progress overlay

- [x] 6.1 Add a fixed full-viewport dim overlay with a spinner in `templates/base.html`, reveal it from `templates/_upload.html` on file selection/submit, and clear it on page load and `pageshow`; verify it covers the sticky topbar and disappears after a failed (error re-render) upload (spec: Upload progress indication)

## 7. Checks

- [x] 7.1 Run `.venv/bin/python -m pytest` and confirm the existing decoded-DTS tests still pass on the Auto path
- [x] 7.2 Run `.venv/bin/ruff check dtbid tests` and `.venv/bin/python -m compileall -q dtbid` and confirm both are clean

## 8. Decoded-tree statistics

- [x] 8.1 Add `delta_stats(query, base_tree)` in `dtbid/dtsdelta.py` mirroring `render_delta`'s classification (rendered/actionable node removals, new-node properties counted as additions); verify with a synthetic count test (spec: Decoded delta statistics)
- [x] 8.2 Add `stats` to the readable meta in `dtbid/pretty.py` (line count plus the four counts; flat renders carry lines only) and bump `RENDER_VERSION` to invalidate stale metas; verify with meta tests (spec: Decoded delta statistics)
- [x] 8.3 Confirm `/r/<md5>/dts.json` serves the stats on the Auto and forced paths; verify with an app test (spec: Statistics accompany the rendered base)
- [x] 8.4 Render the one-line summary below the tree (`id="dts-stats"`), populate it from the fetched meta, show lines-only for a flat tree, and keep it in step with the displayed base; verify with a markup test and that it clears while loading/failed (spec: Decoded tree statistics)
- [x] 8.5 Re-run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid` and confirm all are clean

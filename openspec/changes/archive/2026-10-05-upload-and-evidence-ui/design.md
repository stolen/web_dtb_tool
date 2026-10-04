## Context

See proposal.md — Why. Relevant current state:

- The index upload form is a single `<input type="file">` plus a
  `<button type="submit">Identify device</button>` in `templates/index.html:12-15`;
  `POST /identify` validates the file and redirects to `/r/<md5>`
  (`dtbid/app.py:54-87`).
- `base.html` extends to every page and already carries a sticky site header
  (`templates/base.html:10-15`, `static/style.css:30-38`). Index and result both
  extend `base.html`.
- Evidence is computed once for the closest mainline profile only:
  `matching.identify` derives `closest` from `mainline_ranked` and calls
  `_evidence(closest["details"])`, while the per-device `details` for the rest of
  `mainline_ranked[:top_n]` are discarded (`dtbid/matching.py:150-191`).
- The result view renders one evidence card ("Evidence vs. closest supported
  device") using `result.evidence` (`templates/result.html:62-90`) and lists the
  other mainline devices in a plain score table with no evidence
  (`templates/result.html:30-45`).
- Existing tests assert the "Identify device" flow indirectly (`tests/test_app.py`),
  the closest-match evidence (`tests/test_matching.py:36-41`), and result-page
  markup.

## Goals / Non-Goals

**Goals:**
- Identify a DTB as soon as a file is chosen, with no separate submit action.
- Keep a compact upload control visible at the top on both the index and result
  views, and show the selected file name.
- Attach evidence to every ranked mainline match and render each in a collapsible
  panel that is collapsed by default.

**Non-Goals:**
- Drag-and-drop or paste-a-file upload.
- Changing the matching algorithm, weights, or similarity scores.
- Changing the storage, catalog, or DTB parsing pipeline.
- A no-JavaScript upload fallback (a hidden submit is deliberately not kept; the
  service is a small internal tool and assumes JS).

## Decisions

### Shared sticky upload control in `base.html`
Render the upload form once from a shared partial and include it in `base.html`
below the site header, so index, result, and any future page get the same control.
Make the bar `position: sticky` beneath the already-sticky site header.

- Alternatives: duplicate the form in index and result (drift risk, two markup
  copies to keep in sync); fold it into the site header (mixes navigation and
  action, complicates the existing header layout).

### Immediate upload via `change` listener, not a submit button
Remove the visible "Identify device" button. A small inline script on the upload
partial submits the form when the file input's `change` event fires, preserving
the existing `POST /identify` contract and redirect to `/r/<md5>`. The selected
file name is written into a label next to the control by the same listener.

- Alternatives: server-side polling or an upload-on-`input` widget (needless
  complexity for a file `change` event); keeping the button and only making it
  optional (does not meet the "no button" requirement).

### Per-device evidence in the identification result
In `matching.identify`, build each `mainline` entry with its own `evidence`
(`_evidence(item["details"])`) and keep the existing top-level `evidence` key as
the closest-supported evidence for the primary answer. This is additive: existing
consumers of `result["evidence"]` keep working, and the new per-device evidence
is bounded by `top_n` (default 5).

- Alternatives: compute evidence in the web layer only (duplicates the ranking
  internals and hides the behavior from the `device-identification` contract);
  replace the top-level key with a list (unnecessary breakage).

### Collapsible evidence via native `<details>`
Render each ranked mainline device as a stacked entry (name, source, score bar)
containing a native `<details>` element whose summary is "Evidence vs. this
device". Native `<details>` is collapsed by default and needs no JavaScript. The
"Closest mainline devices" table becomes a list to accommodate the nested panel.

- Alternatives: a JS accordion (extra code and state for no benefit); a table
  row per device with evidence in a second row (awkward markup and semantics);
  showing all evidence expanded (violates "collapsed by default" and makes the
  page long).

## Risks / Trade-offs

- [Auto-submit fires on a cancelled file dialog] → `change` only fires on an
  actual selection; also surface the chosen file name so the user sees what was
  submitted.
- [Sticky upload bar overlaps content or in-page anchors] → Offset it below the
  site header via `top`, and add `scroll-margin-top` to anchor targets; collapse
  it to a compact row under a small-screen media query.
- [Per-device evidence grows the result payload] → Bounded by `top_n` (5) and the
  number of comparable features; no stored data changes.
- [Losing the submit button removes a discoverable affordance] → The file name
  and immediate result navigation provide feedback; `POST /identify` error paths
  (missing/invalid/too-large) are unchanged and still render on the index view.
- [Cross-page form duplication avoided by the shared partial] → Mitigated by
  including the partial once in `base.html`.

## Migration Plan

1. Add the shared upload partial and include it in `base.html`; remove the form
   from `index.html`.
2. Add the `change`-driven submit and file-name display; add sticky-bar and
   filename styles.
3. Add per-device evidence to `matching.identify` and render collapsible panels
   on the result page.
4. Update tests for the new markup and payload; run `pytest`, `ruff`, and
   `compileall`.

No data migration: the result payload change is additive and all stored DTBs and
fingerprints are untouched. Rollback reverts the templates, styles, `app.py`, and
`matching.py` changes.

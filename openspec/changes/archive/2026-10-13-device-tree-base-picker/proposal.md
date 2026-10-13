## Why

The decoded-DTS view silently picks one reference base and gives the reviewer no
way to see how the board delta changes against a different BSP generation, even
though the ranked candidate bases and their coverage are already computed and
printed as an evidence comment. The section also reads as a raw utility panel
("Explore the technology", a plain download link, an empty textbox while
loading), and the upload flow navigates with no feedback, so a slow or failing
identify looks like a frozen page.

## What Changes

- Rename the result-page section "Explore the technology" to "Device tree".
- Add a base selector at the left of "Show decoded DTS": `Auto` (annotated with
  the resolved base id, or `full tree` when flat) plus every ranked candidate
  base, coverage-sorted, each showing its coverage. A forced base renders even
  below the match floor.
- Serve the ranked candidate bases for a DTB over a JSON endpoint so the
  selector is ready on page load.
- Let the decoded-DTS JSON and `.dts` download accept an explicit base; the
  download reflects the currently displayed base. Omitting it keeps today's
  Auto behavior.
- Cache forced renders per `(DTB, base)` separately from the Auto render.
- Replace the "Download .dts" toolbar link with a down-arrow icon button.
- Show a spinner in place of the decoded-tree textbox while it loads.
- Dim the whole page and show a spinner while an upload is being identified.
- Show a one-line statistics summary below the decoded tree: total lines, nodes
  added/removed, and properties added/removed against the displayed base. The
  node removals count only base nodes the renderer actually disables (so the
  numbers match the visible delta), and the counts are cached with the render.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `dtb-dts-rendering`: add ranked-candidate exposure, base forcing below the
  match floor, and per-base cached rendering.
- `device-lookup-web`: add the base selector, rename the decoded-tree section,
  the download icon button, the decoded-tree loading indicator, and the
  upload-in-progress overlay.

## Impact

- `dtbid/dtsdelta.py` (candidate ranking independent of the floor; forced
  selection; rendered-delta statistics), `dtbid/pretty.py` (base-keyed render
  cache, candidate and statistics metadata; `RENDER_VERSION` bump),
  `dtbid/app.py` (`/r/<md5>/bases.json`; `?base=` on `/r/<md5>/dts` and
  `/r/<md5>/dts.json`).
- `templates/result.html`, `templates/_upload.html`, `templates/base.html`,
  `static/style.css`.
- New tests for candidate exposure, forced rendering, base-keyed caching, and
  the upload overlay markup; existing decoded-DTS tests remain the Auto path.

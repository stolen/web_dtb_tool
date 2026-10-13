## Context

See `proposal.md` for motivation and the `dtb-dts-rendering` /
`device-lookup-web` deltas for the behavior contract.

Relevant current state:

- `select_base` (`dtbid/dtsdelta.py:84`) loads the query's SoC-group base
  registry, scores every base by node/property coverage, ranks them, applies the
  match floor and the member-SoC margin tie-break, and returns the best entry
  with the full `candidates` list. It returns `None` — discarding the ranking —
  when the best score is below `BASE_MATCH_FLOOR`.
- `build_readable`/`render_dts` (`dtbid/pretty.py:79,147`) always call
  `select_base` with no override, and cache one render per DTB md5 at
  `var/dts/<md5>.dts` (+ `.meta.json`), validated by `RENDER_VERSION`, the
  registry revision, and the rules revision.
- The result toolbar (`templates/result.html:414-473`) toggles a hidden `<pre>`
  fed by `/r/<md5>/dts.json`; the download is a plain link to `/r/<md5>/dts`.
- Upload auto-submits on file selection (`templates/_upload.html:14-19`) and the
  browser navigates via POST → redirect, so progress feedback must be
  client-side and must survive up to navigation.

## Goals / Non-Goals

**Goals:**
- Reuse the existing coverage ranking as the selector's candidate list, without
  reimplementing scoring.
- Let a reviewer force any considered base, below the floor, and see/download
  that specific render.
- Keep the existing no-parameter (Auto) path byte-for-byte unchanged.
- Add loading feedback to the decoded-tree fetch and the upload navigation.

**Non-Goals:**
- Changing how Auto selects a base, the floor/margin tuning, or the scoring
  metric.
- Letting a user pick a base outside the DTB's considered candidates (e.g. a
  base from another SoC group).
- Restyling the per-family diff download links (`result.html:78-79`) — those
  stay text links.

## Decisions

### Expose candidates through a dedicated ranking helper
Add a helper in `dtbid/dtsdelta.py` that returns `(ranked, loaded)` — the scored
candidates sorted by descending coverage and the parsed `(entry, tree)` pairs —
without applying the floor or the margin tie-break. `select_base` is refactored
to call it and then apply its floor/margin logic, so scoring lives in one place.
`dtbid/pretty.py` builds on the helper to expose candidates and to render a
forced base.

*Alternatives:* calling `select_base(..., floor=0)` was rejected because it still
returns only the best entry (losing the ranking) and applies the margin
tie-break, and because a `floor=0` call would misrepresent the Auto result.

### Selector data via `/r/<md5>/bases.json`
The result page fetches a new endpoint that returns the ranked candidates
(`id`, `soc`, `channel`, `revision`, `coverage`), the resolved Auto base id (or
null when Auto is flat/unavailable), and a flat flag. The selector is populated
on page load so it is ready beside the toggle.

*Alternatives:* embedding the list in the result HTML was rejected because it
would add base parsing to the cached result-route path; folding it into
`/dts.json` was rejected because the selector would stay empty until the first
tree load.

### Force through an optional base parameter
`/r/<md5>/dts.json` and `/r/<md5>/dts` accept `?base=<id>`. `build_readable`
takes an optional `base_id`; when set, it resolves that id within the DTB's
considered candidates and renders the delta against it, bypassing the floor.
Omitting `base` keeps the current Auto flow. A `base` not among the considered
candidates is reported as unavailable (`404`), so typos are not silently
downgraded to Auto.

### Cache forced renders per (md5, base)
Auto keeps `var/dts/<md5>.dts`; a forced render is written to
`var/dts/<md5>.<base_id>.dts` with its own meta. `_cache_current` additionally
verifies the cached meta's `requested_base` equals the request, so an Auto file
and a forced file never alias. `RENDER_VERSION` is not bumped: the emitted text
format is unchanged, and forced renders are new files.

### Coverage/sort presentation
Candidates are coverage-sorted; each entry shows identifier plus coverage as a
whole percentage (matching the existing meta line), e.g.
`rk3326-bsp-5.10 · 98%`. `Auto` is labelled `Auto (<resolved id>)`, or
`Auto (full tree)` when no base applies, and remains a distinct option from the
explicitly listed resolved base.

### Rendered-delta statistics
`delta_stats(query, base_tree)` in `dtbid/dtsdelta.py` mirrors the classification
`render_delta` already performs, so the numbers describe the emitted text rather
than an abstract tree difference. Measured divergence on the fixtures drove this
choice: `rk3566_evb` against its 4.19 base has 341 base nodes absent from the
board, but only 3 are status-bearing and renderable (`/rk-headset`,
`/rk809-codec`, `/rk809-sound`); counting all 341 would contradict the visible
delta. Concretely: node additions are every non-base node emitted; node removals
are the status-bearing base nodes whose parent survives; property additions are
names absent from the base (including every property of a new node); property
removals are base properties absent from a shared node. A separate pass over the
canonical trees costs ~0.5 ms at 547 nodes / ~1 ms at 1070 nodes; it is
piggybacked into `build_readable` and stored in `meta.stats` with the cached
render, so it is paid once per `(md5, base)` and is negligible next to parsing
and identification.

*Alternatives:* the full canonical tree difference was rejected because it
reports removals the renderer never emits (see the `rk3566_evb` count above).
A naive "shared nodes only" property tally was rejected because it undercounts
new-node properties (57 vs 476 on `k36`), which the text does show.

### Client-side loading feedback
- The decoded tree request renders a spinner element in the tree's place,
  swapped for the tree (or the unavailable message) when the response settles.
- `templates/base.html` gains a fixed full-viewport overlay; `_upload.html`
  reveals it on file selection/submit, covering the sticky topbar, and it is
  cleared on any subsequent page load (including the error re-render) and on
  `pageshow` (back/forward cache).
- The toolbar download becomes an anchor styled as an icon button with an
  inline down-arrow SVG and an accessible label; the JS keeps its `href` in sync
  with the displayed base.

## Risks / Trade-offs

- **Cold-cache cost of `/bases.json`** → parsing up to ~10 base DTBs on a cold
  process. Mitigated by the existing in-process `_BASE_CACHE` (`dtsdelta.py:36`);
  the decoded-tree render needs the same trees, so the work is shared, not
  doubled.
- **Selector empty before JS/endpoint responds** → render it disabled with only
  `Auto`, then enable/populate; the tree is still reachable.
- **Forced render cache growth** → one extra file per `(md5, base)` only when a
  user forces; bounded by explicit user action and covered by the existing
  `var/dts/` cleanup expectations.
- **Upload overlay hiding a slow/failed navigation** → cleared on the next page
  load and on `pageshow`; the overlay is presentation only and never blocks the
  server response.
- **Duplicate Auto/explicit row for the resolved base** → accepted; it keeps
  "automatic" distinct from "explicitly forced" as agreed in exploration.

## Migration Plan

Additive. The Auto path, cache filename, and rendered text are unchanged; the
cached `meta` gains a `stats` object, so `RENDER_VERSION` is bumped (6 -> 7) to
invalidate stale metas and force a recompute that includes the statistics. New
forced-render cache files are created lazily and are ignored until requested.
Rollback is deleting the new endpoint/parameter handling and the UI additions,
and reverting the `RENDER_VERSION` bump.

## Open Questions

None.

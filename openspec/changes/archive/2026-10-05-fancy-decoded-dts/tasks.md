## 1. Absorb dtspretty and fdt

- [x] 1.1 Move `dts_parser`, `parse_dts_symbols`, `dereference_phandles`, and `generate_restored_dts` from the sibling `dtspretty` checkout into a `dtbid` subpackage; verify `ruff check dtbid` is clean and the existing DTS-rendering test still passes
- [x] 1.2 Make the `fdt` parser importable from the repo instead of `DTSPRETTY_DIR`; verify `fingerprint` and store tests pass with `DTSPRETTY_DIR` unset
- [x] 1.3 Rewrite `dtbid/pretty.py` to call the absorbed modules in-process and delete the subprocess path; verify `tests/test_matching.py::test_render_readable_dts` and the `/r/<md5>/dts` app test pass

## 2. Base registry

- [x] 2.1 Define the base manifest format (SoC, BSP branch, include list, source revision, base DTB path) and a loader; verify a fixture manifest loads and rejects malformed entries
- [x] 2.2 Write the offline regeneration script that compiles a minimal synthetic base board per branch (`develop-4.4`, `develop-5.10`) with `cpp` + `dtc -@` and writes the base DTB plus manifest; verify it produces two base files and a matching manifest
- [x] 2.3 Add base-registry paths and the coverage threshold to `config.py`, replacing the `DTSPRETTY_DIR` dependency; verify paths resolve and are environment-overridable

## 3. Canonicalization and diff engine

- [x] 3.1 Implement phandle/path/label canonicalization for a parsed tree; verify a unit test where equal references with different phandle numbers compare equal, and unresolved cells fall back to numeric
- [x] 3.2 Implement base selection by canonical coverage with a minimum floor; verify a `/bus` fixture selects `develop-5.10` and an `/amba` + `hevc_service` fixture selects `develop-4.4`, and an unmatched tree selects no base
- [x] 3.3 Implement stripping with label-anchored delta rendering and emission of the `#include` directives plus BSP comment; verify unit tests that common nodes are omitted, board nodes are retained, and includes/comment appear
- [x] 3.4 Cache rendered output keyed by content identity and registry revision; verify repeated renders of the same DTB are byte-identical

## 4. Pipeline integration

- [x] 4.1 Expose the readable DTS through `pretty` with a flat fallback when no base matches; verify the fallback output contains no `#include` and still resolves phandles

## 5. Inline viewer

- [x] 5.1 Update the result view and styles to render the decoded DTS lazily in a scrollable `pre.dts` component and keep the plain-text endpoint for download; verify the result page contains the component and the unavailable path degrades gracefully
- [x] 5.2 Show the `#include` directives and BSP generation (and decide/implement coverage-score disclosure); verify the matched-generation text renders on a result page

## 6. Verification and docs

- [x] 6.1 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass
- [x] 6.2 Manually render one `develop-4.4` and one `develop-5.10` corpus DTB end to end and confirm the selected base, includes, and retained board differences are plausible
- [x] 6.3 Update `AGENTS.md`/`README.md` with the base registry layout and regeneration command; verify the documented commands match the script

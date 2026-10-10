## 1. Direct decoder

- [x] 1.1 Add `dtbid/dts/fdt_to_dict.py` with a decoder returning `(dict, path_to_symbol, phandle_to_path)` per the design's value contract (multi-string -> `list[str]`, bytes -> `bytes`, words -> `list[int]`, flag -> `True`, `phandle` -> scalar); export it from `dtbid/dts/__init__.py`; verify with a unit test over the fixtures asserting each value shape.
- [x] 1.2 Verify the decoder's `phandle_to_path` and `path_to_symbol` maps equal `parse_dts_symbols(parse_dts_content(FDT.to_dts(2)))` for every committed DTB (fixtures, bases, vendor refs), i.e. 0 map diffs.

## 2. Rule-matching guard

- [x] 2.1 Add a type guard so `dereference_phandles.process_node` applies rules only to lists of integers and lets `str`, `list[str]`, `bytes`, and `True` bypass matching; verify the existing rule tests (`tests/test_dtsdelta.py`, `tests/test_treecompare.py`) still pass.
- [x] 2.2 Verify a multi-string property whose name matches a rule pattern (e.g. `pinctrl-names` against `^pinctrl-`) is passed through unchanged instead of crashing in a static-`struct` rule.

## 3. Wire the call sites

- [x] 3.1 Rewrite `dtbid/dtbtree.py:parse_tree` to use the direct decoder, removing `to_dts`/`parse_dts_content`/`parse_dts_symbols` from the comparison path; verify `tests/test_treecompare.py` and `tests/test_fingerprint.py` pass.
- [x] 3.2 Rewrite `dtbid/pretty.py:render_restored_dts` to use the direct decoder; verify `tests/test_dtsdelta.py::test_flat_fallback_has_no_base_include` and `test_render_is_deterministic_and_cached` pass.
- [x] 3.3 Add a rendering test asserting a multi-string property renders as separate quoted strings and a byte-valued property renders as a byte-array literal in the flat DTS.

## 4. Invalidate derived artifacts

- [x] 4.1 Bump `SIGNATURES_VERSION` (`dtbid/config.py`), `RESULT_VERSION` (`dtbid/config.py`), `RENDER_VERSION` (`dtbid/pretty.py`), and `TOKEN_SCHEMA_VERSION` (`dtbid/store.py`); verify first startup rebuilds `var/signatures.sqlite3` and the store reports a token-schema migration.
- [x] 4.2 Verify a previously cached result and a previously rendered DTS are recomputed under the new versions (a stored md5 re-view recomputes instead of serving the stale file).

## 5. Re-verify matching and families

- [x] 5.1 Re-run `dtbid.curated build` and review `data/vendor_refs/construction_report.json` "moved"; verify no DTB moves unexpectedly between families (investigate any move before proceeding).
- [x] 5.2 Re-run the similarity assertions in `tests/test_treecompare.py` (shared structure >= 0.80, different families <= 0.65) and the matching tests; verify they hold without retuning.

## 6. Verification

- [x] 6.1 Run `.venv/bin/python -m pytest`, `.venv/bin/ruff check dtbid tests`, and `.venv/bin/python -m compileall -q dtbid`; verify all pass.
- [x] 6.2 Update `AGENTS.md` to describe the direct FDT decode, the structure-preserving value contract, the rule-matching guard, and the version bumps.

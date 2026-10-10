## Context

See `proposal.md` - Why and `specs/` for the behavior contract. The current
shape of the decode path and the constraints that shape the approach:

- Two production sites need `FDT -> dict`: `dtbid/dtbtree.py:parse_tree`
  (comparison) and `dtbid/pretty.py:render_restored_dts` (readable flat DTS).
  Both today go `parse_dtb -> to_dts -> parse_dts_content -> parse_dts_symbols`.
- `dereference_phandles` consumes the dict and does rule matching by property
  name; it depends on a shape contract produced by the text parser:
  `PropWords -> list[int]`, `Property -> True`, `phandle -> scalar int`, and —
  critically — string-valued properties are Python `str` (or a joined string),
  so they never enter rule matching.
- The text round-trip is lossy in exactly two places: multi-string properties
  collapse to one joined string (`'a", "b'`), and byte-valued properties become a
  one-element list holding a hex blob (`['00 11 2A']`).
- A throwaway faithful direct decoder (reproducing the current shapes exactly)
  was checked against all 135 committed DTBs (fixtures, bases, vendor refs):
  phandle/symbol maps, canonical feature sets, and rendered flat DTS were
  identical (0 diffs). This isolates the deliberate clean-shape change as the
  only source of token differences.

## Goals / Non-Goals

**Goals:**

- One direct `FDT -> (dict, maps)` decoder with an explicit value contract.
- Structure-preserving values so tokens and readable DTS reflect real property
  structure.
- Keep the dereference rules and the comparison kernel (`feature_set`,
  `deviation_*`, `identity_*`) untouched; only their input shapes change.
- Make the invalidation of every derived artifact explicit and mechanical.

**Non-Goals:**

- Deleting the source-DTS parser. `tree_from_dts` / `parse_dts_content` remain
  for source `.dts` ingestion and the rule tests.
- Changing the dereference rule DSL (`dts/rules/*.yaml`) or the vendored
  `dtbid/fdt` package.
- Re-tuning weights/thresholds as part of this change; re-validation is a check,
  not a retune (any retune becomes a separate follow-up).

## Decisions

### 1. New `FDT -> (dict, maps)` decoder; both sites use it

Add a decoder that walks the `FDT` `Node` tree once and returns both the nested
dict and the phandle/path + path/symbol maps.

```
FDT --fdt_to_dict--> (dict, path_to_symbol, phandle_to_path)
                         |
                dereference_phandles (rules unchanged)
                         |                    |
                     _build -> Tree      generate_restored_dts -> wrap
```

Building the maps from the walk (node `path` + `phandle` property, and the
`__symbols__` node) removes `parse_dts_symbols` from the FDT path and is more
direct than re-deriving paths from dict nesting.

- Alternative: keep `parse_dts_symbols` by feeding it the direct dict. Rejected:
  it re-derives paths the FDT already knows and would preserve the text-era path
  fallback.
- Converter home: `dtbid/dts/fdt_to_dict.py`, exported from `dtbid/dts/__init__`.
  Rejected `dtbid/fdt/` (vendored, ruff-excluded) and `dtbid/dtbtree.py`
  (mixing a decode module into the comparison module).

### 2. Structure-preserving value contract

| FDT property | current dict shape | new dict shape |
|---|---|---|
| `PropWords` | `list[int]` | `list[int]` (unchanged) |
| `Property` (flag) | `True` | `True` (unchanged) |
| `phandle` | scalar `int` | scalar `int` (unchanged) |
| `PropStrings` (single) | `'a'` | `'a'` (`str`, unquoted) |
| `PropStrings` (multi) | `'a", "b'` | `['a', 'b']` |
| `PropBytes` | `['00 11 2A']` | `b'\x00\x11\x2a'` (`bytes`) |

This is the change that alters canonical tokens and therefore invalidates
signatures, results, token blobs, and rendered DTS.

### 3. Rules apply only to integer cell arrays

Rule matching today is steered by the implicit `str`/`list` split: a string
property silently bypasses `resolve_property`. With structured values, a
multi-string (a `list[str]`) could match a rule pattern like `^pinctrl-` and a
static-`struct` rule would then try to format a string as a hex phandle (a crash
observed while prototyping). Make the contract explicit: `process_node` applies
`resolve_property` only to lists of integers; `str`, `list[str]`, `bytes`, and
`True` bypass rule matching. The rule DSL and `resolve_struct` are unchanged.

- Alternative: keep strings as `str` and only clean bytes/multi-strings.
  Rejected: multi-strings still collide with patterns, and the implicit split is
  the fragility we are removing.
- This is the one small edit to `dereference_phandles.py`; the rules themselves
  are untouched.

### 4. Bump every token-derived version, then verify

Because tokens change, invalidate all derived artifacts by bumping:
`config.SIGNATURES_VERSION`, `config.RESULT_VERSION`, `pretty.RENDER_VERSION`,
`store.TOKEN_SCHEMA_VERSION`. Then rebuild `var/signatures.sqlite3`, drop
`var/results/` and `var/dts/`, and let the store rebuild token blobs from the
legacy path if a blob schema mismatch is detected (existing mechanism).

### 5. Re-run curated construction and re-check matching

Identity tokens feed board-level family grouping, so `dtbid.curated build` is
re-run and `construction_report.json`'s "moved" list is reviewed. Matching
fixture thresholds (`tests/test_treecompare.py`) are re-checked; a failure is a
signal to investigate, not to silently retune.

## Risks / Trade-offs

- [Token change shifts family assignments] -> Re-run construction and review the
  construction report "moved" list; treat unexpected moves as blocking.
- [Matching thresholds no longer hold] -> Re-run the similarity assertions;
  investigate divergence before considering any retune (out of scope here).
- [String/bytes values bypassing rules lose a reference] -> Only integer cell
  arrays ever contained phandles; the new guard is strictly more correct.
- [Stale caches after deploy] -> Version bumps force rebuild; document each bump
  next to its constant.
- [Source-DTS path diverges from FDT path] -> `tree_from_dts` still produces the
  old (joined/quoted) shapes for hand-written DTS; rule tests exercise
  `dereference_phandles` directly, so this is acceptable. If it matters later, it
  is a separate change.

## Migration Plan

Deploy by restart.

1. Ship the decoder, the `process_node` guard, and the version bumps.
2. On first startup, signatures rebuild; the store rebuilds token blobs on
   schema mismatch; `var/results/` and `var/dts/` are stale and recomputed (or
   deleted before deploy).
3. Re-run `dtbid.curated build` offline and commit the resulting manifest/catalog
   after reviewing `construction_report.json`.

Rollback: revert the code; the previous versions rebuild their artifacts
(version bumps are self-healing in both directions).

## Open Questions

- Whether to eventually delete `parse_dts_content`/`parse_dts_symbols` entirely
  (once no source-DTS path needs them). Deferrable; does not affect the specs,
  approach, or tasks.

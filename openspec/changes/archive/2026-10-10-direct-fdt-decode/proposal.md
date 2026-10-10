## Why

The canonical decode path runs two avoidable and lossy steps: the parsed `FDT`
is serialized back to DTS text (`FDT.to_dts`) and immediately re-parsed into a
dict by a line-oriented parser (`parse_dts_content`). That round-trip exists only
to bridge `FDT -> dict` and quietly mangles property values: multi-string
properties collapse to a single joined string (`'a", "b'`) and byte properties
become a one-element list holding a hex blob (`['00 11 2A']`). Those shapes leak
into the canonical feature tokens that drive matching, signatures, and family
construction. Removing the text hop and decoding the FDT directly both eliminates
the fragile parser and lets the tokens reflect real property structure.

## What Changes

- **BREAKING (internal data):** Replace the `FDT -> to_dts -> DTS text ->
  parse_dts_content -> dict` round-trip with a direct `FDT -> dict` decoder used
  by both `parse_tree` (comparison) and `render_restored_dts` (readable DTS).
- **BREAKING (canonical tokens):** Make decoded property values
  structure-preserving: multi-string properties become ordered string lists,
  byte properties become byte sequences, and string values are no longer
  synthetically quoted or joined. This changes canonical feature tokens.
- Build the phandle/path and path/symbol maps directly from the FDT tree walk
  instead of re-deriving them from the parsed dict.
- Leave the YAML dereference rules and `resolve_struct` unchanged; add a type
  guard in `process_node` so rules apply only to integer cell arrays, letting
  string and byte values bypass rule matching under the new value contract.
- Keep `tree_from_dts` and `parse_dts_content` for the source-DTS entry point
  (rule tests and `.dts` ingestion); they leave the FDT decode path, not the
  repository.
- Invalidate artifacts derived from canonical tokens: bump the signature, result,
  render, and store token-schema versions, rebuild the signature artifact, and
  drop the cached readable DTS and persisted results.
- Re-run curated family construction and review the construction report, because
  the changed identity tokens can move DTBs between board-level families.

### Non-goals

- No change to the matching metric, feature weights, or confidence thresholds;
  only the canonical token representation feeding them changes.
- No change to the coarse fingerprint path (`dtb-fingerprint`), neighbor index
  format, overlay generation, HTTP API, response shape, or templates.
- No change to the vendored `dtbid/fdt` parser or the dereference rule DSL.
- No rerouting of the source-DTS entry point; `tree_from_dts` remains.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `dtb-tree-comparison`: The canonical tree is decoded directly from the parsed
  blob without an intermediate DTS-text round-trip, and its flat feature tokens
  carry structure-preserving property values (ordered string lists for
  multi-string properties, byte sequences for byte properties).
- `dtb-dts-rendering`: The readable flat DTS renders multi-string properties as
  separate strings and byte properties as byte sequences, instead of the joined
  and blob representations produced by the text round-trip.

## Impact

- Code: `dtbid/dtbtree.py` (`parse_tree`, new direct decoder), `dtbid/pretty.py`
  (`render_restored_dts`), a new `FDT -> dict`+maps decoder (proposed home
  `dtbid/dts/fdt_to_dict.py`), `dtbid/dts/__init__.py`, `dtbid/dts/
  dereference_phandles.py` (rule-matching type guard only).
- Code (version bumps): `dtbid/config.py` (`SIGNATURES_VERSION`, `RESULT_VERSION`),
  `dtbid/pretty.py` (`RENDER_VERSION`), `dtbid/store.py`
  (`TOKEN_SCHEMA_VERSION`).
- Data: `var/signatures.sqlite3` rebuilt; `var/index.sqlite3` token blobs
  rebuilt; `var/dts/` and `var/results/` caches invalidated; `data/catalog.json`
  and the curated manifest re-verified by re-running `dtbid.curated build`.
- Behavior: canonical tokens change, so matching scores and curated family
  assignments must be re-checked against the fixture thresholds and the
  construction report's "moved" list.
- Dependencies: none added.

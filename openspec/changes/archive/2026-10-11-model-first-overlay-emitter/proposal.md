## Why

The overlay generator in `dtbid/overlay.py` assembles the `fragment@N` /
`__overlay__` / `__fixups__` / `__local_fixups__` tree by hand: it computes fixup
byte offsets as strings, tracks phandles and local fixups manually, and moves the
metadata nodes to the end. pyFDT now exposes an explicit overlay model
(`Overlay` / `Fragment` / `Ref`) whose `finalize()` assigns phandles and builds
exactly that metadata. Using it removes a class of offset/ordering bugs and
aligns generated overlays with `dtc`'s canonical encoding.

## What Changes

- Rewrite the emitter in `dtbid/overlay.py` to build an `Overlay` of `Fragment`s
  with `Ref` reference cells, then `finalize()` and serialize. Replaces
  `add_overlay` / `add_fixup` / `add_local_fixup` / `add_label` and
  absolute-path `set_property` calls.
- Depend on the pyFDT construction API (path-based node creation,
  reference-bearing property values, public model surface).
- Generated overlays with internal references now carry a canonical `__symbols__`
  node and `dtc`-ordered metadata; **BREAKING** for the "Legacy output
  compatibility" contract, which is relaxed to byte-identity only where the
  legacy output is already `dtc`-canonical.
- Regenerate the byte-pinned fixtures under `tests/fixtures/overlay/` and update
  `tests/test_overlay.py` to assert the new contract (retained byte-parity for
  the pinned legacy cases that stay canonical, structural/round-trip checks
  elsewhere).
- Domain behavior (feature toggles, per-family defaults, device-knowledge gate,
  symptom-guided tuning, URL/session/logging) is unchanged.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `dtb-overlay-generation`: "Legacy output compatibility" changes from
  unconditional byte-identity to `dtc`-canonical output, byte-identical for the
  legacy cases that are already canonical.

## Impact

- Code: `dtbid/overlay.py`; tests `tests/test_overlay.py`; fixtures
  `tests/fixtures/overlay/`.
- Dependencies: the `fdt` pin in `requirements.txt` moves to the pyFDT branch
  carrying the construction API, and the installed package must be reinstalled.
- No change to the web/UI surface or stored-DTB handling.

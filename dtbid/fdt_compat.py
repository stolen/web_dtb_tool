"""Access to the in-tree ``fdt`` parser used by ``dtspretty``.

The parser is not published as a package; it lives next to ``dtspretty.py``.
We make it importable by appending ``DTSPRETTY_DIR`` to ``sys.path`` (append,
not insert, so the project's own dependencies win).
"""

import sys

from . import config

if config.DTSPRETTY_DIR not in sys.path:
    sys.path.append(config.DTSPRETTY_DIR)

try:  # pragma: no cover - import guard
    import fdt as _fdt
except Exception as exc:  # pragma: no cover
    raise ImportError(
        "Could not import the in-tree 'fdt' parser. Set DTBSPRETTY_DIR "
        f"(currently {config.DTSPRETTY_DIR!r}) to the dtspretty checkout."
    ) from exc

fdt = _fdt
ItemType = _fdt.ItemType
parse_dtb = _fdt.parse_dtb


def load_dtb_bytes(data):
    """Parse raw DTB bytes into an FDT object."""
    return _fdt.parse_dtb(data)

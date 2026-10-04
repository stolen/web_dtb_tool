"""Access to the in-tree ``fdt`` parser.

The parser originated in the sibling ``dtspretty`` project and is now vendored
under ``dtbid.fdt`` so no external checkout is required.
"""

from . import fdt as _fdt

fdt = _fdt
ItemType = _fdt.ItemType
parse_dtb = _fdt.parse_dtb


def load_dtb_bytes(data):
    """Parse raw DTB bytes into an FDT object."""
    return _fdt.parse_dtb(data)

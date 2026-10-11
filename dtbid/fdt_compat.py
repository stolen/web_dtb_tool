"""Access to the external ``fdt`` package.

The device tree parser is the ``stolen/pyFDT`` fork (see ``requirements.txt``),
which adds device-tree overlay (``/plugin/``) support. It used to be vendored
under ``dtbid.fdt``; this shim keeps the service imports stable.
"""

import fdt as _fdt

fdt = _fdt
FDT = _fdt.FDT
Header = _fdt.Header
ItemType = _fdt.ItemType
Node = _fdt.Node
Property = _fdt.Property
PropBytes = _fdt.PropBytes
PropIncBin = _fdt.PropIncBin
PropStrings = _fdt.PropStrings
PropWords = _fdt.PropWords
Ref = _fdt.Ref
parse_dtb = _fdt.parse_dtb
parse_dts = _fdt.parse_dts


def load_dtb_bytes(data):
    """Parse raw DTB bytes into an FDT object."""
    return _fdt.parse_dtb(data)

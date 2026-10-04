"""In-tree DTS parsing, dereferencing, and rendering.

Absorbed from the sibling ``dtspretty`` project so the service no longer shells
out or depends on an external checkout.
"""

from .dereference_phandles import dereference_phandles
from .dts_parser import parse_dts_content
from .generate_restored_dts import generate_restored_dts
from .parse_dts_symbols import parse_dts_symbols
from .rules import load_yaml_rules, recursive_load_yaml

__all__ = [
    "dereference_phandles",
    "generate_restored_dts",
    "load_yaml_rules",
    "parse_dts_content",
    "parse_dts_symbols",
    "recursive_load_yaml",
]

import glob
import os

from conftest import FIXTURE_DIR, fixture_bytes

from dtbid import config
from dtbid.dts import fdt_to_dict, parse_dts_content, parse_dts_symbols
from dtbid.fdt_compat import load_dtb_bytes


def _walk_dict(node):
    yield node
    for value in node.values():
        if isinstance(value, dict):
            yield from _walk_dict(value)


def test_value_shapes_in_a_fixture():
    node, path_to_symbol, phandle_to_path = fdt_to_dict(
        load_dtb_bytes(fixture_bytes("mymini.dtb"))
    )

    assert isinstance(node["compatible"], list)
    assert all(isinstance(item, str) for item in node["compatible"])
    assert isinstance(node["model"], str)
    assert not node["model"].startswith('"')

    assert isinstance(node["interrupt-parent"], list)
    assert all(isinstance(item, int) for item in node["interrupt-parent"])

    flag_seen = bytes_seen = phandle_seen = False
    for entry in _walk_dict(node):
        for name, value in entry.items():
            if value is True:
                flag_seen = True
            if isinstance(value, bytes):
                bytes_seen = True
            if name == "phandle" and isinstance(value, int):
                phandle_seen = True
    assert flag_seen and bytes_seen and phandle_seen
    assert path_to_symbol and phandle_to_path


def test_maps_match_the_text_path_for_every_committed_dtb():
    roots = [
        os.path.join(FIXTURE_DIR, "*.dtb"),
        os.path.join(config.BASES_DIR, "*.dtb"),
        os.path.join(config.VENDOR_REFS_DIR, "*", "*.dtb"),
    ]
    files = sorted({path for pattern in roots for path in glob.glob(pattern)})
    assert files

    for path in files:
        with open(path, "rb") as handle:
            data = handle.read()
        dt = load_dtb_bytes(data)
        _node, path_to_symbol, phandle_to_path = fdt_to_dict(dt)

        parsed = parse_dts_content(dt.to_dts(2))
        expected_phandle, expected_symbol = parse_dts_symbols(parsed)

        assert path_to_symbol == expected_symbol, path
        assert phandle_to_path == expected_phandle, path

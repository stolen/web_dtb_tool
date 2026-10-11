"""Integration checks for the external pyFDT fork used as the DTB parser.

The parser (with device-tree overlay ``/plugin/`` support) lives in the
``stolen/pyFDT`` fork pinned in ``requirements.txt`` and is reached through
``dtbid.fdt_compat``.  The fork has its own exhaustive suite; these tests only
guard the shim and the service-visible behavior.
"""

import glob
import os
import shutil
import subprocess

import fdt as external_fdt
import pytest

from dtbid import fdt_compat

DTC = shutil.which("dtc")
OVERLAY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "overlay")
OVERLAYS = sorted(glob.glob(os.path.join(OVERLAY_DIR, "*.dtbo")))

SUGAR_DTS = """\
/dts-v1/;
/plugin/;

&ocp {
    bar {
        compatible = "corp,bar";
    };
};
"""


def test_shim_exposes_the_external_fork():
    assert fdt_compat.fdt is external_fdt
    assert fdt_compat.parse_dtb is external_fdt.parse_dtb
    assert fdt_compat.Ref is external_fdt.Ref
    assert fdt_compat.ItemType is external_fdt.ItemType


def test_committed_overlay_fixtures_roundtrip():
    assert OVERLAYS
    for path in OVERLAYS:
        with open(path, "rb") as handle:
            blob = handle.read()
        tree = fdt_compat.load_dtb_bytes(blob)
        assert tree.overlay is not None, path
        assert tree.to_dtb() == blob, path


def test_sugar_source_is_an_overlay():
    tree = fdt_compat.parse_dts(SUGAR_DTS)
    assert tree.overlay is not None
    assert tree.overlay.fragments[0].target_name() == "&ocp"
    assert "&ocp {" in tree.to_dts()


@pytest.mark.skipif(DTC is None, reason="dtc is required")
def test_sugar_source_matches_dtc(tmp_path):
    src = os.path.join(str(tmp_path), "in.dts")
    out = os.path.join(str(tmp_path), "out.dtb")
    with open(src, "w", encoding="utf-8") as handle:
        handle.write(SUGAR_DTS)
    subprocess.run(
        ["dtc", "-@", "-I", "dts", "-O", "dtb", src, "-o", out],
        check=True,
        capture_output=True,
    )
    with open(out, "rb") as handle:
        expected = handle.read()
    assert fdt_compat.parse_dts(SUGAR_DTS).to_dtb() == expected

import json

from dtbid import config
from dtbid.curated import (
    build_manifest,
    inventory_from_curated,
    load_curated,
    vendored_relpath,
    verify_vendored,
)
from dtbid.fingerprint import fingerprint_from_dtb_bytes

SOC = "rk3326"


def test_vendored_relpath_is_stable():
    rel = vendored_relpath(SOC, "lcdyk", "a" * 32, "dtbTools/data/dtbs/rk3326-u8-linux.dtb")
    assert rel == f"data/vendor_refs/{SOC}/lcdyk/{'a' * 32}__rk3326-u8-linux.dtb"


def test_committed_crosswalk_is_fully_vendored():
    curated = load_curated(SOC)
    assert curated["version"] == 3
    assert len(curated["dtbs"]) >= 100
    assert verify_vendored(SOC, curated) == []


def test_build_manifest_constructs_families_from_seeds():
    manifest = build_manifest(SOC)
    assert manifest["version"] == 2
    ids = [family["id"] for family in manifest["families"]]
    assert "eeclone" in ids
    assert "r36s" in ids
    for family in manifest["families"]:
        assert family["names"]
        assert family["variants"]
        assert any(v["path"] == family["reference"] for v in family["variants"])


def test_committed_rk3326_inventory_holds_only_rk3326():
    curated = load_curated(SOC)
    for entry in inventory_from_curated(SOC, curated):
        with open(entry["path"], "rb") as handle:
            soc = fingerprint_from_dtb_bytes(handle.read())["root"]["soc"]
        assert soc == SOC, f"{entry['md5']} is {soc}"


def test_committed_manifest_families_carry_variant_names():
    with open(config.manifest_file(SOC), encoding="utf-8") as handle:
        manifest = json.load(handle)
    assert manifest["version"] == 2
    for family in manifest["families"]:
        assert family["names"]
        assert family["variants"]
        for variant in family["variants"]:
            assert variant.get("name")
            assert variant.get("path")

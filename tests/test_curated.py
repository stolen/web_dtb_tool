import json

from dtbid import config
from dtbid.curated import (
    build_manifest,
    load_curated,
    vendored_relpath,
    verify_vendored,
)


def test_vendored_relpath_is_stable():
    rel = vendored_relpath("lcdyk", "a" * 32, "dtbTools/data/dtbs/rk3326-u8-linux.dtb")
    assert rel == f"data/vendor_refs/lcdyk/{'a' * 32}__rk3326-u8-linux.dtb"


def test_committed_crosswalk_is_fully_vendored():
    curated = load_curated()
    assert len(curated["families"]) >= 8
    assert verify_vendored(curated) == []


def test_build_manifest_names_variants_and_reference():
    curated = {
        "version": 1,
        "soc": "rk3326",
        "sources": {},
        "families": [
            {
                "id": "demo",
                "names": ["Demo"],
                "reference_md5": "b" * 32,
                "mainline_target": "r36s",
                "variants": [
                    {"md5": "a" * 32, "name": "Demo V1", "source": "s", "source_path": "v1.dtb"},
                    {"md5": "b" * 32, "name": "Demo V2", "source": "s", "source_path": "v2.dtb"},
                ],
            }
        ],
    }
    manifest = build_manifest(curated)
    assert manifest["version"] == 2
    family = manifest["families"][0]
    assert family["mainline_target"] == "r36s"
    assert [v["name"] for v in family["variants"]] == ["Demo V1", "Demo V2"]
    assert family["reference"] == vendored_relpath("s", "b" * 32, "v2.dtb")


def test_committed_manifest_families_carry_variant_names():
    with open(config.VENDOR_REFS_MANIFEST, encoding="utf-8") as handle:
        manifest = json.load(handle)
    assert manifest["version"] == 2
    for family in manifest["families"]:
        assert family["names"]
        assert family["variants"]
        for variant in family["variants"]:
            assert variant.get("name")
            assert variant.get("path")

import json

import pytest
from conftest import fixture_bytes, fixture_path

from dtbid.families import FamilyYamlError, construct, load_families
from dtbid.store import Store


def _md5(name):
    return Store.md5_of(fixture_bytes(name))


def _inventory(*names):
    return [
        {
            "md5": _md5(name),
            "name": name,
            "source": "test",
            "path": fixture_path(name),
            "aliases": [],
            "family": name,
        }
        for name in names
    ]


def _families(*entries):
    return [
        {"id": family_id, "name": name, "references": list(refs), "target": None}
        for family_id, name, refs in entries
    ]


def test_load_families_reads_multiple_references(tmp_path):
    path = tmp_path / "families.yaml"
    path.write_text(
        "families:\n"
        "  - id: e\n"
        "    name: EE-Clone\n"
        "    references:\n"
        "      - aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
        "      - bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\n"
        "    target: eeclone\n"
    )
    families = load_families(str(path))
    assert families == [
        {
            "id": "e",
            "name": "EE-Clone",
            "references": ["a" * 32, "b" * 32],
            "target": "eeclone",
        }
    ]


def test_load_families_defaults_id_from_name(tmp_path):
    path = tmp_path / "families.yaml"
    path.write_text(
        "families:\n  - name: R36 Ultra\n    references: [cccccccccccccccccccccccccccccccc]\n"
    )
    family = load_families(str(path))[0]
    assert family["id"] == "r36-ultra"


@pytest.mark.parametrize(
    "body",
    [
        "families: []\n",
        "families:\n  - references: [aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]\n",
        "families:\n  - name: X\n    references: []\n",
        "families:\n  - name: X\n    references: [nope]\n",
        "families:\n  - name: X\n    references: [aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]\n"
        "  - name: Y\n    references: [aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]\n",
        "families:\n  - name: X\n    references: [aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]\n"
        "  - name: X\n    references: [bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb]\n",
        "families:\n  - id: dup\n    name: X\n    references: [aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]\n"
        "  - id: dup\n    name: Y\n    references: [bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb]\n",
    ],
)
def test_load_families_rejects_invalid(tmp_path, body):
    path = tmp_path / "families.yaml"
    path.write_text(body)
    with pytest.raises(FamilyYamlError):
        load_families(str(path))


def test_load_families_missing_file(tmp_path):
    with pytest.raises(FamilyYamlError):
        load_families(str(tmp_path / "absent.yaml"))


def test_construct_assigns_to_nearest_reference():
    k36, mymini, odroid = _inventory("k36_st7703.dtb", "mymini.dtb", "odroidgo2.dtb")
    families = _families(
        ("k36", "K36", [_md5("k36_st7703.dtb")]),
        ("odroid", "ODROID", [_md5("odroidgo2.dtb")]),
    )
    manifest, report = construct([k36, mymini, odroid], families, assign_floor=0.9)
    by_id = {family["id"]: family for family in manifest}
    assert {v["md5"] for v in by_id["k36"]["variants"]} == {k36["md5"], mymini["md5"]}
    assert {v["md5"] for v in by_id["odroid"]["variants"]} == {odroid["md5"]}
    assert report["new_families"] == []


def test_construct_multi_reference_family_stays_intact():
    names = ("k36_st7703.dtb", "mymini.dtb", "odroidgo2.dtb", "r36s_elida.dtb")
    inventory = _inventory(*names)
    families = _families(
        ("combined", "Combined", [_md5("k36_st7703.dtb"), _md5("odroidgo2.dtb")])
    )
    manifest, _ = construct(inventory, families, assign_floor=0.9)
    assert len(manifest) == 1
    assert len(manifest[0]["variants"]) == len(names)


def test_construct_forms_new_family_for_far_devices():
    k36, mymini, odroid = _inventory("k36_st7703.dtb", "mymini.dtb", "odroidgo2.dtb")
    families = _families(("k36", "K36", [_md5("k36_st7703.dtb")]))
    manifest, report = construct([k36, mymini, odroid], families, assign_floor=0.9)
    assert manifest[0]["id"] == "k36"
    assert len(report["new_families"]) == 1
    new = report["new_families"][0]
    assert new["members"] == [odroid["md5"]]
    assert new["reference"] == odroid["md5"]


def test_construct_rejects_unknown_reference():
    inventory = _inventory("k36_st7703.dtb")
    families = _families(("x", "X", ["f" * 32]))
    with pytest.raises(FamilyYamlError):
        construct(inventory, families)


def test_construct_rejects_device_outside_group():
    inventory = _inventory("k36_st7703.dtb", "rk3566_evb.dtb")
    families = _families(("k36", "K36", [_md5("k36_st7703.dtb")]))
    with pytest.raises(FamilyYamlError):
        construct(inventory, families, group="rk3326")


def test_construct_accepts_group_member():
    inventory = _inventory("rk3566_evb.dtb")
    families = _families(("evb", "EVB", [_md5("rk3566_evb.dtb")]))
    manifest, _ = construct(inventory, families, group="rk356x")
    assert [family["id"] for family in manifest] == ["evb"]


def test_construct_is_deterministic():
    inventory = _inventory("k36_st7703.dtb", "mymini.dtb", "odroidgo2.dtb")
    families = _families(
        ("k36", "K36", [_md5("k36_st7703.dtb")]),
        ("odroid", "ODROID", [_md5("odroidgo2.dtb")]),
    )
    first = json.dumps(construct(inventory, families, assign_floor=0.9), sort_keys=True)
    second = json.dumps(construct(inventory, families, assign_floor=0.9), sort_keys=True)
    assert first == second

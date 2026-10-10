from conftest import fixture_path

from dtbid.dts.dereference_phandles import UNRESOLVED_REF, dereference_phandles
from dtbid.treecompare import attribute_diff, deviation_set, parse_tree, tree_similarity


def _tree(name):
    with open(fixture_path(name), "rb") as handle:
        return parse_tree(handle.read())


def test_string_and_byte_values_bypass_rule_matching():
    rules = {"pinctrl": {"patterns": ["^pinctrl-"], "struct": ["ref", "ref"]}}

    out = dereference_phandles({"n": {"pinctrl-names": ["default", "sleep"]}}, {}, {}, rules)
    assert out["n"]["pinctrl-names"] == ["default", "sleep"]

    out = dereference_phandles({"n": {"pinctrl-names": "default"}}, {}, {}, rules)
    assert out["n"]["pinctrl-names"] == "default"

    out = dereference_phandles(
        {"n": {"pinctrl-blob": b"\x00\x01", "pinctrl-flag": True}}, {}, {}, rules
    )
    assert out["n"]["pinctrl-blob"] == b"\x00\x01"
    assert out["n"]["pinctrl-flag"] is True


def test_unresolved_phandles_are_canonicalized():
    rules = {
        "native-mode": {"patterns": ["^native-mode$"], "struct": ["ref"]},
        "gpio": {"patterns": ["^gpios?$"], "struct": ["ref", "d", "x"]},
    }

    def make(phandle):
        return {"n": {"native-mode": [phandle], "gpios": [phandle, 1, 0]}}

    a = dereference_phandles(make(0xA0), {}, {}, rules)
    b = dereference_phandles(make(0xB0), {}, {}, rules)
    assert a == b
    assert UNRESOLVED_REF in repr(a)
    assert "ERROR_CANNOT_DEREFERENCE" not in repr(a)


def test_identical_trees_have_empty_deviation():
    a = _tree("k36_st7703.dtb")
    b = _tree("k36_st7703.dtb")
    assert deviation_set(a, b) == set()
    assert tree_similarity(a, b) == 1.0


def test_shared_structure_scores_high():
    clone = _tree("k36_st7703.dtb")
    variant = _tree("mymini.dtb")
    assert tree_similarity(clone, variant) >= 0.80


def test_cross_source_r36s_stays_same_family():
    vendor = _tree("r36s_elida.dtb")
    arkos = _tree("r36s_arkos.dtb")
    assert tree_similarity(vendor, arkos) >= 0.80


def test_different_families_stay_separated():
    clone = _tree("k36_st7703.dtb")
    r36s = _tree("r36s_elida.dtb")
    assert tree_similarity(clone, r36s) <= 0.65


def test_attribute_diff_lists_differences():
    clone = _tree("k36_st7703.dtb")
    variant = _tree("mymini.dtb")
    diff = attribute_diff(clone, variant)
    assert set(diff) == {"added", "changed", "removed"}
    assert diff["added"] or diff["changed"] or diff["removed"]

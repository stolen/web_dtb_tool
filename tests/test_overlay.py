"""Tests for the ported Rocknix overlay generator.

Two fixture sets are kept, both named ``<dtb-stem>-<option>.dtbo``:

- ``tests/fixtures/overlay/`` holds the *canonical* output of the current
  generator (assembled on pyFDT's explicit overlay model and finalized), pinned
  byte-for-byte so the emitter cannot drift.
- ``tests/fixtures/overlay/legacy/`` holds the original ``overlay_server``
  snapshots, retained as a reference for the *meaning* of each option set.

The finalizer emits ``__fixups__`` in ``dtc``-canonical tree-traversal order,
while the legacy generator ordered it by call order.  Byte identity against the
legacy snapshots therefore no longer holds, so that parity is asserted
structurally with order-insensitive fixup metadata, and the produced bytes are
separately checked for canonical self-consistency
(``parse_dtb(blob).to_dtb() == blob``).

The source DTB and option list for each fixture are declared in
``PARITY_CASES`` below.
"""

import os

import pytest

from dtbid import config, overlay
from dtbid.fdt_compat import fdt

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
OVERLAY_DIR = os.path.join(FIXTURE_DIR, "overlay")

PARITY_CASES = [
    (
        "eeclone_44a2d5ff",
        "data/vendor_refs/rk3326/vik36/44a2d5ff435eadee4df36f1a4417ad45__rk3326-evb-lp3-v12-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
    (
        "eeclone_5cb5429b",
        "data/vendor_refs/rk3326/vik36/5cb5429b5418aa71b730501786578d04__rk3326-evb-lp3-v12-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
    (
        "eeclone_7adcdce4",
        "data/vendor_refs/rk3326/lcdyk/7adcdce431dedc7f9665c2fff50decc2__rk3326-u8-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
]


def _source(rel):
    with open(os.path.join(config.ROOT, rel), "rb") as handle:
        return handle.read()


def _fixture(name):
    with open(os.path.join(OVERLAY_DIR, name + ".dtbo"), "rb") as handle:
        return handle.read()


def _legacy_fixture(name):
    with open(os.path.join(OVERLAY_DIR, "legacy", name + ".dtbo"), "rb") as handle:
        return handle.read()


def _volkeys_fixture():
    with open(os.path.join(OVERLAY_DIR, "volkeys-base.dtbo"), "rb") as handle:
        return handle.read()


def _walk(tree):
    # The parser keeps overlays in a model; project them back to a node tree.
    root = fdt.overlay.project(tree) if tree.overlay is not None else tree.root
    nodes, props = set(), set()

    def visit(node):
        for prop in node.props:
            props.add(prop.name)
        for child in node.nodes:
            nodes.add(child.name)
            visit(child)

    visit(root)
    return nodes, props


def _canon_cell(cell):
    if isinstance(cell, fdt.Ref):
        return ("ref", cell.label, cell.path, cell.value)
    return cell


def _canon_value(prop):
    if isinstance(prop, fdt.PropWords):
        return ("words", tuple(_canon_cell(cell) for cell in prop.data))
    if isinstance(prop, fdt.PropStrings):
        return ("strings", tuple(prop.data))
    if isinstance(prop, fdt.PropBytes):
        return ("bytes", bytes(prop.data))
    return ("none",)


def _canon_node(node, metadata=False):
    # Fixup metadata is order-insensitive: both the label order and each label's
    # reference list may differ from the legacy generator's call order.
    if metadata or node.name == "__fixups__":
        props = frozenset((prop.name, frozenset(prop.data)) for prop in node.props)
    else:
        props = frozenset((prop.name, _canon_value(prop)) for prop in node.props)
    children = frozenset(
        (child.name, _canon_node(child, metadata or node.name == "__local_fixups__"))
        for child in node.nodes
    )
    return (node.name, props, children)


def _canon(blob):
    tree = fdt.parse_dtb(blob)
    root = fdt.overlay.project(tree) if tree.overlay is not None else tree.root
    return _canon_node(root)


def test_parity_fixtures_exist():
    for stem, _, options in PARITY_CASES:
        for option in options:
            path = os.path.join(OVERLAY_DIR, f"{stem}-{option}.dtbo")
            assert os.path.getsize(path) > 0


@pytest.mark.parametrize("stem,rel,options", PARITY_CASES)
def test_all_features_match_canonical_bytes(stem, rel, options):
    data = _source(rel)
    for option, flags in options.items():
        produced = overlay.make_dtbo(data, flags, overlay.ALL_FEATURES)
        assert produced == _fixture(f"{stem}-{option}"), (stem, option)


@pytest.mark.parametrize("stem,rel,options", PARITY_CASES)
def test_all_features_match_legacy_meaning(stem, rel, options):
    data = _source(rel)
    for option, flags in options.items():
        produced = overlay.make_dtbo(data, flags, overlay.ALL_FEATURES)
        assert _canon(produced) == _canon(_legacy_fixture(f"{stem}-{option}")), (stem, option)


@pytest.mark.parametrize("stem,rel,options", PARITY_CASES)
def test_model_output_roundtrips(stem, rel, options):
    data = _source(rel)
    for flags in options.values():
        blob = overlay.make_dtbo(data, flags, overlay.ALL_FEATURES)
        assert fdt.parse_dtb(blob).to_dtb() == blob, stem


def test_internal_reference_metadata():
    with open(os.path.join(FIXTURE_DIR, "mymini.dtb"), "rb") as handle:
        data = handle.read()
    blob = overlay.make_dtbo(data, [], overlay.ALL_FEATURES)

    root = fdt.overlay.project(fdt.parse_dtb(blob))
    symbols = root.get_subnode("__symbols__")
    assert symbols is not None
    assert symbols.get_property("overlay_btns") is not None

    local = root.get_subnode("__local_fixups__")
    assert local is not None
    assert local.get_node("/fragment@1/__overlay__/gpio-keys-overlay").exist_property("pinctrl-0")

    assert blob == _volkeys_fixture()


def test_display_only_omits_other_fragments():
    data = _source(PARITY_CASES[0][1])
    nodes, props = _walk(fdt.parse_dtb(overlay.make_dtbo(data, [], {"display"})))
    assert "panel_description" in props
    assert "adc-keys" not in nodes
    assert not any(name.startswith("rk817-sound") for name in nodes)


def test_gamepad_only_omits_other_fragments():
    data = _source(PARITY_CASES[0][1])
    tree = fdt.parse_dtb(overlay.make_dtbo(data, [], {"gamepad"}))
    nodes, props = _walk(tree)
    assert "panel_description" not in props
    assert tree.overlay.fixups_node.get_property("joypad") is not None


def test_sound_only_omits_other_fragments():
    data = _source(PARITY_CASES[0][1])
    nodes, props = _walk(fdt.parse_dtb(overlay.make_dtbo(data, [], {"sound"})))
    assert "panel_description" not in props
    assert any(name.startswith("rk817-sound") for name in nodes)


def test_keys_only_omits_other_fragments():
    data = _source(PARITY_CASES[0][1])
    nodes, props = _walk(fdt.parse_dtb(overlay.make_dtbo(data, [], {"keys"})))
    assert "panel_description" not in props
    assert "adc-keys" in nodes


def test_empty_features_rejected():
    data = _source(PARITY_CASES[0][1])
    with pytest.raises(ValueError):
        overlay.make_dtbo(data, [], set())


def test_unknown_features_rejected():
    data = _source(PARITY_CASES[0][1])
    with pytest.raises(ValueError):
        overlay.make_dtbo(data, [], {"nope"})


def test_each_flag_changes_output():
    with open(os.path.join(FIXTURE_DIR, "k36_st7703.dtb"), "rb") as handle:
        data = handle.read()
    base = overlay.make_dtbo(data, [], overlay.ALL_FEATURES)
    for flag in (
        "Dno",
        "DR90",
        "DR180",
        "DR270",
        "HPi",
        "SRs",
        "LSi",
        "RSi",
        "LSxi",
        "LSyi",
        "RSxi",
        "RSyi",
        "JPmm",
    ):
        assert overlay.make_dtbo(data, [flag], overlay.ALL_FEATURES) != base, flag
    assert overlay.make_dtbo(data, ["JPk36"], overlay.ALL_FEATURES) == base
    assert overlay.make_dtbo(data, ["JPmm"], overlay.ALL_FEATURES) != overlay.make_dtbo(
        data, ["JPk36"], overlay.ALL_FEATURES
    )


def test_granular_axis_flags_match_combined_aliases():
    with open(os.path.join(FIXTURE_DIR, "k36_st7703.dtb"), "rb") as handle:
        data = handle.read()
    assert overlay.make_dtbo(data, ["LSi"], overlay.ALL_FEATURES) == overlay.make_dtbo(
        data, ["LSxi", "LSyi"], overlay.ALL_FEATURES
    )
    assert overlay.make_dtbo(data, ["RSi"], overlay.ALL_FEATURES) == overlay.make_dtbo(
        data, ["RSxi", "RSyi"], overlay.ALL_FEATURES
    )
    assert overlay.make_dtbo(data, ["LSxi"], overlay.ALL_FEATURES) != overlay.make_dtbo(
        data, ["LSyi"], overlay.ALL_FEATURES
    )


def test_default_features_by_family():
    assert overlay.default_features("r36s") == {"display"}
    assert overlay.default_features("eeclone") == set(overlay.FEATURES)
    assert overlay.default_features("d007") == {"display"}
    assert overlay.default_features(None) == {"display"}


def test_defaults_are_data_driven(tmp_path):
    path = tmp_path / "overlay_defaults.yaml"
    path.write_text("default: [display]\nfamilies:\n  foo: [display, sound]\n")
    assert overlay.default_features("foo", str(path)) == {"display", "sound"}
    assert overlay.default_features("bar", str(path)) == {"display"}


def test_symptoms_reference_known_flags():
    assert overlay.SYMPTOMS
    for symptom in overlay.SYMPTOMS:
        assert symptom["id"]
        assert symptom["label"]
        assert symptom["feature"] in overlay.ALL_FEATURES
        flags = [symptom.get("flag")] + [option["flag"] for option in symptom.get("options") or []]
        for flag in flags:
            if flag is not None:
                assert flag in overlay.FLAGS, (symptom["id"], flag)


def test_rotation_symptom_offers_options():
    rotation = next(s for s in overlay.SYMPTOMS if s["id"] == "rotation")
    assert {option["flag"] for option in rotation["options"]} == {"DR90", "DR180", "DR270"}


def test_joystick_variant_symptom_is_single_choice():
    symptom = next(s for s in overlay.SYMPTOMS if s["id"] == "joysticks")
    assert not symptom.get("multiple")
    assert {option["flag"] for option in symptom["options"]} == {"JPmm", "JPk36"}
    assert {option["label"] for option in symptom["options"]} == {
        "Single joystick",
        "K36 joysticks",
    }


def test_axis_inversion_symptom_is_multi_choice():
    symptom = next(s for s in overlay.SYMPTOMS if s["id"] == "axis_inverted")
    assert symptom.get("multiple")
    assert {option["flag"] for option in symptom["options"]} == {
        "LSxi",
        "LSyi",
        "RSxi",
        "RSyi",
    }
    assert {option["label"] for option in symptom["options"]} == {
        "Left Horizontal",
        "Left Vertical",
        "Right Horizontal",
        "Right Vertical",
    }


def _overlay_root(features):
    blob = overlay.make_dtbo(_source(PARITY_CASES[0][1]), [], features)
    tree = fdt.parse_dtb(blob)
    assert tree.to_dtb() == blob
    return fdt.overlay.project(tree)


def _fragments(root):
    """Map each fragment's target label to its ``__overlay__`` node."""
    fixups = {
        entry.split(":")[0].strip("/"): prop.name
        for node in root.nodes
        if node.name == "__fixups__"
        for prop in node.props
        for entry in prop.data
    }
    return {
        fixups[node.name]: node.get_node("__overlay__")
        for node in root.nodes
        if node.name.startswith("fragment@")
    }


def test_gpu_feature_fragments():
    fragments = _fragments(_overlay_root({"gpu"}))
    assert set(fragments) == {"cru", "gpu_opp_table", "vdd_logic"}
    assert fragments["cru"].get_property("assigned-clock-rates").data[0] == overlay.NPLL_HZ
    table = fragments["gpu_opp_table"]
    assert table.get_node("opp-560000000").get_property("status").value == "disabled"
    for hz, microvolt in overlay.GPU_OPPS:
        node = table.get_node(f"opp-{hz}")
        assert list(node.get_property("opp-hz").data) == [0, hz]
        assert node.get_property("opp-microvolt").value == microvolt
    minimum = fragments["vdd_logic"].get_property("regulator-min-microvolt").value
    assert minimum <= min(microvolt for _, microvolt in overlay.GPU_OPPS)


def test_cpu_feature_fragments():
    fragments = _fragments(_overlay_root({"cpu"}))
    assert set(fragments) == {"cpu0_opp_table"}
    table = fragments["cpu0_opp_table"]
    for hz, microvolt in overlay.CPU_OPPS:
        node = table.get_node(f"opp-{hz}")
        assert list(node.get_property("opp-microvolt").data) == [microvolt, microvolt, overlay.CPU_MAX_UV]
    suspend = [node.name for node in table.nodes if node.exist_property("opp-suspend")]
    assert suspend == ["opp-600000000"]


def test_frequency_features_are_optional_and_per_family():
    assert overlay.offered_features("eeclone") == overlay.FEATURES + ("gpu", "cpu")
    assert overlay.offered_features("r36s") == overlay.FEATURES
    assert overlay.offered_features(None) == overlay.FEATURES
    assert not overlay.default_features("eeclone") & set(overlay.OPTIONAL_FEATURES)

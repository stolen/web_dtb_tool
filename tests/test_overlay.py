"""Tests for the ported Rocknix overlay generator.

The parity fixtures under ``tests/fixtures/overlay/`` are byte snapshots of the
legacy ``overlay_server`` generator, pinned so the vendored-parser port cannot
drift.  They are regenerated offline (no network) with the legacy server's
pure-Python pyfdt copy:

    .venv/bin/python - <<'PY'
    import sys, os, logging
    sys.path.insert(0, "/home/stolen/soft/overlay_server/venv/lib/python3.13/site-packages")
    sys.path.insert(0, "/home/stolen/soft/overlay_server")
    import rocknix_dtbo
    ...
    PY

Each fixture is named ``<dtb-stem>-<option>.dtbo``; the source DTB and option
list are declared in ``PARITY_CASES`` below.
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
        "data/vendor_refs/vik36/44a2d5ff435eadee4df36f1a4417ad45__rk3326-evb-lp3-v12-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
    (
        "eeclone_5cb5429b",
        "data/vendor_refs/vik36/5cb5429b5418aa71b730501786578d04__rk3326-evb-lp3-v12-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
    (
        "eeclone_7adcdce4",
        "data/vendor_refs/lcdyk/7adcdce431dedc7f9665c2fff50decc2__rk3326-u8-linux.dtb",
        {"base": [], "hpi": ["HPi"], "jpmm_lsi_rsi": ["JPmm", "LSi", "RSi"]},
    ),
]


def _source(rel):
    with open(os.path.join(config.ROOT, rel), "rb") as handle:
        return handle.read()


def _fixture(name):
    with open(os.path.join(OVERLAY_DIR, name + ".dtbo"), "rb") as handle:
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


def test_parity_fixtures_exist():
    for stem, _, options in PARITY_CASES:
        for option in options:
            path = os.path.join(OVERLAY_DIR, f"{stem}-{option}.dtbo")
            assert os.path.getsize(path) > 0


@pytest.mark.parametrize("stem,rel,options", PARITY_CASES)
def test_all_features_match_legacy_bytes(stem, rel, options):
    data = _source(rel)
    for option, flags in options.items():
        produced = overlay.make_dtbo(data, flags, overlay.ALL_FEATURES)
        assert produced == _fixture(f"{stem}-{option}"), (stem, option)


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

from conftest import fixture_bytes, fixture_path

from dtbid import pretty
from dtbid.dtbtree import feature_set, parse_tree, tree_from_dts
from dtbid.dtsdelta import render_delta, select_base


def _dts(phandle):
    return f"""/dts-v1/;

/ {{
    #address-cells = <1>;
    #size-cells = <1>;
    cru: clock-controller@1000 {{
        #clock-cells = <1>;
        phandle = <0x{phandle:x}>;
    }};
    dev@2000 {{
        clocks = <0x{phandle:x} 0x07>;
        mycell = <0x99>;
    }};
    __symbols__ {{
        cru = "/clock-controller@1000";
    }};
}};
"""


def test_equal_refs_with_different_phandles_compare_equal():
    low = tree_from_dts(_dts(0x05))
    high = tree_from_dts(_dts(0x21))
    low_clocks = low.nodes["/dev@2000"]["props"]["clocks"]
    high_clocks = high.nodes["/dev@2000"]["props"]["clocks"]
    assert low_clocks == high_clocks == [["&cru", 7]]
    assert feature_set(low) == feature_set(high)


def test_feature_set_is_memoized():
    tree = parse_tree(fixture_bytes("k36_st7703.dtb"))
    first = feature_set(tree)
    assert feature_set(tree) is first


def test_unresolved_cell_falls_back_to_numeric():
    tree = tree_from_dts(_dts(0x05))
    tokens = feature_set(tree)
    assert any("mycell" in token and "153" in token for token in tokens)
    assert any("mycell" in token and "&" not in token for token in tokens)


def test_connect_is_dereferenced():
    tree = tree_from_dts(
        """/dts-v1/;
/ {
    vopb_out_dsi: endpoint {
        phandle = <0x13>;
    };
    route_dsi {
        connect = <0x13>;
    };
    __symbols__ {
        vopb_out_dsi = "/vopb_out_dsi";
    };
};
"""
    )
    assert tree.nodes["/route_dsi"]["props"]["connect"] == [["&vopb_out_dsi"]]


def test_shmem_is_dereferenced():
    tree = tree_from_dts(
        """/dts-v1/;
/ {
    scmi_shmem: scmi-shmem@10f000 {
        phandle = <0x15>;
    };
    scmi {
        shmem = <0x15>;
    };
    __symbols__ {
        scmi_shmem = "/scmi-shmem@10f000";
    };
};
"""
    )
    assert tree.nodes["/scmi"]["props"]["shmem"] == [["&scmi_shmem"]]


def test_selects_bsp_generation_per_device():
    elida = select_base(parse_tree(fixture_bytes("r36s_elida.dtb")))
    assert elida is not None
    assert elida["entry"]["bsp"] == "develop-4.4"

    k36 = select_base(parse_tree(fixture_bytes("k36_st7703.dtb")))
    assert k36 is not None
    assert k36["entry"]["bsp"] == "develop-5.10"


def test_unrelated_device_selects_no_base():
    unrelated = tree_from_dts(
        """/dts-v1/;
/ {
    compatible = "acme,unrelated";
    model = "Unrelated board";
    soc {
        uart@1000 {
            compatible = "acme,uart";
            status = "okay";
        };
    };
};
"""
    )
    assert select_base(unrelated) is None


def test_delta_omits_common_content_and_emits_includes():
    tree = parse_tree(fixture_bytes("k36_st7703.dtb"))
    selected = select_base(tree)
    text = render_delta(tree, selected["entry"], selected["tree"])

    assert '/dts-v1/;' in text
    assert '#include "rk3326.dtsi"' in text
    assert "develop-5.10" in text
    assert "&" in text
    assert "\n    serial@ff030000 {" not in text
    assert "adc-keys" in text or "play_joystick" in text


def test_render_is_deterministic_and_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(pretty.config, "DTS_DIR", str(tmp_path / "dts"))
    out = pretty.render_dts("sample", fixture_path("k36_st7703.dtb"), force=True)
    assert out is not None
    first = pretty.read_dts("sample")
    assert pretty.render_dts("sample", fixture_path("k36_st7703.dtb")) == out
    assert pretty.read_dts("sample") == first
    meta = pretty.read_meta("sample")
    assert meta["base_id"] == "rk3326-develop-5.10"
    assert meta["flat"] is False


def test_flat_render_expands_multistring_and_bytes(monkeypatch):
    monkeypatch.setattr(pretty.config, "BASE_MATCH_FLOOR", 2.0)
    text, meta = pretty.build_readable(fixture_path("mymini.dtb"))
    assert meta["flat"] is True
    assert 'compatible = "rockchip,rk3326-evb-lp3-v12-linux", "rockchip,rk3326";' in text
    assert "panel-init-sequence = [" in text
    assert "39 00 04 b9" in text


def test_flat_fallback_has_no_base_include(tmp_path, monkeypatch):
    monkeypatch.setattr(pretty.config, "DTS_DIR", str(tmp_path / "dts"))
    monkeypatch.setattr(pretty.config, "BASE_MATCH_FLOOR", 2.0)
    out = pretty.render_dts("flat", fixture_path("mymini.dtb"), force=True)
    assert out is not None
    text = pretty.read_dts("flat")
    assert "dts-v1" in text
    assert "rk3326.dtsi" not in text
    assert pretty.read_meta("flat")["flat"] is True

from conftest import fixture_bytes, fixture_path

from dtbid import config, pretty
from dtbid.dtbtree import feature_set, parse_tree, tree_from_dts
from dtbid.dtsdelta import query_soc, render_delta, select_base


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
    assert elida["entry"]["revision"] == "develop-4.4"

    k36 = select_base(parse_tree(fixture_bytes("k36_st7703.dtb")))
    assert k36 is not None
    assert k36["entry"]["revision"] == "develop-5.10"


def test_selects_rk3566_base_for_rk3566_device():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    selected = select_base(tree)
    assert selected is not None
    assert selected["entry"]["soc"] == "rk3566"
    assert selected["score"] >= config.BASE_MATCH_FLOOR


def test_selects_rk3562_base_for_rg52mini():
    tree = parse_tree(fixture_bytes("rk3562_rg52mini.dtb"))
    selected = select_base(tree)
    assert selected is not None
    assert selected["entry"]["soc"] == "rk3562"
    assert selected["entry"]["id"].startswith("rk3562-bsp-")
    assert selected["score"] >= config.BASE_MATCH_FLOOR


def test_select_base_reports_ranked_candidates():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    selected = select_base(tree)
    candidates = selected["candidates"]
    assert candidates[0]["entry"]["id"] == selected["entry"]["id"]
    assert candidates[0]["score"] == selected["score"]
    scores = [item["score"] for item in candidates]
    assert scores == sorted(scores, reverse=True)


def test_rk3566_evb_stays_on_4_19():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    assert select_base(tree)["entry"]["id"] == "rk3566-bsp-4.19"


def test_rk3566_419_shared_soc_linux_is_base_content():
    tree = parse_tree(fixture_bytes("rk3566_rg503_419.dtb"))
    selected = select_base(tree)
    assert selected["entry"]["id"] == "rk3566-bsp-4.19"

    text = render_delta(
        tree,
        selected["entry"],
        selected["tree"],
        candidates=selected["candidates"],
    )
    assert "Base selection: rk3566-bsp-4.19" in text
    assert "rk3566-bsp-5.10" in text
    assert "fiq-debugger" not in text
    assert "debug@fd904000" not in text
    assert "cspmu@fd90c000" not in text


def test_soc_scope_keeps_sibling_socs_apart():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    assert select_base(tree)["entry"]["soc"] == "rk3566"
    forced = select_base(tree, soc="rk3568")
    assert forced is not None
    assert forced["entry"]["soc"] == "rk3568"


def test_rk356x_group_pools_sibling_bases():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    selected = select_base(tree)
    assert selected["entry"]["id"] == "rk3566-bsp-4.19"
    ids = {item["entry"]["id"] for item in selected["candidates"]}
    assert {"rk3566-bsp-4.19", "rk3568-bsp-4.19"} <= ids


def test_thin_margin_keeps_detected_soc_base():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    selected = select_base(tree)
    assert selected["entry"]["soc"] == "rk3566"
    leader = selected["candidates"][0]
    sibling = min(
        (c for c in selected["candidates"] if c["entry"]["soc"] == "rk3568"),
        key=lambda c: -c["score"],
    )
    assert leader["score"] - sibling["score"] <= config.BASE_GROUP_SOC_MARGIN


def test_mislabeled_rk3568_board_selects_rk3568_base():
    # The RG DS declares rk3566 but carries the rk3568 peripheral set, so its
    # rk3568 base wins by more than the tie-break margin.
    tree = parse_tree(fixture_bytes("rk3568_rg_ds.dtb"))
    selected = select_base(tree)
    assert selected["entry"]["soc"] == "rk3568"
    assert selected["entry"]["id"].startswith("rk3568-bsp-")


def test_unknown_soc_falls_back_to_coverage():
    tree = parse_tree(fixture_bytes("rk3566_evb.dtb"))
    tree.nodes["/"]["props"].pop("compatible", None)
    tree._feature_set = None
    selected = select_base(tree)
    assert selected is not None
    assert selected["entry"]["soc"] == "rk3566"


def test_query_soc_reads_root_compatible():
    assert query_soc(parse_tree(fixture_bytes("rk3566_evb.dtb"))) == "rk3566"
    unrelated = tree_from_dts(
        '/dts-v1/;\n/ {\n    compatible = "acme,unrelated";\n};\n'
    )
    assert query_soc(unrelated) is None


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
    assert meta["base_id"] == "rk3326-bsp-5.10"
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
    assert "Base selection" not in text
    assert pretty.read_meta("flat")["flat"] is True

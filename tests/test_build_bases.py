from dtbid import build_bases


def test_synthetic_board_uses_row_soc_and_includes():
    fields = build_bases._row(
        "rk3326", "develop-5.10", ["rk3326.dtsi", "rk3326-linux.dtsi"]
    )
    source = build_bases._synthetic_board(fields)
    assert 'compatible = "rockchip,rk3326";' in source
    assert '#include "rk3326.dtsi"' in source
    assert '#include "rk3326-linux.dtsi"' in source


def test_synthetic_board_emits_stub_labels():
    fields = build_bases._row(
        "rk3566",
        "develop-5.10",
        ["rk3566.dtsi", "rk3568-linux.dtsi"],
        ("vdd_logic",),
    )
    source = build_bases._synthetic_board(fields)
    assert 'compatible = "rockchip,rk3566";' in source
    assert "vdd_logic: vdd-logic {" in source


def test_row_id_encodes_channel_and_revision_keeps_branch():
    row = build_bases._row("rk3326", "develop-5.10", ["rk3326.dtsi"])
    assert row["id"] == "rk3326-bsp-5.10"
    assert row["channel"] == "bsp"
    assert row["revision"] == "develop-5.10"


def test_branch_matrix_covers_rk356x_generations():
    ids = {row["id"] for row in build_bases.BRANCHES}
    assert len(build_bases.BRANCHES) == 20
    for bsp in build_bases._RK356X_BRANCHES:
        version = bsp.replace("develop-", "")
        assert f"rk3566-bsp-{version}" in ids
        assert f"rk3568-bsp-{version}" in ids
    assert "rk3326-bsp-4.4" in ids
    assert "rk3566-bsp-4.4" not in ids


def test_rk3562_branch_matrix_and_stubs():
    rows = [row for row in build_bases.BRANCHES if row["soc"] == "rk3562"]
    versions = sorted(row["revision"] for row in rows)
    assert versions == [
        "develop-5.10",
        "develop-6.1",
        "develop-6.12",
        "develop-6.6",
    ]
    for row in rows:
        assert row["stubs"] == []
        assert row["includes"] == ["rk3562.dtsi", "rk3562-linux.dtsi"]
        assert row["tree_default"].endswith(f"kernel/{row['revision']}")


def test_all_rk356x_rows_stub_vdd_logic():
    for row in build_bases.BRANCHES:
        if row["soc"] in ("rk3566", "rk3568"):
            assert "vdd_logic" in row["stubs"]
        else:
            assert row["stubs"] == []


def test_rk356x_rows_share_one_group():
    rows = [row for row in build_bases.BRANCHES if row["group"] == "rk356x"]
    assert len(rows) == 10
    assert {row["soc"] for row in rows} == {"rk3566", "rk3568"}
    for row in build_bases.BRANCHES:
        if row["soc"] in ("rk3566", "rk3568"):
            continue
        assert row["group"] == row["soc"]
        assert row["stubs"] == []


def test_rk356x_419_includes_shared_linux_dtsi():
    rows = [
        row
        for row in build_bases.BRANCHES
        if row["soc"] in ("rk3566", "rk3568")
        and row["revision"] == "develop-4.19"
    ]
    assert len(rows) == 2
    for row in rows:
        assert row["includes"] == [f'{row["soc"]}.dtsi', "rk3568-linux.dtsi"]
        assert set(build_bases._BOARD_STUBS) <= set(row["stubs"])
        source = build_bases._synthetic_board(row)
        assert "#include <dt-bindings/gpio/gpio.h>" in source
        stubs = source.index("vdd_logic: vdd-logic {")
        assert stubs < source.index('#include "rk3568-linux.dtsi"')


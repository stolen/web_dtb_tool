from dtbid.dtsformat import highlight_dts, wrap_dts


def test_wraps_comma_separated_groups():
    line = "    key-gpios = " + ", ".join(
        f"<&gpio3 RK_PB{i} GPIO_ACTIVE_LOW>" for i in range(20)
    ) + ";"
    out = wrap_dts(line)
    lines = out.splitlines()
    assert len(lines) > 1
    assert all(len(item) <= 100 for item in lines)
    assert " ".join(out.split()) == " ".join(line.split())
    assert lines[0].startswith("    key-gpios = <")


def test_wraps_single_group():
    line = "        brightness-levels = <" + " ".join(str(i) for i in range(256)) + ">;"
    out = wrap_dts(line)
    lines = out.splitlines()
    assert len(lines) > 1
    assert all(len(item) <= 100 for item in lines)
    assert " ".join(out.split()) == " ".join(line.split())
    assert lines[-1].endswith(">;")


def test_long_string_is_left_alone():
    line = '    bootargs = "' + "x" * 200 + '";'
    assert wrap_dts(line) == line


def test_short_lines_are_unchanged():
    text = "        clocks = <&cru 254>, <&cru 256>;\n        status = \"okay\";\n"
    assert wrap_dts(text) == text


def test_highlight_token_classes():
    html = highlight_dts(
        '#include "rk3326.dtsi"\n'
        "&i2c0 {\n"
        "    status = \"okay\";\n"
        "    clocks = <&cru 254>; /* note */\n"
        "    rk817: pmic@20 {\n"
        "        RK_PA4;\n"
        "    };\n"
        "};\n"
    )
    for token_class in ("t-directive", "t-ref", "t-string", "t-number", "t-comment", "t-label", "t-const"):
        assert f'class="{token_class}"' in html


def test_highlight_escapes_html():
    html = highlight_dts('label = "<&>";\n')
    assert "&lt;" in html and "&gt;" in html and "&amp;" in html
    assert "<&>" not in html

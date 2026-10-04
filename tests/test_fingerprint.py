import json

import pytest
from conftest import fixture_bytes, fixture_path

from dtbid.fingerprint import InvalidDtb, _joypad_family, fingerprint_from_dtb_bytes


def test_panel_extraction():
    fp = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    panel = fp["panel"]
    assert panel["present"] is True
    assert panel["controller"] == "elida,kd35t133"
    assert panel["lanes"] == 4
    assert panel["reset"] == {"controller": "gpio3", "pin": 16, "polarity": "active-low"}
    assert "init_seq" in panel


def test_joypad_families_cover_variants():
    # Normalization maps vendor and mainline driver names onto the same family.
    assert _joypad_family("rocknix-singleadc-joypad") == "singleadc"
    assert _joypad_family("odroidgo3-joypad") == "singleadc"
    assert _joypad_family("odroidgo2-joypad") == "odroidgo2"
    assert _joypad_family("xu10-joypad") == "xu10"
    assert _joypad_family("rocknix-joypad") == "legacy-rocknix"

    elida = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    mymini = fingerprint_from_dtb_bytes(fixture_bytes("mymini.dtb"))
    assert elida["joypad"]["family"] == "singleadc"
    assert elida["joypad"]["invert_absx"] is True
    assert mymini["joypad"]["family"] == "play-joystick"
    assert mymini["joypad"]["adc_channels"] == 4


def test_keys_capture_adc_and_gpio_variants():
    adc = fingerprint_from_dtb_bytes(fixture_bytes("k36_st7703.dtb"))
    gpio = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    assert adc["keys"]["adc_keys"] is True
    assert gpio["keys"]["adc_keys"] is False


def test_audio_and_wireless():
    elida = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    assert elida["audio"]["codec"] == "rockchip,rk817"
    assert elida["audio"]["amp"]["present"] is True

    ultra = fingerprint_from_dtb_bytes(fixture_bytes("r36ultra.dtb"))
    assert ultra["wireless"]["present"] is True
    assert ultra["wireless"]["chip"] == "rk915"


def test_memory_and_root_identity():
    fp = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    assert fp["root"]["soc"] == "rk3326"
    assert fp["root"]["compatible"]
    assert "model" in fp["root"]
    assert "size_bytes" in fp["memory"]


def test_absent_features_are_explicit_not_missing():
    fp = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    for group in ("panel", "joypad", "keys", "audio", "wireless", "memory", "root"):
        assert group in fp
    # Explicit absence: the group key is present with present=false (not omitted).
    assert fp["wireless"]["present"] is False
    assert "chip" in fp["wireless"] and fp["wireless"]["chip"] is None
    assert fp["memory"]["present"] is False
    assert "size_bytes" in fp["memory"] and fp["memory"]["size_bytes"] is None
    # "not extracted" would surface in errors; a clean parse has none.
    assert fp["errors"] == []
    assert "extraction_error" not in fp["memory"]


def test_deterministic():
    data = fixture_bytes("r36ultra.dtb")
    first = fingerprint_from_dtb_bytes(data)
    second = fingerprint_from_dtb_bytes(data)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_invalid_input_rejected():
    with pytest.raises(InvalidDtb):
        fingerprint_from_dtb_bytes(b"definitely not a device tree")


def test_reads_from_fixture_path():
    assert fixture_path("r36s_elida.dtb").endswith("r36s_elida.dtb")

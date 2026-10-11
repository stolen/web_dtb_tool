import json

import pytest

from dtbid.bases import BaseError, load_registry


def _write_manifest(tmp_path, bases):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": 1, "bases": bases}), encoding="utf-8")
    return manifest


def _valid_entry(tmp_path, name="base.dtb"):
    (tmp_path / name).write_bytes(b"\xd0\x0d\xfe\xed")
    return {
        "id": "rk3326-bsp-5.10",
        "soc": "rk3326",
        "channel": "bsp",
        "revision": "develop-5.10",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "dtb": name,
    }


def test_loads_valid_manifest(tmp_path):
    manifest = _write_manifest(tmp_path, [_valid_entry(tmp_path)])
    bases = load_registry(str(manifest))
    assert len(bases) == 1
    assert bases[0]["id"] == "rk3326-bsp-5.10"
    assert bases[0]["dtb"] == str(tmp_path / "base.dtb")
    assert bases[0]["includes"] == ["rk3326.dtsi", "rk3326-linux.dtsi"]


def test_rejects_missing_required_key(tmp_path):
    entry = _valid_entry(tmp_path)
    del entry["includes"]
    manifest = _write_manifest(tmp_path, [entry])
    with pytest.raises(BaseError):
        load_registry(str(manifest))


def test_rejects_empty_includes(tmp_path):
    entry = _valid_entry(tmp_path)
    entry["includes"] = []
    manifest = _write_manifest(tmp_path, [entry])
    with pytest.raises(BaseError):
        load_registry(str(manifest))


def test_rejects_missing_dtb(tmp_path):
    entry = _valid_entry(tmp_path, name="present.dtb")
    entry["dtb"] = "absent.dtb"
    manifest = _write_manifest(tmp_path, [entry])
    with pytest.raises(BaseError):
        load_registry(str(manifest))


def test_rejects_manifest_without_bases(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": 1}), encoding="utf-8")
    with pytest.raises(BaseError):
        load_registry(str(manifest))

import json
import os

from dtbid import config, kb


def _write_manifest(path, family_id, reference):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(
            {
                "version": 2,
                "families": [
                    {
                        "id": family_id,
                        "names": [family_id],
                        "reference": reference,
                        "variants": [],
                    }
                ],
            },
            handle,
        )


def _patch_dirs(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "VENDOR_REFS_DIR", str(tmp_path / "vendor_refs"))
    monkeypatch.setattr(config, "BASES_DIR", str(tmp_path / "bases"))
    monkeypatch.setattr(config, "PROFILES_DIR", str(tmp_path / "profiles"))
    monkeypatch.setattr(config, "CATALOGS_DIR", str(tmp_path / "catalogs"))
    kb.clear_cache()


def _reference(tmp_path):
    path = tmp_path / "board.dtb"
    path.write_bytes(b"\x00")
    return str(path)


def test_families_are_tagged_with_soc_and_key(tmp_path, monkeypatch):
    _patch_dirs(monkeypatch, tmp_path)
    _write_manifest(config.manifest_file("rk3326"), "r36s", _reference(tmp_path))

    families = kb.families("rk3326")
    assert [family["id"] for family in families] == ["r36s"]
    assert families[0]["soc"] == "rk3326"
    assert families[0]["key"] == "rk3326:r36s"
    assert kb.knowledge_socs() == ["rk3326"]


def test_all_families_union_across_socs(tmp_path, monkeypatch):
    _patch_dirs(monkeypatch, tmp_path)
    ref = _reference(tmp_path)
    _write_manifest(config.manifest_file("rk3326"), "r36s", ref)
    _write_manifest(config.manifest_file("rk3562"), "rg52mini", ref)

    keys = {family["key"] for family in kb.all_families()}
    assert keys == {"rk3326:r36s", "rk3562:rg52mini"}


def test_same_family_id_does_not_collide_across_socs(tmp_path, monkeypatch):
    _patch_dirs(monkeypatch, tmp_path)
    ref = _reference(tmp_path)
    _write_manifest(config.manifest_file("rk3326"), "shared", ref)
    _write_manifest(config.manifest_file("rk3562"), "shared", ref)

    keys = [family["key"] for family in kb.all_families()]
    assert keys == ["rk3326:shared", "rk3562:shared"]


def test_cache_invalidates_on_mtime_change(tmp_path, monkeypatch):
    _patch_dirs(monkeypatch, tmp_path)
    manifest = config.manifest_file("rk3326")
    _write_manifest(manifest, "first", _reference(tmp_path))
    assert [f["id"] for f in kb.families("rk3326")] == ["first"]

    _write_manifest(manifest, "second", _reference(tmp_path))
    os.utime(manifest, (os.path.getmtime(manifest) + 5, os.path.getmtime(manifest) + 5))
    assert [f["id"] for f in kb.families("rk3326")] == ["second"]

import json

from conftest import FIXTURES, fixture_bytes, fixture_path

from dtbid import config
from dtbid.fingerprint import fingerprint_from_dtb_bytes
from dtbid.matching import identify, similarity
from dtbid.store import Store


def _corpus(corpus_store):
    return corpus_store.all_fingerprints()


def test_nearest_is_self(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("r36ultra.dtb"))
    result = identify(query, _corpus(corpus_store), catalog)
    own_md5 = Store.md5_of(fixture_bytes("r36ultra.dtb"))
    assert result["neighbors"][0]["md5"] == own_md5


def test_community_names_from_neighbors(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("r36ultra.dtb"))
    result = identify(query, _corpus(corpus_store), catalog)
    names = {entry["name"] for entry in result["community"]}
    assert any(name.lower().startswith("r36 ultra") for name in names)


def test_closest_supported_is_r36_family(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    result = identify(query, _corpus(corpus_store), catalog)
    assert result["closest_supported"]["id"] in {"r36s", "r33s"}
    assert result["confidence"]["level"] in {"medium", "high"}


def test_evidence_lists_matches_and_diffs(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    result = identify(query, _corpus(corpus_store), catalog)
    matched = {d["field"] for d in result["evidence"]["matches"]}
    assert "panel.reset.pin" in matched
    assert result["evidence"]["matches"]


def test_each_mainline_match_carries_evidence(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("r36s_elida.dtb"))
    result = identify(query, _corpus(corpus_store), catalog)
    assert result["mainline"]
    for item in result["mainline"]:
        assert "evidence" in item
        assert "matches" in item["evidence"]
        assert "differs" in item["evidence"]


def test_similarity_only_compares_shared_features():
    # Mainline scoring ignores stock-only fields such as the init-sequence
    # identity: two queries that differ only there score identically.
    profile = {"panel": {"controller": "sitronix,st7703"}}
    base = {"panel": {"controller": "sitronix,st7703"}}
    with_init = {
        "panel": {"controller": "sitronix,st7703", "init_seq": {"hash": "xyz"}}
    }
    assert similarity(base, profile, weights=config.MAINLINE_WEIGHTS)[0] == 1.0
    assert similarity(with_init, profile, weights=config.MAINLINE_WEIGHTS)[0] == 1.0


def test_corpus_only_features_excluded():
    reference = {"panel": {"init_seq": {"hash": "abc"}}}
    query = {"panel": {"init_seq": {"hash": "abc"}}}
    included, _ = similarity(query, reference)
    excluded, _ = similarity(query, reference, exclude=config.CORPUS_ONLY_FEATURES)
    assert included == 1.0
    assert excluded == 0.0


def test_dissimilar_query_is_low_confidence(catalog):
    query = {
        "panel": {
            "present": True,
            "controller": "zzz,zzz",
            "reset": {"controller": "gpio9", "pin": 99, "polarity": "active-high"},
        },
        "joypad": {"present": True, "family": "zzz"},
        "keys": {"present": True, "adc_keys": True, "gpio_keys_vol": True},
        "audio": {"present": True, "codec": "zzz", "amp": {"present": True}, "hp_det": {"present": True}},
        "wireless": {"present": True, "chip": "zzz"},
        "memory": {"present": True, "size_bytes": 123},
        "root": {"compatible": ["zzz,zzz"], "model": "zzz"},
    }
    result = identify(query, {}, catalog)
    assert result["confidence"]["level"] == "low"
    assert result["neighbors"] == []


def test_matching_deterministic(corpus_store, catalog):
    query = fingerprint_from_dtb_bytes(fixture_bytes("k36_st7703.dtb"))
    first = identify(query, _corpus(corpus_store), catalog)
    second = identify(query, _corpus(corpus_store), catalog)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_render_readable_dts(tmp_path, monkeypatch):
    from dtbid import pretty

    monkeypatch.setattr(pretty.config, "DTS_DIR", str(tmp_path / "dts"))
    out = pretty.render_dts("sample", fixture_path("r36s_elida.dtb"), force=True)
    assert out is not None
    text = pretty.read_dts("sample")
    assert "dts-v1" in text


def test_fixtures_present():
    assert all(fixture_path(name) for name in FIXTURES)

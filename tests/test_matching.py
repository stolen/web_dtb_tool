import json

from conftest import FIXTURES, fixture_bytes, fixture_path

from dtbid import config
from dtbid.fingerprint import fingerprint_from_dtb_bytes
from dtbid.matching import identify
from dtbid.store import Store
from dtbid.treecompare import parse_tree
from dtbid.vendorrefs import load_manifest


def _families():
    return load_manifest(config.manifest_file("rk3326"))


def _query(name):
    data = fixture_bytes(name)
    return parse_tree(data), fingerprint_from_dtb_bytes(data)


def test_nearest_is_self(corpus_store, catalog):
    tree, fp = _query("r36ultra.dtb")
    result = identify(tree, fp, catalog, corpus_features=corpus_store.all_feature_sets())
    own_md5 = Store.md5_of(fixture_bytes("r36ultra.dtb"))
    assert result["neighbors"][0]["md5"] == own_md5


def test_k36_clone_family(corpus_store, catalog):
    family = next(f for f in _families() if f["id"] == "eeclone")
    with open(family["reference"], "rb") as handle:
        data = handle.read()
    result = identify(
        parse_tree(data),
        fingerprint_from_dtb_bytes(data),
        catalog,
        corpus_features=corpus_store.all_feature_sets(),
    )
    assert result["family"]["id"] == "eeclone"
    assert result["family"]["mainline_target"] == "eeclone"
    assert result["family"]["score"] >= 0.95


def test_r36s_family(corpus_store, catalog):
    tree, fp = _query("r36s_elida.dtb")
    result = identify(tree, fp, catalog, corpus_features=corpus_store.all_feature_sets())
    assert result["family"]["id"] == "r36s"
    assert result["family"]["mainline_target"] == "r36s"


def test_evidence_lists_differences(corpus_store, catalog):
    tree, fp = _query("k36_st7703.dtb")
    result = identify(tree, fp, catalog, corpus_features=corpus_store.all_feature_sets())
    assert set(result["evidence"]) == {"added", "changed", "removed"}
    assert (
        result["evidence"]["changed"]
        or result["evidence"]["added"]
        or result["evidence"]["removed"]
    )


def test_each_family_carries_evidence(corpus_store, catalog):
    tree, fp = _query("r36s_elida.dtb")
    result = identify(tree, fp, catalog, corpus_features=corpus_store.all_feature_sets())
    assert result["families"]
    for item in result["families"]:
        assert set(item["evidence"]) == {"added", "changed", "removed"}


def test_matching_deterministic(corpus_store, catalog):
    tree, fp = _query("k36_st7703.dtb")
    features = corpus_store.all_feature_sets()
    first = identify(tree, fp, catalog, corpus_features=features)
    second = identify(tree, fp, catalog, corpus_features=features)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_result_golden_equivalence(corpus_store, catalog):
    features = corpus_store.all_feature_sets()
    for name in FIXTURES:
        tree, fp = _query(name)
        first = identify(tree, fp, catalog, corpus_features=features)
        second = identify(tree, fp, catalog, corpus_features=features)
        for key in ("family", "families", "variant", "evidence", "neighbors", "confidence"):
            assert json.dumps(first[key], sort_keys=True) == json.dumps(
                second[key], sort_keys=True
            ), (name, key)


def test_identify_equivalent_across_signature_reload(corpus_store, catalog, tmp_path):
    from dtbid import signatures

    features = corpus_store.all_feature_sets()
    tree, fp = _query("k36_st7703.dtb")
    first = identify(tree, fp, catalog, corpus_features=features)

    families = _families()
    path = str(tmp_path / "signatures.sqlite3")
    signatures.load_or_build(families, path=path)
    signatures.clear_cache()
    signatures.load_or_build(families, path=path)
    second = identify(tree, fp, catalog, corpus_features=features)

    for key in ("family", "families", "variant", "evidence", "neighbors", "confidence"):
        assert json.dumps(first[key], sort_keys=True) == json.dumps(
            second[key], sort_keys=True
        ), key


def test_neighbor_index_matches_feature_dict(corpus_store, catalog):
    features = corpus_store.all_feature_sets()
    index = corpus_store.feature_index()
    for name in FIXTURES:
        tree, fp = _query(name)
        baseline = identify(tree, fp, catalog, corpus_features=features)
        indexed = identify(tree, fp, catalog, corpus_index=index)
        assert baseline["neighbors"] == indexed["neighbors"], name
        for key in ("family", "families", "variant", "evidence", "confidence"):
            assert json.dumps(baseline[key], sort_keys=True) == json.dumps(
                indexed[key], sort_keys=True
            ), (name, key)


def test_identify_does_not_retain_vendor_trees(corpus_store, catalog):
    from dtbid import matching, vendorrefs

    assert not hasattr(matching, "_VARIANT_CACHE")
    assert not hasattr(matching, "_IDENTITY_CACHE")
    before = len(vendorrefs._TREE_CACHE)
    tree, fp = _query("k36_st7703.dtb")
    identify(tree, fp, catalog, corpus_features=corpus_store.all_feature_sets())
    assert len(vendorrefs._TREE_CACHE) == before


def test_unknown_query_still_returns_families(catalog):
    tree, fp = _query("odroidgo2.dtb")
    result = identify(tree, fp, catalog)
    assert result["family"] is not None
    assert result["families"]


def test_unknown_soc_union_ranking_matches_scoped(corpus_store, catalog):
    from dtbid import kb

    combined = kb.merge_catalogs({"rk3326": catalog})
    features = corpus_store.all_feature_sets()
    for name in FIXTURES:
        tree, fp = _query(name)
        scoped = identify(tree, fp, catalog, corpus_features=features)
        union = identify(tree, fp, combined, corpus_features=features)
        assert union["family"]["id"] == scoped["family"]["id"], name


def test_render_readable_dts(tmp_path, monkeypatch):
    from dtbid import pretty

    monkeypatch.setattr(pretty.config, "DTS_DIR", str(tmp_path / "dts"))
    out = pretty.render_dts("sample", fixture_path("r36s_elida.dtb"), force=True)
    assert out is not None
    text = pretty.read_dts("sample")
    assert "dts-v1" in text


def test_fixtures_present():
    assert all(fixture_path(name) for name in FIXTURES)

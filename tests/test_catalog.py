from dtbid import config
from dtbid.catalog import build_catalog, load_catalog, parse_feedback_labels, save_catalog


def test_build_catalog_targets_and_sources(catalog):
    targets = catalog["mainline_targets"]
    assert len(targets) >= 15
    for target in targets:
        assert target["source_exists"], target["source"]
    assert catalog["stats"]["mainline_sources_found"] == len(targets)


def test_catalog_families(catalog):
    assert catalog["stats"]["families"] >= 2
    assert {"eeclone", "r36s"} <= set(catalog["family_ids"])


def test_community_labels_linked_and_counted(catalog):
    labels = catalog["community_labels"]
    assert catalog["stats"]["labeled_dtbs"] > 40
    # R36 Ultra appears in several feedback reports for one md5.
    entry = labels.get("1837a4e5ff70b6022cf2661d8c77477d")
    assert entry is not None
    assert any(name.lower().startswith("r36 ultra") for name in entry["names"])


def test_junk_labels_skipped(catalog):
    # This md5 only ever received junk names (asdf/sdfa/eqfwef).
    assert "c063209abc99cb31638daf66952af4db" not in catalog["community_labels"]
    assert catalog["stats"]["skipped_junk"] > 0


def test_feedback_labels_are_multiset():
    labels, stats = parse_feedback_labels()
    assert stats["reports"] > 100
    # At least one md5 carries more than one distinct name variant.
    assert any(len(counter) > 1 for counter in labels.values())


def test_catalog_round_trip(tmp_path):
    catalog = build_catalog()
    path = tmp_path / "catalog.json"
    save_catalog(catalog, str(path))
    loaded = load_catalog(str(path))
    assert loaded["stats"] == catalog["stats"]
    assert loaded["mainline_targets"] == catalog["mainline_targets"]


def test_catalog_build_reproducible():
    first = build_catalog()
    second = build_catalog()
    assert first == second
    assert first["stats"]["families"] >= 2


def test_catalog_assets_exist():
    assert config.profiles_file("rk3326")
    assert config.MAINLINE_DTS_DIR
    assert config.manifest_file("rk3326")

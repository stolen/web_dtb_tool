import json
import os

import pytest
from conftest import fixture_path

from dtbid import config
from dtbid.catalog import build_catalog, load_profiles
from dtbid.fingerprint import fingerprint_from_dtb_bytes
from dtbid.matching import identify
from dtbid.treecompare import parse_tree
from dtbid.vendor_cluster import propose_families
from dtbid.vendorrefs import (
    VendorRefError,
    family_devices,
    family_trees,
    load_manifest,
    resolve_device,
    validate_targets,
)


def _write(tmp_path, families):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"version": 1, "families": families}))
    return str(path)


def _manifest():
    return load_manifest(config.manifest_file("rk3326"))


def test_committed_manifest_loads():
    families = _manifest()
    assert {family["id"] for family in families} >= {"eeclone", "r36s"}
    _, profiles = load_profiles(config.profiles_file("rk3326"))
    validate_targets(families, [profile["id"] for profile in profiles])


def test_missing_fields_rejected(tmp_path):
    path = _write(tmp_path, [{"id": "x", "names": ["X"]}])
    with pytest.raises(VendorRefError):
        load_manifest(path)


def test_missing_reference_dtb_rejected(tmp_path):
    path = _write(
        tmp_path,
        [{"id": "x", "names": ["X"], "reference": "nope.dtb", "mainline_target": "r36s"}],
    )
    with pytest.raises(VendorRefError):
        load_manifest(path)


def test_empty_family_list_rejected(tmp_path):
    path = _write(tmp_path, [])
    with pytest.raises(VendorRefError):
        load_manifest(path)


def test_unknown_target_rejected():
    families = _manifest()
    bad = [dict(families[0], mainline_target="does-not-exist")]
    with pytest.raises(VendorRefError):
        validate_targets(bad, {"r36s", "eeclone"})


def test_loader_resolves_reference_and_variant_trees():
    family = next(f for f in _manifest() if f["id"] == "eeclone")
    reference, variants = family_trees(family)
    assert reference is not None
    assert variants
    assert all(tree is not None for _, tree in variants)


def test_family_devices_lead_with_reference_and_resolve_variants():
    family = next(f for f in _manifest() if f["id"] == "eeclone")
    devices = family_devices(family)
    assert devices[0]["key"] == "reference"
    assert devices[0]["is_reference"] is True
    assert devices[0]["path"] == family["reference"]
    keys = [device["key"] for device in devices]
    assert len(keys) == len(set(keys))
    assert resolve_device(family, "reference") == family["reference"]
    assert resolve_device(family, None) == family["reference"]
    variant = family["variants"][1]
    assert resolve_device(family, variant["md5"]) == variant["path"]
    assert resolve_device(family, "deadbeef") is None


def test_family_devices_have_distinct_display_names():
    for family in _manifest():
        devices = family_devices(family)
        labels = [device["display_name"] for device in devices]
        assert len(labels) == len(set(labels)), family["id"]
        assert all(label for label in labels)


def test_eeclone_reference_is_k36_stock_panel1():
    family = next(f for f in _manifest() if f["id"] == "eeclone")
    reference = family_devices(family)[0]
    assert reference["is_reference"] is True
    assert reference["display_name"] == "K36 Stock (Panel1)"
    assert reference["md5"] == "44a2d5ff435eadee4df36f1a4417ad45"


def _tree(name):
    with open(fixture_path(name), "rb") as handle:
        return parse_tree(handle.read())


def test_clustering_recovers_known_clusters():
    entries = [
        ("k36", _tree("k36_st7703.dtb")),
        ("mymini", _tree("mymini.dtb")),
        ("r36s", _tree("r36s_elida.dtb")),
        ("r36s_arkos", _tree("r36s_arkos.dtb")),
        ("odroid", _tree("odroidgo2.dtb")),
        ("r36ultra", _tree("r36ultra.dtb")),
    ]
    clusters = propose_families(entries, threshold=0.75)
    cluster_of = {}
    for index, cluster in enumerate(clusters):
        for member in cluster:
            cluster_of[member] = index
    assert cluster_of["k36"] == cluster_of["mymini"]
    assert cluster_of["r36s"] == cluster_of["r36s_arkos"]
    assert cluster_of["k36"] != cluster_of["r36s"]


def _identify(rel_path):
    with open(os.path.join(config.ROOT, rel_path), "rb") as handle:
        data = handle.read()
    return identify(parse_tree(data), fingerprint_from_dtb_bytes(data), build_catalog())


def _family_path(family_id):
    family = next(f for f in _manifest() if f["id"] == family_id)
    return os.path.relpath(family["reference"], config.ROOT)


def _path_of_md5(md5):
    for family in _manifest():
        for variant in family["variants"]:
            if variant["md5"] == md5:
                return os.path.relpath(variant["path"], config.ROOT)
    raise AssertionError(f"md5 not in manifest: {md5}")


def test_vendored_externals_match_their_family():
    cases = [
        (_family_path("r36s"), "r36s"),
        (_family_path("eeclone"), "eeclone"),
        (_path_of_md5("7adcdce431dedc7f9665c2fff50decc2"), "eeclone"),
        (_path_of_md5("9e344bdd0d8c3928fbdd5223393ab627"), "r36s"),
        (_family_path("xu10"), "xu10"),
    ]
    for rel_path, family_id in cases:
        result = _identify(rel_path)
        assert result["family"]["id"] == family_id, rel_path
        assert result["family"]["score"] >= config.FAMILY_COVERAGE_FLOOR, rel_path


def test_deviation_retrieval_picks_the_variant():
    with open(fixture_path("mymini.dtb"), "rb") as handle:
        data = handle.read()
    result = identify(
        parse_tree(data), fingerprint_from_dtb_bytes(data), build_catalog()
    )
    assert result["variant"] is not None
    assert result["variant"]["name"] == "MyMini"


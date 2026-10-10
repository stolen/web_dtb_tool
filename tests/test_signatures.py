import os

from conftest import fixture_path

from dtbid import signatures
from dtbid.dtbtree import feature_set, parse_tree
from dtbid.treecompare import (
    attribute_diff,
    attribute_diff_sets,
    deviation_names,
    deviation_set,
    identity_tokens,
    identity_tokens_from_features,
)


def _tree(path):
    with open(path, "rb") as handle:
        return parse_tree(handle.read())


def _family():
    reference = fixture_path("r36s_elida.dtb")
    variant_paths = [fixture_path("k36_st7703.dtb"), fixture_path("mymini.dtb")]
    return {
        "id": "t",
        "names": ["T"],
        "reference": reference,
        "variants": [
            {"path": path, "name": os.path.basename(path)} for path in variant_paths
        ],
    }


def test_signature_reconstruction_matches_trees():
    family = _family()
    signature = signatures.build_signatures([family])["t"]
    reference_tree = _tree(family["reference"])
    assert signature["reference_features"] == feature_set(reference_tree)
    assert signature["reference_identity"] == identity_tokens(reference_tree)

    query_tree = _tree(fixture_path("odroidgo2.dtb"))
    query_features = feature_set(query_tree)
    for variant in signature["variants"]:
        variant_tree = _tree(variant["path"])
        full = signatures.reconstruct_features(signature, variant)
        assert full == feature_set(variant_tree)
        assert identity_tokens_from_features(full) == identity_tokens(variant_tree)
        assert signatures.reconstruct_identity(signature, variant) == identity_tokens(
            variant_tree
        )
        assert deviation_names(
            signature["reference_features"], full
        ) == deviation_set(variant_tree, reference_tree)
        assert attribute_diff_sets(
            query_features, full
        ) == attribute_diff(query_tree, variant_tree)


def test_artifact_round_trip_and_invalidation(tmp_path):
    family = _family()
    built = signatures.build_signatures([family])
    path = str(tmp_path / "signatures.sqlite3")

    assert signatures.write_artifact(path, "key-1", built)
    loaded = signatures.read_artifact(path, "key-1")
    assert loaded is not None
    assert loaded["t"]["reference_features"] == built["t"]["reference_features"]
    assert len(loaded["t"]["variants"]) == len(built["t"]["variants"])
    assert loaded["t"]["variants"][0]["delta"] == built["t"]["variants"][0]["delta"]
    assert (
        loaded["t"]["variants"][0]["identity_delta"]
        == built["t"]["variants"][0]["identity_delta"]
    )
    assert loaded["t"]["reference_identity"] == built["t"]["reference_identity"]

    assert signatures.read_artifact(path, "key-2") is None
    assert signatures.read_artifact(str(tmp_path / "missing.sqlite3"), "key-1") is None


def test_artifact_round_trip_reconstructs_identity(tmp_path):
    family = _family()
    built = signatures.build_signatures([family])
    path = str(tmp_path / "signatures.sqlite3")
    assert signatures.write_artifact(path, "key-1", built)
    loaded = signatures.read_artifact(path, "key-1")
    rebuilt_variants = {v["path"]: v for v in built["t"]["variants"]}
    for variant in loaded["t"]["variants"]:
        fresh = rebuilt_variants[variant["path"]]
        assert signatures.reconstruct_identity(
            loaded["t"], variant
        ) == signatures.reconstruct_identity(built["t"], fresh)


def test_load_or_build_reuses_persisted_artifact(tmp_path, monkeypatch):
    families = [_family()]
    path = str(tmp_path / "signatures.sqlite3")
    first = signatures.load_or_build(families, path=path)
    signatures.clear_cache()

    def _boom(*args, **kwargs):
        raise AssertionError("signatures were rebuilt instead of loaded")

    monkeypatch.setattr(signatures, "build_signatures", _boom)
    loaded = signatures.load_or_build(families, path=path)

    assert set(loaded) == set(first)
    assert loaded["t"]["reference_features"] == first["t"]["reference_features"]
    assert loaded["t"]["reference_identity"] == first["t"]["reference_identity"]
    assert sorted(
        (variant["path"], variant["delta"]) for variant in loaded["t"]["variants"]
    ) == sorted(
        (variant["path"], variant["delta"]) for variant in first["t"]["variants"]
    )
    assert sorted(
        (variant["path"], variant["identity_delta"])
        for variant in loaded["t"]["variants"]
    ) == sorted(
        (variant["path"], variant["identity_delta"])
        for variant in first["t"]["variants"]
    )


def test_build_key_tracks_inputs(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    rules = tmp_path / "rk.yaml"
    manifest.write_text("a")
    rules.write_text("b")
    monkeypatch.setattr(signatures.config, "VENDOR_REFS_MANIFEST", str(manifest))
    monkeypatch.setattr(signatures.config, "RULES_FILE", str(rules))

    first = signatures.build_key([])
    assert first == signatures.build_key([])
    manifest.write_text("changed")
    assert signatures.build_key([]) != first


def test_cached_build_key_tracks_inputs(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    rules = tmp_path / "rk.yaml"
    manifest.write_text("a")
    rules.write_text("b")
    monkeypatch.setattr(signatures.config, "VENDOR_REFS_MANIFEST", str(manifest))
    monkeypatch.setattr(signatures.config, "RULES_FILE", str(rules))
    signatures.clear_cache()

    first = signatures.cached_build_key([])
    assert first == signatures.cached_build_key([])
    manifest.write_text("changed")
    assert signatures.cached_build_key([]) != first

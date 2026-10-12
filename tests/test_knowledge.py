"""Tests for the device-knowledge gate and runtime labels."""

import os

from dtbid import kb, knowledge
from dtbid.catalog import build_catalog, parse_feedback_labels

# A curated eeclone variant md5 recorded in the committed manifest.
CURATED_MD5 = "44a2d5ff435eadee4df36f1a4417ad45"


def _families():
    return kb.all_families()


def test_curated_md5s_include_manifest_entries():
    md5s = knowledge.curated_md5s(_families())
    assert CURATED_MD5 in md5s
    assert md5s


def test_known_unknown_and_label_only():
    families = _families()
    curated = knowledge.is_known(CURATED_MD5, catalog={}, families=families)
    assert curated
    assert not knowledge.is_known("0" * 32, catalog={}, families=families)
    catalog = {"community_labels": {"a" * 32: {"names": {"Foo": 1}}}}
    assert knowledge.is_known("a" * 32, catalog=catalog, families=families)
    assert not knowledge.is_known("f" * 32, catalog=catalog, families=families)


def test_parse_feedback_labels_reads_labels_dir(tmp_path):
    labels_dir = tmp_path / "labels"
    labels_dir.mkdir()
    (labels_dir / f"{'b' * 32}-1.0").write_text("dev: `Some Clone`\n")
    labels, _ = parse_feedback_labels(feedback_dir=str(tmp_path / "none"), labels_dir=str(labels_dir))
    assert "Some Clone" in labels["b" * 32]


def test_build_catalog_includes_runtime_label(tmp_path):
    labels_dir = tmp_path / "labels"
    labels_dir.mkdir()
    md5 = "c" * 32
    (labels_dir / f"{md5}-1.0").write_text("dev: `Runtime Device`\n")
    catalog = build_catalog(
        feedback_dir=str(tmp_path / "none"),
        user_dtbs_dir=str(tmp_path / "none"),
        labels_dir=str(labels_dir),
    )
    assert "Runtime Device" in catalog["community_labels"][md5]["names"]


def test_write_label_then_catalog_lists_it(tmp_path):
    labels_dir = tmp_path / "labels"
    path = knowledge.write_label("d" * 32, "Prompted Device", labels_dir=str(labels_dir))
    assert os.path.exists(path)
    catalog = build_catalog(
        feedback_dir=str(tmp_path / "none"),
        user_dtbs_dir=str(tmp_path / "none"),
        labels_dir=str(labels_dir),
    )
    assert "Prompted Device" in catalog["community_labels"]["d" * 32]["names"]


def test_write_label_uses_feedback_format(tmp_path):
    labels_dir = tmp_path / "labels"
    path = knowledge.write_label("e" * 32, "Prefix Check", labels_dir=str(labels_dir))
    assert os.path.basename(path).startswith("e" * 32)
    with open(path, encoding="utf-8") as handle:
        assert "dev:" in handle.read()

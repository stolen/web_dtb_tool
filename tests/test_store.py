import os

import pytest
from conftest import fixture_bytes

from dtbid.dtbtree import feature_set
from dtbid.fingerprint import InvalidDtb
from dtbid.store import Store, UploadTooLarge, decode_token_ids, encode_token_ids
from dtbid.treecompare import parse_tree


def make_store(tmp_path, **kwargs):
    return Store(
        db_path=str(tmp_path / "index.sqlite3"),
        dtb_dir=str(tmp_path / "dtbs"),
        **kwargs,
    )


def test_store_round_trip(tmp_path):
    store = make_store(tmp_path)
    data = fixture_bytes("r36s_elida.dtb")
    entry = store.store(data, "r36s_elida.dtb")
    assert entry["md5"] == Store.md5_of(data)
    assert entry["filename"] == "r36s_elida.dtb"
    assert entry["fingerprint"]["panel"]["controller"] == "elida,kd35t133"
    assert "features" not in entry
    assert store.load(entry["md5"]) == data
    assert store.get(entry["md5"])["md5"] == entry["md5"]
    store.close()


def test_token_blob_codec_round_trip():
    for ids in ([1], [1, 2, 3], [1, 2, 3, 128, 129, 16384, 1000000], list(range(1, 500))):
        assert decode_token_ids(encode_token_ids(ids)) == sorted(set(ids))
    assert decode_token_ids(b"") == []


def test_duplicate_upload_reuses_identity(tmp_path):
    store = make_store(tmp_path)
    data = fixture_bytes("k36_st7703.dtb")
    first = store.store(data, "a.dtb")
    second = store.store(data, "b.dtb")
    assert first["md5"] == second["md5"]
    assert store.count() == 1
    assert len(os.listdir(store.dtb_dir)) == 1
    store.close()


def test_invalid_upload_not_persisted(tmp_path):
    store = make_store(tmp_path)
    with pytest.raises(InvalidDtb):
        store.store(b"not a dtb at all", "junk.dtb")
    assert store.count() == 0
    assert os.listdir(store.dtb_dir) == []
    store.close()


def test_oversized_upload_not_persisted(tmp_path):
    store = make_store(tmp_path, max_upload_bytes=64)
    with pytest.raises(UploadTooLarge):
        store.store(fixture_bytes("r36s_elida.dtb"), "big.dtb")
    assert store.count() == 0
    assert os.listdir(store.dtb_dir) == []
    store.close()


def test_survives_restart(tmp_path):
    data = fixture_bytes("odroidgo2.dtb")
    store = make_store(tmp_path)
    entry = store.store(data, "odroidgo2.dtb")
    store.close()

    reopened = make_store(tmp_path)
    fetched = reopened.get(entry["md5"])
    assert fetched is not None
    assert fetched["filename"] == "odroidgo2.dtb"
    assert reopened.load(entry["md5"]) == data
    reopened.close()


def test_generation_bumps_only_on_new_store(tmp_path):
    store = make_store(tmp_path)
    assert store.generation == 0
    store.store(fixture_bytes("k36_st7703.dtb"), "a.dtb")
    assert store.generation == 1
    store.store(fixture_bytes("k36_st7703.dtb"), "a2.dtb")
    assert store.generation == 1
    store.close()


def test_feature_index_rebuilds_after_store(tmp_path):
    store = make_store(tmp_path)
    store.store(fixture_bytes("k36_st7703.dtb"), "a.dtb")
    assert len(store.feature_index()) == 1

    md5_b = store.md5_of(fixture_bytes("odroidgo2.dtb"))
    store.store(fixture_bytes("odroidgo2.dtb"), "b.dtb")
    rebuilt = store.feature_index()
    assert len(rebuilt) == 2

    query = feature_set(parse_tree(fixture_bytes("k36_st7703.dtb")))
    assert md5_b in {doc["md5"] for doc in rebuilt.neighbors(query, 5)}
    store.close()

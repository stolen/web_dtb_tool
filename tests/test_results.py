from dtbid import results


def _catalog():
    return {"version": 1, "stats": {}, "community_labels": {}}


def test_result_cache_round_trip(tmp_path):
    directory = str(tmp_path / "results")
    cache = results.ResultCache(directory)
    record = {
        "store_revision": 3,
        "result": {"family": {"id": "x"}},
        "query_features": ["a", "b"],
    }
    assert cache.save("m" * 32, "k1", record)
    loaded = cache.load("m" * 32, "k1")
    assert loaded["key"] == "k1"
    assert loaded["store_revision"] == 3
    assert loaded["result"] == record["result"]
    assert loaded["query_features"] == ["a", "b"]
    assert not (tmp_path / "results" / ("m" * 32 + ".json.tmp")).exists()


def test_result_cache_key_change_forces_miss(tmp_path):
    cache = results.ResultCache(str(tmp_path / "results"))
    cache.save("m" * 32, "k1", {"result": {}})
    assert cache.load("m" * 32, "k1") is not None
    assert cache.load("m" * 32, "k2") is None


def test_result_cache_malformed_file_ignored(tmp_path):
    directory = tmp_path / "results"
    directory.mkdir()
    (directory / ("m" * 32 + ".json")).write_text("{not json")
    cache = results.ResultCache(str(directory))
    assert cache.load("m" * 32, "k1") is None


def test_result_key_tracks_content():
    md5 = "m" * 32
    base = results.result_key(md5, _catalog(), "sig")
    assert base == results.result_key(md5, _catalog(), "sig")
    assert base != results.result_key("n" * 32, _catalog(), "sig")
    assert base != results.result_key(md5, {"version": 2}, "sig")
    assert base != results.result_key(md5, _catalog(), "sig2")

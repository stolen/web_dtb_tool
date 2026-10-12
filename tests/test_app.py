import io

from conftest import FIXTURES, fixture_bytes

from dtbid.app import create_app
from dtbid.store import Store


def make_client(tmp_path, catalog, load_corpus=True):
    store = Store(
        db_path=str(tmp_path / "index.sqlite3"),
        dtb_dir=str(tmp_path / "dtbs"),
    )
    if load_corpus:
        for name in FIXTURES:
            store.store(fixture_bytes(name), name)
    app = create_app(
        store=store, catalog=catalog, results_dir=str(tmp_path / "results")
    )
    app.config.update(TESTING=True)
    return app.test_client(), store


def test_index_shows_upload_and_disclosure(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'name="dtb"' in body
    assert "stored" in body.lower()
    store.close()


def test_index_upload_control_has_no_submit_button(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    body = client.get("/").get_data(as_text=True)
    assert 'id="dtb-input"' in body
    assert 'id="upload-filename"' in body
    assert "Identify device" not in body
    store.close()


def test_result_page_keeps_upload_control(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="dtb-input"' in body
    assert 'id="upload-filename"' in body
    store.close()


def test_result_has_collapsible_evidence_per_family(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    devices = body.count('<li class="device">')
    panels = body.count("DTS diff vs. this family")
    assert devices >= 1
    assert devices == panels
    assert '<details class="evidence" open' not in body
    store.close()


def test_web_paths_are_page_relative(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)

    index = client.get("/").get_data(as_text=True)
    assert 'href="static/style.css"' in index
    assert 'action="identify"' in index
    assert '"/static/' not in index

    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    result = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'href="../static/style.css"' in result
    assert 'href="../static/vendor/diff2html.min.css"' in result
    assert 'src="../static/vendor/diff.min.js"' in result
    assert f'data-json="../r/{md5}/dts.json"' in result
    assert '"/static/' not in result
    store.close()


def test_missing_file_is_reported(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    response = client.post("/identify", data={})
    assert response.status_code == 400
    assert "choose a DTB file" in response.get_data(as_text=True)
    store.close()


def test_invalid_file_is_reported(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    response = client.post(
        "/identify",
        data={"dtb": (io.BytesIO(b"not a dtb"), "junk.dtb")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "not a valid device tree blob" in body
    assert "Traceback" not in body
    store.close()


def test_valid_upload_reaches_result(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    response = client.post(
        "/identify",
        data={"dtb": (io.BytesIO(fixture_bytes("r36s_elida.dtb")), "r36s_elida.dtb")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    location = response.headers["Location"]
    assert location.startswith("r/")
    assert not location.startswith("/")

    page = client.get("/" + location)
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert "Game Console R" in body
    assert "DTS diff" in body
    assert "confidence" in body.lower()
    store.close()


def test_upload_name_is_carried_in_redirect(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    response = client.post(
        "/identify",
        data={"dtb": (io.BytesIO(fixture_bytes("r36s_elida.dtb")), "my_device.dtb")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    assert "name=my_device.dtb" in response.headers["Location"]
    store.close()


def test_result_shows_uploaded_name_from_query(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    known = store.get(md5)["filename"]
    body = client.get(f"/r/{md5}?name=my_device.dtb").get_data(as_text=True)
    assert "<bdi>my_device.dtb</bdi>" in body
    assert f"<bdi>{known}</bdi>" not in body
    store.close()


def test_result_falls_back_to_stored_name_without_query(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    known = store.get(md5)["filename"]
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert f"<bdi>{known}</bdi>" in body
    store.close()


def test_result_retrievable_without_reupload(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}")
    assert response.status_code == 200
    assert "Matched reference family" in response.get_data(as_text=True)
    store.close()


def test_unknown_result_is_404(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    assert client.get("/r/deadbeef").status_code == 404
    store.close()


def test_readable_dts_endpoint(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("r36s_elida.dtb"))
    response = client.get(f"/r/{md5}/dts")
    assert response.status_code == 200
    assert "dts-v1" in response.get_data(as_text=True)
    store.close()


def test_result_page_has_inline_dts_component(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="dts-view"' in body
    assert 'id="dts-toggle"' in body
    assert f"/r/{md5}/dts.json" in body
    store.close()


def test_readable_dts_json_reports_base(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}/dts.json")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["meta"]["base_id"] == "rk3326-bsp-5.10"
    assert '#include "rk3326.dtsi"' in payload["text"]
    assert 'class="t-directive"' in payload["html"]
    assert 'class="t-ref"' in payload["html"]
    store.close()


def test_diff_endpoint_returns_side_by_side_texts(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}/diff.json?family=rk3326:eeclone")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["left"]["path"]
    assert payload["left"]["text"]
    assert payload["right"]["label"]
    assert payload["right"]["text"]
    store.close()


def test_diff_endpoint_uses_uploaded_name_from_query(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}/diff.json?family=rk3326:eeclone&name=my_device.dtb")
    assert response.status_code == 200
    assert response.get_json()["right"]["label"] == "my_device.dtb"
    store.close()


def test_result_page_offers_device_choice_and_reference_downloads(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'class="diff-device"' in body
    assert "/family/rk3326:eeclone/dtb" in body
    assert "/family/rk3326:eeclone/dts" in body
    store.close()


def test_diff_endpoint_honours_selected_device(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    variant = "57ab952be0c0c6f13f9246ecf3a2aa5f"
    response = client.get(f"/r/{md5}/diff.json?family=rk3326:eeclone&device={variant}")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["left"]["path"] == f"{variant}__rf3536k4ka.dtb"
    assert payload["left"]["text"]
    store.close()


def test_diff_endpoint_unknown_device_is_404(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}/diff.json?family=rk3326:eeclone&device=deadbeef")
    assert response.status_code == 404
    store.close()


def test_family_reference_dtb_download(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    response = client.get("/family/rk3326:eeclone/dtb")
    assert response.status_code == 200
    assert "attachment" in response.headers.get("Content-Disposition", "")
    assert response.data[:4] == b"\xd0\x0d\xfe\xed"
    store.close()


def test_family_reference_dts_download(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    response = client.get("/family/rk3326:eeclone/dts")
    assert response.status_code == 200
    assert "dts-v1" in response.get_data(as_text=True)
    assert "attachment" in response.headers.get("Content-Disposition", "")
    store.close()


def test_family_download_unknown_family_and_device_are_404(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    assert client.get("/family/nope/dtb").status_code == 404
    assert client.get("/family/rk3326:eeclone/dtb?device=deadbeef").status_code == 404
    store.close()


def test_result_page_loads_diff2html_assets(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert "vendor/diff.min.js" in body
    assert "vendor/diff2html.min.js" in body
    assert "vendor/diff2html.min.css" in body
    store.close()


def test_diff_endpoint_unknown_family_is_404(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    assert client.get(f"/r/{md5}/diff.json?family=nope").status_code == 404
    store.close()


def test_repeated_result_is_served_from_cache(tmp_path, catalog, monkeypatch):
    import dtbid.app as app_module

    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.get(f"/r/{md5}")

    calls = {"n": 0}
    real = app_module.identify

    def counting(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(app_module, "identify", counting)
    response = client.get(f"/r/{md5}")
    assert response.status_code == 200
    assert calls["n"] == 0
    store.close()


def test_cached_result_matches_first_view(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    first = client.get(f"/r/{md5}").get_data()
    second = client.get(f"/r/{md5}").get_data()
    assert first == second
    store.close()


def test_comparison_control_groups_reference_and_variants(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert '<optgroup label="Reference">' in body
    assert '<optgroup label="Variants">' in body
    assert '<option value="reference" selected>' in body
    assert body.index('<optgroup label="Reference">') < body.index(
        '<optgroup label="Variants">'
    )
    store.close()


def test_result_cache_tracks_new_upload(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    query = fixture_bytes("k36_st7703.dtb")
    store.store(query, "query.dtb")
    md5 = store.md5_of(query)
    first = client.get(f"/r/{md5}").get_data(as_text=True)

    odroid = fixture_bytes("odroidgo2.dtb")
    odroid_md5 = store.md5_of(odroid)
    labelled = (catalog["community_labels"].get(odroid_md5) or {}).get("dtb")
    marker = labelled or odroid_md5
    assert marker not in first

    store.store(odroid, "odroid.dtb")
    second = client.get(f"/r/{md5}").get_data(as_text=True)
    assert marker in second
    store.close()


def _answer_block(body):
    import re

    match = re.search(r'<div class="answer">(.*?)</div>', body, re.S)
    return match.group(1) if match else None


def test_new_upload_keeps_cached_identity(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    query = fixture_bytes("k36_st7703.dtb")
    store.store(query, "query.dtb")
    md5 = store.md5_of(query)
    first = client.get(f"/r/{md5}").get_data(as_text=True)

    store.store(fixture_bytes("odroidgo2.dtb"), "odroid.dtb")
    second = client.get(f"/r/{md5}").get_data(as_text=True)

    assert _answer_block(first)
    assert _answer_block(first) == _answer_block(second)
    store.close()


def test_repeated_view_skips_neighbor_recompute(tmp_path, catalog, monkeypatch):
    import dtbid.app as app_module

    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.get(f"/r/{md5}")

    calls = {"n": 0}
    real = app_module.neighbors

    def counting(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(app_module, "neighbors", counting)
    response = client.get(f"/r/{md5}")
    assert response.status_code == 200
    assert calls["n"] == 0
    store.close()


def test_catalog_change_forces_recompute(tmp_path, catalog, monkeypatch):
    import dtbid.app as app_module

    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.get(f"/r/{md5}")

    changed = dict(catalog)
    changed["stats"] = dict(catalog.get("stats", {}), families=999)
    changed_app = app_module.create_app(
        store=store, catalog=changed, results_dir=str(tmp_path / "results")
    )
    calls = {"n": 0}
    real = app_module.identify

    def counting(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(app_module, "identify", counting)
    changed_app.test_client().get(f"/r/{md5}")
    assert calls["n"] >= 1
    store.close()


def test_cached_and_fresh_identity_agree(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    cached = client.get(f"/r/{md5}").get_data(as_text=True)

    import shutil

    shutil.rmtree(tmp_path / "results")
    fresh = client.get(f"/r/{md5}").get_data(as_text=True)
    assert cached == fresh


def test_result_served_from_disk_cache_after_restart(tmp_path, catalog, monkeypatch):
    import dtbid.app as app_module

    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    first = client.get(f"/r/{md5}").get_data()
    store.close()

    reopened = Store(
        db_path=str(tmp_path / "index.sqlite3"), dtb_dir=str(tmp_path / "dtbs")
    )
    app = app_module.create_app(
        store=reopened, catalog=catalog, results_dir=str(tmp_path / "results")
    )
    calls = {"n": 0}
    real = app_module.identify

    def counting(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(app_module, "identify", counting)
    second = app.test_client().get(f"/r/{md5}").get_data()
    assert calls["n"] == 0
    assert first == second
    reopened.close()

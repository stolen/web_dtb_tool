"""Route-level tests for overlay generation, sessions, logging, and labels."""

import io
import logging
import re

from conftest import FIXTURES, fixture_bytes

import dtbid.app as app_module
from dtbid import config
from dtbid.app import create_app
from dtbid.catalog import build_catalog
from dtbid.store import Store
from dtbid.vendorrefs import load_manifest

KNOWN = "mymini.dtb"  # curated manifest md5
UNKNOWN = "r36s_arkos.dtb"  # not curated and carries no community label
SESSION = "a" * 32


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


def _upload(client, name):
    return client.post(
        "/identify",
        data={"dtb": (io.BytesIO(fixture_bytes(name)), name)},
        content_type="multipart/form-data",
    )


def test_session_cookie_set_and_regenerated(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    first = _upload(client, "r36s_elida.dtb")
    second = _upload(client, "k36_st7703.dtb")
    first_cookie = first.headers.get("Set-Cookie", "")
    second_cookie = second.headers.get("Set-Cookie", "")
    assert "dtbid_session=" in first_cookie
    assert "dtbid_session=" in second_cookie
    assert first_cookie != second_cookie
    store.close()


def test_overlay_requires_session(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    response = client.get(f"/r/{md5}/overlay.dtbo?features=display")
    assert response.status_code == 403
    store.close()


def test_overlay_download(tmp_path, catalog, monkeypatch):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.set_cookie("dtbid_session", SESSION)
    response = client.get(f"/r/{md5}/overlay.dtbo?features=display,gamepad&opts=HPi")
    assert response.status_code == 200
    assert response.data[:4] == b"\xd0\x0d\xfe\xed"
    assert "mipi-panel.dtbo" in response.headers.get("Content-Disposition", "")
    store.close()


def test_overlay_empty_features_rejected(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.set_cookie("dtbid_session", SESSION)
    response = client.get(f"/r/{md5}/overlay.dtbo?features=")
    assert response.status_code == 400
    store.close()


def test_overlay_unparseable_dtb_reports_failure(tmp_path, catalog, monkeypatch):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.get(f"/r/{md5}")  # populate the identification cache
    with open(store._blob_path(md5), "wb") as handle:
        handle.write(b"not a dtb")
    client.set_cookie("dtbid_session", SESSION)
    response = client.get(f"/r/{md5}/overlay.dtbo?features=display")
    assert response.status_code == 422
    store.close()


def test_overlay_generation_is_logged(tmp_path, catalog, monkeypatch, caplog):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.set_cookie("dtbid_session", SESSION)
    with caplog.at_level(logging.INFO, logger="dtbid.app"):
        client.get(f"/r/{md5}/overlay.dtbo?features=display&opts=HPi")
    lines = [record.getMessage() for record in caplog.records if "dtbo session=" in record.getMessage()]
    assert lines
    assert f"session={SESSION}" in lines[-1]
    assert f"md5={md5}" in lines[-1]
    assert "features=display" in lines[-1]
    assert "opts=HPi" in lines[-1]
    assert "result=ok" in lines[-1]
    store.close()


def test_last_option_set_per_session_recoverable(tmp_path, catalog, monkeypatch, caplog):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.set_cookie("dtbid_session", SESSION)
    with caplog.at_level(logging.INFO, logger="dtbid.app"):
        client.get(f"/r/{md5}/overlay.dtbo?features=display&opts=DR90")
        client.get(f"/r/{md5}/overlay.dtbo?features=display,gamepad&opts=LSi")
    lines = [record.getMessage() for record in caplog.records if "dtbo session=" in record.getMessage()]
    assert "opts=LSi" in lines[-1]
    assert "features=display,gamepad" in lines[-1]
    store.close()


def test_overlay_is_cached(tmp_path, catalog, monkeypatch, caplog):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    client.set_cookie("dtbid_session", SESSION)
    url = f"/r/{md5}/overlay.dtbo?features=display"
    first = client.get(url).data
    with caplog.at_level(logging.INFO, logger="dtbid.app"):
        second = client.get(url).data
    assert first == second
    lines = [record.getMessage() for record in caplog.records if "dtbo session=" in record.getMessage()]
    assert "cached=True" in lines[-1]
    store.close()


def test_label_route_persists_feedback_format(tmp_path, catalog, monkeypatch):
    labels_dir = tmp_path / "labels"
    monkeypatch.setattr(app_module.config, "LABELS_DIR", str(labels_dir))
    client, store = make_client(tmp_path, catalog)
    store.store(fixture_bytes(UNKNOWN), UNKNOWN)
    md5 = store.md5_of(fixture_bytes(UNKNOWN))
    response = client.post(f"/r/{md5}/label", data={"device": "ArkOS Clone"})
    assert response.status_code == 200
    assert response.get_json()["name"] == "ArkOS Clone"
    built = build_catalog(
        feedback_dir=str(tmp_path / "none"),
        user_dtbs_dir=str(tmp_path / "none"),
        labels_dir=str(labels_dir),
    )
    assert "ArkOS Clone" in built["community_labels"][md5]["names"]
    store.close()


def test_label_route_requires_name(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    store.store(fixture_bytes(UNKNOWN), UNKNOWN)
    md5 = store.md5_of(fixture_bytes(UNKNOWN))
    response = client.post(f"/r/{md5}/label", data={})
    assert response.status_code == 400
    store.close()


def _store_reference(store, family_id):
    family = next(
        f for f in load_manifest(config.manifest_file("rk3326")) if f["id"] == family_id
    )
    with open(family["reference"], "rb") as handle:
        data = handle.read()
    store.store(data, f"{family_id}.dtb")
    return Store.md5_of(data)


def test_known_result_shows_panel_with_family_defaults(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "eeclone")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="overlay-panel"' in body
    assert 'id="overlay-prompt"' not in body
    for feature in ("display", "gamepad", "sound", "keys"):
        assert re.search(rf'value="{feature}"\s+checked', body), feature


def test_r36s_result_defaults_to_display_only(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "r36s")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert re.search(r'value="display"\s+checked', body)
    assert not re.search(r'value="gamepad"\s+checked', body)


def test_unknown_result_shows_prompt(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    store.store(fixture_bytes(UNKNOWN), UNKNOWN)
    md5 = store.md5_of(fixture_bytes(UNKNOWN))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="overlay-prompt"' in body
    assert 'id="overlay-panel"' not in body


def test_naming_unknown_device_unlocks_panel(tmp_path, catalog, monkeypatch):
    labels_dir = tmp_path / "labels"
    monkeypatch.setattr(app_module.config, "LABELS_DIR", str(labels_dir))
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    store.store(fixture_bytes(UNKNOWN), UNKNOWN)
    md5 = store.md5_of(fixture_bytes(UNKNOWN))
    assert 'id="overlay-prompt"' in client.get(f"/r/{md5}").get_data(as_text=True)
    client.post(f"/r/{md5}/label", data={"device": "ArkOS Clone"})
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="overlay-panel"' in body
    assert 'id="overlay-prompt"' not in body


def test_result_page_embeds_overlay_controls(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert f"/r/{md5}/overlay.dtbo" in body
    assert f"/r/{md5}/label" in body
    assert "Speaker works only when headphones are plugged" in body
    assert 'id="overlay-error"' in body
    assert "Enable at least one feature." in body
    assert 'id="overlay-tuning"' in body
    assert "features=" in body and "&opts=" in body
    assert 'selectedFeatures().join(",")' in body
    assert 'flags.join(",")' in body
    assert "encodeURIComponent(selectedFeatures" not in body
    assert "encodeURIComponent(flags" not in body


def test_symptoms_are_checkboxes_with_options(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'type="checkbox" class="overlay-symptom"' in body
    assert 'class="overlay-symptom-option"' in body
    for flag in ("DR90", "DR180", "DR270"):
        assert f'value="{flag}"' in body
    assert "Image is rotated or flipped" in body


def test_joystick_and_axis_symptoms_render_options(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert "Joysticks are completely broken" in body
    assert "Single joystick" in body and "K36 joysticks" in body
    assert "Some joystick axis inverted" in body
    for label in ("Left Horizontal", "Left Vertical", "Right Horizontal", "Right Vertical"):
        assert label in body
    for flag in ("JPmm", "JPk36", "LSxi", "LSyi", "RSxi", "RSyi"):
        assert f'value="{flag}"' in body


def test_symptom_selection_does_not_generate(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    start = body.rindex('.overlay-symptom")).forEach')
    end = body.index("featureBoxes().forEach(function (box) {", start)
    handler = body[start:end]
    assert "updateTuning();" in handler
    assert "generate()" not in handler


def test_generate_control_is_below_symptom_list(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog)
    md5 = store.md5_of(fixture_bytes("k36_st7703.dtb"))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert body.index('id="overlay-symptom-list"') < body.index('id="overlay-generate"')
    assert body.index('id="overlay-issues"') < body.index('id="overlay-generate"')


def test_install_guide_present_and_collapsed_on_known_result(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "eeclone")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="install-guide-toggle"' in body
    assert 'id="install-guide"' in body
    assert re.search(r'id="install-guide"[^>]*\bhidden\b', body)
    assert 'aria-expanded="false"' in body
    store.close()


def test_install_guide_absent_without_overlay_panel(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    store.store(fixture_bytes(UNKNOWN), UNKNOWN)
    md5 = store.md5_of(fixture_bytes(UNKNOWN))
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert 'id="overlay-prompt"' in body
    assert 'id="install-guide"' not in body
    assert 'id="install-guide-toggle"' not in body
    store.close()


def test_install_guide_discloses_methods_and_ssh_credentials(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "eeclone")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert "My computer can't read the card / has no SD slot" in body
    assert "Advanced: USB Ethernet + SSH" in body
    assert "Still not working?" in body
    assert "mount -o remount,rw /flash" in body
    assert "user <code>root</code>, password <code>rocknix</code>" in body
    store.close()


def test_install_guide_toggle_bound_outside_symptom_handler(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "eeclone")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    bind = body.index('var guideToggle = document.getElementById("install-guide-toggle")')
    symptom_wiring = body.index("featureBoxes().forEach(function (box) {")
    assert bind > symptom_wiring
    store.close()


def test_install_guide_states_exact_destination_and_tree(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    md5 = _store_reference(store, "eeclone")
    body = client.get(f"/r/{md5}").get_data(as_text=True)
    assert "overlays/mipi-panel.dtbo" in body
    assert "loads only" in body
    assert "ROCKNIX/" in body
    assert "the drive you open" in body
    assert "create it if missing" in body
    assert "the file you downloaded" in body
    store.close()


def test_install_guide_wiki_link_by_family(tmp_path, catalog):
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    r36s_md5 = _store_reference(store, "r36s")
    ee_md5 = _store_reference(store, "eeclone")
    xu10_md5 = _store_reference(store, "xu10")
    r36s_body = client.get(f"/r/{r36s_md5}").get_data(as_text=True)
    ee_body = client.get(f"/r/{ee_md5}").get_data(as_text=True)
    xu10_body = client.get(f"/r/{xu10_md5}").get_data(as_text=True)
    assert "game-console-r35s-r36s" in r36s_body
    assert "EE-clones" in ee_body
    assert "game-console-r35s-r36s" not in ee_body
    assert "https://rocknix.org/play/install/" in xu10_body
    store.close()


def test_frequency_features_only_for_listed_families(tmp_path, catalog, monkeypatch):
    monkeypatch.setattr(app_module.config, "OVERLAY_CACHE_DIR", str(tmp_path / "overlays"))
    client, store = make_client(tmp_path, catalog, load_corpus=False)
    client.set_cookie("dtbid_session", SESSION)
    for family_id, status in (("eeclone", 200), ("r36s", 400)):
        md5 = _store_reference(store, family_id)
        body = client.get(f"/r/{md5}").get_data(as_text=True)
        assert ('value="gpu"' in body) == (status == 200)
        assert not re.search(r'value="(gpu|cpu)"\s+checked', body)
        response = client.get(f"/r/{md5}/overlay.dtbo?features=display,gpu,cpu")
        assert response.status_code == status
    store.close()

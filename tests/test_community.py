import hashlib

from conftest import fixture_bytes

from dtbid.community import clean_filename, import_corpus, suggest_families
from dtbid.store import Store


def test_clean_filename_strips_stacked_md5():
    md5 = "a" * 32
    assert (
        clean_filename(f"{md5}-EMUELEC_rk3326-evb-lp3-v12-linux.dtb")
        == "EMUELEC_rk3326-evb-lp3-v12-linux.dtb"
    )
    assert (
        clean_filename(f"{md5}-{md5}_-_rf3536k4ka_panel2.dtb")
        == "rf3536k4ka_panel2.dtb"
    )
    assert clean_filename("reference-K36.dtb") == "reference-K36.dtb"


def test_import_corpus_cleans_names_and_dedups(tmp_path):
    source = tmp_path / "user_dtbs"
    source.mkdir()
    data = fixture_bytes("r36s_elida.dtb")
    md5 = hashlib.md5(data).hexdigest()
    (source / f"{md5}-rk3326-r36s-linux.dtb").write_bytes(data)
    (source / f"{md5}-{md5}_-_rk3326-r36s-linux.dtb").write_bytes(data)

    store = Store(
        db_path=str(tmp_path / "index.sqlite3"),
        dtb_dir=str(tmp_path / "dtbs"),
    )
    stats = import_corpus(store, str(source))
    assert stats["scanned"] == 2
    assert stats["imported"] == 1
    assert stats["duplicate"] == 1
    assert store.get(md5)["filename"] == "rk3326-r36s-linux.dtb"


def test_suggest_families_reports_known_curated(corpus_store, catalog):
    from dtbid import kb

    report = suggest_families(
        corpus_store,
        families_by_soc={"rk3326": kb.families("rk3326")},
        catalogs={"rk3326": catalog},
    )
    assert set(report) >= {"stored", "covered", "uncovered", "proposals"}
    assert report["stored"] == len(corpus_store.all_feature_sets())
    assert isinstance(report["proposals"], list)
    assert report["covered"] + report["uncovered"] <= report["stored"]

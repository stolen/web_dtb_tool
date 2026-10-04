import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dtbid.catalog import build_catalog  # noqa: E402
from dtbid.fingerprint import fingerprint_from_dtb_bytes  # noqa: E402
from dtbid.store import Store  # noqa: E402

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

FIXTURES = [
    "r36s_elida.dtb",
    "k36_st7703.dtb",
    "k36_simple.dtb",
    "odroidgo2.dtb",
    "mymini.dtb",
    "r36ultra.dtb",
]


def fixture_path(name):
    return os.path.join(FIXTURE_DIR, name)


def fixture_bytes(name):
    with open(fixture_path(name), "rb") as handle:
        return handle.read()


@pytest.fixture(scope="session")
def catalog():
    return build_catalog()


@pytest.fixture
def corpus_store(tmp_path):
    store = Store(
        db_path=str(tmp_path / "index.sqlite3"),
        dtb_dir=str(tmp_path / "dtbs"),
    )
    for name in FIXTURES:
        store.store(fixture_bytes(name), name)
    yield store
    store.close()


@pytest.fixture
def fingerprints():
    return {name: fingerprint_from_dtb_bytes(fixture_bytes(name)) for name in FIXTURES}

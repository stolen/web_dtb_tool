import importlib

from dtbid import config


def test_matching_thresholds_are_env_overridable(monkeypatch):
    monkeypatch.setenv("DTBID_FAMILY_COVERAGE_FLOOR", "0.42")
    monkeypatch.setenv("DTBID_FAMILY_PREFILTER_SIZE", "5")
    monkeypatch.setenv("DTBID_DEVIATION_CANDIDATE_LIMIT", "3")
    monkeypatch.setenv("DTBID_HIGH_SCORE", "0.9")
    try:
        importlib.reload(config)
        assert config.FAMILY_COVERAGE_FLOOR == 0.42
        assert config.FAMILY_PREFILTER_SIZE == 5
        assert config.DEVIATION_CANDIDATE_LIMIT == 3
        assert config.HIGH_SCORE == 0.9
    finally:
        monkeypatch.delenv("DTBID_FAMILY_COVERAGE_FLOOR")
        monkeypatch.delenv("DTBID_FAMILY_PREFILTER_SIZE")
        monkeypatch.delenv("DTBID_DEVIATION_CANDIDATE_LIMIT")
        monkeypatch.delenv("DTBID_HIGH_SCORE")
        importlib.reload(config)

"""Central configuration: paths and tuning values.

All paths are configurable through environment variables so the service can run
against a different checkout or a different rule set without code changes.
"""

import os

# Repository root (parent of the ``dtbid`` package).
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _path(env_name, default):
    return os.path.abspath(os.environ.get(env_name, default))


# Dereferencing rules, absorbed from the sibling dtspretty project.
RULES_FILE = _path("DTBID_RULES_FILE", os.path.join(ROOT, "dtbid", "dts", "rules", "rk.yaml"))

# In-repo inputs.
USER_DTBS_DIR = _path("DTBID_USER_DTBS", os.path.join(ROOT, "user_dtbs"))
FEEDBACK_DIR = _path("DTBID_FEEDBACK", os.path.join(ROOT, "dtb_feedback"))
MAINLINE_DTS_DIR = _path(
    "DTBID_MAINLINE_DTS",
    os.path.join(ROOT, "rocknix-devices", "RK3326", "linux", "dts", "rockchip"),
)

# Generated catalog and reference data, organized per SoC.
DATA_DIR = _path("DTBID_DATA", os.path.join(ROOT, "data"))
VENDOR_REFS_DIR = _path("DTBID_VENDOR_REFS", os.path.join(DATA_DIR, "vendor_refs"))
PROFILES_DIR = _path("DTBID_PROFILES", os.path.join(DATA_DIR, "profiles"))
CATALOGS_DIR = _path("DTBID_CATALOGS", os.path.join(DATA_DIR, "catalogs"))
BASES_DIR = _path("DTBID_BASES", os.path.join(DATA_DIR, "bases"))
OVERLAY_DEFAULTS_FILE = _path(
    "DTBID_OVERLAY_DEFAULTS", os.path.join(DATA_DIR, "overlay_defaults.yaml")
)
# Committed SoC-group membership (sibling SoCs sharing one knowledge unit).
SOC_GROUPS_FILE = _path(
    "DTBID_SOC_GROUPS", os.path.join(DATA_DIR, "soc_groups.yaml")
)


def soc_groups_file():
    """Committed SoC-group membership file."""
    return SOC_GROUPS_FILE


def vendor_refs_dir(soc):
    """Per-SoC curated knowledge directory."""
    return os.path.join(VENDOR_REFS_DIR, soc)


def curated_file(soc):
    """Per-SoC curated inventory file."""
    return os.path.join(vendor_refs_dir(soc), "curated.json")


def families_file(soc):
    """Per-SoC family seed file."""
    return os.path.join(vendor_refs_dir(soc), "families.yaml")


def manifest_file(soc):
    """Per-SoC generated reference manifest."""
    return os.path.join(vendor_refs_dir(soc), "manifest.json")


def report_file(soc):
    """Per-SoC construction report."""
    return os.path.join(vendor_refs_dir(soc), "construction_report.json")


def profiles_file(soc):
    """Per-SoC mainline profile file."""
    return os.path.join(PROFILES_DIR, f"{soc}.yaml")


def catalog_file(soc):
    """Per-SoC generated catalog."""
    return os.path.join(CATALOGS_DIR, f"{soc}.json")


def bases_dir(soc):
    """Per-SoC reference-base directory."""
    return os.path.join(BASES_DIR, soc)


def bases_manifest(soc):
    """Per-SoC reference-base manifest."""
    return os.path.join(bases_dir(soc), "manifest.json")

# Runtime storage (uploads, fingerprints, rendered dts, index).
VAR_DIR = _path("DTBID_VAR", os.path.join(ROOT, "var"))
DTB_DIR = os.path.join(VAR_DIR, "dtbs")
DTS_DIR = os.path.join(VAR_DIR, "dts")
INDEX_DB = os.path.join(VAR_DIR, "index.sqlite3")
# Runtime device labels written by the unknown-DTB prompt (feedback format).
LABELS_DIR = _path("DTBID_LABELS", os.path.join(VAR_DIR, "labels"))
# Generated overlay cache, keyed by md5 plus normalized options.
OVERLAY_CACHE_DIR = _path("DTBID_OVERLAY_CACHE", os.path.join(VAR_DIR, "overlays"))
# Persisted compact vendor-variant signatures (reference feature sets plus a
# feature delta per variant), reused across restarts. One artifact per SoC.
SIGNATURES_DIR = _path("DTBID_SIGNATURES", os.path.join(VAR_DIR, "signatures"))


def signatures_file(soc):
    """Per-SoC persisted signature artifact."""
    return os.path.join(SIGNATURES_DIR, f"{soc}.sqlite3")

# Bump when the canonical feature-set / identity / deviation logic changes, so a
# persisted signature artifact built by older code is rebuilt.
SIGNATURES_VERSION = 3

# Persisted identification results (store-invariant identity part), unbounded and
# restart-proof.  Bump RESULT_VERSION when the identity computation changes.
RESULTS_DIR = _path("DTBID_RESULTS", os.path.join(VAR_DIR, "results"))
RESULT_VERSION = 2

# A DTBs are ~100K; 512K is a generous ceiling.
MAX_UPLOAD_BYTES = int(os.environ.get("DTBID_MAX_UPLOAD_BYTES", 512 * 1024))

# Similarity tuning.  See design.md - weights are refined after the first build.
FEATURE_WEIGHTS = {
    "panel.controller": 5.0,
    "panel.reset.controller": 3.0,
    "panel.reset.pin": 4.0,
    "panel.reset.polarity": 2.0,
    "panel.lanes": 4.0,
    "panel.format": 1.0,
    "panel.init_seq.hash": 3.0,
    "panel.timings.clock_frequency": 2.0,
    "panel.timings.hactive": 3.0,
    "panel.timings.vactive": 3.0,
    "joypad.family": 4.0,
    "joypad.driver": 1.0,
    "joypad.node": 0.5,
    "joypad.amux_count": 2.0,
    "joypad.adc_channels": 1.0,
    "joypad.invert_absx": 1.0,
    "joypad.invert_absy": 1.0,
    "keys.adc_keys": 3.0,
    "keys.gpio_keys_vol": 3.0,
    "audio.codec": 2.0,
    "audio.amp.present": 3.0,
    "audio.hp_det.present": 2.0,
    "wireless.chip": 2.0,
    "memory.size_bytes": 2.0,
    "root.compatible": 0.5,
    "root.model": 0.5,
}

# Confidence thresholds.
HIGH_SCORE = float(os.environ.get("DTBID_HIGH_SCORE", "0.80"))
HIGH_MARGIN = float(os.environ.get("DTBID_HIGH_MARGIN", "0.05"))
MEDIUM_SCORE = float(os.environ.get("DTBID_MEDIUM_SCORE", "0.50"))

# Vendor reference matching (see design.md).
# Number of coarse-prefilter families carried into structural confirmation.
FAMILY_PREFILTER_SIZE = int(os.environ.get("DTBID_FAMILY_PREFILTER_SIZE", "3"))
# Minimum structural coverage for a family to be confirmed as the match.
FAMILY_COVERAGE_FLOOR = float(os.environ.get("DTBID_FAMILY_COVERAGE_FLOOR", "0.65"))
# Maximum deviation-set candidates re-ranked with the precise full-tree score.
DEVIATION_CANDIDATE_LIMIT = int(os.environ.get("DTBID_DEVIATION_CANDIDATE_LIMIT", "10"))

# Minimum canonical node/property coverage for a reference base to be selected.
# Below this the DTS is rendered flat, without an #include.
BASE_MATCH_FLOOR = float(os.environ.get("DTBID_BASE_MATCH_FLOOR", "0.5"))
# Within one SoC group, a base whose member SoC matches the query's detected SoC
# wins over a higher-coverage sibling whenever the leader's margin is below this;
# a wider margin lets a mislabeled board select its true SoC's base.
BASE_GROUP_SOC_MARGIN = float(os.environ.get("DTBID_BASE_GROUP_SOC_MARGIN", "0.01"))

# Identity metric (see design.md).  Features that describe a configuration
# variant rather than the board itself are down-weighted or ignored so that
# curated lists collapse into fewer, board-level families.
# Weight of button/joystick, storage (eMMC/SD), and wireless features.
IDENTITY_LOW_WEIGHT = float(os.environ.get("DTBID_IDENTITY_LOW_WEIGHT", "0.15"))
# Regulator voltages are bucketed at this granularity (microvolts); 1.8V vs
# 1.95V land in one bucket while 1.8V vs 3.0V do not.
REGULATOR_VOLTAGE_BUCKET_UV = int(
    os.environ.get("DTBID_REGULATOR_VOLTAGE_BUCKET_UV", "500000")
)
# Curated families whose reference identity similarity reaches this threshold
# are merged into one family.
FAMILY_MERGE_THRESHOLD = float(os.environ.get("DTBID_FAMILY_MERGE_THRESHOLD", "0.97"))
# Seeded family construction (see families.yaml): a curated DTB joins the
# declared family whose nearest reference reaches this identity similarity;
# below it the DTB is a candidate for a new family.
FAMILY_ASSIGN_FLOOR = float(os.environ.get("DTBID_FAMILY_ASSIGN_FLOOR", "0.85"))
# Far-pool DTBs are clustered at this feature similarity to form new families.
FAMILY_CLUSTER_FLOOR = float(os.environ.get("DTBID_FAMILY_CLUSTER_FLOOR", "0.90"))

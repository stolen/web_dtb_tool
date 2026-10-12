"""Reference catalog: vendor reference families + community name vocabulary.

The catalog has two tiers (see design.md):

* ``families`` - curated vendor reference families from the committed manifest
  (``data/vendor_refs/``).  Each family maps to an actionable mainline target.
* ``community_labels`` - a per-DTB multiset of device names harvested from
  ``dtb_feedback``.  Descriptive only, never ground truth.
"""

import json
import os
import re
from collections import Counter

from . import config
from .community import clean_filename
from .vendorrefs import load_manifest, validate_targets

_FEEDBACK_NAME_RE = re.compile(r"^\s*([0-9a-f]{32})-", re.IGNORECASE)
_MD5_DTB_RE = re.compile(r"^([0-9a-f]{32})-(.*)$", re.IGNORECASE)
_JUNK_LABELS = {"asdf", "sdfa", "eqfwef", "barney dtb", "none", "null", "n/a", "?", "unknown"}


def clean_label(value):
    """Strip decoration from a feedback-provided device name."""
    if value is None:
        return None
    text = value.strip().strip("`").strip('"').strip("'").strip()
    return text or None


def is_junk_label(label):
    if not label:
        return True
    lowered = label.lower()
    if lowered in _JUNK_LABELS:
        return True
    return not any(ch.isalpha() for ch in label)


def _extract_device_name(text):
    for line in text.splitlines():
        match = re.match(r"^\s*dev:\s*(.*?)\s*$", line)
        if not match:
            match = re.match(r"^\s*device:\s*(.*?)\s*$", line)
        if match:
            return clean_label(match.group(1))
    return None


def parse_feedback_labels(feedback_dir=None, labels_dir=None):
    """Return (labels_by_md5, stats).

    ``labels_by_md5`` maps md5 -> Counter(name -> occurrences).  Junk and empty
    labels are skipped and counted in stats so the build never fails on them.
    Both the committed ``dtb_feedback`` corpus and the runtime label directory
    are read, in the same report format.
    """
    directories = [feedback_dir or config.FEEDBACK_DIR]
    labels_dir = config.LABELS_DIR if labels_dir is None else labels_dir
    if labels_dir:
        directories.append(labels_dir)
    labels = {}
    stats = {"reports": 0, "labeled_reports": 0, "skipped_reports": 0, "skipped_junk": 0}
    for directory in directories:
        if not os.path.isdir(directory):
            continue
        for filename in sorted(os.listdir(directory)):
            match = _FEEDBACK_NAME_RE.match(filename)
            if not match:
                continue
            stats["reports"] += 1
            md5 = match.group(1).lower()
            path = os.path.join(directory, filename)
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    name = _extract_device_name(handle.read())
            except OSError:
                name = None
            if name is None:
                stats["skipped_reports"] += 1
                continue
            if is_junk_label(name):
                stats["skipped_junk"] += 1
                continue
            labels.setdefault(md5, Counter())[name] += 1
            stats["labeled_reports"] += 1
    return labels, stats


def _dtb_name_by_md5(user_dtbs_dir):
    mapping = {}
    if not os.path.isdir(user_dtbs_dir):
        return mapping
    for filename in sorted(os.listdir(user_dtbs_dir)):
        match = _MD5_DTB_RE.match(filename)
        if match:
            mapping.setdefault(match.group(1).lower(), clean_filename(filename))
    return mapping


def load_profiles(path=None, soc=None):
    """Load reviewed mainline profiles from YAML and verify their sources exist.

    A missing profile file is not an error: a SoC may have no reviewed mainline
    profiles yet, in which case it contributes no targets.
    """
    import yaml

    path = path or config.profiles_file(soc)
    try:
        with open(path, encoding="utf-8") as handle:
            document = yaml.safe_load(handle) or {}
    except FileNotFoundError:
        return soc, []
    soc = document.get("soc") or soc
    profiles = []
    for entry in document.get("profiles", []) or []:
        source = entry.get("source")
        source_path = os.path.join(config.MAINLINE_DTS_DIR, source) if source else None
        profiles.append(
            {
                "id": entry.get("id"),
                "name": entry.get("name"),
                "soc": soc,
                "source": source,
                "source_path": source_path,
                "source_exists": bool(source_path and os.path.exists(source_path)),
                "model": entry.get("model"),
                "compatible": entry.get("compatible", []),
                "fingerprint": entry.get("fingerprint", {}),
            }
        )
    return soc, profiles


def build_catalog(
    soc="rk3326",
    profiles_file=None,
    feedback_dir=None,
    user_dtbs_dir=None,
    mainline_dts_dir=None,
    manifest_file=None,
    labels_dir=None,
):
    """Build one SoC's catalog dict from repository inputs."""
    if mainline_dts_dir:
        config.MAINLINE_DTS_DIR = mainline_dts_dir
    profiles_file = profiles_file or config.profiles_file(soc)
    manifest_file = manifest_file or config.manifest_file(soc)
    _, profiles = load_profiles(profiles_file, soc)
    families = load_manifest(manifest_file)
    validate_targets(families, [profile["id"] for profile in profiles])
    labels, feedback_stats = parse_feedback_labels(feedback_dir, labels_dir)
    dtb_names = _dtb_name_by_md5(user_dtbs_dir or config.USER_DTBS_DIR)

    community_labels = {}
    for md5, counter in labels.items():
        community_labels[md5] = {
            "names": dict(counter.most_common()),
            "dtb": dtb_names.get(md5),
        }

    targets = [
        {
            "id": profile["id"],
            "soc": soc,
            "name": profile["name"],
            "source": profile["source"],
            "source_exists": profile["source_exists"],
        }
        for profile in profiles
    ]
    catalog = {
        "version": 2,
        "soc": soc,
        "mainline_targets": targets,
        "family_ids": [family["id"] for family in families],
        "community_labels": community_labels,
        "stats": {
            "families": len(families),
            "reference_dtbs": len(families),
            "variant_dtbs": sum(len(family["variants"]) for family in families),
            "mainline_targets": len(targets),
            "mainline_sources_found": sum(1 for target in targets if target["source_exists"]),
            "labeled_dtbs": len(community_labels),
            "distinct_community_names": sum(len(v["names"]) for v in community_labels.values()),
            **feedback_stats,
        },
    }
    return catalog


def save_catalog(catalog, path=None):
    path = path or config.catalog_file(catalog["soc"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(catalog, handle, indent=2, sort_keys=True)
    return path


def load_catalog(path=None, soc=None):
    path = path or config.catalog_file(soc)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def build_all_catalogs(socs=None):
    """Build every knowledge SoC's catalog and return ``{soc: catalog}``."""
    from . import kb

    socs = socs if socs is not None else kb.knowledge_socs()
    return {soc: build_catalog(soc) for soc in socs}

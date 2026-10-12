"""Per-SoC knowledge-base resolution.

Every committed knowledge artifact is organized by SoC: curated knowledge under
``data/vendor_refs/<soc>/``, mainline profiles under ``data/profiles/<soc>.yaml``,
generated catalogs under ``data/catalogs/<soc>.json``, and reference bases under
``data/bases/<soc>/``.  This module resolves a SoC to those paths, caches the
loaded artifacts, and exposes the union across SoCs for an unknown-SoC query.
"""

import os

from . import config
from .bases import load_registry
from .catalog import load_catalog
from .vendorrefs import load_manifest

__all__ = [
    "all_base_registries",
    "all_catalogs",
    "all_families",
    "base_registry",
    "base_socs",
    "catalog",
    "clear_cache",
    "combined_catalog",
    "families",
    "knowledge_socs",
    "merge_catalogs",
    "profile_socs",
]

_CACHE = {}


def _cache_key(path):
    try:
        stat = os.stat(path)
    except OSError:
        return (path, None, None)
    return (path, stat.st_mtime_ns, stat.st_size)


def _cached(path, loader):
    key = _cache_key(path)
    entry = _CACHE.get(path)
    if entry is not None and entry[0] == key:
        return entry[1]
    value = loader(path)
    _CACHE[path] = (key, value)
    return value


def _subdirs(base):
    try:
        names = os.listdir(base)
    except OSError:
        return []
    return sorted(name for name in names if os.path.isdir(os.path.join(base, name)))


def knowledge_socs():
    """SoCs with a committed curated manifest."""
    return [
        soc
        for soc in _subdirs(config.VENDOR_REFS_DIR)
        if os.path.exists(config.manifest_file(soc))
    ]


def base_socs():
    """SoCs with a committed reference-base manifest."""
    return [
        soc
        for soc in _subdirs(config.BASES_DIR)
        if os.path.exists(config.bases_manifest(soc))
    ]


def profile_socs():
    """SoCs with a committed mainline profile file."""
    try:
        names = os.listdir(config.PROFILES_DIR)
    except OSError:
        return []
    return sorted(
        os.path.splitext(name)[0] for name in names if name.endswith(".yaml")
    )


def _tag(soc, family):
    tagged = dict(family)
    tagged["soc"] = soc
    tagged["key"] = f"{soc}:{family['id']}"
    return tagged


def families(soc):
    """Families of one SoC, each tagged with ``soc`` and a namespaced ``key``."""
    loaded = _cached(config.manifest_file(soc), load_manifest)
    return [_tag(soc, family) for family in loaded]


def all_families():
    """Families from every SoC, each tagged with ``soc`` and ``key``."""
    result = []
    for soc in knowledge_socs():
        result.extend(families(soc))
    return result


def catalog(soc):
    """The generated catalog for one SoC."""
    return _cached(config.catalog_file(soc), load_catalog)


def all_catalogs():
    """Mapping of SoC to its generated catalog."""
    return {soc: catalog(soc) for soc in knowledge_socs()}


def merge_catalogs(catalogs):
    """Merge ``{soc: catalog}`` into one catalog spanning every SoC.

    Targets and family ids are namespaced by SoC; community labels are unioned;
    the reported stats are aggregated without double-counting labels.
    """
    targets = []
    family_ids = []
    labels = {}
    stats = {
        "families": 0,
        "reference_dtbs": 0,
        "variant_dtbs": 0,
        "mainline_targets": 0,
        "mainline_sources_found": 0,
        "labeled_dtbs": 0,
        "distinct_community_names": 0,
        "reports": 0,
        "labeled_reports": 0,
        "skipped_reports": 0,
        "skipped_junk": 0,
    }
    for soc, soc_catalog in catalogs.items():
        for target in soc_catalog.get("mainline_targets", []):
            merged = dict(target)
            merged["soc"] = soc
            targets.append(merged)
        for family_id in soc_catalog.get("family_ids", []):
            family_ids.append(f"{soc}:{family_id}")
        for md5, entry in (soc_catalog.get("community_labels") or {}).items():
            labels.setdefault(md5, entry)
        soc_stats = soc_catalog.get("stats") or {}
        for key in ("families", "reference_dtbs", "variant_dtbs", "mainline_targets",
                    "mainline_sources_found", "distinct_community_names"):
            stats[key] += soc_stats.get(key, 0)
        for key in ("reports", "labeled_reports", "skipped_reports", "skipped_junk"):
            stats[key] = max(stats[key], soc_stats.get(key, 0))
    stats["labeled_dtbs"] = len(labels)
    return {
        "version": 2,
        "soc": None,
        "mainline_targets": targets,
        "family_ids": family_ids,
        "community_labels": labels,
        "stats": stats,
    }


def combined_catalog():
    """A merged catalog spanning every SoC, for an unknown-SoC query."""
    return merge_catalogs(all_catalogs())


def base_registry(soc):
    """Reference-base entries for one SoC."""
    return _cached(config.bases_manifest(soc), load_registry)


def all_base_registries():
    """Reference-base entries from every SoC."""
    result = []
    for soc in base_socs():
        result.extend(base_registry(soc))
    return result


def clear_cache():
    """Drop the in-process artifact cache (used by tests)."""
    _CACHE.clear()

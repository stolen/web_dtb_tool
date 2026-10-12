"""Per-group knowledge-base resolution.

Every committed knowledge artifact is organized by SoC group: curated knowledge
under ``data/vendor_refs/<group>/``, mainline profiles under
``data/profiles/<group>.yaml``, generated catalogs under
``data/catalogs/<group>.json``, and reference bases under ``data/bases/<group>/``.
A *group* is one or more sibling SoCs sharing one knowledge unit (``rk356x``);
an ungrouped SoC is its own singleton group.  This module resolves a detected
SoC to its group, resolves a group to those paths, caches the loaded artifacts,
and exposes the union across groups for an unknown-SoC query.
"""

import os

from . import config, socgroups
from .bases import load_registry
from .catalog import load_catalog
from .vendorrefs import load_manifest

__all__ = [
    "all_base_registries",
    "all_catalogs",
    "all_families",
    "base_groups",
    "base_registry",
    "catalog",
    "clear_cache",
    "combined_catalog",
    "families",
    "group",
    "groups",
    "merge_catalogs",
    "profile_groups",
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


def group(soc):
    """The knowledge group a detected SoC belongs to (itself when ungrouped)."""
    return socgroups.group(soc)


def groups():
    """Group names with a committed curated manifest."""
    return [
        name
        for name in _subdirs(config.VENDOR_REFS_DIR)
        if os.path.exists(config.manifest_file(name))
    ]


def base_groups():
    """Group names with a committed reference-base manifest."""
    return [
        name
        for name in _subdirs(config.BASES_DIR)
        if os.path.exists(config.bases_manifest(name))
    ]


def profile_groups():
    """Group names with a committed mainline profile file."""
    try:
        names = os.listdir(config.PROFILES_DIR)
    except OSError:
        return []
    return sorted(
        os.path.splitext(name)[0] for name in names if name.endswith(".yaml")
    )


def _tag(unit, family):
    tagged = dict(family)
    tagged["soc"] = unit
    tagged["key"] = f"{unit}:{family['id']}"
    return tagged


def families(unit):
    """Families of one group, each tagged with ``soc`` and a namespaced ``key``."""
    loaded = _cached(config.manifest_file(unit), load_manifest)
    return [_tag(unit, family) for family in loaded]


def all_families():
    """Families from every group, each tagged with ``soc`` and ``key``."""
    result = []
    for unit in groups():
        result.extend(families(unit))
    return result


def catalog(unit):
    """The generated catalog for one group."""
    return _cached(config.catalog_file(unit), load_catalog)


def all_catalogs():
    """Mapping of group to its generated catalog."""
    return {unit: catalog(unit) for unit in groups()}


def merge_catalogs(catalogs):
    """Merge ``{group: catalog}`` into one catalog spanning every group.

    Targets and family ids are namespaced by group; community labels are
    unioned; the reported stats are aggregated without double-counting labels.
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
    for unit, group_catalog in catalogs.items():
        for target in group_catalog.get("mainline_targets", []):
            merged = dict(target)
            merged["soc"] = unit
            targets.append(merged)
        for family_id in group_catalog.get("family_ids", []):
            family_ids.append(f"{unit}:{family_id}")
        for md5, entry in (group_catalog.get("community_labels") or {}).items():
            labels.setdefault(md5, entry)
        group_stats = group_catalog.get("stats") or {}
        for key in ("families", "reference_dtbs", "variant_dtbs", "mainline_targets",
                    "mainline_sources_found", "distinct_community_names"):
            stats[key] += group_stats.get(key, 0)
        for key in ("reports", "labeled_reports", "skipped_reports", "skipped_junk"):
            stats[key] = max(stats[key], group_stats.get(key, 0))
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
    """A merged catalog spanning every group, for an unknown-SoC query."""
    return merge_catalogs(all_catalogs())


def base_registry(unit):
    """Reference-base entries for one group."""
    return _cached(config.bases_manifest(unit), load_registry)


def all_base_registries():
    """Reference-base entries from every group."""
    result = []
    for unit in base_groups():
        result.extend(base_registry(unit))
    return result


def clear_cache():
    """Drop the in-process artifact cache (used by tests)."""
    _CACHE.clear()

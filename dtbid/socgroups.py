"""SoC groups: sibling SoCs that share one knowledge unit.

A group is a named set of SoCs whose curated families, reference bases, and
catalog are addressed together (``rk356x = {rk3566, rk3568}``).  A SoC that is
not listed in any group is its own singleton group, so every detected SoC still
resolves to a knowledge unit.  Membership is committed data
(``data/soc_groups.yaml``) so it can change without code edits.
"""

import os

import yaml

from . import config

__all__ = ["clear_cache", "declared_groups", "group", "load_groups", "members"]

_CACHE = {"key": None, "groups": None}


def _cache_key(path):
    try:
        stat = os.stat(path)
    except OSError:
        return (path, None, None)
    return (path, stat.st_mtime_ns, stat.st_size)


def load_groups(path=None):
    """Return an ordered mapping of group name to a tuple of member SoCs.

    An absent or malformed file declares no groups, so every SoC is treated as
    its own singleton group.
    """
    path = path or config.soc_groups_file()
    key = _cache_key(path)
    if _CACHE["groups"] is not None and _CACHE["key"] == key:
        return _CACHE["groups"]
    declared = {}
    try:
        with open(path, encoding="utf-8") as handle:
            document = yaml.safe_load(handle) or {}
    except (OSError, ValueError):
        document = {}
    entries = document.get("groups") if isinstance(document, dict) else None
    if isinstance(entries, dict):
        for name, members in entries.items():
            if not isinstance(name, str) or not name.strip():
                continue
            if not isinstance(members, (list, tuple)):
                continue
            clean = tuple(
                member.strip()
                for member in members
                if isinstance(member, str) and member.strip()
            )
            if clean:
                declared[name.strip()] = clean
    _CACHE["key"] = key
    _CACHE["groups"] = declared
    return declared


def group(soc, declared=None):
    """Resolve a SoC to its group name (itself when ungrouped, ``None`` if unset)."""
    if not soc:
        return None
    declared = load_groups() if declared is None else declared
    for name, members in declared.items():
        if soc in members:
            return name
    return soc


def members(name, declared=None):
    """Member SoCs of a group name (``(name,)`` for a singleton)."""
    declared = load_groups() if declared is None else declared
    return declared.get(name, (name,))


def declared_groups(declared=None):
    """Names of the declared multi-SoC groups."""
    declared = load_groups() if declared is None else declared
    return sorted(declared)


def clear_cache():
    """Drop the in-process group cache (used by tests)."""
    _CACHE["key"] = None
    _CACHE["groups"] = None

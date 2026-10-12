"""Select a reference base and render a board delta against it.

The delta replaces common SoC content with ``#include`` directives for the
selected base's source files, keeping only board-specific nodes and properties.
"""

import hashlib
import os
import re

from . import config, socgroups
from .dtbtree import PHANDLE_PROPS, coverage, parse_tree

_BASE_CACHE = {}
_SOC_RE = re.compile(r"^(rk[0-9]+)")


def query_soc(tree):
    """Return the SoC name from a parsed tree's root compatible, or None."""
    info = tree.nodes.get("/")
    if not info:
        return None
    compatible = info["props"].get("compatible")
    values = compatible if isinstance(compatible, (list, tuple)) else [compatible]
    for value in values:
        if not isinstance(value, str):
            continue
        parts = value.split(",")
        if len(parts) == 2:
            match = _SOC_RE.match(parts[1])
            if match:
                return match.group(1)
    return None


def load_base_trees(registry=None):
    """Return ``[(entry, tree), ...]``, parsing each base DTB at most once.

    With no explicit registry, every SoC's bases are considered.
    """
    if registry is None:
        from . import kb

        registry = kb.all_base_registries()
    loaded = []
    for entry in registry:
        path = entry["dtb"]
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0
        cached = _BASE_CACHE.get(path)
        if cached and cached[0] == mtime:
            tree = cached[1]
        else:
            with open(path, "rb") as handle:
                tree = parse_tree(handle.read())
            _BASE_CACHE[path] = (mtime, tree)
        loaded.append((entry, tree))
    return loaded


def registry_revision(registry=None):
    """A stable fingerprint of the registry contents, for cache keys."""
    try:
        if registry is None:
            from . import kb

            registry = kb.all_base_registries()
    except (OSError, ValueError):
        return ""
    digest = hashlib.md5()
    for entry in sorted(registry, key=lambda item: item["id"]):
        digest.update(entry["id"].encode())
        digest.update(",".join(entry["includes"]).encode())
        try:
            with open(entry["dtb"], "rb") as handle:
                digest.update(handle.read())
        except OSError:
            pass
    return digest.hexdigest()[:12]


def select_base(query, registry=None, floor=None, soc=None, margin=None):
    """Return the best-matching base above the coverage floor, or None.

    When the query's root SoC is known (or passed via ``soc``), the bases of
    that SoC's group are considered, so sibling members (rk3566 vs rk3568) pool
    their bases.  The highest-coverage base wins unless the query's detected SoC
    has a base within ``margin`` of the leader, in which case the matching-SoC
    base is preferred; a sibling that leads by more than ``margin`` still wins,
    so a mislabeled board renders against its true SoC's base.  Unknown SoC or
    no same-group base falls back to the full registry.

    The result carries a ``candidates`` list of every considered base in
    descending coverage order, so callers can report why the base was chosen.
    """
    floor = config.BASE_MATCH_FLOOR if floor is None else floor
    margin = config.BASE_GROUP_SOC_MARGIN if margin is None else margin
    if soc is None:
        soc = query_soc(query)
    unit = socgroups.group(soc)
    if registry is None:
        from . import kb

        scoped = []
        if unit is not None:
            try:
                scoped = kb.base_registry(unit)
            except (OSError, ValueError):
                scoped = []
        registry = scoped or kb.all_base_registries()
    try:
        loaded = load_base_trees(registry)
    except (OSError, ValueError):
        return None
    candidates = [
        (entry, tree)
        for entry, tree in loaded
        if unit is None or entry.get("group", entry.get("soc")) == unit
    ]
    if not candidates:
        candidates = loaded
    scored = [
        {"entry": entry, "tree": base_tree, "score": coverage(query, base_tree)}
        for entry, base_tree in candidates
    ]
    ranked = sorted(scored, key=lambda item: item["score"], reverse=True)
    best = ranked[0] if ranked else None
    if best is None:
        return None
    if soc is not None and best["entry"].get("soc") != soc:
        same_soc = [item for item in ranked if item["entry"].get("soc") == soc]
        if same_soc and best["score"] - same_soc[0]["score"] <= margin:
            best = same_soc[0]
    if best["score"] >= floor:
        best["candidates"] = ranked
        return best
    return None


def format_value(value):
    """Render a dereferenced property value as DTS, or None for a boolean.

    Mirrors the absorbed generator: quoted strings stay quoted, grouped lists
    become ``<...>`` cells, and scalars become single-cell groups.
    """
    if value is True:
        return None
    if value is False:
        return "false"
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, str):
                parts.append(f'"{item}"')
            elif isinstance(item, list):
                parts.append("<" + " ".join(_format_cell(cell) for cell in item) + ">")
            else:
                parts.append("<" + _format_cell(item) + ">")
        return ", ".join(parts)
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, (bytes, bytearray)):
        return "[" + " ".join(f"{byte:02x}" for byte in value) + "]"
    return f"<{value}>"


def _format_cell(value):
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def _prop_line(name, value, indent):
    rendered = format_value(value)
    if rendered is None:
        return f"{indent}{name};"
    return f"{indent}{name} = {rendered};"


def _comparable(name):
    return name not in PHANDLE_PROPS


def _diff_props(query, base_tree, path):
    q_props = query.nodes[path]["props"]
    b_props = base_tree.nodes[path]["props"]
    added = {
        name: value
        for name, value in q_props.items()
        if _comparable(name) and name not in b_props
    }
    changed = {
        name: value
        for name, value in q_props.items()
        if _comparable(name)
        and name in b_props
        and query.canonical_value(value) != base_tree.canonical_value(b_props[name])
    }
    removed = [name for name in b_props if _comparable(name) and name not in q_props]
    return added, changed, removed


def _evidence_lines(candidates, selected_id=None):
    """Render the ranked base-selection evidence as comment lines."""
    if not candidates:
        return []
    if selected_id is None:
        selected_id = candidates[0]["entry"]["id"]
    width = max(len(item["entry"]["id"]) for item in candidates)
    lines = [
        "/*",
        f" * Base selection: {selected_id}  (coverage {candidates[0]['score']:.4f})",
        " * Candidates:",
    ]
    for item in candidates:
        entry_id = item["entry"]["id"]
        marker = "  <- selected" if entry_id == selected_id else ""
        lines.append(f" *   {entry_id.ljust(width)}   {item['score']:.4f}{marker}")
    lines.append(" */")
    return lines


def render_delta(query, entry, base_tree, candidates=None):
    """Render the reconstructed board DTS against ``base_tree``'s source files.

    When ``candidates`` (the ranked bases considered during selection) is given,
    a comment block recording the coverage scores is emitted after the includes.
    """
    q_paths = set(query.nodes)
    b_paths = set(base_tree.nodes)
    q_paths.discard("/__symbols__")
    b_paths.discard("/__symbols__")

    new_paths = q_paths - b_paths
    changed = {}
    for path in q_paths & b_paths:
        added, changed_props, removed = _diff_props(query, base_tree, path)
        if added or changed_props or removed:
            changed[path] = {"added": added, "changed": changed_props, "removed": removed}

    delta_paths = new_paths | set(changed)

    anchors = {}
    for path in delta_paths:
        anchor = path if path in b_paths else query.nearest_base_ancestor(path, b_paths)
        anchors.setdefault(anchor, set()).add(path)

    removed_roots = []
    for path in b_paths - q_paths:
        if "status" not in base_tree.nodes[path]["props"]:
            continue
        parent = base_tree.parent(path)
        if parent in q_paths:
            removed_roots.append(path)

    lines = [
        "/dts-v1/;",
        "",
        f"/* Reconstructed board DTS; common SoC content replaced by the "
        f"{entry['soc']} {entry['channel']} base ({entry['revision']}). */",
    ]
    lines += [f'#include "{name}"' for name in entry["includes"]]
    lines += [f"#include {name}" for name in query.includes]
    evidence = _evidence_lines(candidates, entry["id"])
    if evidence:
        lines.append("")
        lines += evidence
    lines.append("")

    for anchor in sorted(anchors, key=_anchor_sort_key):
        _render_anchor(lines, anchor, anchors[anchor], query, base_tree, changed, new_paths)

    for path in sorted(removed_roots):
        label = base_tree.path_to_label.get(path)
        reference = f"&{label}" if label else f"&{{{path}}}"
        lines.append(f"{reference} {{")
        lines.append('    status = "disabled";')
        lines.append("};")
        lines.append("")

    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def _anchor_sort_key(path):
    return (path.count("/"), path)


def _render_anchor(lines, anchor, assigned, query, base_tree, changed, new_paths):
    label = base_tree.path_to_label.get(anchor)
    if anchor == "/":
        header = "/"
    elif label:
        header = f"&{label}"
    elif anchor in base_tree.nodes:
        header = f"&{{{anchor}}}"
    else:  # pragma: no cover - anchor is always a base node or root
        header = "/"

    lines.append(f"{header} {{")
    if anchor in changed:
        _render_diff_props(lines, anchor, query, base_tree, changed[anchor], "    ")
    for child in query.children.get(anchor, []):
        if child in assigned:
            _render_new_node(lines, child, query, assigned, "    ")
    lines.append("};")
    lines.append("")


def _render_diff_props(lines, path, query, base_tree, diff, indent):
    for name, value in diff["added"].items():
        lines.append(_prop_line(name, query.canonical_value(value), indent))
    for name, value in diff["changed"].items():
        lines.append(_prop_line(name, query.canonical_value(value), indent))
    for name in diff["removed"]:
        lines.append(f"{indent}/delete-property/ {name};")


def _render_new_node(lines, path, query, assigned, indent):
    info = query.nodes[path]
    label = query.path_to_label.get(path)
    header = f"{label}: {info['name']}" if label else info["name"]
    lines.append(f"{indent}{header} {{")
    for name, value in info["props"].items():
        if not _comparable(name):
            continue
        lines.append(_prop_line(name, query.canonical_value(value), indent + "    "))
    for child in query.children.get(path, []):
        if child in assigned:
            _render_new_node(lines, child, query, assigned, indent + "    ")
    lines.append(f"{indent}}};")


__all__ = [
    "format_value",
    "load_base_trees",
    "query_soc",
    "registry_revision",
    "render_delta",
    "select_base",
]

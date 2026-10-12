"""Seeded family construction from a curated inventory and ``families.yaml``.

``data/vendor_refs/families.yaml`` declares, per family, a human name and one or
more reference DTB md5s (the first is canonical).  Construction assigns every
curated DTB to the declared family whose nearest reference it is, and clusters
the DTBs far from every reference into new families.  The result is the
``manifest.json`` the rest of the service consumes.
"""

import os
import re
from collections import Counter, defaultdict

import yaml

from . import config, socgroups
from .dtsdelta import query_soc
from .treecompare import (
    canonical_tokens,
    feature_similarity,
    identity_similarity,
    identity_tokens,
    parse_tree,
)

__all__ = [
    "FamilyYamlError",
    "construct",
    "load_families",
]

_REF_RE = re.compile(r"^[0-9a-f]{32}$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_TREE_CACHE = {}


class FamilyYamlError(ValueError):
    """Raised when ``families.yaml`` is missing or malformed."""


def _slug(text):
    return _SLUG_RE.sub("-", (text or "").strip().lower()).strip("-") or "family"


def _tree(path):
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0
    cached = _TREE_CACHE.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    with open(path, "rb") as handle:
        tree = parse_tree(handle.read())
    _TREE_CACHE[path] = (mtime, tree)
    return tree


def load_families(path):
    """Load and validate the family seed file.

    Returns an ordered list of ``{id, name, references, target}`` mappings.  Each
    family has at least one reference; the first is the canonical reference.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            document = yaml.safe_load(handle)
    except FileNotFoundError as exc:
        raise FamilyYamlError(f"family seed file not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise FamilyYamlError(f"family seed file is not valid YAML: {exc}") from exc

    entries = document.get("families") if isinstance(document, dict) else document
    if not isinstance(entries, list) or not entries:
        raise FamilyYamlError("family seed file must contain a non-empty list")

    families = []
    seen_ids, seen_names, seen_refs = set(), set(), set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise FamilyYamlError("each family entry must be a mapping")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise FamilyYamlError("family entry needs a non-empty 'name'")
        name = name.strip()
        references = entry.get("references")
        if references is None and entry.get("reference"):
            references = [entry["reference"]]
        if not isinstance(references, list) or not references:
            raise FamilyYamlError(f"family {name!r} needs a non-empty 'references' list")
        clean = []
        for ref in references:
            if not isinstance(ref, str) or not _REF_RE.match(ref.strip().lower()):
                raise FamilyYamlError(f"family {name!r} has an invalid reference md5: {ref!r}")
            clean.append(ref.strip().lower())
        family_id = entry.get("id") or _slug(name)
        if not isinstance(family_id, str) or not family_id.strip():
            raise FamilyYamlError(f"family {name!r} has an invalid 'id'")
        family_id = family_id.strip()
        if family_id in seen_ids:
            raise FamilyYamlError(f"duplicate family id: {family_id!r}")
        if name in seen_names:
            raise FamilyYamlError(f"duplicate family name: {name!r}")
        for ref in clean:
            if ref in seen_refs:
                raise FamilyYamlError(f"reference md5 used by more than one family: {ref}")
            seen_refs.add(ref)
        target = entry.get("target")
        if target is not None and (not isinstance(target, str) or not target.strip()):
            raise FamilyYamlError(f"family {name!r} has an invalid 'target'")
        families.append(
            {
                "id": family_id,
                "name": name,
                "references": clean,
                "target": target.strip() if isinstance(target, str) else None,
            }
        )
        seen_ids.add(family_id)
        seen_names.add(name)
    return families


def _cluster_ids(ids, features, threshold):
    """Single-linkage groups of ``ids`` whose feature sets reach ``threshold``."""
    ids = sorted(ids)
    parent = {identifier: identifier for identifier in ids}

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for i, left in enumerate(ids):
        for right in ids[i + 1 :]:
            if feature_similarity(features[left], features[right]) >= threshold:
                root_left, root_right = find(left), find(right)
                if root_left != root_right:
                    parent[root_right] = root_left
    groups = defaultdict(list)
    for identifier in ids:
        groups[find(identifier)].append(identifier)
    return [sorted(members) for members in groups.values()]


def _medoid(ids, features):
    """The member with the greatest total feature similarity to the rest."""
    if len(ids) == 1:
        return ids[0]
    best, best_total = ids[0], -1.0
    for identifier in ids:
        total = sum(
            feature_similarity(features[identifier], features[other])
            for other in ids
            if other != identifier
        )
        if total > best_total:
            best, best_total = identifier, total
    return best


def _generated_name(dtbs, used_ids):
    """A slug-unique name from the most common curated member name."""
    counter = Counter(dtb.get("name") for dtb in dtbs if dtb.get("name"))
    base = counter.most_common(1)[0][0] if counter else dtbs[0]["md5"][:8]
    name, suffix = base, 1
    family_id = _slug(name)
    while family_id in used_ids:
        suffix += 1
        name = f"{base} ({suffix})"
        family_id = _slug(name)
    used_ids.add(family_id)
    return name, family_id


def _manifest_family(family, canonical, member_md5s, by_md5):
    variants = []
    for md5 in sorted(member_md5s):
        dtb = by_md5[md5]
        entry = {
            "name": dtb.get("name") or md5,
            "path": os.path.relpath(dtb["path"], config.ROOT),
            "md5": md5,
            "source": dtb.get("source"),
        }
        if dtb.get("aliases"):
            entry["aliases"] = list(dtb["aliases"])
        variants.append(entry)
    sources = sorted(
        {
            by_md5[md5].get("source")
            for md5 in member_md5s
            if by_md5[md5].get("source")
        }
    )
    result = {
        "id": family["id"],
        "names": [family["name"]],
        "reference": os.path.relpath(by_md5[canonical]["path"], config.ROOT),
        "variants": variants,
        "provenance": [{"source": source} for source in sources],
    }
    if family.get("target"):
        result["mainline_target"] = family["target"]
    return result


def construct(inventory, families, assign_floor=None, cluster_floor=None, group=None):
    """Build manifest families and a review report from seeds and inventory.

    ``inventory`` is a list of ``{md5, name, source, path, aliases, family}``
    where ``path`` is absolute and ``family`` is the curated family (review
    metadata).  When ``group`` is given, every curated DTB whose detected root
    SoC resolves outside that group is rejected, so a group's inventory cannot
    hold another group's devices.  Returns ``(manifest_families, report)``.
    """
    assign_floor = config.FAMILY_ASSIGN_FLOOR if assign_floor is None else assign_floor
    cluster_floor = config.FAMILY_CLUSTER_FLOOR if cluster_floor is None else cluster_floor
    by_md5 = {dtb["md5"]: dtb for dtb in inventory}
    for family in families:
        for ref in family["references"]:
            if ref not in by_md5:
                raise FamilyYamlError(
                    f"family {family['name']!r} references unknown DTB {ref}"
                )

    identity, features = {}, {}
    for md5, dtb in by_md5.items():
        tree = _tree(dtb["path"])
        if group is not None:
            soc = query_soc(tree)
            if soc is not None and socgroups.group(soc) != group:
                raise FamilyYamlError(
                    f"device {md5} is {soc}, not a member of group {group!r}"
                )
        identity[md5] = identity_tokens(tree)
        features[md5] = canonical_tokens(tree)

    members = {family["id"]: [] for family in families}
    curated_of = {dtb["md5"]: dtb.get("family") for dtb in inventory}
    moved = []
    far = []
    for md5 in sorted(by_md5):
        token_set = identity[md5]
        best_family, best_score = None, -1.0
        for family in families:
            score = max(identity_similarity(token_set, identity[ref]) for ref in family["references"])
            if score > best_score:
                best_family, best_score = family, score
        if best_score >= assign_floor:
            members[best_family["id"]].append(md5)
            curated = curated_of.get(md5)
            if curated and curated != best_family["id"]:
                moved.append(
                    {"md5": md5, "curated": curated, "constructed": best_family["id"]}
                )
        else:
            far.append(md5)

    used_ids = {family["id"] for family in families}
    new_families = []
    for cluster in _cluster_ids(far, features, cluster_floor):
        medoid = _medoid(cluster, features)
        name, family_id = _generated_name([by_md5[md5] for md5 in cluster], used_ids)
        new_families.append(
            {"id": family_id, "name": name, "references": [medoid], "members": cluster}
        )

    manifest_families = []
    report_families = []
    for family in families:
        member_md5s = members[family["id"]]
        manifest_families.append(
            _manifest_family(family, family["references"][0], member_md5s, by_md5)
        )
        report_families.append(
            {
                "id": family["id"],
                "name": family["name"],
                "reference": family["references"][0],
                "size": len(member_md5s),
            }
        )
    new_report = []
    for new_family in sorted(new_families, key=lambda item: (-len(item["members"]), item["id"])):
        manifest_families.append(
            _manifest_family(new_family, new_family["references"][0], new_family["members"], by_md5)
        )
        new_report.append(
            {
                "id": new_family["id"],
                "name": new_family["name"],
                "reference": new_family["references"][0],
                "size": len(new_family["members"]),
                "members": list(new_family["members"]),
            }
        )

    report = {
        "assign_floor": assign_floor,
        "cluster_floor": cluster_floor,
        "inventory": len(inventory),
        "families": report_families,
        "new_families": new_report,
        "far": sorted(far),
        "moved": moved,
    }
    return manifest_families, report

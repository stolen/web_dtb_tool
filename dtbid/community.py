"""Community corpus: import seen DTBs and propose new families.

The ``user_dtbs/`` tray is a collection of previously seen files, not a source
of truth.  Import stores each unique DTB content-addressed under its original
name with every md5 prefix stripped (re-uploads stack md5s onto the name).  The
suggestion pass then looks for community DTBs that no curated family covers and
clusters them, proposing a descriptive name for a human to review.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

from . import config, socgroups
from .fingerprint import InvalidDtb
from .store import UploadTooLarge
from .treecompare import canonical_tokens, feature_similarity
from .vendorrefs import family_trees

__all__ = [
    "clean_filename",
    "import_corpus",
    "suggest_families",
    "write_suggestions",
]

_MD5_PREFIX = re.compile(r"^[0-9a-fA-F]{32}(?:[-_ ]+|$)")


def clean_filename(filename):
    """Strip stacked md5 prefixes from a corpus filename.

    ``44a2...-EMUELEC_rk3326-evb-lp3-v12-linux.dtb`` becomes
    ``EMUELEC_rk3326-evb-lp3-v12-linux.dtb``; a second md5 prefix left by a
    re-upload is stripped too.
    """
    name = os.path.basename(filename or "")
    while True:
        match = _MD5_PREFIX.match(name)
        if not match:
            break
        name = name[match.end() :]
    return name or os.path.basename(filename or "")


def import_corpus(store, user_dtbs_dir=None, limit=None):
    """Import every DTB in the corpus, storing only content not seen before.

    Returns a stats dict with counts of imported, duplicate, and failed files.
    """
    user_dtbs_dir = user_dtbs_dir or config.USER_DTBS_DIR
    stats = {"scanned": 0, "imported": 0, "duplicate": 0, "failed": 0, "failures": []}
    if not os.path.isdir(user_dtbs_dir):
        return stats
    entries = sorted(os.listdir(user_dtbs_dir))
    if limit:
        entries = entries[:limit]
    for filename in entries:
        path = os.path.join(user_dtbs_dir, filename)
        if not os.path.isfile(path):
            continue
        stats["scanned"] += 1
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError as exc:
            stats["failed"] += 1
            stats["failures"].append((filename, f"read error: {exc}"))
            continue
        md5 = store.md5_of(data)
        existed = store.exists(md5)
        try:
            store.store(data, clean_filename(filename))
        except (InvalidDtb, UploadTooLarge) as exc:
            stats["failed"] += 1
            stats["failures"].append((filename, str(exc)))
            continue
        if existed:
            stats["duplicate"] += 1
        else:
            stats["imported"] += 1
    return stats


def _reference_token_sets(families):
    result = []
    for family in families:
        reference_tree, _ = family_trees(family)
        result.append((family, canonical_tokens(reference_tree)))
    return result


def _cluster(items, threshold):
    """Single-linkage clustering over ``(id, token_set)`` items."""
    parent = {identifier: identifier for identifier, _ in items}
    tokens = dict(items)

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    ids = list(tokens)
    for i, left in enumerate(ids):
        for right in ids[i + 1 :]:
            if feature_similarity(tokens[left], tokens[right]) >= threshold:
                root_left, root_right = find(left), find(right)
                if root_left != root_right:
                    parent[root_right] = root_left
    groups = defaultdict(list)
    for identifier in ids:
        groups[find(identifier)].append(identifier)
    return list(groups.values())


def _suggested_names(members, labels, store):
    """Blend feedback names with filename stems, feedback first."""
    counter = Counter()
    for md5 in members:
        entry = labels.get(md5) or {}
        for name in (entry.get("names") or {}):
            counter[name] += 1
    names = [name for name, _ in counter.most_common(5)]
    for md5 in members:
        entry = store.get(md5)
        if not entry or not entry.get("filename"):
            continue
        stem = os.path.splitext(entry["filename"])[0]
        if stem not in names:
            names.append(stem)
    return names[:5]


def suggest_families(
    store,
    families_by_soc=None,
    catalogs=None,
    coverage_floor=0.85,
    cluster_threshold=0.90,
    min_size=2,
    limit=600,
):
    """Cluster community DTBs not covered by any curated family, per SoC.

    ``families_by_soc`` maps each SoC to its curated families and ``catalogs``
    maps each SoC to its catalog.  A stored DTB is matched against the families
    of its own SoC; a DTB whose SoC has no families is matched against every
    SoC's families.  A DTB is *covered* when its feature set is at least
    ``coverage_floor`` similar to a family reference; uncovered DTBs are
    clustered per SoC at ``cluster_threshold`` and clusters of at least
    ``min_size`` members are proposed as new families with suggested names.
    """
    families_by_soc = families_by_soc or {}
    catalogs = catalogs or {}
    all_families = [family for families in families_by_soc.values() for family in families]
    labels_by_soc = {
        soc: (catalog.get("community_labels") or {}) for soc, catalog in catalogs.items()
    }
    reference_cache = {}

    def _references(soc):
        if soc not in reference_cache:
            families = families_by_soc.get(soc) if soc else all_families
            reference_cache[soc] = _reference_token_sets(families)
        return reference_cache[soc]

    fingerprints = store.all_fingerprints()
    covered = 0
    uncovered = []
    for md5, features in store.all_feature_sets().items():
        stored_soc = ((fingerprints.get(md5) or {}).get("root") or {}).get("soc")
        unit = socgroups.group(stored_soc)
        soc = unit if unit in families_by_soc else None
        best_score = 0.0
        best_id = None
        for family, reference in _references(soc):
            score = feature_similarity(features, reference)
            if score > best_score:
                best_score, best_id = score, family["id"]
        if best_score >= coverage_floor:
            covered += 1
        else:
            uncovered.append((md5, features, best_score, best_id, soc))
    uncovered.sort(key=lambda item: (-item[2], item[0]))
    considered = uncovered[:limit]

    grouped = defaultdict(list)
    for item in considered:
        grouped[item[4]].append(item)

    proposals = []
    for soc, items in grouped.items():
        labels = labels_by_soc.get(soc) or {}
        clusters = _cluster(
            [(md5, tokens) for md5, tokens, _, _, _ in items], cluster_threshold
        )
        for members in clusters:
            if len(members) < min_size:
                continue
            member_set = set(members)
            labelled = Counter()
            for md5, _, _, nearest, _ in items:
                if md5 in member_set and nearest:
                    labelled[nearest] += 1
            medoid = min(members)
            proposals.append(
                {
                    "soc": soc,
                    "size": len(members),
                    "medoid_md5": medoid,
                    "suggested_names": _suggested_names(members, labels, store),
                    "nearest_family": labelled.most_common(1)[0][0] if labelled else None,
                    "members": sorted(members),
                }
            )
    proposals.sort(key=lambda p: (-p["size"], p["medoid_md5"]))
    return {
        "coverage_floor": coverage_floor,
        "cluster_threshold": cluster_threshold,
        "socs": sorted(families_by_soc),
        "stored": store.count(),
        "covered": covered,
        "uncovered": len(uncovered),
        "considered": len(considered),
        "proposals": proposals,
    }


def write_suggestions(report, path=None):
    path = path or os.path.join(config.VAR_DIR, "community_suggestions.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Import and cluster the community corpus.")
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="store unique corpus DTBs under cleaned names")
    imp.add_argument("--user-dtbs", default=config.USER_DTBS_DIR)
    imp.add_argument("--limit", type=int, default=0)
    sug = sub.add_parser("suggest", help="propose new families from the community corpus")
    sug.add_argument("--coverage-floor", type=float, default=0.85)
    sug.add_argument("--cluster-threshold", type=float, default=0.90)
    sug.add_argument("--min-size", type=int, default=2)
    sug.add_argument("--limit", type=int, default=600)
    args = parser.parse_args(argv)

    from . import kb
    from .store import Store

    store = Store()
    if args.command == "import":
        stats = import_corpus(store, args.user_dtbs, args.limit or None)
        print(
            "scanned {scanned}: imported {imported}, duplicate {duplicate}, "
            "failed {failed}".format(**stats)
        )
        for filename, reason in stats["failures"][:20]:
            print(f"  - {filename}: {reason}")
        return 0

    socs = kb.groups()
    families_by_soc = {soc: kb.families(soc) for soc in socs}
    catalogs = {soc: kb.catalog(soc) for soc in socs}
    report = suggest_families(
        store,
        families_by_soc=families_by_soc,
        catalogs=catalogs,
        coverage_floor=args.coverage_floor,
        cluster_threshold=args.cluster_threshold,
        min_size=args.min_size,
        limit=args.limit,
    )
    path = write_suggestions(report)
    print(
        "stored {stored}: covered {covered}, uncovered {uncovered} "
        "(considered {considered})".format(**report)
    )
    print(f"proposed {len(report['proposals'])} new families -> {path}")
    for proposal in report["proposals"][:20]:
        names = ", ".join(proposal["suggested_names"][:3]) or "(no name)"
        print(f"  [{proposal['size']:2d}] {names}  nearest={proposal['nearest_family']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

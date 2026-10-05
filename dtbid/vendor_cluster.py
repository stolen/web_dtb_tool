"""Offline clustering that proposes vendor reference families.

Reads canonical trees and groups them by structural similarity (design.md, C3).
It only proposes: the committed manifest is the source of truth.
"""

from collections import defaultdict

from .treecompare import tree_similarity

__all__ = ["propose_families"]


def _find(parent, node):
    while parent[node] != node:
        parent[node] = parent[parent[node]]
        node = parent[node]
    return node


def _union(parent, a, b):
    root_a, root_b = _find(parent, a), _find(parent, b)
    if root_a != root_b:
        parent[root_b] = root_a


def propose_families(entries, threshold=0.70):
    """Group ``(id, tree)`` entries by structural similarity.

    Returns clusters ordered largest first; each cluster lists its medoid first
    followed by the remaining members. Medoid is the member with the greatest
    total similarity to the rest of the cluster.
    """
    items = list(entries)
    ids = [identifier for identifier, _ in items]
    trees = dict(items)
    parent = {identifier: identifier for identifier in ids}
    for i, left in enumerate(ids):
        for right in ids[i + 1:]:
            if tree_similarity(trees[left], trees[right]) >= threshold:
                _union(parent, left, right)

    groups = defaultdict(list)
    for identifier in ids:
        groups[_find(parent, identifier)].append(identifier)

    clusters = []
    for members in groups.values():
        members = sorted(members)
        medoid = max(
            members,
            key=lambda m: sum(tree_similarity(trees[m], trees[o]) for o in members),
        )
        clusters.append([medoid] + [m for m in members if m != medoid])
    clusters.sort(key=lambda cluster: (-len(cluster), cluster[0]))
    return clusters


def _main(argv=None):
    import argparse
    import json
    import os

    from . import config
    from .treecompare import parse_tree

    parser = argparse.ArgumentParser(description="Propose vendor reference families.")
    parser.add_argument("--threshold", type=float, default=0.70)
    parser.add_argument("--dir", default=config.USER_DTBS_DIR)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)

    entries = []
    names = sorted(os.listdir(args.dir))
    if args.limit:
        names = names[: args.limit]
    for name in names:
        path = os.path.join(args.dir, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as handle:
                entries.append((name, parse_tree(handle.read())))
        except Exception:
            continue
    clusters = propose_families(entries, threshold=args.threshold)
    print(json.dumps([cluster[:8] for cluster in clusters], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())

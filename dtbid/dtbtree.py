"""Parse a DTB into a normalized node tree for comparison and rendering.

Property values are canonicalized with the in-tree dtspretty rules, so phandle
references become ``&label`` symbols while ordinary numeric cells stay numeric.
This makes two trees comparable even though phandle numbers depend on allocation
order.
"""

from . import config
from .dts import (
    dereference_phandles,
    fdt_to_dict,
    load_yaml_rules,
    parse_dts_content,
    parse_dts_symbols,
)
from .fdt_compat import load_dtb_bytes

PHANDLE_PROPS = {"phandle", "linux,phandle"}


class Tree:
    """A parsed, canonically-dereferenced DTB plus its label map."""

    def __init__(self):
        self.nodes = {}
        self.children = {}
        self.path_to_label = {}
        self.includes = []
        self._feature_set = None

    def parent(self, path):
        if path == "/":
            return None
        parent = path.rsplit("/", 1)[0]
        return parent or "/"

    def canonical_value(self, value):
        """Values are already dereferenced on parse; provided for symmetry."""
        return value

    def nearest_base_ancestor(self, path, base_paths):
        parent = self.parent(path)
        while parent is not None:
            if parent in base_paths:
                return parent
            parent = self.parent(parent)
        return "/"


def parse_tree(data):
    """Parse DTB bytes into a canonically-dereferenced :class:`Tree`."""
    dt = load_dtb_bytes(data)
    dts, path_to_symbol, phandle_to_path = fdt_to_dict(dt)
    return tree_from_dict(dts, phandle_to_path, path_to_symbol)


def tree_from_dict(dts, phandle_to_path, path_to_symbol, rules=None):
    """Build a :class:`Tree` from a decoded DTS dict and its reference maps."""
    rules = rules if rules is not None else load_yaml_rules(config.RULES_FILE)
    restored = dereference_phandles(dts, phandle_to_path, path_to_symbol, rules)
    includes = restored.pop("$includes", [])

    tree = Tree()
    tree.path_to_label = dict(path_to_symbol)
    tree.includes = list(includes)
    _build(tree, restored, "/")
    return tree


def tree_from_dts(dts_text, rules=None):
    """Build a :class:`Tree` from decompiled DTS text."""
    dts = parse_dts_content(dts_text)
    phandle_to_path, path_to_symbol = parse_dts_symbols(dts)
    return tree_from_dict(dts, phandle_to_path, path_to_symbol, rules)


def _join(parent_path, name):
    return (parent_path if parent_path != "/" else "") + "/" + name


def _build(tree, node, path):
    props = {}
    children = []
    for key, value in node.items():
        if isinstance(value, dict):
            children.append((key, value))
        elif isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
            for index, item in enumerate(value):
                name = key if index == 0 else f"{key}#{index}"
                children.append((name, item))
        else:
            props[key] = value

    tree.nodes[path] = {"name": path.rsplit("/", 1)[-1] or "/", "props": props}
    tree.children.setdefault(path, [])
    for name, child in children:
        child_path = _join(path, name)
        tree.children[path].append(child_path)
        _build(tree, child, child_path)


def feature_set(tree):
    """Return the set of canonical node/property tokens a base can account for.

    The result is memoized on the tree: tokenizing a parsed tree is pure and is
    reused by deviation, coverage, and similarity comparisons within a request.
    """
    cached = tree._feature_set
    if cached is not None:
        return cached
    features = set()
    for path, info in tree.nodes.items():
        if path == "/__symbols__":
            continue
        features.add("node:" + path)
        for name, value in info["props"].items():
            if name in PHANDLE_PROPS:
                continue
            features.add(f"prop:{path}:{name}={value!r}")
    frozen = frozenset(features)
    tree._feature_set = frozen
    return frozen


def coverage(query, base):
    """Fraction of the query's canonical features present in the base."""
    q_features = feature_set(query)
    if not q_features:
        return 0.0
    return len(q_features & feature_set(base)) / len(q_features)


__all__ = [
    "PHANDLE_PROPS",
    "Tree",
    "coverage",
    "feature_set",
    "parse_tree",
    "tree_from_dict",
    "tree_from_dts",
]

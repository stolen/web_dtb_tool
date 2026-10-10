"""Canonical device-tree comparison: feature sets, deviation sets, similarity.

Builds on :mod:`dtbid.dtbtree`, which parses a DTB into a canonically
dereferenced tree whose phandle references are symbolic and whose rule-mapped
values are restored.  Every comparison here is set logic over those canonical
tokens, so results are deterministic and independent of phandle allocation
order.

Three granularities share one kernel:

* family selection - coverage/overlap of a query against a reference tree;
* candidate retrieval - Jaccard over deviation sets against a family reference;
* precise score - Jaccard over full feature sets.
"""

import functools
import re

from . import config
from .dtbtree import coverage as _coverage
from .dtbtree import feature_set, parse_tree

__all__ = [
    "attribute_diff",
    "attribute_diff_sets",
    "attribute_name",
    "canonical_tokens",
    "deviation_names",
    "deviation_set",
    "deviation_similarity",
    "feature_similarity",
    "identity_coverage",
    "identity_similarity",
    "identity_tokens",
    "identity_tokens_from_features",
    "parse_tree",
    "tree_coverage",
    "tree_similarity",
]

# Configuration features that do not identify a board family.  Panel, audio,
# and battery are dropped entirely; regulator presence is dropped and only
# bucketed voltage values survive; button/joystick, storage, and wireless are
# kept at a low weight.
_IDENTITY_DROP = (
    re.compile(r"panel@|display-timings|/backlight|panel-init-sequence|dsi,|/dsi@\w+/panel"),
    re.compile(r"codec|sound|/i2s@|/pdm|spk|hp-|headphone|use-ext-amplifier|audio|play-pause"),
    re.compile(r"battery|charger|charge-animation|ocv_table|design_capacity|design_qmax"),
)
_IDENTITY_REGULATOR = re.compile(r"/regulators/|/vcc18-lcd-n|/vccsys")
_IDENTITY_MICROVOLT = re.compile(r"microvolt")
_IDENTITY_LOW = (
    re.compile(r"joypad|play_joystick|adc-keys|gpio-keys|/buttons|pwrkey|gpio-key"),
    re.compile(r"mmc|sdhci|dwmmc|sdmmc|nandc|/flash|emmc"),
    re.compile(r"wireless|wifi|wlan|sdio|seekwcn"),
)
_VOLTAGE_RE = re.compile(r"=(-?\d+)$")


def _quantize_voltage(token):
    match = _VOLTAGE_RE.search(token)
    if not match:
        return token
    value = int(match.group(1))
    if value <= 0:
        return token
    bucket = config.REGULATOR_VOLTAGE_BUCKET_UV
    return token[: match.start(1)] + str(round(value / bucket) * bucket)


def identity_tokens(tree):
    """Return the board-identity token set for a parsed tree."""
    return identity_tokens_from_features(feature_set(tree))


def identity_tokens_from_features(features):
    """Return the board-identity token set for a canonical feature set.

    Panel, audio, and battery features are removed; regulator nodes are removed
    but significant voltage values survive, bucketed; button, storage, and
    wireless features are retained and down-weighted by :func:`_token_weight`.
    """
    tokens = set()
    for token in features:
        if _IDENTITY_REGULATOR.search(token):
            if _IDENTITY_MICROVOLT.search(token):
                tokens.add(_quantize_voltage(token))
            continue
        if any(pattern.search(token) for pattern in _IDENTITY_DROP):
            continue
        tokens.add(token)
    return tokens


@functools.lru_cache(maxsize=65536)
def _token_weight(token):
    for pattern in _IDENTITY_LOW:
        if pattern.search(token):
            return config.IDENTITY_LOW_WEIGHT
    return 1.0


def identity_similarity(a, b):
    """Weighted Jaccard over two identity token sets."""
    union = a | b
    if not union:
        return 1.0
    numerator = 0.0
    denominator = 0.0
    for token in union:
        weight = _token_weight(token)
        denominator += weight
        if token in a and token in b:
            numerator += weight
    return numerator / denominator if denominator else 1.0


def identity_coverage(query, reference):
    """Fraction of the query's identity weight present in the reference."""
    if not query:
        return 0.0
    denominator = 0.0
    numerator = 0.0
    for token in query:
        weight = _token_weight(token)
        denominator += weight
        if token in reference:
            numerator += weight
    return numerator / denominator if denominator else 0.0


def attribute_name(token):
    """Reduce a canonical feature token to the attribute name it identifies."""
    if token.startswith("prop:"):
        return token.rsplit("=", 1)[0]
    return token


def canonical_tokens(tree):
    """Return the canonical feature set for a parsed tree."""
    return feature_set(tree)


def deviation_set(query, reference):
    """Attribute names that differ between two trees.

    A name is included when it is present on only one side, or present on both
    with a different canonical value.
    """
    return deviation_names(feature_set(query), feature_set(reference))


def deviation_names(a_features, b_features):
    """Attribute names that differ between two canonical feature sets."""
    return {attribute_name(token) for token in (a_features ^ b_features)}


def _jaccard(a, b):
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


def deviation_similarity(a, b):
    """Jaccard similarity between two deviation sets."""
    return _jaccard(a, b)


def tree_similarity(query, reference):
    """Jaccard similarity between two canonical trees' feature sets."""
    return _jaccard(feature_set(query), feature_set(reference))


def feature_similarity(a, b):
    """Jaccard similarity between two already-computed feature sets."""
    return _jaccard(a, b)


def tree_coverage(query, reference):
    """Fraction of the query's canonical features present in the reference."""
    return _coverage(query, reference)


def attribute_diff(query, reference, limit=None):
    """Added, changed, and removed attribute names between two trees."""
    return attribute_diff_sets(feature_set(query), feature_set(reference), limit)


def attribute_diff_sets(q_tokens, r_tokens, limit=None):
    """Added, changed, and removed attribute names between two feature sets.

    Returned for evidence; values are carried as the canonical token so the
    caller can render the query's value alongside the reference's.
    """
    q_names = {attribute_name(token): token for token in q_tokens}
    r_names = {attribute_name(token): token for token in r_tokens}
    added = sorted(name for name in q_names if name not in r_names)
    removed = sorted(name for name in r_names if name not in q_names)
    changed = sorted(
        name
        for name in q_names.keys() & r_names.keys()
        if q_names[name] != r_names[name]
    )
    if limit:
        added, changed, removed = added[:limit], changed[:limit], removed[:limit]
    return {"added": added, "changed": changed, "removed": removed}

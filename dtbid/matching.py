"""Vendor-reference matching: family -> deviation -> precise score.

See design.md.  The coarse fingerprint prefilters candidate families;
structural tree comparison confirms the family; deviation-set similarity
retrieves candidate variants; the precise full-tree score ranks them.  The
actionable answer is the selected family's declared mainline target.
"""

from . import config
from .fingerprint import fingerprint_from_dtb_bytes
from .treecompare import (
    attribute_diff,
    canonical_tokens,
    deviation_set,
    deviation_similarity,
    feature_similarity,
    identity_coverage,
    identity_similarity,
    identity_tokens,
)
from .vendorrefs import family_trees, load_manifest

_MISSING = object()
_REFERENCE_FP_CACHE = {}
_IDENTITY_CACHE = {}


def _identity_for(path, tree):
    cached = _IDENTITY_CACHE.get(path)
    if cached is None:
        cached = identity_tokens(tree)
        _IDENTITY_CACHE[path] = cached
    return cached


def get_path(fingerprint, path):
    current = fingerprint
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return _MISSING
        current = current[part]
    return current


def _is_present(value):
    return value is not _MISSING and value is not None


def compare_value(a, b):
    """Return a match fraction in [0, 1], or None when not comparable."""
    if a is None or b is None:
        return None
    if isinstance(a, (list, tuple, set)) and isinstance(b, (list, tuple, set)):
        sa, sb = set(a), set(b)
        if not sa and not sb:
            return 1.0
        return len(sa & sb) / len(sa | sb)
    if isinstance(a, (list, tuple, set)):
        return 1.0 if b in set(a) else 0.0
    if isinstance(b, (list, tuple, set)):
        return 1.0 if a in set(b) else 0.0
    return 1.0 if a == b else 0.0


def similarity(query, reference, weights=None, exclude=()):
    """Weighted coarse-fingerprint similarity, used only to prefilter families.

    The denominator is the weight of every feature the query exhibits, so a
    sparse reference profile cannot win by simply not specifying features the
    query has.  A feature the reference omits counts as a miss.
    """
    weights = weights or config.FEATURE_WEIGHTS
    numerator = 0.0
    denominator = 0.0
    details = []
    for field, weight in weights.items():
        if field in exclude:
            continue
        q = get_path(query, field)
        if not _is_present(q):
            continue
        denominator += weight
        r = get_path(reference, field)
        reference_present = _is_present(r)
        match = compare_value(q, r) if reference_present else 0.0
        if match is None:
            match = 0.0
        numerator += weight * match
        details.append(
            {
                "field": field,
                "query": q,
                "reference": r if reference_present else None,
                "reference_present": reference_present,
                "weight": weight,
                "match": match,
            }
        )
    score = (numerator / denominator) if denominator else 0.0
    return score, details


def _reference_fingerprint(path):
    cached = _REFERENCE_FP_CACHE.get(path)
    if cached is not None:
        return cached
    with open(path, "rb") as handle:
        fingerprint = fingerprint_from_dtb_bytes(handle.read())
    _REFERENCE_FP_CACHE[path] = fingerprint
    return fingerprint


def _target_index(catalog):
    return {target["id"]: target for target in catalog.get("mainline_targets", [])}


def _confidence(selected, ranked):
    if selected is None:
        return {"level": "low", "score": 0.0, "margin": 0.0}
    top = selected["score"]
    others = [
        item["score"] for item in ranked if item["family"]["id"] != selected["family"]["id"]
    ]
    second = max(others) if others else 0.0
    margin = top - second
    if selected["coverage"] < config.FAMILY_COVERAGE_FLOOR:
        level = "low"
    elif top >= config.HIGH_SCORE and margin >= config.HIGH_MARGIN:
        level = "high"
    elif top >= config.MEDIUM_SCORE:
        level = "medium"
    else:
        level = "low"
    return {"level": level, "score": round(top, 4), "margin": round(margin, 4)}


def _family_result(item, catalog):
    family = item["family"]
    return {
        "id": family["id"],
        "names": list(family["names"]),
        "mainline_target": family["mainline_target"],
        "target": _target_index(catalog).get(family["mainline_target"]),
        "score": round(item["score"], 4),
        "coverage": round(item["coverage"], 4),
        "evidence": item["evidence"],
    }


def _neighbors(query_features, catalog, corpus_features, top_n):
    labels = catalog.get("community_labels") or {}
    ranked = []
    for md5, features in (corpus_features or {}).items():
        ranked.append(
            {
                "md5": md5,
                "score": round(feature_similarity(query_features, features), 4),
            }
        )
    ranked.sort(key=lambda item: (-item["score"], item["md5"]))
    result = []
    for item in ranked[:top_n]:
        entry = labels.get(item["md5"]) or {}
        result.append(
            {
                "md5": item["md5"],
                "dtb": entry.get("dtb"),
                "labels": list((entry.get("names") or {}).keys()),
                "score": item["score"],
            }
        )
    return result


def identify(
    query_tree,
    query_fingerprint,
    catalog,
    families=None,
    corpus_features=None,
    top_n=5,
    candidate_limit=None,
):
    """Match a canonical query tree against vendor reference families."""
    families = families if families is not None else load_manifest()
    candidate_limit = candidate_limit or config.DEVIATION_CANDIDATE_LIMIT
    query_features = canonical_tokens(query_tree)
    query_identity = identity_tokens(query_tree)

    prefiltered = []
    for family in families:
        reference_fingerprint = _reference_fingerprint(family["reference"])
        score, _ = similarity(query_fingerprint, reference_fingerprint)
        prefiltered.append((score, family))
    prefiltered.sort(key=lambda item: (-item[0], item[1]["id"]))
    size = max(config.FAMILY_PREFILTER_SIZE, len(families) if len(families) <= 10 else 0)
    shortlist = [family for _, family in prefiltered[:size]]
    if not shortlist:
        shortlist = [family for _, family in prefiltered]

    items = []
    for family in shortlist:
        reference_tree, variants = family_trees(family)
        reference_identity = _identity_for(family["reference"], reference_tree)
        coverage = identity_coverage(query_identity, reference_identity)
        query_deviation = deviation_set(query_tree, reference_tree)
        candidates = []
        for variant_entry, variant_tree in variants:
            variant_deviation = deviation_set(variant_tree, reference_tree)
            candidates.append(
                {
                    "path": variant_entry["path"],
                    "name": variant_entry.get("name"),
                    "source": variant_entry.get("source"),
                    "md5": variant_entry.get("md5"),
                    "deviation_similarity": deviation_similarity(
                        query_deviation, variant_deviation
                    ),
                    "score": identity_similarity(
                        query_identity, _identity_for(variant_entry["path"], variant_tree)
                    ),
                }
            )
        candidates.sort(key=lambda c: (-c["deviation_similarity"], -c["score"], c["path"]))
        if candidates:
            best = max(candidates, key=lambda c: (c["score"], -c["deviation_similarity"]))
            precise = best["score"]
            evidence_tree = next(
                tree for entry, tree in variants if entry["path"] == best["path"]
            )
            variant = {
                "path": best["path"],
                "name": best.get("name"),
                "source": best.get("source"),
                "md5": best.get("md5"),
                "score": round(precise, 4),
            }
        else:
            precise = identity_similarity(query_identity, reference_identity)
            evidence_tree = reference_tree
            variant = None
        items.append(
            {
                "family": family,
                "coverage": coverage,
                "score": precise,
                "evidence": attribute_diff(query_tree, evidence_tree),
                "variant": variant,
                "candidates": candidates[:candidate_limit],
            }
        )

    ranked = sorted(
        items, key=lambda item: (-item["score"], -item["coverage"], item["family"]["id"])
    )
    selected = ranked[0] if ranked else None

    return {
        "confidence": _confidence(selected, ranked),
        "family": _family_result(selected, catalog) if selected else None,
        "families": [_family_result(item, catalog) for item in ranked[:top_n]],
        "variant": selected["variant"] if selected else None,
        "evidence": selected["evidence"] if selected else {"added": [], "changed": [], "removed": []},
        "neighbors": _neighbors(query_features, catalog, corpus_features, top_n),
    }

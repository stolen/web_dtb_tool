"""Vendor-reference matching: family -> deviation -> precise score.

See design.md.  The coarse fingerprint prefilters candidate families;
structural tree comparison confirms the family; deviation-set similarity
retrieves candidate variants; the precise full-tree score ranks them.  The
actionable answer is the selected family's declared mainline target.
"""

from . import config, signatures
from .fingerprint import fingerprint_from_dtb_bytes
from .treecompare import (
    attribute_diff_sets,
    attribute_name,
    canonical_tokens,
    deviation_names,
    deviation_similarity,
    feature_similarity,
    identity_coverage,
    identity_similarity,
    identity_tokens,
)

_MISSING = object()
_REFERENCE_FP_CACHE = {}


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
    index = {}
    for target in catalog.get("mainline_targets", []):
        soc = target.get("soc")
        key = f"{soc}:{target['id']}" if soc else target["id"]
        index[key] = target
    return index


def _confidence(selected, ranked):
    if selected is None:
        return {"level": "low", "score": 0.0, "margin": 0.0}
    top = selected["score"]
    selected_key = selected["family"].get("key", selected["family"]["id"])
    others = [
        item["score"]
        for item in ranked
        if item["family"].get("key", item["family"]["id"]) != selected_key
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
    soc = family.get("soc")
    target_key = f"{soc}:{family['mainline_target']}" if soc else family["mainline_target"]
    return {
        "id": family["id"],
        "key": family.get("key", family["id"]),
        "soc": soc,
        "names": list(family["names"]),
        "mainline_target": family["mainline_target"],
        "target": _target_index(catalog).get(target_key),
        "score": round(item["score"], 4),
        "coverage": round(item["coverage"], 4),
        "evidence": item["evidence"],
    }


def neighbors(query_features, catalog, corpus_features=None, corpus_index=None, top_n=5):
    """Return the ``top_n`` nearest stored DTBs as ``md5``/``dtb``/``labels``/score.

    Split out from :func:`identify` so the store-dependent neighbor set can be
    recomputed without re-running family identification.
    """
    labels = catalog.get("community_labels") or {}
    if corpus_index is not None:
        ranked = corpus_index.neighbors(query_features, top_n)
    else:
        ranked = []
        for md5, features in (corpus_features or {}).items():
            ranked.append(
                {
                    "md5": md5,
                    "score": round(feature_similarity(query_features, features), 4),
                }
            )
        ranked.sort(key=lambda item: (-item["score"], item["md5"]))
        ranked = ranked[:top_n]
    result = []
    for item in ranked:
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


def _families_for(unit):
    """Resolve the family list for a group, falling back to every group's families."""
    from . import kb

    if unit:
        try:
            families = kb.families(unit)
        except (OSError, ValueError):
            families = []
        if families:
            return families
    try:
        return kb.all_families()
    except (OSError, ValueError):
        return []


def identify(
    query_tree,
    query_fingerprint,
    catalog,
    families=None,
    corpus_features=None,
    corpus_index=None,
    top_n=5,
    candidate_limit=None,
):
    """Match a canonical query tree against vendor reference families."""
    if families is None:
        families = _families_for(catalog.get("soc"))
    candidate_limit = candidate_limit or config.DEVIATION_CANDIDATE_LIMIT
    query_features = canonical_tokens(query_tree)
    query_identity = identity_tokens(query_tree)

    prefiltered = []
    for family in families:
        reference_fingerprint = _reference_fingerprint(family["reference"])
        score, _ = similarity(query_fingerprint, reference_fingerprint)
        prefiltered.append((score, family))
    prefiltered.sort(key=lambda item: (-item[0], item[1].get("key", item[1]["id"])))
    size = max(config.FAMILY_PREFILTER_SIZE, len(families) if len(families) <= 10 else 0)
    shortlist = [family for _, family in prefiltered[:size]]
    if not shortlist:
        shortlist = [family for _, family in prefiltered]

    signature_map = signatures.get_signatures(families)
    items = []
    for family in shortlist:
        signature = signature_map.get(family.get("key", family["id"]))
        if signature is None:
            continue
        reference_features = signature["reference_features"]
        reference_identity = signature["reference_identity"]
        coverage = identity_coverage(query_identity, reference_identity)
        query_deviation = deviation_names(query_features, reference_features)
        candidates = []
        features_by_path = {}
        for variant in signature["variants"]:
            features = signatures.reconstruct_features(signature, variant)
            features_by_path[variant["path"]] = features
            variant_deviation = {attribute_name(token) for token in variant["delta"]}
            candidates.append(
                {
                    "path": variant["path"],
                    "name": variant.get("name"),
                    "source": variant.get("source"),
                    "md5": variant.get("md5"),
                    "deviation_similarity": deviation_similarity(
                        query_deviation, variant_deviation
                    ),
                    "score": identity_similarity(
                        query_identity, signatures.reconstruct_identity(signature, variant)
                    ),
                }
            )
        candidates.sort(key=lambda c: (-c["deviation_similarity"], -c["score"], c["path"]))
        if candidates:
            best = max(candidates, key=lambda c: (c["score"], -c["deviation_similarity"]))
            precise = best["score"]
            evidence_features = features_by_path.get(best["path"], reference_features)
            variant = {
                "path": best["path"],
                "name": best.get("name"),
                "source": best.get("source"),
                "md5": best.get("md5"),
                "score": round(precise, 4),
            }
        else:
            precise = identity_similarity(query_identity, reference_identity)
            evidence_features = reference_features
            variant = None
        items.append(
            {
                "family": family,
                "coverage": coverage,
                "score": precise,
                "evidence": attribute_diff_sets(query_features, evidence_features),
                "variant": variant,
                "candidates": candidates[:candidate_limit],
            }
        )

    ranked = sorted(
        items,
        key=lambda item: (
            -item["score"],
            -item["coverage"],
            item["family"].get("key", item["family"]["id"]),
        ),
    )
    selected = ranked[0] if ranked else None

    return {
        "confidence": _confidence(selected, ranked),
        "family": _family_result(selected, catalog) if selected else None,
        "families": [_family_result(item, catalog) for item in ranked[:top_n]],
        "variant": selected["variant"] if selected else None,
        "evidence": selected["evidence"] if selected else {"added": [], "changed": [], "removed": []},
        "neighbors": neighbors(
            query_features, catalog, corpus_features, corpus_index, top_n
        ),
    }

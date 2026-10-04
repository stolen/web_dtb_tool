"""Similarity matching and evidence generation.

Two passes (see design.md):

* corpus pass - full fingerprint including stock-only fields such as the panel
  init-sequence identity; finds the nearest uploaded devices and their labels.
* mainline pass - shared-feature subset; finds the closest supported device.
"""

from collections import Counter

from . import config

_MISSING = object()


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
    """Weighted feature similarity plus per-field detail.

    The denominator is the weight of every feature the *query* exhibits, so a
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


def rank(query, entries, weights=None, exclude=()):
    weights = weights or config.FEATURE_WEIGHTS
    ranked = []
    for entry in entries:
        score, details = similarity(query, entry["fingerprint"], weights, exclude)
        ranked.append({**entry, "score": score, "details": details})
    ranked.sort(key=lambda item: (-item["score"], str(item.get("id", ""))))
    return ranked


def _confidence(mainline_ranked):
    if not mainline_ranked:
        return {"level": "low", "score": 0.0, "margin": 0.0}
    top = mainline_ranked[0]["score"]
    second = mainline_ranked[1]["score"] if len(mainline_ranked) > 1 else 0.0
    margin = top - second
    if top >= config.HIGH_SCORE and margin >= config.HIGH_MARGIN:
        level = "high"
    elif top >= config.MEDIUM_SCORE:
        level = "medium"
    else:
        level = "low"
    return {"level": level, "score": round(top, 4), "margin": round(margin, 4)}


def _evidence(details):
    specified = [d for d in details if d.get("reference_present")]
    matches = [d for d in specified if d["match"] >= 0.999]
    differs = [d for d in specified if d["match"] < 0.999]
    matches.sort(key=lambda d: (-d["weight"], d["field"]))
    differs.sort(key=lambda d: (-d["weight"], d["field"]))
    return {"matches": matches, "differs": differs}


def _community_ranking(corpus_ranked, catalog, top_n):
    scores = Counter()
    for neighbor in corpus_ranked[: max(top_n, 5)]:
        entry = (catalog.get("community_labels") or {}).get(neighbor["id"]) or {}
        for name, count in (entry.get("names") or {}).items():
            scores[name] += count * max(neighbor["score"], 0.01)
    return [
        {"name": name, "score": round(score, 4)}
        for name, score in scores.most_common(8)
    ]


def identify(query_fingerprint, corpus_fingerprints, catalog, top_n=5, weights=None):
    """Match a fingerprint against corpus devices and mainline profiles."""
    weights = weights or config.FEATURE_WEIGHTS

    corpus_entries = [
        {"id": md5, "fingerprint": fp} for md5, fp in (corpus_fingerprints or {}).items()
    ]
    corpus_ranked = rank(query_fingerprint, corpus_entries, weights)

    mainline_entries = []
    for profile in catalog.get("mainline_profiles", []):
        mainline_entries.append(
            {
                "id": profile["id"],
                "name": profile["name"],
                "source": profile.get("source"),
                "compatible": profile.get("compatible", []),
                "fingerprint": profile.get("fingerprint", {}),
            }
        )
    mainline_ranked = rank(
        query_fingerprint, mainline_entries, config.MAINLINE_WEIGHTS
    )

    communities = _community_ranking(corpus_ranked, catalog, top_n)
    closest = mainline_ranked[0] if mainline_ranked else None
    evidence = _evidence(closest["details"]) if closest else {"matches": [], "differs": []}

    return {
        "confidence": _confidence(mainline_ranked),
        "closest_supported": (
            {
                "id": closest["id"],
                "name": closest["name"],
                "source": closest.get("source"),
                "score": round(closest["score"], 4),
            }
            if closest
            else None
        ),
        "mainline": [
            {
                "id": item["id"],
                "name": item["name"],
                "source": item.get("source"),
                "score": round(item["score"], 4),
                "evidence": _evidence(item["details"]),
            }
            for item in mainline_ranked[:top_n]
        ],
        "community": communities,
        "neighbors": [
            {
                "md5": item["id"],
                "dtb": (catalog.get("community_labels", {}).get(item["id"]) or {}).get("dtb"),
                "labels": list(
                    ((catalog.get("community_labels", {}).get(item["id"]) or {}).get("names") or {}).keys()
                ),
                "score": round(item["score"], 4),
            }
            for item in corpus_ranked[:top_n]
        ],
        "evidence": evidence,
    }

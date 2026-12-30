"""Checks whether live applicants still look like the training data.

Uses the population stability index (PSI). Split a feature into the ranges seen
in training, then compare what share of applicants lands in each one. Common
rule of thumb: under 0.10 is stable, over 0.25 has shifted.
"""
import math
from bisect import bisect_left

MIN_ROWS = 100


def population_stability(values: list[float], edges: list[float], expected: list[float]) -> float:
    counts = [0] * len(expected)
    for v in values:
        counts[bisect_left(edges, v)] += 1
    total = 0.0
    for count, share in zip(counts, expected):
        actual = max(count / len(values), 1e-4)  # avoids log(0) for empty ranges
        share = max(share, 1e-4)
        total += (actual - share) * math.log(actual / share)
    return total


def drift_report(rows: list[dict], training_bins: dict) -> dict:
    """rows holds the features of recent applicants."""
    if len(rows) < MIN_ROWS:
        return {"rows": len(rows), "status": "not enough data", "needed": MIN_ROWS, "features": []}
    features = []
    for name, ref in training_bins.items():
        psi = population_stability([r[name] for r in rows], ref["edges"], ref["shares"])
        status = "stable" if psi < 0.10 else "watch" if psi < 0.25 else "shifted"
        features.append({"name": name, "psi": round(psi, 3), "status": status})
    features.sort(key=lambda f: -f["psi"])
    return {"rows": len(rows), "status": features[0]["status"], "features": features}

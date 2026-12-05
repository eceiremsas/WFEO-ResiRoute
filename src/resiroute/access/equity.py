"""Equity of access loss across districts (proposal, section 6.1).

    G = sum_i sum_j |x_i - x_j| / (2 n^2 x_mean)

where ``x_i`` is the access loss of district ``i`` (baseline coverage minus scenario coverage).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from resiroute.access.coverage import CoverageResult


def gini(values: Sequence[float]) -> float:
    """Gini coefficient of non-negative values (0 = equal, ->1 = concentrated)."""
    xs = [max(float(v), 0.0) for v in values]
    n = len(xs)
    if n == 0:
        return 0.0
    mean = sum(xs) / n
    if mean == 0:
        return 0.0
    total = sum(abs(a - b) for a in xs for b in xs)
    return total / (2 * n * n * mean)


def access_loss_by_district(baseline: CoverageResult, scenario: CoverageResult) -> dict[str, float]:
    return {
        d: max(0.0, baseline.by_district[d] - scenario.by_district.get(d, 0.0))
        for d in baseline.by_district
    }


def equity_report(baseline: CoverageResult, scenario: CoverageResult) -> Mapping[str, object]:
    loss = access_loss_by_district(baseline, scenario)
    worst = max(loss, key=loss.get) if loss else None
    return {
        "access_loss_by_district": {k: round(v, 4) for k, v in loss.items()},
        "gini": round(gini(list(loss.values())), 4),
        "most_affected_district": worst,
    }

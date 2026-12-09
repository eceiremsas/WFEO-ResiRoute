"""Ranking metrics for the measured validation.

A flooded point is a *hit* at ``k`` when any of its candidate links (links within the snapping
radius) is among the first ``k`` links of the ranking. Points without candidates are counted as
misses (``not_on_network``) and stay in the denominator.

Baselines answer the jury question "would a simple rule have found the same points?":

* **B0 random** — expected recall of a uniformly random ranking, computed analytically.
* **B1 underpass + rain** — every underpass first, ordered by its zone's peak rainfall, then sags,
  then all other links; ties broken by link identifier.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import numpy as np

from resiroute.network.model import RoadNetwork

KIND_ORDER = {"underpass": 0, "sag": 1, "torrent": 2, "street": 3}


def hits_at_k(ranked: Sequence[str], candidates: Mapping[str, Sequence[str]], k: int) -> list[str]:
    """Point identifiers hit within the first ``k`` ranked links (input order preserved)."""
    top = set(ranked[:k])
    return [pid for pid, links in candidates.items() if any(lid in top for lid in links)]


def recall_at_k(ranked: Sequence[str], candidates: Mapping[str, Sequence[str]], k: int) -> float:
    if not candidates:
        return 0.0
    return len(hits_at_k(ranked, candidates, k)) / len(candidates)


def k_for_share(n_links: int, share: float) -> int:
    """Number of links in the top ``share`` of a ranking of ``n_links`` (at least one)."""
    if not 0 < share <= 1:
        raise ValueError("share must be in (0, 1]")
    return max(1, math.ceil(share * n_links - 1e-9))


def first_hit_rank(ranked: Sequence[str], links: Sequence[str]) -> int | None:
    """1-based rank of the best-ranked candidate link, or ``None``."""
    pos = {lid: i for i, lid in enumerate(ranked)}
    ranks = [pos[lid] for lid in links if lid in pos]
    return min(ranks) + 1 if ranks else None


def bootstrap_ci(
    hit: Sequence[bool], n_boot: int = 2000, seed: int = 2027, level: float = 0.95
) -> tuple[float, float]:
    """Percentile bootstrap interval of the recall, resampling points with replacement."""
    x = np.asarray(hit, dtype=float)
    if x.size == 0:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, x.size, size=(n_boot, x.size))].mean(axis=1)
    alpha = (1.0 - level) / 2.0
    lo, hi = np.quantile(means, [alpha, 1.0 - alpha])
    return (round(float(lo), 4), round(float(hi), 4))


def _hit_probability(n_links: int, m: int, k: int) -> float:
    """P(at least one of ``m`` given links is in a random top ``k`` of ``n_links``)."""
    if m <= 0:
        return 0.0
    if k >= n_links or m > n_links - k:
        return 1.0
    return 1.0 - math.comb(n_links - m, k) / math.comb(n_links, k)


def random_expected_recall(n_links: int, candidates: Mapping[str, Sequence[str]], k: int) -> float:
    """Expected recall@k of a uniformly random ranking of ``n_links`` links (baseline B0)."""
    if not candidates:
        return 0.0
    probs = [_hit_probability(n_links, len(set(links)), k) for links in candidates.values()]
    return sum(probs) / len(candidates)


def baseline_underpass_rain_ranking(
    network: RoadNetwork, zone_rain_mm: Mapping[str, float], link_ids: Sequence[str] | None = None
) -> list[str]:
    """Baseline B1: link kind first (underpass, sag, torrent, street), then zone rainfall.

    ``zone_rain_mm`` is keyed by ``HydroLink.district`` (the gauge identifier after Thiessen
    zoning). Links without hydrology go last. Uses OSM-derived kinds only, never the flooded list.
    """
    ids = list(link_ids) if link_ids is not None else list(network.links)

    def key(lid: str) -> tuple:
        h = network.links[lid].hydro
        if h is None:
            return (len(KIND_ORDER), 0.0, lid)
        return (KIND_ORDER.get(h.kind, len(KIND_ORDER)), -zone_rain_mm.get(h.district, 0.0), lid)

    return sorted(ids, key=key)


def paired_bootstrap_diff(
    hit_a: Sequence[bool], hit_b: Sequence[bool], n_boot: int = 2000, seed: int = 2027,
    level: float = 0.95,
) -> tuple[float, float]:
    """Percentile interval of recall(A) - recall(B), resampling the same points for both."""
    a = np.asarray(hit_a, dtype=float)
    b = np.asarray(hit_b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("paired samples must have the same length")
    if a.size == 0:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(n_boot, a.size))
    diffs = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    alpha = (1.0 - level) / 2.0
    lo, hi = np.quantile(diffs, [alpha, 1.0 - alpha])
    return (round(float(lo), 4), round(float(hi), 4))


def mcnemar_exact_one_sided(model_only: int, baseline_only: int) -> float:
    """Exact one-sided McNemar (sign) test on discordant pairs.

    ``model_only`` points are hit by the model and missed by the baseline, ``baseline_only`` the
    reverse. Under H0 each discordant point is a fair coin, so the p-value is
    ``P(X >= model_only)`` for ``X ~ Binomial(model_only + baseline_only, 1/2)``; 1.0 without
    discordant points.
    """
    if model_only < 0 or baseline_only < 0:
        raise ValueError("counts must be non-negative")
    n = model_only + baseline_only
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(model_only, n + 1)) / 2 ** n


def hit_probabilities(
    n_links: int, candidates: Mapping[str, Sequence[str]], k: int
) -> dict[str, float]:
    """Per-point probability that a uniformly random ranking puts a candidate in the top ``k``."""
    return {pid: _hit_probability(n_links, len(set(links)), k)
            for pid, links in candidates.items()}


def poisson_binomial_sf(probs: Sequence[float], hits: int) -> float:
    """Exact ``P(X >= hits)`` for a sum ``X`` of independent Bernoulli(p_i) variables.

    The one-sided test of the model against the random baseline B0: under H0 each point is hit
    with its own B0 probability, which depends on its number of candidate links.
    """
    if hits <= 0:
        return 1.0
    dist = [1.0]
    for p in probs:
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"probability out of range: {p!r}")
        nxt = [0.0] * (len(dist) + 1)
        for i, q in enumerate(dist):
            nxt[i] += q * (1.0 - p)
            nxt[i + 1] += q * p
        dist = nxt
    return min(1.0, math.fsum(dist[hits:]))


EXACT_PERMUTATION_MAX = 16


def paired_permutation_median(
    a: Sequence[float], b: Sequence[float], n_perm: int = 2000, seed: int = 2027
) -> dict:
    """One-sided paired permutation test of ``median(a) < median(b)`` (smaller is better).

    Under H0 the two values of each pair are exchangeable, so every pair is swapped or not. The
    p-value is the share of swap patterns whose ``median(a') - median(b')`` is at most the observed
    difference. All ``2**n`` patterns are enumerated for ``n <= 16`` pairs (exact and
    deterministic); otherwise ``n_perm`` seeded random patterns are drawn.
    """
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    if x.shape != y.shape:
        raise ValueError("paired samples must have the same length")
    if x.size == 0:
        return {"median_a": None, "median_b": None, "difference": None, "p_one_sided": 1.0,
                "method": "no pairs"}
    observed = float(np.median(x) - np.median(y))
    n = x.size
    if n <= EXACT_PERMUTATION_MAX:
        swap = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(bool)
        method = f"exact paired permutation (2^{n} patterns)"
    else:
        swap = np.random.default_rng(seed).integers(0, 2, size=(n_perm, n)).astype(bool)
        method = f"paired permutation, {n_perm} random patterns (seed {seed})"
    pa = np.where(swap, y, x)
    pb = np.where(swap, x, y)
    diffs = np.median(pa, axis=1) - np.median(pb, axis=1)
    p = float(np.mean(diffs <= observed + 1e-12))
    return {"median_a": float(np.median(x)), "median_b": float(np.median(y)),
            "difference": observed, "p_one_sided": round(p, 4), "method": method}

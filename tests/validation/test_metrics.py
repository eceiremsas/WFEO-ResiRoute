import math

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.metrics import (
    baseline_underpass_rain_ranking,
    bootstrap_ci,
    first_hit_rank,
    hits_at_k,
    k_for_share,
    mcnemar_exact_one_sided,
    paired_bootstrap_diff,
    paired_permutation_median,
    random_expected_recall,
    recall_at_k,
)

RANKED = ["a", "b", "c", "d", "e", "f"]
CANDS = {"p1": ["b"], "p2": ["x", "e"], "p3": []}


def test_recall_counts_any_candidate_and_keeps_unsnapped_points():
    assert hits_at_k(RANKED, CANDS, 2) == ["p1"]
    assert recall_at_k(RANKED, CANDS, 2) == pytest.approx(1 / 3)
    assert recall_at_k(RANKED, CANDS, 5) == pytest.approx(2 / 3)
    assert recall_at_k(RANKED, {}, 5) == 0.0


def test_k_for_share():
    assert k_for_share(1000, 0.01) == 10
    assert k_for_share(1001, 0.01) == 11
    assert k_for_share(30, 0.01) == 1
    with pytest.raises(ValueError):
        k_for_share(10, 0)


def test_first_hit_rank():
    assert first_hit_rank(RANKED, ["e", "c"]) == 3
    assert first_hit_rank(RANKED, ["x"]) is None


def test_bootstrap_is_deterministic_and_brackets_the_mean():
    hit = [True] * 6 + [False] * 4
    ci = bootstrap_ci(hit, n_boot=1000, seed=2027)
    assert ci == bootstrap_ci(hit, n_boot=1000, seed=2027)
    assert ci[0] <= 0.6 <= ci[1]
    assert bootstrap_ci([True] * 5) == (1.0, 1.0)
    assert bootstrap_ci([]) == (0.0, 0.0)


def test_random_baseline_is_analytic():
    # one candidate link: k/N; two candidates: 1 - C(N-2,k)/C(N,k)
    assert random_expected_recall(100, {"p": ["a"]}, 20) == pytest.approx(0.2)
    expected = 1 - math.comb(98, 20) / math.comb(100, 20)
    assert random_expected_recall(100, {"p": ["a", "b"]}, 20) == pytest.approx(expected)
    assert random_expected_recall(100, {"p": []}, 20) == 0.0
    assert random_expected_recall(10, {"p": ["a"]}, 10) == 1.0


def test_underpass_rain_baseline_order():
    net = build_demo_network()
    rain = {d: 10.0 for d in {lk.hydro.district for lk in net.links.values() if lk.hydro}}
    rain["Beykoz"] = 50.0
    order = baseline_underpass_rain_ranking(net, rain)
    kinds = [net.links[lid].hydro.kind if net.links[lid].hydro else None for lid in order]
    n_under = kinds.count("underpass")
    assert set(kinds[:n_under]) == {"underpass"}
    assert net.links[order[0]].hydro.district == "Beykoz"
    assert kinds[n_under] == "sag"


def test_paired_bootstrap_difference():
    a = [True, True, True, False, False]
    b = [True, False, False, False, False]
    lo, hi = paired_bootstrap_diff(a, b, n_boot=1000, seed=1)
    assert lo <= 0.4 <= hi and lo >= -0.2
    assert paired_bootstrap_diff(a, a) == (0.0, 0.0)
    with pytest.raises(ValueError):
        paired_bootstrap_diff([True], [True, False])


def test_mcnemar_exact_one_sided():
    assert mcnemar_exact_one_sided(0, 0) == 1.0
    assert mcnemar_exact_one_sided(3, 0) == pytest.approx(1 / 8)
    assert mcnemar_exact_one_sided(5, 1) == pytest.approx(7 / 64)
    assert mcnemar_exact_one_sided(0, 4) == 1.0
    with pytest.raises(ValueError):
        mcnemar_exact_one_sided(-1, 2)


def test_paired_permutation_median_is_exact_and_deterministic():
    model = [1, 2, 3]
    base = [10, 20, 30]
    out = paired_permutation_median(model, base)
    assert out["median_a"] == 2 and out["median_b"] == 20 and out["difference"] == -18
    # Only "no swap" reaches -18 among the 8 patterns.
    assert out["p_one_sided"] == pytest.approx(1 / 8)
    assert out["method"].startswith("exact")
    tied = paired_permutation_median([5, 5], [5, 5])
    assert tied["p_one_sided"] == 1.0
    many = paired_permutation_median(list(range(20)), list(range(1, 21)), n_perm=300, seed=3)
    again = paired_permutation_median(list(range(20)), list(range(1, 21)), n_perm=300, seed=3)
    assert many == again and "300 random" in many["method"]
    with pytest.raises(ValueError):
        paired_permutation_median([1], [1, 2])


def test_poisson_binomial_sf_matches_binomial_and_edges():
    import math

    from resiroute.validation.metrics import poisson_binomial_sf

    p, n = 0.3, 6
    for x in range(n + 1):
        exact = sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(x, n + 1))
        assert abs(poisson_binomial_sf([p] * n, x) - exact) < 1e-12
    assert poisson_binomial_sf([0.01, 0.02], 0) == 1.0
    assert poisson_binomial_sf([0.0, 0.0], 1) == 0.0
    assert abs(poisson_binomial_sf([0.1, 0.5], 2) - 0.05) < 1e-12


def test_hit_probabilities_follow_candidate_counts():
    from resiroute.validation.metrics import hit_probabilities

    pr = hit_probabilities(100, {"a": ["x"], "b": ["x", "y"], "c": []}, 10)
    assert abs(pr["a"] - 0.1) < 1e-12 and pr["b"] > pr["a"] and pr["c"] == 0.0

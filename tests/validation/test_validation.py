import pytest

from resiroute.demo_data import OBSERVED_3H_MM_2026_10_14, demo_library
from resiroute.network.demo import build_demo_network
from resiroute.validation import demo_flooded_links, rank_and_score, run_validation


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def report(net):
    return run_validation(net, n_samples=200)


def test_flooded_point_list_has_proposal_size_and_composition(net):
    pts = demo_flooded_links(net)
    assert len(pts) == 16 == len(set(pts))
    kinds = [net.links[p].hydro.kind for p in pts]
    assert kinds.count("underpass") == 7 and kinds.count("sag") == 6 and kinds.count("street") == 3


def test_recall_is_a_fraction_and_misses_are_explained(report):
    a = report.test_a
    assert 0.0 <= a["recall_at_20"] <= 1.0
    assert len(a["hits"]) + len(a["missed"]) == a["observed_points"]
    assert all(m["reason"] for m in a["missed"])


def test_dem_correction_sensitivity_is_reported(report):
    """Test C is a sensitivity run (jury A7): its direction is reported, not asserted."""
    c = report.test_c
    assert 0.0 <= c["recall_with_correction"] <= 1.0
    assert 0.0 <= c["recall_without_correction"] <= 1.0


def test_forecast_decision_protects_access(report):
    b = report.test_b
    assert b["coverage_with_moves"] >= b["coverage_without_moves"]
    assert b["protected_coverage"] >= 0
    cf = b["counterfactuals"]["plans"]
    assert cf["no_moves"]["coverage"] == b["coverage_without_moves"]
    assert cf["forecast"]["coverage"] == b["coverage_with_moves"]


def test_sensitivity_and_transfer(report):
    assert 0.0 <= report.test_d["identical_share"] <= 1.0
    e = report.test_e
    assert e["closed_links"]["car"] >= 1
    assert e["runtime_s"] < 10


def test_markdown_report(report):
    md = report.to_markdown()
    assert md.startswith("# ResiRoute validation report")
    assert "recall@20" in md and "synthetic" in md
    assert "Counterfactual plans" in md and "Value of the forecast" in md


def test_ranking_without_rain_finds_nothing(net):
    lib = demo_library()
    s = lib.find(2, 180, "uniform", "working", "wet")
    dry = {d: 0.0 for d in OBSERVED_3H_MM_2026_10_14}
    r = rank_and_score(net, s, demo_flooded_links(net), dry, True, n_samples=50)
    assert r.recall_at_k <= 0.5


def test_test_b_scores_the_same_plans_on_the_dashboard_storm(report):
    ds = report.test_b["dashboard_storm"]
    plans = ds["plans"]
    assert ds["scenario"].startswith("T050") and set(plans) >= {
        "no_moves", "random", "dry", "forecast", "hindcast"}
    # one storm for every row: each plan is scored on the same state as "no moves"
    assert plans["forecast"]["coverage"] > plans["no_moves"]["coverage"]
    assert "dashboard's storm" in report.to_markdown()

import math
from datetime import UTC, datetime, timedelta

import pytest

from resiroute.access import (
    cut_off_facilities,
    equity_report,
    evaluate_coverage,
    gini,
    plan_relocation,
    sensitivity_analysis,
    service_coverage,
)
from resiroute.access.coverage import DemandPoint
from resiroute.engine import assess_passability
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def heavy(net):
    s = ScenarioLibrary().find(100, 60, "uniform", "pump_failure", "wet")
    a = FloodPlugin(s, NOW - timedelta(minutes=10), n_samples=200).assess(net, NOW)
    return assess_passability(net, [a], NOW)


def test_evaluate_coverage_formula():
    demand = [
        DemandPoint("a", "a", "dialysis", "n1", "X", 5.0),
        DemandPoint("b", "b", "school", "n2", "X", 3.0),
        DemandPoint("c", "c", "population", "n3", "Y", 2.0),
    ]
    r = evaluate_coverage("ambulance", demand, {"a": 100, "b": 900, "c": 200}, 480)
    assert r.coverage == pytest.approx(7 / 10)
    assert r.by_district == {"X": pytest.approx(5 / 8), "Y": 1.0}
    assert r.uncovered() == ["b"]


def test_gini_properties():
    assert gini([0.2, 0.2, 0.2]) == 0.0
    assert gini([0, 0, 0, 1]) == pytest.approx(0.75)
    assert gini([]) == 0.0
    assert gini([0, 0]) == 0.0


def test_hazard_reduces_ambulance_coverage(net, heavy):
    base = service_coverage(net, None, "ambulance")
    hit = service_coverage(net, heavy, "ambulance")
    assert 0 < hit.coverage < base.coverage <= 1
    rep = equity_report(base, hit)
    assert 0.0 <= rep["gini"] <= 1.0
    assert rep["most_affected_district"] in net.districts


def test_cut_off_facilities_are_critical_sites(net, heavy):
    base = service_coverage(net, None, "ambulance")
    hit = service_coverage(net, heavy, "ambulance")
    cut = cut_off_facilities(net, base, hit)
    assert all(c["kind"] != "population" for c in cut)


def test_surge_changes_weights(net):
    plain = service_coverage(net, None, "ambulance")
    surged = service_coverage(net, None, "ambulance", surge={"Beykoz": 3.0})
    beykoz = next(f.facility_id for f in net.facilities.values() if f.district == "Beykoz")
    assert surged.weights[beykoz] == pytest.approx(3 * plain.weights[beykoz])


def test_relocation_respects_constraints_and_improves(net, heavy):
    plan = plan_relocation(net, heavy, "ambulance", max_moves=3)
    assert len(plan.moves) <= 3
    assert plan.coverage_after >= plan.coverage_before
    assert len({m.team_id for m in plan.moves}) == len(plan.moves)
    districts_before = {net.teams[t].district for t in plan.positions_after}
    districts_after = {net.nodes[n].district for n in plan.positions_after.values()}
    assert districts_before <= districts_after
    for m in plan.moves:
        assert m.to_node in net.staging_nodes
        assert m.gain > 0
    assert sum(m.gain for m in plan.moves) == pytest.approx(
        plan.coverage_after - plan.coverage_before, abs=1e-9
    )


def test_zero_moves_means_no_change(net, heavy):
    plan = plan_relocation(net, heavy, "ambulance", max_moves=0)
    assert plan.moves == [] and plan.coverage_after == plan.coverage_before


def test_sensitivity_report(net, heavy):
    plan = plan_relocation(net, heavy, "ambulance", max_moves=2)
    s = sensitivity_analysis(net, heavy, plan, max_moves=2)
    assert s["runs"] == 2 * len({f.kind for f in net.facilities.values()}) + 5 + 2
    assert 0.0 <= s["identical_share"] <= 1.0
    assert plan.sensitivity is s


def test_coverage_sum_is_correctly_rounded_on_every_python():
    # Left-to-right float addition (sum() before Python 3.12) loses the two 1.0 weights:
    # 0.5 instead of the correctly rounded 0.5000000000000001.
    weights = [1e16, 1.0, 1.0, 1e16]
    demand = [DemandPoint(f"D{i}", f"D{i}", "population", f"N{i}", "X", w)
              for i, w in enumerate(weights)]
    times = {"D0": 0.0, "D1": 0.0, "D2": 0.0, "D3": 1e9}
    result = evaluate_coverage("ambulance", demand, times, 480.0)
    assert result.coverage == math.fsum(weights[:3]) / math.fsum(weights)
    assert result.coverage == 0.5000000000000001

"""Expected coverage over the Monte Carlo draws (jury C5)."""

from datetime import timedelta

import numpy as np
import pytest

from resiroute.access.coverage import GraphCache, service_coverage
from resiroute.access.expected import (
    DrawSampler,
    exceedance_draws,
    expected_coverage,
    multi_source_bounded,
    risk_rule_sensitivity,
)
from resiroute.core.vehicles import get_vehicle
from resiroute.demo_data import EVENT_TIME, OBSERVED_3H_MM_2026_10_14, demo_library
from resiroute.engine.passability import assess_passability
from resiroute.flood.selection import select_scenario
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def pas(net):
    sel = select_scenario(demo_library(), OBSERVED_3H_MM_2026_10_14, duration_min=180,
                          uncertain=True)
    flood = FloodPlugin(sel.selected, EVENT_TIME - timedelta(minutes=10), n_samples=200)
    return assess_passability(net, [flood.assess(net, EVENT_TIME)], EVENT_TIME)


def test_draws_reproduce_exceedance_probability(pas):
    sim = pas.assessments[0].flood
    for key in ("car", "ambulance_2x4"):
        v = get_vehicle(key)
        draws = exceedance_draws(sim, v, np.arange(sim.n_samples))
        assert np.allclose(draws.mean(axis=1), sim.exceedance(v))


def test_multi_source_bounded():
    adj = {"a": [("b", 1.0)], "b": [("c", 1.0)], "c": [], "d": [("c", 0.5)]}
    assert multi_source_bounded(adj, ["a", "d"], 10.0) == {"a": 0.0, "d": 0.0, "c": 0.5,
                                                          "b": 1.0}
    assert "c" not in multi_source_bounded(adj, ["a"], 1.5)


def test_expected_coverage_bounds(net, pas):
    e = expected_coverage(net, pas, "ambulance", n_draws=50)
    assert e.n_draws == 50
    det = service_coverage(net, pas, "ambulance", cache=GraphCache(net, pas))
    assert e.deterministic == pytest.approx(det.coverage)
    dry = service_coverage(net, None, "ambulance").coverage
    # planned routes cannot beat re-routing on the realised network, nor the dry network
    assert e.planned_route <= e.expected + 1e-12 <= dry + 1e-12
    assert all(0.0 <= p <= 1.0 for p in e.p_covered.values())
    out = e.to_dict()
    assert {"deterministic", "expected_rerouting", "expected_planned_route"} <= set(out)


def test_no_hazard_gives_deterministic_coverage(net):
    clear = assess_passability(net, [], EVENT_TIME)
    e = expected_coverage(net, clear, "ambulance", n_draws=5)
    assert e.expected == pytest.approx(e.deterministic)
    assert e.planned_route == pytest.approx(e.deterministic)


def test_sampler_is_shared_and_seeded(net, pas):
    s = DrawSampler(net, pas, 20, seed=1)
    a = expected_coverage(net, pas, "ambulance", sampler=s)
    b = expected_coverage(net, pas, "ambulance", n_draws=20, seed=1)
    assert a.expected == b.expected and a.planned_route == b.planned_route


def test_risk_rule_sensitivity_rows(net, pas):
    rows = risk_rule_sensitivity(net, pas, p_max_values=(0.1, None), stall_costs=(0.0, 900.0),
                                 n_draws=10)
    assert len(rows) == 4
    assert {r["emergency_p_max"] for r in rows} == {0.1, None}

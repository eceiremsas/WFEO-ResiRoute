"""Counterfactual plans for test B (jury E1)."""

from datetime import timedelta

import pytest

from resiroute.access.counterfactual import plan_counterfactuals, random_plans
from resiroute.access.coverage import team_positions
from resiroute.demo_data import (
    EVENT_TIME,
    FORECAST_3H_MM_2026_10_13,
    OBSERVED_3H_MM_2026_10_14,
    demo_library,
)
from resiroute.engine.passability import assess_passability
from resiroute.flood.selection import select_scenario
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network


@pytest.fixture(scope="module")
def setup():
    net = build_demo_network()
    lib = demo_library()
    obs = select_scenario(lib, OBSERVED_3H_MM_2026_10_14, duration_min=180).matched
    fc = select_scenario(lib, FORECAST_3H_MM_2026_10_13, duration_min=180,
                         uncertain=True).selected
    t0 = EVENT_TIME - timedelta(minutes=10)
    ref = assess_passability(net, [FloodPlugin(obs, t0, n_samples=100,
                                               rainfall_override_mm=OBSERVED_3H_MM_2026_10_14)
                                   .assess(net, EVENT_TIME)], EVENT_TIME)
    fore = assess_passability(net, [FloodPlugin(fc, t0, n_samples=100).assess(net, EVENT_TIME)],
                              EVENT_TIME)
    return net, ref, fore


def test_random_plans_are_feasible_and_seeded(setup):
    net, _, _ = setup
    a = random_plans(net, "ambulance", 3, 5, seed=1)
    assert a == random_plans(net, "ambulance", 3, 5, seed=1)
    home = team_positions(net, "ambulance")
    districts = {net.nodes[n].district for n in home.values()}
    for p in a:
        assert sum(p[t] != home[t] for t in home) <= 3
        assert {net.nodes[n].district for n in p.values()} >= districts


def test_counterfactual_table(setup):
    net, ref, fore = setup
    cf = plan_counterfactuals(net, ref, fore, "ambulance", 3, n_random=5)
    plans = cf["plans"]
    assert set(plans) == {"no_moves", "random", "dry", "forecast", "hindcast"}
    # the greedy plan on the reference state is the best of the greedy plans there
    assert plans["hindcast"]["coverage"] >= plans["no_moves"]["coverage"]
    assert plans["random"]["min"] <= plans["random"]["coverage"] <= plans["random"]["max"]
    v = cf["value_of_forecast"]
    if plans["hindcast"]["coverage"] > plans["dry"]["coverage"]:
        expected = ((plans["forecast"]["coverage"] - plans["dry"]["coverage"])
                    / (plans["hindcast"]["coverage"] - plans["dry"]["coverage"]))
        assert v == pytest.approx(expected, abs=1e-3)
    else:
        assert v is None

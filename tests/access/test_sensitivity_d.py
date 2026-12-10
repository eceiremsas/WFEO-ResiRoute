"""Test D: perturbations that can change the plan (jury E2)."""

import pytest

from resiroute.access.relocation import plan_relocation, sensitivity_analysis
from resiroute.network.demo import build_demo_network
from resiroute.network.model import RoadNetwork


@pytest.fixture(scope="module")
def hospitals_only():
    data = build_demo_network().to_dict()
    data["facilities"] = [f for f in data["facilities"] if f["kind"] == "hospital"]
    return RoadNetwork.from_dict(data)


def test_single_kind_weight_runs_are_skipped(hospitals_only):
    plan = plan_relocation(hospitals_only, None, "ambulance", 3)
    s = sensitivity_analysis(hospitals_only, None, plan, 3)
    assert [x["run"] for x in s["skipped"]] == ["weight[hospital] x0.5", "weight[hospital] x1.5"]
    assert not any(label.startswith("weight[") for label in s["unstable_cases"])
    assert s["runs"] == 5 + 2  # random joint perturbations + thresholds
    assert s["identical_by_group"].keys() == {"random_weights", "threshold"}


def test_random_weights_are_seeded_and_optional(hospitals_only):
    plan = plan_relocation(hospitals_only, None, "ambulance", 3)
    a = sensitivity_analysis(hospitals_only, None, plan, 3, n_random=3, seed=7)
    b = sensitivity_analysis(hospitals_only, None, plan, 3, n_random=3, seed=7)
    assert a == b
    none = sensitivity_analysis(hospitals_only, None, plan, 3, n_random=0)
    assert none["runs"] == 2


def test_multi_kind_network_keeps_kind_runs():
    net = build_demo_network()
    plan = plan_relocation(net, None, "ambulance", 3)
    s = sensitivity_analysis(net, None, plan, 3, n_random=0)
    kinds = {f.kind for f in net.facilities.values()}
    assert s["runs"] == 2 * len(kinds) + 2 and not s["skipped"]

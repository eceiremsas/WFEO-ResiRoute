"""Person-weighted demand (jury C3, C4)."""

import pytest

from resiroute.access.coverage import demand_points, evaluate_coverage, service_coverage
from resiroute.network.demo import build_demo_network
from resiroute.network.model import (
    FACILITY_WEIGHTS,
    PERSON_WEIGHTS,
    RR_ELDERLY,
    Facility,
)


def test_population_cell_counts_people():
    f = Facility("P", "p", "population", "n", "D", population=1000, elderly_share=0.1)
    assert f.person_weight == pytest.approx(1000 * (1 + (RR_ELDERLY - 1) * 0.1))
    assert RR_ELDERLY == pytest.approx(90 / 39)


def test_facility_counts_occupants_times_multiplier():
    default = Facility("C", "c", "care_home", "n", "D")
    pw = PERSON_WEIGHTS["care_home"]
    assert default.person_weight == pytest.approx(pw.occupants * pw.multiplier)
    sized = Facility("C", "c", "care_home", "n", "D", population=10)
    assert sized.person_weight == pytest.approx(10 * pw.multiplier)


def test_every_facility_kind_has_a_stated_basis():
    assert set(PERSON_WEIGHTS) == set(FACILITY_WEIGHTS)
    assert all(w.basis and w.occupants > 0 and w.multiplier >= 1 for w in PERSON_WEIGHTS.values())
    assert "disability_home" in PERSON_WEIGHTS


def test_demo_demand_has_people_and_disability_homes():
    net = build_demo_network()
    kinds = {f.kind for f in net.facilities.values()}
    assert {"population", "disability_home", "dialysis", "care_home"} <= kinds
    persons = demand_points(net)
    points = demand_points(net, scheme="points")
    share_pop = (sum(d.weight for d in persons if d.kind == "population")
                 / sum(d.weight for d in persons))
    assert share_pop > 0.9  # people dominate, not facility counts
    assert {d.demand_id for d in persons} == {d.demand_id for d in points}
    with pytest.raises(ValueError):
        demand_points(net, scheme="beds")


def test_weight_scale_by_demand_id_and_by_kind_report():
    net = build_demo_network()
    base = {d.demand_id: d.weight for d in demand_points(net)}
    scaled = {d.demand_id: d.weight for d in demand_points(net, weight_scale={"D1": 2.0})}
    assert scaled["D1"] == pytest.approx(2 * base["D1"]) and scaled["D2"] == base["D2"]
    cov = service_coverage(net, None, "ambulance")
    assert set(cov.by_kind) >= {"population", "dialysis"}
    assert "by_kind" in cov.to_dict()


def test_coverage_counts_people_not_points():
    net = build_demo_network()
    demand = [d for d in demand_points(net) if d.kind == "population"][:2]
    big, small = sorted(demand, key=lambda d: -d.weight)
    res = evaluate_coverage("ambulance", demand, {big.demand_id: 0.0}, 480)
    assert res.coverage == pytest.approx(big.weight / (big.weight + small.weight))

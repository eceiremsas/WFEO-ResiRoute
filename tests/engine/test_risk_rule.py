"""Risk-averse routing rule for emergency vehicles (jury C5, B5)."""

from datetime import UTC, datetime

import pytest

from resiroute.core.status import LinkStatus, classify_status
from resiroute.core.vehicles import get_vehicle
from resiroute.engine.passability import LinkState, PassabilityResult
from resiroute.engine.routing import (
    STATUS_RULE_ONLY,
    RoutingOptions,
    link_weight,
    route_reliability,
    shortest_route,
    vehicle_graph,
)
from resiroute.network.model import Node, RoadLink, RoadNetwork
from resiroute.provenance import Provenance

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


def triangle() -> RoadNetwork:
    """a-b direct (1 km) or a-c-b detour (2 x 1.5 km), all at 36 km/h."""
    nodes = [Node("a", 41.0, 29.0, "X"), Node("b", 41.0, 29.01, "X"),
             Node("c", 41.01, 29.005, "X")]
    links = [RoadLink("ab", "a", "b", 1000.0, "local", 36.0, "ab", "X"),
             RoadLink("ac", "a", "c", 1500.0, "local", 36.0, "ac", "X"),
             RoadLink("cb", "c", "b", 1500.0, "local", 36.0, "cb", "X")]
    return RoadNetwork("triangle", nodes, links, provenance=Provenance.SYNTHETIC)


def passability(net: RoadNetwork, p_ab: float | None, current: bool = True
                ) -> PassabilityResult:
    states = {}
    for v in ("car", "ambulance_2x4"):
        per = {}
        for lid in net.links:
            p = p_ab if lid == "ab" else 0.0
            per[lid] = LinkState(lid, v, p, classify_status(p, current), current)
        states[v] = per
    return PassabilityResult(states, [], NOW, Provenance.SYNTHETIC)


def test_emergency_route_avoids_likely_closed_link():
    net = triangle()
    pas = passability(net, 0.5)
    assert pas.status("ab", "ambulance_2x4") is LinkStatus.LIKELY_CLOSED
    amb = shortest_route(net, vehicle_graph(net, "ambulance_2x4", pas), "a", "b")
    assert amb.link_ids == ["ac", "cb"]
    # the v1.2 status rule still routes the ambulance through the 50 % link
    old = vehicle_graph(net, "ambulance_2x4", pas, options=STATUS_RULE_ONLY)
    assert "ab" in {d["link_id"] for _, _, d in old.edges(data=True)}


def test_civil_classes_keep_status_rule():
    net = triangle()
    g = vehicle_graph(net, "car", passability(net, 0.5))
    assert "ab" in {d["link_id"] for _, _, d in g.edges(data=True)}


def test_expected_delay_below_cutoff():
    net = triangle()
    amb = get_vehicle("ambulance_2x4")
    w0, _ = link_weight(net.links["ab"], amb, passability(net, 0.0))
    w, status = link_weight(net.links["ab"], amb, passability(net, 0.2))
    # 0.2 is above the likely-closed label threshold, but a current probability below the
    # emergency cut-off is priced by its expected delay, not by the status penalty
    assert status is LinkStatus.LIKELY_CLOSED
    assert w == pytest.approx(w0 + 0.2 * 900.0)
    w_cheap, _ = link_weight(net.links["ab"], amb, passability(net, 0.2),
                             options=RoutingOptions(stall_cost_s=0.0))
    assert w_cheap == pytest.approx(w0)


def test_cutoff_is_a_parameter():
    net = triangle()
    amb = get_vehicle("ambulance_2x4")
    pas = passability(net, 0.2)
    assert link_weight(net.links["ab"], amb, pas, options=RoutingOptions(0.1)) is None
    assert link_weight(net.links["ab"], amb, pas, options=RoutingOptions(0.3)) is not None
    with pytest.raises(ValueError):
        RoutingOptions(emergency_p_max=0.0)


def test_unknown_or_stale_probability_keeps_penalty():
    net = triangle()
    amb = get_vehicle("ambulance_2x4")
    t = net.links["ab"].free_travel_time_s
    w, status = link_weight(net.links["ab"], amb, passability(net, None, current=False))
    assert status is LinkStatus.LIKELY_CLOSED and w == pytest.approx(4 * t + 180)
    w, _ = link_weight(net.links["ab"], amb, passability(net, 0.1, current=False))
    assert w == pytest.approx(4 * t + 180)


def test_route_reliability_is_product_of_link_survival():
    net = triangle()
    pas = passability(net, 0.05)  # below the civilian likely-closed threshold (0.10)
    car = shortest_route(net, vehicle_graph(net, "car", pas), "a", "b", pas, "car")
    assert car.link_ids == ["ab"] and car.reliability == pytest.approx(0.95)
    assert car.to_dict()["reliability"] == 0.95
    r, unknown = route_reliability(["ab", "ac"], passability(net, None, current=False), "car")
    assert r == 1.0 and unknown == 1
    assert route_reliability(["ab"], None, "car") == (1.0, 0)

from datetime import UTC, datetime, timedelta

import pytest

from resiroute.core.status import LinkStatus
from resiroute.core.vehicles import FLOW_HAZARD_FLOOR_M
from resiroute.engine import (
    assess_passability,
    shortest_route,
    transit_line_status,
    travel_times_from,
    vehicle_graph,
)
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FieldReport, FieldReportPlugin, FloodPlugin
from resiroute.network.demo import build_demo_network
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)
LIB = ScenarioLibrary()


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def heavy(net):
    s = LIB.find(50, 60, "uniform", "working", "wet")
    a = FloodPlugin(s, NOW - timedelta(minutes=15), n_samples=300).assess(net, NOW)
    return assess_passability(net, [a], NOW)


def test_no_hazard_means_no_known_obstruction(net):
    r = assess_passability(net, [], NOW, vehicles=["car"])
    assert r.counts("car")["no_known_obstruction"] == len(net.links)
    assert r.provenance is Provenance.SYNTHETIC


def test_vehicle_monotonicity(heavy):
    """A link closed to a high-water vehicle is closed to an ambulance too.

    Probabilities are monotone across classes; status labels are monotone within each threshold
    group (emergency classes use the stricter 0.05 likely-closed threshold).
    """
    order = ["ambulance_2x4", "car", "large_suv", "fire_high_water"]
    for lid in heavy.states["car"]:
        p = [heavy.states[v][lid].p_block for v in order]
        assert p == sorted(p, reverse=True), lid
        for group in (["car", "large_suv"], ["ambulance_2x4", "fire_high_water"]):
            sev = [heavy.status(lid, v).severity for v in group]
            assert sev == sorted(sev, reverse=True), lid


def test_flowing_water_closes_2x4_ambulance_first(net, heavy):
    torrents = [lid for lid, lk in net.links.items() if lk.hydro.kind == "torrent"]
    for lid in torrents:
        assert heavy.status(lid, "ambulance_2x4").severity >= heavy.status(lid, "car").severity
        st = heavy.states["ambulance_2x4"][lid]
        if st.depth_p90_m <= FLOW_HAZARD_FLOOR_M and st.velocity_p50_ms < 3.0:
            # A few centimetres of sheet flow no longer close the 2x4 by a coding rule (B1).
            assert st.status is not LinkStatus.CLOSED, lid


def test_differential_links_exist(heavy):
    diff = heavy.differential_links(open_for="large_suv", closed_for="ambulance_2x4")
    assert diff, "expected links open for SUVs but closed for 2x4 ambulances"


def test_stale_flood_data_is_never_unobstructed(net):
    s = LIB.find(2, 30, "uniform", "working", "dry")
    stale = FloodPlugin(s, NOW - timedelta(hours=5), n_samples=50).assess(net, NOW)
    r = assess_passability(net, [stale], NOW, vehicles=["car"])
    for lid, link in net.links.items():
        if link.hydro.kind in {"underpass", "sag", "torrent"}:
            assert r.status(lid, "car") is not LinkStatus.NO_KNOWN_OBSTRUCTION


def test_missing_hydrology_is_likely_closed(net):
    clone = RoadNetwork.from_dict(net.to_dict())
    missing = next(iter(clone.links))
    clone.links[missing].hydro = None
    s = LIB.find(2, 30, "uniform", "working", "dry")
    a = FloodPlugin(s, NOW, n_samples=20).assess(clone, NOW)
    assert any("lack hydrological data" in n for n in a.notes)
    r = assess_passability(clone, [a], NOW, vehicles=["car"])
    assert r.state(missing, "car").p_block is None
    assert r.status(missing, "car") is LinkStatus.LIKELY_CLOSED


def test_field_report_combines_with_flood(net, heavy):
    s = LIB.find(50, 60, "uniform", "working", "wet")
    flood = FloodPlugin(s, NOW, n_samples=300).assess(net, NOW)
    open_link = heavy.links_with_status("fire_high_water", LinkStatus.NO_KNOWN_OBSTRUCTION)[0]
    rep = FieldReportPlugin([FieldReport("r", open_link, "collapse", NOW, "crew", verified_at=NOW)])
    r = assess_passability(net, [flood, rep.assess(net, NOW)], NOW, vehicles=["fire_high_water"])
    st = r.state(open_link, "fire_high_water")
    assert st.status is LinkStatus.CLOSED
    assert "field_report" in st.drivers


def test_closed_links_removed_from_vehicle_graph(net, heavy):
    closed = heavy.links_with_status("ambulance_2x4", LinkStatus.CLOSED)
    g = vehicle_graph(net, "ambulance_2x4", heavy)
    present = {d["link_id"] for _, _, d in g.edges(data=True)}
    assert not present & set(closed)


def test_hazard_slows_travel(net, heavy):
    base = vehicle_graph(net, "car")
    hit = vehicle_graph(net, "car", heavy)
    t_base = travel_times_from(base, ["n0000"])
    t_hit = travel_times_from(hit, ["n0000"])
    common = set(t_base) & set(t_hit)
    assert all(t_hit[n] >= t_base[n] - 1e-6 for n in common)
    assert sum(t_hit[n] for n in common) > sum(t_base[n] for n in common)


def test_shortest_route_and_unreachable(net):
    g = vehicle_graph(net, "car")
    route = shortest_route(net, g, "n0000", "n1113")
    assert route is not None and route.nodes[0] == "n0000" and route.nodes[-1] == "n1113"
    assert route.length_m > 0 and len(route.link_ids) == len(route.nodes) - 1
    assert shortest_route(net, g, "n0000", "nope") is None


def test_congestion_multiplier(net):
    g1 = vehicle_graph(net, "ambulance_2x4")
    some = next(iter(net.links))
    g2 = vehicle_graph(net, "ambulance_2x4", congestion={some: 2.0})
    lk = net.links[some]
    assert g2[lk.u][lk.v]["weight"] == pytest.approx(2 * g1[lk.u][lk.v]["weight"])


def test_transit_line_status(net, heavy):
    lines = {x["line_id"]: x for x in transit_line_status(net, heavy)}
    assert lines["M5"]["status"] == "running" and lines["M5"]["safe_alternative"]
    assert any(x["status"] != "running" for x in lines.values() if x["mode"] == "bus")


def test_same_threshold_differential_is_a_subset_of_the_label_differential():
    from resiroute.pipeline import run_scenario
    from resiroute.service import ResiRouteService

    svc = ResiRouteService(n_samples=100)
    sid = "T050-D180-north_convective-working-wet"
    run = run_scenario(svc.network, svc._plugins(sid, ("flood",)), svc.now, sid,
                       expected_draws=None)
    labels = set(run.passability.differential_links("large_suv", "ambulance_2x4"))
    same = set(run.passability.differential_same_threshold("large_suv", "ambulance_2x4"))
    assert same and same <= labels
    assert "same_threshold" in run.brief()["differential"]

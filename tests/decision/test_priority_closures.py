"""Corridor-priority closures: screened evaluation equals brute force; large-network cap."""

from datetime import UTC, datetime, timedelta

import pytest

from resiroute.access.coverage import GraphCache, service_coverage
from resiroute.access.relocation import MIN_MOVE_GAIN
from resiroute.decision import recommendations as rec
from resiroute.decision.recommendations import civil_congestion, corridor_priority_closures
from resiroute.engine import assess_passability
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)
SURGE = {"Beykoz": 1.5, "Çekmeköy": 1.2}


def brute_force(network, passability, service, surge, positions=None):
    """The original algorithm: one full coverage evaluation per congested link."""
    congestion = civil_congestion(network, passability)
    base = service_coverage(network, passability, service, positions, surge,
                            cache=GraphCache(network, passability, congestion))
    ranked = []
    for lid in sorted(congestion):
        relieved = dict(congestion)
        relieved.pop(lid)
        cov = service_coverage(network, passability, service, positions, surge,
                               cache=GraphCache(network, passability, relieved))
        gain = cov.coverage - base.coverage
        if gain >= MIN_MOVE_GAIN:
            link = network.links[lid]
            ranked.append({"link_id": lid, "name": link.name, "district": link.district,
                           "coverage_gain": round(gain, 4),
                           "coverage_with_closure": round(cov.coverage, 4),
                           "coverage_congested": round(base.coverage, 4)})
    ranked.sort(key=lambda x: (-x["coverage_gain"], x["link_id"]))
    return ranked


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module", params=[(10, "working", "dry"), (50, "working", "wet"),
                                        (100, "pump_failure", "wet")])
def passability(request, net):
    rp, drainage, soil = request.param
    s = ScenarioLibrary().find(rp, 60, "uniform", drainage, soil)
    flood = FloodPlugin(s, NOW - timedelta(minutes=10), n_samples=100).assess(net, NOW)
    return assess_passability(net, [flood], NOW)


@pytest.mark.parametrize("service", ["ambulance", "fire"])
@pytest.mark.parametrize("surge", [None, SURGE])
def test_screened_ranking_equals_brute_force(net, passability, service, surge):
    expected = brute_force(net, passability, service, surge)
    got = corridor_priority_closures(net, passability, service=service, top_n=10_000,
                                     surge=surge)
    assert got == expected
    assert corridor_priority_closures(net, passability, service=service, top_n=10_000,
                                      surge=surge, max_candidates=None) == expected


def test_screened_ranking_with_moved_teams(net, passability):
    ambulances = sorted(t.team_id for t in net.teams.values() if t.service == "ambulance")
    positions = {t: net.staging_nodes[i] for i, t in enumerate(ambulances)}
    assert corridor_priority_closures(net, passability, positions, top_n=10_000) \
        == brute_force(net, passability, "ambulance", None, positions)


def test_demo_network_is_below_the_large_network_cap(net):
    assert len(net.links) <= rec.LARGE_NETWORK_LINKS


def test_cap_on_large_networks_is_deterministic(net, passability, monkeypatch):
    full = corridor_priority_closures(net, passability, top_n=10_000, max_candidates=None)
    monkeypatch.setattr(rec, "LARGE_NETWORK_LINKS", 10)
    monkeypatch.setattr(rec, "DEFAULT_MAX_PRIORITY_CANDIDATES", 3)
    capped = corridor_priority_closures(net, passability, top_n=10_000)
    assert len(capped) <= 3
    assert capped == corridor_priority_closures(net, passability, top_n=10_000)
    assert capped == corridor_priority_closures(net, passability, top_n=10_000,
                                                max_candidates=3)
    # every capped entry is exact (same numbers as the uncapped evaluation)
    assert all(c in full for c in capped)
    assert corridor_priority_closures(net, passability, max_candidates=0) == []
    assert corridor_priority_closures(net, passability, top_n=10_000,
                                      max_candidates=10_000) == full


def test_invalid_cap_is_refused(net, passability):
    with pytest.raises(ValueError):
        corridor_priority_closures(net, passability, max_candidates=-1)

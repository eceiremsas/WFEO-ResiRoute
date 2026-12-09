"""Directed routing graph from OSM ``oneway`` (jury C1)."""

import networkx as nx
import pytest

from resiroute.access.coverage import GraphCache
from resiroute.engine.routing import shortest_route, travel_times_from, vehicle_graph
from resiroute.network.demo import build_demo_network
from resiroute.network.model import Node, RoadLink, RoadNetwork
from resiroute.network.osm import network_from_osmnx_graph, oneway_direction
from resiroute.provenance import Provenance


@pytest.mark.parametrize(("tags", "expected"), [
    ({"oneway": "yes"}, 1), ({"oneway": True}, 1), ({"oneway": "1"}, 1),
    ({"oneway": "-1"}, -1), ({"oneway": "no"}, 0), ({"oneway": False}, 0), ({}, 0),
    ({"highway": "motorway"}, 1), ({"highway": "motorway", "oneway": "no"}, 0),
    ({"junction": "roundabout"}, 1), ({"oneway": "reversible"}, 0),
    ({"highway": ["motorway", "trunk"]}, 1),
])
def test_oneway_direction(tags, expected):
    assert oneway_direction(tags) == expected


def square(oneway_ab: bool) -> RoadNetwork:
    """a-b (1 km) plus the detour a-c-d-b (3 x 1 km), all at 36 km/h."""
    nodes = [Node(n, 41.0, 29.0 + i / 100, "X") for i, n in enumerate("abcd")]
    links = [RoadLink("ab", "a", "b", 1000.0, "local", 36.0, "ab", "X", oneway=oneway_ab),
             RoadLink("ac", "a", "c", 1000.0, "local", 36.0, "ac", "X"),
             RoadLink("cd", "c", "d", 1000.0, "local", 36.0, "cd", "X"),
             RoadLink("db", "d", "b", 1000.0, "local", 36.0, "db", "X")]
    return RoadNetwork("square", nodes, links, provenance=Provenance.SYNTHETIC)


def test_oneway_link_is_one_arc():
    net = square(oneway_ab=True)
    g = vehicle_graph(net, "car")
    assert isinstance(g, nx.DiGraph)
    assert g.has_edge("a", "b") and not g.has_edge("b", "a")
    assert travel_times_from(g, ["a"])["b"] == pytest.approx(100.0)
    assert travel_times_from(g, ["b"])["a"] == pytest.approx(300.0)
    assert shortest_route(net, g, "b", "a").link_ids == ["db", "cd", "ac"]
    two_way = vehicle_graph(square(oneway_ab=False), "car")
    assert two_way.has_edge("b", "a")


def test_times_to_node_use_the_reversed_graph():
    cache = GraphCache(square(oneway_ab=True), None)
    assert cache.times_within("car", "a", 1e9)["b"] == pytest.approx(100.0)
    assert cache.times_to_within("car", "a", 1e9)["b"] == pytest.approx(300.0)


def test_oneway_serialisation_keeps_old_fingerprint():
    demo = build_demo_network()
    assert not demo.directed
    assert all("oneway" not in lk for lk in demo.to_dict()["links"])
    net = square(oneway_ab=True)
    back = RoadNetwork.from_dict(net.to_dict())
    assert back.links["ab"].oneway and not back.links["ac"].oneway and back.directed


def test_osmnx_oneway_edges_stay_directed():
    g = nx.MultiDiGraph()
    for i in (1, 2, 3):
        g.add_node(i, x=29.0 + i / 100, y=41.0)
    g.add_edge(1, 2, key=0, highway="primary", length=840.0, oneway=True)
    g.add_edge(2, 1, key=0, highway="primary", length=860.0, oneway=True)  # other carriageway
    g.add_edge(2, 3, key=0, highway="residential", length=500.0, oneway=False)
    g.add_edge(3, 2, key=0, highway="residential", length=500.0, oneway=False)
    net = network_from_osmnx_graph(g, "t", district_of=lambda lat, lon: "D")
    assert len(net.links) == 3
    oneway = sorted((lk.u, lk.v) for lk in net.links.values() if lk.oneway)
    assert oneway == [("1", "2"), ("2", "1")]

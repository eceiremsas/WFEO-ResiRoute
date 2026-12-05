import networkx as nx
import pytest

from resiroute.network.demo import UNDERPASSES, build_demo_network
from resiroute.network.model import Facility, Node, RoadLink, RoadNetwork, haversine_m
from resiroute.network.osm import classify_osm_edge, network_from_osmnx_graph
from resiroute.provenance import Provenance


@pytest.fixture(scope="module")
def demo():
    return build_demo_network()


def test_demo_is_deterministic_and_synthetic(demo):
    again = build_demo_network()
    assert demo.to_dict() == again.to_dict()
    assert demo.provenance is Provenance.SYNTHETIC
    assert "synthetic" in demo.name


def test_demo_is_connected_and_sized(demo):
    g = demo.base_graph()
    assert nx.is_connected(g)
    assert len(demo.nodes) == 168
    assert 250 < len(demo.links) < 320
    assert set(demo.districts) == {"Beykoz", "Çekmeköy", "Üsküdar", "Ümraniye"}


def test_demo_contains_proposal_features(demo):
    kinds = demo.summary()["link_kinds"]
    assert kinds["underpass"] == len(UNDERPASSES)
    assert kinds["torrent"] > 5 and kinds["sag"] == 14
    not_inventoried = [lk for lk in demo.hydro_links() if lk.kind == "underpass"
                       and not lk.inventory_geometry]
    assert len(not_inventoried) == 2
    assert any(lk.structure == "bridge" for lk in demo.links.values())
    assert any(lk.hydro.dem_artifact == "bridge_dam" for lk in demo.links.values())
    assert {s.kind for s in demo.stations.values()} == {"ambulance", "fire", "afad"}
    metro = demo.transit_lines["M5"]
    assert not metro.flood_exposed


def test_every_district_has_an_ambulance_team(demo):
    covered = {t.district for t in demo.teams.values() if t.service == "ambulance"}
    assert covered == set(demo.districts)


def test_facility_weights(demo):
    assert demo.facilities["D1"].weight == 5.0
    assert demo.facilities["C1"].weight == 4.0
    pop = next(f for f in demo.facilities.values() if f.kind == "population")
    assert pop.weight == pytest.approx(1.0 + pop.elderly_share)


def test_round_trip_serialisation(demo):
    clone = RoadNetwork.from_dict(demo.to_dict())
    assert clone.to_dict() == demo.to_dict()


def test_validation_rejects_dangling_links():
    with pytest.raises(ValueError, match="unknown node"):
        RoadNetwork("x", [Node("a", 0, 0, "d")], [RoadLink("l", "a", "b", 10, "local", 30, "", "d")])
    with pytest.raises(ValueError):
        RoadNetwork("x", [Node("a", 0, 0, "d")], [],
                    facilities=[Facility("f", "f", "school", "zz", "d")])


def test_haversine_one_degree_latitude():
    assert haversine_m(41, 29, 42, 29) == pytest.approx(111_195, rel=1e-3)


def test_osm_tag_classification():
    assert classify_osm_edge({"tunnel": "yes"}) == ("tunnel", "underpass")
    assert classify_osm_edge({"layer": "-1"}) == ("tunnel", "underpass")
    assert classify_osm_edge({"bridge": "yes", "layer": "1"}) == ("bridge", "street")
    assert classify_osm_edge({"highway": "primary"}) == ("road", "street")
    assert classify_osm_edge({"tunnel": "no"}) == ("road", "street")


def test_osmnx_graph_conversion_merges_directions():
    g = nx.MultiDiGraph()
    g.add_node(1, x=29.0, y=41.0)
    g.add_node(2, x=29.01, y=41.0)
    g.add_node(3, x=29.02, y=41.0)
    g.add_edge(1, 2, key=0, highway="primary", length=840.0, maxspeed="50", name="Cad")
    g.add_edge(2, 1, key=0, highway="primary", length=840.0)
    g.add_edge(2, 3, key=0, highway=["residential"], length=840.0, tunnel="yes")
    net = network_from_osmnx_graph(g, "test", district_of=lambda lat, lon: "D")
    assert len(net.links) == 2
    kinds = sorted(lk.hydro.kind for lk in net.links.values())
    assert kinds == ["street", "underpass"]
    primary = next(lk for lk in net.links.values() if lk.road_class == "primary")
    assert primary.free_speed_kmh == 50.0
    assert net.provenance is Provenance.MEASURED
    assert "OpenStreetMap" in net.attribution

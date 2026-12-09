"""OSM import of 112 stations and vulnerable facilities (jury C3)."""

import pytest

from resiroute.network.osm import (
    capacity_of,
    demand_from_overpass,
    demand_kind,
    is_ambulance_station,
    overpass_demand_query,
)


@pytest.mark.parametrize(("tags", "kind"), [
    ({"healthcare": "dialysis"}, "dialysis"),
    ({"amenity": "clinic", "healthcare:speciality": "nephrology;dialysis"}, "dialysis"),
    ({"amenity": "social_facility", "social_facility": "nursing_home"}, "care_home"),
    ({"amenity": "social_facility", "social_facility:for": "senior"}, "care_home"),
    ({"amenity": "social_facility", "social_facility:for": "disabled"}, "disability_home"),
    ({"amenity": "social_facility", "social_facility": "food_bank"}, None),
    ({"amenity": "nursing_home"}, "care_home"),
    ({"healthcare": "birthing_centre"}, "maternity"),
    ({"amenity": "hospital", "healthcare:speciality": "obstetrics"}, "maternity"),
    ({"amenity": "school"}, "school"),
    ({"amenity": "cafe"}, None),
])
def test_demand_kind(tags, kind):
    assert demand_kind(tags) == kind


def test_capacity_and_station_tags():
    assert capacity_of({"capacity": "120"}) == 120
    assert capacity_of({"capacity": "about 40"}) == 0
    assert capacity_of({}) == 0
    assert is_ambulance_station({"emergency": "ambulance_station"})
    assert not is_ambulance_station({"amenity": "hospital"})


def test_query_and_conversion():
    q = overpass_demand_query((28.5, 40.8, 29.45, 41.32))
    assert '"emergency"="ambulance_station"' in q and "(40.8,28.5,41.32,29.45)" in q
    elements = [
        {"type": "node", "id": 1, "lat": 41.0, "lon": 29.0,
         "tags": {"emergency": "ambulance_station", "name": "112 A"}},
        {"type": "way", "id": 2, "center": {"lat": 41.01, "lon": 29.01},
         "tags": {"healthcare": "dialysis", "capacity": "30"}},
        {"type": "node", "id": 3, "lat": 41.02, "lon": 29.02, "tags": {"amenity": "cafe"}},
        {"type": "node", "id": 4, "tags": {"amenity": "school"}},  # no position
    ]
    facilities, stations = demand_from_overpass(elements, lambda la, lo: f"n{la:.2f}",
                                                lambda la, lo: "D")
    assert [s.station_id for s in stations] == ["AMB-node/1"]
    assert stations[0].node == "n41.00" and stations[0].kind == "ambulance"
    (f,) = facilities
    assert f.kind == "dialysis" and f.population == 30 and f.source == "osm:way/2"


def test_with_demand_replaces_synthetic_ambulances():
    from resiroute.network.demo import build_demo_network
    from resiroute.network.model import Facility, Station
    from resiroute.network.osm import with_demand

    net = build_demo_network()
    before = net.to_dict()
    extra = [Facility("dialysis-node/9", "D", "dialysis", "n0505", "Ümraniye", population=12),
             Facility("x", "off-network", "school", "nope", "X")]
    st = [Station("AMB-node/1", "112 A", "ambulance", "n0303", "Üsküdar"),
          Station("AMB-node/2", "112 B", "ambulance", "n0909", "Çekmeköy")]
    out = with_demand(net, extra, st)
    assert net.to_dict() == before  # input untouched
    amb = sorted(t.node for t in out.teams.values() if t.service == "ambulance")
    assert amb == ["n0303", "n0909"]
    assert any(t.service == "fire" for t in out.teams.values())
    assert "dialysis-node/9" in out.facilities and "x" not in out.facilities
    assert {"n0303", "n0909"} <= set(out.staging_nodes)
    assert "n0102" not in out.staging_nodes  # old synthetic ambulance station
    assert with_demand(net, extra).teams.keys() == net.teams.keys()

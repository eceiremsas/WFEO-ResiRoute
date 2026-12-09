"""OpenStreetMap import (optional dependency ``osmnx``).

Real deployments build the network from OSM. The importer converts an OSMnx graph into a
:class:`~resiroute.network.model.RoadNetwork` and derives first-cut hydrological attributes:

* ``tunnel=*`` or ``layer < 0`` on a drivable way -> underpass whose geometry is inventoried from
  OSM tags (proposal, section 4.2);
* ``bridge=*`` -> bridge structure (burned into the DEM);
* everything else -> street with conservative defaults;
* ``oneway`` (explicit, or implied by ``highway=motorway`` and ``junction=roundabout``) -> a
  one-way link from ``u`` to ``v``; ``oneway=-1`` is stored reversed. Divided carriageways are
  separate one-way ways in OSM and stay separate links.

Catchment areas, curve numbers (GCN250 / ESA WorldCover) and drainage capacities must be
attached afterwards from municipal records; until then the defaults below apply and every link
is labelled accordingly.

OSM data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from resiroute.flood.hydrology import HydroLink
from resiroute.network.model import Facility, Node, RoadLink, RoadNetwork, Station, Team
from resiroute.provenance import Provenance

OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"

SPEED_BY_HIGHWAY: dict[str, float] = {
    "motorway": 90.0,
    "trunk": 80.0,
    "primary": 60.0,
    "secondary": 50.0,
    "tertiary": 40.0,
    "residential": 30.0,
    "unclassified": 30.0,
    "service": 20.0,
    "living_street": 15.0,
}

DEFAULT_UNDERPASS = {"catchment_m2": 20000.0, "cn": 92.0, "drain_capacity_m3s": 0.15,
                     "pond_area_m2": 1200.0, "pumped": True}
DEFAULT_STREET = {"catchment_m2": 5000.0, "cn": 88.0, "drain_capacity_m3s": 0.2,
                  "pond_area_m2": 15000.0}


def _first(value: Any) -> Any:
    if isinstance(value, list | tuple):
        return value[0] if value else None
    return value


def _is_truthy_tag(value: Any) -> bool:
    value = _first(value)
    return value not in (None, "no", "0", 0, False)


def _layer(value: Any) -> int:
    try:
        return int(float(_first(value)))
    except (TypeError, ValueError):
        return 0


ONEWAY_FORWARD = ("yes", "true", "1")
ONEWAY_REVERSE = ("-1", "reverse")
IMPLIED_ONEWAY_HIGHWAY = ("motorway",)
IMPLIED_ONEWAY_JUNCTION = ("roundabout",)
"""Tags that imply ``oneway=yes`` per the OSM wiki (Key:oneway); ``oneway=no`` overrides."""


def oneway_direction(tags: dict) -> int:
    """Direction of travel of an OSM way: ``1`` along the way, ``-1`` against it, ``0`` both.

    Values that are neither one-way nor two-way (``reversible``, ``alternating``) count as
    two-way: the network has no time-of-day state.
    """
    raw = _first(tags.get("oneway"))
    value = str(raw).strip().lower() if raw is not None else None
    if raw is True:
        return 1
    if value in ONEWAY_FORWARD:
        return 1
    if value in ONEWAY_REVERSE:
        return -1
    if raw is False or value in ("no", "false", "0"):
        return 0
    if value is None and (_first(tags.get("highway")) in IMPLIED_ONEWAY_HIGHWAY
                          or _first(tags.get("junction")) in IMPLIED_ONEWAY_JUNCTION):
        return 1
    return 0


def classify_osm_edge(tags: dict) -> tuple[str, str]:
    """Return ``(structure, hydro_kind)`` for an OSM way's tags."""
    if _is_truthy_tag(tags.get("tunnel")) or _layer(tags.get("layer")) < 0:
        return "tunnel", "underpass"
    if _is_truthy_tag(tags.get("bridge")):
        return "bridge", "street"
    return "road", "street"


def network_from_osmnx_graph(
    graph: Any,
    name: str,
    district_of: Callable[[float, float], str] | None = None,
) -> RoadNetwork:
    """Convert an OSMnx ``MultiDiGraph`` into a :class:`RoadNetwork`.

    A two-way street appears in OSMnx as two edges (u->v and v->u); they are merged into one
    link. A one-way edge (OSMnx sets ``oneway=True`` and already orients ``oneway=-1`` ways)
    becomes a one-way link ``u -> v``.
    """
    district_of = district_of or (lambda lat, lon: "unknown")
    nodes = {}
    for nid, data in graph.nodes(data=True):
        lat, lon = float(data["y"]), float(data["x"])
        nodes[str(nid)] = Node(str(nid), lat, lon, district_of(lat, lon))

    seen: set[tuple[str, ...]] = set()
    links: list[RoadLink] = []
    for u, v, key, data in _iter_edges(graph):
        su, sv = str(u), str(v)
        oneway = oneway_direction(data) != 0
        pair = (su, sv, str(key)) if oneway else (min(su, sv), max(su, sv))
        if su == sv or pair in seen:
            continue
        seen.add(pair)
        highway = _first(data.get("highway")) or "unclassified"
        speed = _speed(data.get("maxspeed"), highway)
        structure, kind = classify_osm_edge(data)
        lid = f"osm-{su}-{sv}-{key}"
        district = nodes[su].district
        defaults = DEFAULT_UNDERPASS if kind == "underpass" else DEFAULT_STREET
        hydro = HydroLink(lid, district, kind, inventory_geometry=kind == "underpass", **defaults)
        geometry = []
        geom = data.get("geometry")
        if geom is not None and hasattr(geom, "coords"):
            geometry = [(float(y), float(x)) for x, y in geom.coords]
        links.append(
            RoadLink(
                link_id=lid,
                u=su,
                v=sv,
                length_m=max(float(data.get("length", 1.0)), 1.0),
                road_class=highway,
                free_speed_kmh=speed,
                name=str(_first(data.get("name")) or highway),
                district=district,
                structure=structure,
                hydro=hydro,
                geometry=geometry,
                oneway=oneway,
            )
        )
    return RoadNetwork(name, nodes.values(), links, provenance=Provenance.MEASURED,
                       attribution=OSM_ATTRIBUTION)


def _iter_edges(graph: Any) -> Iterable[tuple[Any, Any, Any, dict]]:
    if graph.is_multigraph():
        yield from graph.edges(keys=True, data=True)
    else:
        for u, v, data in graph.edges(data=True):
            yield u, v, 0, data


def _speed(maxspeed: Any, highway: str) -> float:
    value = _first(maxspeed)
    try:
        return float(str(value).split()[0])
    except (TypeError, ValueError, IndexError):
        return SPEED_BY_HIGHWAY.get(highway, 30.0)


def load_osm_network(place: str, district_of: Callable[[float, float], str] | None = None
                     ) -> RoadNetwork:  # pragma: no cover - requires network access
    """Download the drivable network of ``place`` with OSMnx and convert it."""
    try:
        import osmnx as ox
    except ImportError as exc:
        raise RuntimeError("OSM import requires the optional dependency: pip install "
                           "'resiroute[osm]'") from exc
    graph = ox.graph_from_place(place, network_type="drive", simplify=True)
    return network_from_osmnx_graph(graph, name=f"OSM: {place}", district_of=district_of)


# ------------------------------------------------------------------ demand and 112 stations
SOCIAL_FACILITY_KIND = {"senior": "care_home", "disabled": "disability_home"}
VULNERABLE_KINDS = ("dialysis", "care_home", "disability_home", "maternity", "school")


def demand_kind(tags: dict) -> str | None:
    """Facility kind of an OSM feature for the demand model, or ``None``.

    * ``healthcare=dialysis`` or ``healthcare:speciality`` containing ``dialysis`` -> dialysis;
    * ``amenity=social_facility`` (or legacy ``amenity=nursing_home``): ``social_facility=
      nursing_home`` or ``social_facility:for=senior`` -> care home, ``social_facility:for=
      disabled`` -> disability group home;
    * ``healthcare=birthing_centre`` or a ``healthcare:speciality`` containing ``obstetrics``
      -> maternity;
    * ``amenity=school`` -> school.
    """
    t = {k: str(_first(v)).lower() for k, v in tags.items() if v is not None}
    speciality = t.get("healthcare:speciality", "").replace(" ", "").split(";")
    if t.get("healthcare") == "dialysis" or "dialysis" in speciality:
        return "dialysis"
    if t.get("amenity") in ("social_facility", "nursing_home"):
        target = t.get("social_facility:for", "")
        if target in SOCIAL_FACILITY_KIND:
            return SOCIAL_FACILITY_KIND[target]
        if t.get("social_facility") == "nursing_home" or t.get("amenity") == "nursing_home":
            return "care_home"
        return None
    if t.get("healthcare") == "birthing_centre" or "obstetrics" in speciality:
        return "maternity"
    if t.get("amenity") == "school":
        return "school"
    return None


def is_ambulance_station(tags: dict) -> bool:
    """OSM ``emergency=ambulance_station`` (112 station)."""
    return str(_first(tags.get("emergency"))).lower() == "ambulance_station"


def capacity_of(tags: dict) -> int:
    """Occupants from the OSM ``capacity`` tag (``0`` if absent or not a number)."""
    try:
        return max(int(float(str(_first(tags.get("capacity"))).split()[0])), 0)
    except (TypeError, ValueError, IndexError):
        return 0


def overpass_demand_query(bbox: tuple[float, float, float, float], timeout: int = 180) -> str:
    """Overpass QL for 112 stations and vulnerable facilities in ``(min_lon, min_lat, max_lon,
    max_lat)``; ways and relations return their centre."""
    min_lon, min_lat, max_lon, max_lat = bbox
    b = f"{min_lat},{min_lon},{max_lat},{max_lon}"
    selectors = [
        '["emergency"="ambulance_station"]',
        '["healthcare"="dialysis"]',
        '["healthcare:speciality"~"dialysis|obstetrics"]',
        '["healthcare"="birthing_centre"]',
        '["amenity"="social_facility"]',
        '["amenity"="nursing_home"]',
        '["amenity"="school"]',
    ]
    body = "".join(f"nwr{s}({b});\n" for s in selectors)
    return f"[out:json][timeout:{timeout}];\n(\n{body});\nout center tags qt;\n"


def demand_from_overpass(
    elements: Iterable[dict],
    nearest_node: Callable[[float, float], str],
    district_of: Callable[[float, float], str],
) -> tuple[list[Facility], list[Station]]:
    """Facilities (vulnerable demand) and 112 stations from Overpass ``elements``.

    Each feature is snapped with ``nearest_node``; ``capacity`` becomes the occupant count. The
    source of every record is kept as ``osm:<type>/<id>``.
    """
    facilities: list[Facility] = []
    stations: list[Station] = []
    for el in elements:
        tags = el.get("tags") or {}
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        if lat is None or lon is None:
            continue
        ref = f"{el.get('type', 'node')}/{el['id']}"
        node = nearest_node(float(lat), float(lon))
        district = district_of(float(lat), float(lon))
        name = str(tags.get("name") or ref)
        if is_ambulance_station(tags):
            stations.append(Station(f"AMB-{ref}", name, "ambulance", node, district))
            continue
        kind = demand_kind(tags)
        if kind is not None:
            facilities.append(Facility(f"{kind}-{ref}", name, kind, node, district,
                                       population=capacity_of(tags), source=f"osm:{ref}"))
    return facilities, stations


def with_demand(
    network: RoadNetwork,
    facilities: Iterable[Facility] = (),
    stations: Iterable[Station] = (),
    ambulance_class: str = "ambulance_2x4",
    keep_facilities: bool = True,
) -> RoadNetwork:
    """A copy of ``network`` with extra demand and, if given, real 112 stations.

    When ``stations`` contains ambulance stations, the existing ambulance stations and teams
    (synthetic in the v1.2 Istanbul case: one per district at a hospital) are replaced by one
    ``ambulance_class`` team per real station, and the staging sites become the station nodes
    (plus the existing non-ambulance staging nodes). The input network is not modified, so its
    content fingerprint is unchanged.
    """
    data = network.to_dict()
    new_fac = [f for f in facilities if f.node in network.nodes]
    new_st = [s for s in stations if s.node in network.nodes]
    if not keep_facilities:
        data["facilities"] = []
    out = RoadNetwork.from_dict(data)
    out.facilities.update({f.facility_id: f for f in new_fac})
    amb = [s for s in new_st if s.kind == "ambulance"]
    if amb:
        old_nodes = {s.node for s in out.stations.values() if s.kind == "ambulance"}
        out.stations = {k: s for k, s in out.stations.items() if s.kind != "ambulance"}
        out.teams = {k: t for k, t in out.teams.items() if t.service != "ambulance"}
        out.staging_nodes = sorted((set(out.staging_nodes) - old_nodes)
                                   | {s.node for s in amb})
    for s in new_st:
        out.stations[s.station_id] = s
        if s.kind == "ambulance":
            tid = f"T-{s.station_id}"
            out.teams[tid] = Team(tid, s.station_id, ambulance_class, s.node, s.district,
                                  "ambulance")
    out.name = f"{network.name} + OSM demand"
    return out

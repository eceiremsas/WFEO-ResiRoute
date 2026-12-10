"""Road network domain model.

The network is deliberately independent of any GIS library so that the core engine runs anywhere.
Real networks are imported from OpenStreetMap with :mod:`resiroute.network.osm`; the demonstration
network is produced by :mod:`resiroute.network.demo`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field

import networkx as nx

from resiroute.flood.hydrology import HydroLink
from resiroute.provenance import Provenance

EARTH_RADIUS_M = 6_371_000.0

FACILITY_WEIGHTS: dict[str, float] = {
    "dialysis": 5.0,
    "care_home": 4.0,
    "disability_home": 4.0,
    "maternity": 3.0,
    "school": 3.0,
    "hospital": 3.0,
    "assembly_area": 2.0,
}
"""Demand weights (proposal, section 6.1). ``hospital`` and ``assembly_area`` are not weighted in
the proposal and use documented assumptions. Population cells weigh ``1 + share of 65+``.
These are the v1.2 *point* weights (``Facility.weight``, kept for the map symbols); coverage
counts people with :data:`PERSON_WEIGHTS` (``Facility.person_weight``)."""

RR_ELDERLY = 90.0 / 39.0
"""Ambulance use of people aged 65-84 relative to adults aged 25-64: 90 vs 37-41 transports per
1,000 per year in Tokyo (Tokuda et al. 2010, J Epidemiol 20(6):468-472, Table 1; 39 is the mean
of 37 and 41). Transfer to Istanbul is an assumption."""
RR_OLDEST_OLD = 250.0 / 39.0
"""Same source, residents aged 85-99 (250 per 1,000 per year)."""


@dataclass(frozen=True)
class PersonWeight:
    """Person-equivalent demand of one facility kind: ``occupants x multiplier``.

    ``occupants`` is used when the facility record has no ``population`` (e.g. an OSM
    ``capacity`` tag); ``multiplier`` is the expected emergency demand per occupant relative to
    an average resident. ``basis`` states where each number comes from.
    """

    occupants: float
    multiplier: float
    basis: str


PERSON_WEIGHTS: dict[str, PersonWeight] = {
    "dialysis": PersonWeight(
        20.0, 3.0, "assumption: about 20 patients on one shift; multiplier 3 for "
        "time-critical, high-acuity patients (missed sessions are life-threatening)"),
    "care_home": PersonWeight(
        50.0, RR_OLDEST_OLD, "occupants: assumption (50 residents); multiplier: ambulance use "
        "of residents aged 85+ vs adults 25-64, Tokuda et al. 2010"),
    "disability_home": PersonWeight(
        20.0, RR_ELDERLY, "assumption: 20 residents; multiplier taken equal to the 65-84 "
        "ratio of Tokuda et al. 2010 (no source read for disability group homes)"),
    "maternity": PersonWeight(
        20.0, 2.0, "assumption: 20 obstetric beds; multiplier 2 for obstetric emergencies"),
    "school": PersonWeight(
        500.0, 1.0, "assumption: 500 pupils in school hours; children are not a high-use "
        "group (multiplier 1)"),
    "hospital": PersonWeight(
        200.0, 1.0, "assumption: 200 in-patients; a hospital is a demand point only in the "
        "v1.2 Istanbul case, where it stands in for the population around it"),
    "assembly_area": PersonWeight(
        100.0, 1.0, "assumption: 100 people sheltering"),
}
"""Person-equivalent weights (jury C4). Population cells weigh
``population x (1 + (RR_ELDERLY - 1) x share of 65+)``."""

FACILITY_LABELS_TR: dict[str, str] = {
    "dialysis": "Diyaliz merkezi",
    "care_home": "Bakım evi",
    "disability_home": "Engelli bakım evi",
    "maternity": "Doğumevi",
    "school": "Okul",
    "hospital": "Hastane",
    "assembly_area": "Toplanma alanı",
    "population": "Nüfus hücresi",
}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class Node:
    node_id: str
    lat: float
    lon: float
    district: str


@dataclass
class RoadLink:
    """A road segment between two nodes, drivable both ways unless ``oneway``."""

    link_id: str
    u: str
    v: str
    length_m: float
    road_class: str
    free_speed_kmh: float
    name: str
    district: str
    structure: str = "road"
    """``road``, ``bridge``, ``viaduct`` or ``tunnel`` (used by the earthquake plug-in)."""
    slope: float = 0.01
    hydro: HydroLink | None = None
    geometry: list[tuple[float, float]] = field(default_factory=list)
    """Polyline as ``(lat, lon)`` pairs."""
    oneway: bool = False
    """Drivable only from ``u`` to ``v`` (OSM ``oneway=yes``; ``-1`` is stored reversed).

    Not serialised when false, so networks without direction data (the shipped Istanbul shards)
    keep their content fingerprint."""

    def arcs(self) -> tuple[tuple[str, str], ...]:
        """Directed arcs ``(from, to)`` that traffic may use."""
        return ((self.u, self.v),) if self.oneway else ((self.u, self.v), (self.v, self.u))

    @property
    def free_travel_time_s(self) -> float:
        return self.length_m / (self.free_speed_kmh / 3.6)


@dataclass(frozen=True)
class Facility:
    facility_id: str
    name: str
    kind: str
    node: str
    district: str
    population: int = 0
    elderly_share: float = 0.0
    source: str = ""
    """Origin of the record, for example ``"osm:node/123456"`` (empty for synthetic data)."""

    @property
    def weight(self) -> float:
        if self.kind == "population":
            return 1.0 + self.elderly_share
        return FACILITY_WEIGHTS[self.kind]

    @property
    def person_weight(self) -> float:
        """Person-equivalent emergency demand (:data:`PERSON_WEIGHTS`)."""
        if self.kind == "population":
            return self.population * (1.0 + (RR_ELDERLY - 1.0) * self.elderly_share)
        pw = PERSON_WEIGHTS[self.kind]
        occupants = self.population if self.population > 0 else pw.occupants
        return occupants * pw.multiplier


@dataclass(frozen=True)
class Station:
    station_id: str
    name: str
    kind: str
    """``ambulance``, ``fire`` or ``afad``."""
    node: str
    district: str


@dataclass(frozen=True)
class Team:
    team_id: str
    station_id: str
    vehicle_class: str
    node: str
    district: str
    service: str
    """``ambulance`` or ``fire``."""


@dataclass(frozen=True)
class TransitLine:
    """A public transport line (GTFS route) and the road links or stations it uses."""

    line_id: str
    name: str
    mode: str
    """``bus``, ``metro``, ``rail``, ``ferry``."""
    link_ids: tuple[str, ...] = ()
    districts: tuple[str, ...] = ()
    flood_exposed: bool = True


class RoadNetwork:
    """Container for nodes, links, facilities, stations, teams and transit lines."""

    def __init__(
        self,
        name: str,
        nodes: Iterable[Node],
        links: Iterable[RoadLink],
        facilities: Iterable[Facility] = (),
        stations: Iterable[Station] = (),
        teams: Iterable[Team] = (),
        staging_nodes: Iterable[str] = (),
        transit_lines: Iterable[TransitLine] = (),
        provenance: Provenance = Provenance.MEASURED,
        attribution: str = "",
    ) -> None:
        self.name = name
        self.nodes: dict[str, Node] = {n.node_id: n for n in nodes}
        self.links: dict[str, RoadLink] = {lk.link_id: lk for lk in links}
        self.facilities: dict[str, Facility] = {f.facility_id: f for f in facilities}
        self.stations: dict[str, Station] = {s.station_id: s for s in stations}
        self.teams: dict[str, Team] = {t.team_id: t for t in teams}
        self.staging_nodes: list[str] = list(staging_nodes)
        self.transit_lines: dict[str, TransitLine] = {t.line_id: t for t in transit_lines}
        self.provenance = provenance
        self.attribution = attribution
        self._validate()
        for link in self.links.values():
            if not link.geometry:
                a, b = self.nodes[link.u], self.nodes[link.v]
                link.geometry = [(a.lat, a.lon), (b.lat, b.lon)]

    def _validate(self) -> None:
        for link in self.links.values():
            for end in (link.u, link.v):
                if end not in self.nodes:
                    raise ValueError(f"link {link.link_id} references unknown node {end}")
            if link.length_m <= 0 or link.free_speed_kmh <= 0:
                raise ValueError(f"link {link.link_id} has non-positive length or speed")
        for item in (*self.facilities.values(), *self.stations.values(), *self.teams.values()):
            if item.node not in self.nodes:
                raise ValueError(f"{item} references unknown node")
        for node in self.staging_nodes:
            if node not in self.nodes:
                raise ValueError(f"staging node {node} is unknown")

    # ------------------------------------------------------------------ queries
    @property
    def districts(self) -> list[str]:
        return sorted({n.district for n in self.nodes.values()})

    def hydro_links(self) -> list[HydroLink]:
        return [lk.hydro for lk in self.links.values() if lk.hydro is not None]

    def link_midpoint(self, link_id: str) -> tuple[float, float]:
        geom = self.links[link_id].geometry
        lat = sum(p[0] for p in geom) / len(geom)
        lon = sum(p[1] for p in geom) / len(geom)
        return lat, lon

    def bounds(self) -> tuple[float, float, float, float]:
        lats = [n.lat for n in self.nodes.values()]
        lons = [n.lon for n in self.nodes.values()]
        return min(lons), min(lats), max(lons), max(lats)

    @property
    def directed(self) -> bool:
        """True if any link carries direction data (``oneway``)."""
        return any(lk.oneway for lk in self.links.values())

    def base_graph(self) -> nx.Graph:
        """Undirected graph with free-flow travel time as ``weight`` (connectivity checks).

        Parallel links between the same node pair keep the fastest one. Routing uses the
        directed vehicle graphs of :mod:`resiroute.engine.routing`.
        """
        g = nx.Graph()
        for node in self.nodes.values():
            g.add_node(node.node_id, district=node.district)
        for link in self.links.values():
            w = link.free_travel_time_s
            if g.has_edge(link.u, link.v) and g[link.u][link.v]["weight"] <= w:
                continue
            g.add_edge(link.u, link.v, weight=w, link_id=link.link_id)
        return g

    # --------------------------------------------------------------- serialise
    def summary(self) -> dict:
        kinds: dict[str, int] = {}
        for link in self.links.values():
            k = link.hydro.kind if link.hydro else "unmodelled"
            kinds[k] = kinds.get(k, 0) + 1
        return {
            "name": self.name,
            "provenance": self.provenance.value,
            "attribution": self.attribution,
            "nodes": len(self.nodes),
            "links": len(self.links),
            "link_kinds": kinds,
            "facilities": len(self.facilities),
            "stations": len(self.stations),
            "teams": len(self.teams),
            "districts": self.districts,
            "total_length_km": round(sum(lk.length_m for lk in self.links.values()) / 1000, 1),
        }

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "provenance": self.provenance.value,
            "attribution": self.attribution,
            "nodes": [asdict(n) for n in self.nodes.values()],
            "links": [
                {**{k: v for k, v in asdict(lk).items()
                    if k != "hydro" and not (k == "oneway" and not v)},
                 "hydro": asdict(lk.hydro) if lk.hydro else None}
                for lk in self.links.values()
            ],
            "facilities": [asdict(f) for f in self.facilities.values()],
            "stations": [asdict(s) for s in self.stations.values()],
            "teams": [asdict(t) for t in self.teams.values()],
            "staging_nodes": list(self.staging_nodes),
            "transit_lines": [asdict(t) for t in self.transit_lines.values()],
        }

    @classmethod
    def from_dict(cls, data: dict) -> RoadNetwork:
        links = []
        for raw in data["links"]:
            raw = dict(raw)
            hydro = raw.pop("hydro")
            raw["geometry"] = [tuple(p) for p in raw.get("geometry", [])]
            links.append(RoadLink(**raw, hydro=HydroLink(**hydro) if hydro else None))
        return cls(
            name=data["name"],
            nodes=[Node(**n) for n in data["nodes"]],
            links=links,
            facilities=[Facility(**f) for f in data.get("facilities", [])],
            stations=[Station(**s) for s in data.get("stations", [])],
            teams=[Team(**t) for t in data.get("teams", [])],
            staging_nodes=data.get("staging_nodes", []),
            transit_lines=[
                TransitLine(**{**t, "link_ids": tuple(t["link_ids"]),
                               "districts": tuple(t["districts"])})
                for t in data.get("transit_lines", [])
            ],
            provenance=Provenance(data.get("provenance", "measured")),
            attribution=data.get("attribution", ""),
        )

"""Deterministic demonstration network (SYNTHETIC).

A 14 x 12 street lattice laid over the Asian side of Istanbul (Üsküdar, Ümraniye, Beykoz,
Çekmeköy). Geometry, hydrology, facilities, stations and teams are **synthetic** and labelled as
such in every output. The generator exists so that the complete decision chain can be demonstrated
and tested offline; operational deployments load the real OpenStreetMap network with
:func:`resiroute.network.osm.load_osm_network`.

Design features reproduced from the proposal:

* an east-west and a north-south arterial with underpasses where they cross other streets
  (two of the underpasses are deliberately missing from the inventory, see validation test A);
* a creek in the north (Beykoz) with bridges, steep torrent links and DEM bridge-dam artefacts;
* weighted critical facilities, ambulance / fire / AFAD stations, mobile teams and staging points;
* bus lines that run over flood-exposed links and an underground metro line that does not.
"""

from __future__ import annotations

import networkx as nx
import numpy as np

from resiroute.flood.hydrology import HydroLink
from resiroute.network.model import (
    Facility,
    Node,
    RoadLink,
    RoadNetwork,
    Station,
    Team,
    TransitLine,
    haversine_m,
)
from resiroute.provenance import Provenance

ROWS, COLS = 12, 14
LAT0, LON0 = 41.005, 29.035
DLAT, DLON = 0.0105, 0.0115
SEED = 14102026

STREAM_WEST_COL = 6
STREAM_FIRST_ROW = 5
ARTERIAL_ROW = 3
ARTERIAL_COL = 4

UNDERPASSES: dict[tuple[str, int, int], bool] = {
    # (orientation, row, col) -> inventory_geometry
    ("v", 2, 1): True,
    ("v", 2, 2): True,
    ("v", 2, 5): True,
    ("v", 2, 8): True,
    ("v", 2, 10): False,
    ("v", 2, 12): True,
    ("h", 1, 3): True,
    ("h", 6, 3): True,
    ("h", 8, 3): False,
    ("h", 10, 3): True,
}


def node_id(r: int, c: int) -> str:
    return f"n{r:02d}{c:02d}"


def link_id(orientation: str, r: int, c: int) -> str:
    return f"L{r:02d}{c:02d}{orientation}"


def district_of(r: int, c: int) -> str:
    if r >= 6 and c < 9:
        return "Beykoz"
    if r >= 4 and c >= 9:
        return "Çekmeköy"
    if c < 5:
        return "Üsküdar"
    return "Ümraniye"


def _road_class(orientation: str, r: int, c: int) -> tuple[str, float, str]:
    if (orientation == "h" and r == ARTERIAL_ROW) or (orientation == "v" and c == ARTERIAL_COL):
        name = "Demo Arter A1 (D-B)" if orientation == "h" else "Demo Arter A2 (K-G)"
        return "arterial", 70.0, name
    if (orientation == "h" and r % 3 == 0) or (orientation == "v" and c % 3 == 0):
        idx = r if orientation == "h" else c
        return "collector", 50.0, f"Demo Bağlantı Yolu {orientation.upper()}{idx}"
    return "local", 35.0, f"Demo Sokak {r:02d}{c:02d}{orientation}"


def build_demo_network() -> RoadNetwork:
    """Build the synthetic demonstration network (deterministic)."""
    rng = np.random.default_rng(SEED)

    nodes: dict[str, Node] = {}
    for r in range(ROWS):
        for c in range(COLS):
            jitter_lat, jitter_lon = rng.uniform(-0.15, 0.15, 2)
            nodes[node_id(r, c)] = Node(
                node_id(r, c),
                round(LAT0 + (r + jitter_lat) * DLAT, 6),
                round(LON0 + (c + jitter_lon) * DLON, 6),
                district_of(r, c),
            )

    candidates: list[tuple[str, int, int, int, int]] = []
    for r in range(ROWS):
        for c in range(COLS):
            if c + 1 < COLS:
                candidates.append(("h", r, c, r, c + 1))
            if r + 1 < ROWS:
                candidates.append(("v", r, c, r + 1, c))

    sag_pool = [
        cand
        for cand in candidates
        if _road_class(cand[0], cand[1], cand[2])[0] == "local"
        and (cand[0], cand[1], cand[2]) not in UNDERPASSES
    ]
    sag_idx = rng.choice(len(sag_pool), size=14, replace=False)
    sags = {(sag_pool[i][0], sag_pool[i][1], sag_pool[i][2]) for i in sag_idx}
    drop = rng.random(len(candidates)) < 0.08

    links: list[RoadLink] = []
    for keep_out, (o, r1, c1, r2, c2) in zip(drop, candidates, strict=True):
        road_class, speed, name = _road_class(o, r1, c1)
        key = (o, r1, c1)
        if keep_out and road_class == "local" and key not in UNDERPASSES and key not in sags:
            continue
        a, b = nodes[node_id(r1, c1)], nodes[node_id(r2, c2)]
        length = haversine_m(a.lat, a.lon, b.lat, b.lon) * (1.0 if road_class == "arterial" else 1.15)
        lid = link_id(o, r1, c1)
        district = district_of(r1, c1)
        north = r1 >= STREAM_FIRST_ROW
        slope = float(rng.uniform(0.03, 0.08) if north else rng.uniform(0.005, 0.03))

        structure = "road"
        if o == "h" and north and c1 == STREAM_WEST_COL:
            structure = "bridge"
        if road_class == "arterial" and o == "v" and r1 in (7, 8):
            structure = "viaduct"
        if key in UNDERPASSES:
            structure = "tunnel"

        near_stream = o == "v" and north and c1 in (STREAM_WEST_COL, STREAM_WEST_COL + 1)
        if key in UNDERPASSES:
            hydro = HydroLink(
                lid, district, "underpass",
                catchment_m2=float(rng.uniform(16000, 28000)),
                cn=float(rng.uniform(90, 95)),
                drain_capacity_m3s=float(rng.uniform(0.10, 0.18)),
                pond_area_m2=float(rng.uniform(900, 1400)),
                side_slope=float(rng.uniform(0, 250)),
                pumped=True,
                inventory_geometry=UNDERPASSES[key],
            )
        elif near_stream:
            hydro = HydroLink(
                lid, district, "torrent",
                catchment_m2=float(rng.uniform(30000, 60000)),
                cn=float(rng.uniform(75, 85)),
                drain_capacity_m3s=0.05,
                pond_area_m2=float(rng.uniform(2500, 4000)),
                slope=slope,
            )
        elif key in sags:
            hydro = HydroLink(
                lid, district, "sag",
                catchment_m2=float(rng.uniform(10000, 22000)),
                cn=float(rng.uniform(85, 92)),
                drain_capacity_m3s=float(rng.uniform(0.12, 0.25)),
                pond_area_m2=float(rng.uniform(2200, 4500)),
                side_slope=1500.0,
            )
        else:
            bridge_dam = o == "h" and north and c1 == STREAM_WEST_COL - 1
            hydro = HydroLink(
                lid, district, "street",
                catchment_m2=float(rng.uniform(3000, 8000)),
                cn=88.0,
                drain_capacity_m3s=0.08 if bridge_dam else 0.2,
                pond_area_m2=15000.0,
                dem_artifact="bridge_dam" if bridge_dam else None,
            )
        links.append(
            RoadLink(lid, a.node_id, b.node_id, round(length, 1), road_class, speed, name,
                     district, structure=structure, slope=round(slope, 4), hydro=hydro)
        )

    links = _ensure_connected(nodes, links, candidates)

    facilities = _facilities(rng)
    stations = [
        Station("AMB-USK", "112 İstasyonu Üsküdar (sentetik)", "ambulance", "n0102", "Üsküdar"),
        Station("AMB-UMR", "112 İstasyonu Ümraniye (sentetik)", "ambulance", "n0207", "Ümraniye"),
        Station("AMB-BYK", "112 İstasyonu Beykoz (sentetik)", "ambulance", "n0805", "Beykoz"),
        Station("AMB-CKM", "112 İstasyonu Çekmeköy (sentetik)", "ambulance", "n0611", "Çekmeköy"),
        Station("FIRE-USK", "İtfaiye Üsküdar (sentetik)", "fire", "n0304", "Üsküdar"),
        Station("FIRE-CKM", "İtfaiye Çekmeköy (sentetik)", "fire", "n0909", "Çekmeköy"),
        Station("AFAD-IST", "AFAD Lojistik Noktası (sentetik)", "afad", "n0506", "Ümraniye"),
    ]
    teams = [
        Team("T-USK-1", "AMB-USK", "ambulance_2x4", "n0102", "Üsküdar", "ambulance"),
        Team("T-UMR-1", "AMB-UMR", "ambulance_2x4", "n0207", "Ümraniye", "ambulance"),
        Team("T-UMR-2", "AMB-UMR", "ambulance_4x4", "n0207", "Ümraniye", "ambulance"),
        Team("T-BYK-1", "AMB-BYK", "ambulance_2x4", "n0805", "Beykoz", "ambulance"),
        Team("T-CKM-1", "AMB-CKM", "ambulance_2x4", "n0611", "Çekmeköy", "ambulance"),
        Team("T-USK-2", "AMB-USK", "ambulance_2x4", "n0102", "Üsküdar", "ambulance"),
        Team("F-USK-1", "FIRE-USK", "fire_high_water", "n0304", "Üsküdar", "fire"),
        Team("F-CKM-1", "FIRE-CKM", "fire_high_water", "n0909", "Çekmeköy", "fire"),
    ]
    staging = sorted(
        {s.node for s in stations}
        | {"n0404", "n0606", "n0808", "n1004", "n0710", "n0310", "n1011", "n0503", "n1007",
           "n0412", "n0901"}
    )
    link_ids = {lk.link_id for lk in links}

    def line(o: str, fixed: int, rng_: range) -> tuple[str, ...]:
        ids = [link_id(o, fixed, k) if o == "h" else link_id(o, k, fixed) for k in rng_]
        return tuple(i for i in ids if i in link_ids)

    transit = [
        TransitLine("BUS-14A", "Otobüs 14A (sentetik)", "bus", line("h", ARTERIAL_ROW, range(13)),
                    ("Üsküdar", "Ümraniye")),
        TransitLine("BUS-22K", "Otobüs 22K (sentetik)", "bus", line("v", ARTERIAL_COL, range(11)),
                    ("Üsküdar", "Beykoz")),
        TransitLine("BUS-15B", "Otobüs 15B (sentetik)", "bus", line("h", 9, range(13)),
                    ("Beykoz", "Çekmeköy")),
        TransitLine("BUS-9C", "Otobüs 9C (sentetik)", "bus", line("v", 10, range(11)),
                    ("Ümraniye", "Çekmeköy")),
        TransitLine("M5", "M5 Metro hattı (yeraltı)", "metro", (),
                    ("Üsküdar", "Ümraniye", "Çekmeköy"), flood_exposed=False),
        TransitLine("FERRY-USK", "Üsküdar vapuru", "ferry", (), ("Üsküdar",), flood_exposed=False),
    ]
    return RoadNetwork(
        name="ResiRoute demo network — Istanbul Asian side (synthetic)",
        nodes=nodes.values(),
        links=links,
        facilities=facilities,
        stations=stations,
        teams=teams,
        staging_nodes=staging,
        transit_lines=transit,
        provenance=Provenance.SYNTHETIC,
        attribution="Synthetic lattice; district names for orientation only.",
    )


def _ensure_connected(nodes, links, candidates) -> list[RoadLink]:
    g = nx.Graph()
    g.add_nodes_from(nodes)
    g.add_edges_from((lk.u, lk.v) for lk in links)
    if nx.is_connected(g):
        return links
    present = {lk.link_id for lk in links}
    for o, r1, c1, r2, c2 in candidates:
        lid = link_id(o, r1, c1)
        u, v = node_id(r1, c1), node_id(r2, c2)
        if lid in present or nx.has_path(g, u, v):
            continue
        a, b = nodes[u], nodes[v]
        road_class, speed, name = _road_class(o, r1, c1)
        district = district_of(r1, c1)
        links.append(
            RoadLink(lid, u, v, round(haversine_m(a.lat, a.lon, b.lat, b.lon) * 1.15, 1),
                     road_class, speed, name, district,
                     hydro=HydroLink(lid, district, "street", 5000.0, 88.0, 0.2, 15000.0))
        )
        g.add_edge(u, v)
    return links


def _facilities(rng: np.random.Generator) -> list[Facility]:
    spec = [
        ("H1", "Hastane H1", "hospital", 2, 2),
        ("H2", "Hastane H2", "hospital", 4, 8),
        ("H3", "Hastane H3", "hospital", 9, 5),
        ("H4", "Hastane H4", "hospital", 7, 11),
        ("D1", "Diyaliz Merkezi D1", "dialysis", 10, 2),
        ("D2", "Diyaliz Merkezi D2", "dialysis", 1, 9),
        ("D3", "Diyaliz Merkezi D3", "dialysis", 9, 12),
        ("C1", "Bakım Evi C1", "care_home", 3, 1),
        ("C2", "Bakım Evi C2", "care_home", 11, 8),
        ("C3", "Bakım Evi C3", "care_home", 5, 13),
        ("C4", "Bakım Evi C4", "care_home", 1, 6),
        ("E1", "Engelli Bakım Evi E1", "disability_home", 6, 4),
        ("E2", "Engelli Bakım Evi E2", "disability_home", 10, 11),
        ("M1", "Doğumevi M1", "maternity", 2, 3),
        ("M2", "Doğumevi M2", "maternity", 8, 9),
        ("S1", "Okul S1", "school", 0, 1),
        ("S2", "Okul S2", "school", 4, 3),
        ("S3", "Okul S3", "school", 6, 1),
        ("S4", "Okul S4", "school", 10, 6),
        ("S5", "Okul S5", "school", 3, 7),
        ("S6", "Okul S6", "school", 0, 11),
        ("S7", "Okul S7", "school", 8, 12),
        ("S8", "Okul S8", "school", 11, 3),
        ("A1", "Toplanma Alanı A1", "assembly_area", 1, 4),
        ("A2", "Toplanma Alanı A2", "assembly_area", 7, 7),
        ("A3", "Toplanma Alanı A3", "assembly_area", 5, 10),
        ("A4", "Toplanma Alanı A4", "assembly_area", 10, 10),
    ]
    out = [
        Facility(fid, f"{name} (sentetik)", kind, node_id(r, c), district_of(r, c))
        for fid, name, kind, r, c in spec
    ]
    for r in range(0, ROWS, 2):
        for c in range(1, COLS, 2):
            out.append(
                Facility(
                    f"P{r:02d}{c:02d}",
                    f"Nüfus hücresi {r:02d}{c:02d} (sentetik)",
                    "population",
                    node_id(r, c),
                    district_of(r, c),
                    population=int(rng.integers(2000, 9000)),
                    elderly_share=round(float(rng.uniform(0.07, 0.22)), 3),
                )
            )
    return out

"""Vehicle-class routing graphs (proposal, section 5).

One graph per vehicle class:

* closed links are removed;
* "likely closed" links receive a penalty weight;
* all other links have their travel time updated with the depth-speed function.

Shortest paths are computed with Dijkstra. City-scale deployments use OSRM or pgRouting with the
same weights exported per vehicle class.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import networkx as nx

from resiroute.core.speed import effective_speed_kmh
from resiroute.core.status import LinkStatus
from resiroute.core.vehicles import VehicleClass, get_vehicle
from resiroute.engine.passability import PassabilityResult
from resiroute.network.model import RoadLink, RoadNetwork

LIKELY_CLOSED_FACTOR = 4.0
LIKELY_CLOSED_PENALTY_S = 180.0
MIN_SPEED_KMH = 5.0


def link_weight(
    link: RoadLink,
    vclass: VehicleClass,
    passability: PassabilityResult | None = None,
    congestion: Mapping[str, float] | None = None,
) -> tuple[float, LinkStatus] | None:
    """Routing weight (s) and status of one link for ``vclass``; ``None`` if it is closed."""
    status = LinkStatus.NO_KNOWN_OBSTRUCTION
    depth = 0.0
    if passability is not None:
        st = passability.state(link.link_id, vclass.key)
        status, depth = st.status, st.depth_p50_m
    if status is LinkStatus.CLOSED:
        return None
    if status is LinkStatus.LIKELY_CLOSED:
        weight = link.free_travel_time_s * LIKELY_CLOSED_FACTOR + LIKELY_CLOSED_PENALTY_S
    else:
        speed = max(effective_speed_kmh(link.free_speed_kmh, depth, vclass), MIN_SPEED_KMH)
        weight = link.length_m / (speed / 3.6)
    weight *= (congestion or {}).get(link.link_id, 1.0)
    return weight, status


def vehicle_graph(
    network: RoadNetwork,
    vehicle: str,
    passability: PassabilityResult | None = None,
    congestion: Mapping[str, float] | None = None,
) -> nx.Graph:
    """Build the routing graph of ``vehicle``.

    Args:
        network: Road network.
        vehicle: Vehicle class key.
        passability: Engine result; ``None`` gives the undisturbed baseline graph.
        congestion: Optional travel-time multipliers per link (civil traffic on emergency routes).
    """
    vclass = get_vehicle(vehicle)
    congestion = congestion or {}
    g = nx.Graph()
    for node in network.nodes.values():
        g.add_node(node.node_id, district=node.district)
    for link in network.links.values():
        lw = link_weight(link, vclass, passability, congestion)
        if lw is None:
            continue
        weight, status = lw
        if g.has_edge(link.u, link.v) and g[link.u][link.v]["weight"] <= weight:
            continue
        g.add_edge(link.u, link.v, weight=weight, link_id=link.link_id, status=status.value)
    return g


def travel_times_from(graph: nx.Graph, sources: Iterable[str]) -> dict[str, float]:
    """Shortest travel time (s) from the nearest of ``sources`` to every reachable node."""
    sources = [s for s in sources if s in graph]
    if not sources:
        return {}
    return nx.multi_source_dijkstra_path_length(graph, sources, weight="weight")


@dataclass
class Route:
    nodes: list[str]
    link_ids: list[str]
    travel_time_s: float
    length_m: float

    def to_dict(self) -> dict:
        return {
            "nodes": self.nodes,
            "link_ids": self.link_ids,
            "travel_time_s": round(self.travel_time_s, 1),
            "travel_time_min": round(self.travel_time_s / 60, 2),
            "length_m": round(self.length_m, 1),
        }


def shortest_route(network: RoadNetwork, graph: nx.Graph, origin: str, destination: str
                   ) -> Route | None:
    """Dijkstra route between two nodes, or ``None`` if unreachable."""
    try:
        time_s, path = nx.single_source_dijkstra(graph, origin, destination, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    link_ids = [graph[a][b]["link_id"] for a, b in zip(path, path[1:], strict=False)]
    length = sum(network.links[lid].length_m for lid in link_ids)
    return Route(path, link_ids, time_s, length)


def transit_line_status(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    """Line-based public transport status (GTFS route level).

    A bus line is *suspended* if any of its links is closed for buses and *disrupted* if any is
    likely closed. Lines that are not flood exposed (underground metro, ferry) keep running.
    """
    out = []
    for line in network.transit_lines.values():
        status = "running"
        affected: list[str] = []
        if line.flood_exposed and line.link_ids:
            for lid in line.link_ids:
                st = passability.status(lid, "bus")
                if st is LinkStatus.CLOSED:
                    status = "suspended"
                    affected.append(lid)
                elif st is LinkStatus.LIKELY_CLOSED:
                    affected.append(lid)
                    if status == "running":
                        status = "disrupted"
        out.append({
            "line_id": line.line_id,
            "name": line.name,
            "mode": line.mode,
            "status": status,
            "affected_links": affected,
            "safe_alternative": not line.flood_exposed,
        })
    return out

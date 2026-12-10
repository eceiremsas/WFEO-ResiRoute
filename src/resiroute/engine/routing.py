"""Vehicle-class routing graphs (proposal, section 5).

One graph per vehicle class:

* closed links are removed;
* "likely closed" links receive a penalty weight;
* all other links have their travel time updated with the depth-speed function.

Emergency vehicles follow a risk-averse rule (:class:`RoutingOptions`) instead of the status
classes alone, so that a route never runs through a link that is more likely than not to stop the
vehicle:

* a link whose blockage probability ``p`` is at least ``emergency_p_max`` (default 0.3; an
  assumption, above the 0.05 emergency "likely closed" label) is removed from the emergency graph (a per-link chance constraint);
* below that, the expected delay of meeting a blocked link is added to the travel time::

      w = t(depth) + p * C_stall

  ``C_stall`` (default 900 s) is the time lost when the vehicle meets the obstruction and the
  call has to be served another way (turn back and re-route, or a second unit). It is an
  **assumption** of the order of one urban response time; the sensitivity of coverage to
  ``emergency_p_max`` and ``C_stall`` is reported by :func:`resiroute.access.expected.
  risk_rule_sensitivity`.
* a link whose probability is unknown (missing or stale data, ``p`` is ``None``) keeps the
  status penalty below: excluding it would disconnect the network wherever data is missing.

Civil vehicle classes keep the status-based rule (closed removed, likely closed penalised).

The graphs are directed: a link with ``oneway`` gives one arc ``u -> v``, any other link two.
Divided carriageways are separate one-way OSM ways and stay separate links. Networks without
direction data (the shipped Istanbul shards) give two arcs per link, i.e. an undirected graph.

Storm-time speeds. Two documented reductions act on every link and vehicle class:

* water on the link: the depth-disruption function of Pregnolato et al. (2017,
  Transportation Research Part D 55, 67-81, eq. 4; :mod:`resiroute.core.speed`) on the median
  sampled depth;
* rain on the road: the free-flow speed weather adjustment factor of the FHWA report
  "Empirical Studies on Traffic Flow in Inclement Weather" (Figure ES.3): 0.98 as soon as it
  rains, falling linearly to 0.94 at 1.6 cm/h; held at 0.94 above, where the report gives no
  estimate (:func:`rain_speed_factor`). The factor was estimated on freeways and is applied to
  every road class (assumption).

Neither covers storm congestion (gridlock from traffic volume and incidents), which no source we
read quantifies for Istanbul: ``storm_congestion_factor`` multiplies all travel times and is a
sensitivity parameter (default 1.0).

Shortest paths are computed with Dijkstra. City-scale deployments would use OSRM or pgRouting with
the same weights per vehicle class; that exporter is not implemented yet (docs/ARCHITECTURE.md).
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
EMERGENCY_P_MAX = 0.3
STALL_COST_S = 900.0
RAIN_WAF_ONSET = 0.98
RAIN_WAF_AT_REF = 0.94
RAIN_REF_MM_H = 16.0


def rain_speed_factor(intensity_mm_h: float) -> float:
    """Free-flow speed factor under rain (FHWA weather adjustment factor, Figure ES.3).

    1.0 without rain, 0.98 at the onset, linear to 0.94 at 16 mm/h and constant above.
    """
    if intensity_mm_h < 0.0:
        raise ValueError("rain intensity must be >= 0")
    if intensity_mm_h == 0.0:
        return 1.0
    share = min(intensity_mm_h / RAIN_REF_MM_H, 1.0)
    return RAIN_WAF_ONSET + (RAIN_WAF_AT_REF - RAIN_WAF_ONSET) * share


@dataclass(frozen=True)
class RoutingOptions:
    """How link probabilities and storm conditions enter the routing weights.

    Attributes:
        emergency_p_max: Emergency classes never use a link with blockage probability at or
            above this value. ``None`` switches the risk rule off (status rule only, as before
            v1.3).
        stall_cost_s: Expected time lost (s) when an emergency vehicle meets a blocked link;
            ``p * stall_cost_s`` is added to the link's travel time. Assumption.
        rain_intensity_mm_h: Rain intensity for the rain speed factor (0: dry road).
        storm_congestion_factor: Multiplier on every travel time for storm congestion
            (sensitivity parameter, default 1.0).
    """

    emergency_p_max: float | None = EMERGENCY_P_MAX
    stall_cost_s: float = STALL_COST_S
    rain_intensity_mm_h: float = 0.0
    storm_congestion_factor: float = 1.0

    def __post_init__(self) -> None:
        if self.emergency_p_max is not None and not 0.0 < self.emergency_p_max <= 1.0:
            raise ValueError("emergency_p_max must be in (0, 1] or None")
        if self.stall_cost_s < 0.0:
            raise ValueError("stall_cost_s must be >= 0")
        if self.rain_intensity_mm_h < 0.0:
            raise ValueError("rain_intensity_mm_h must be >= 0")
        if self.storm_congestion_factor < 1.0:
            raise ValueError("storm_congestion_factor must be >= 1")

    @property
    def speed_factor(self) -> float:
        return rain_speed_factor(self.rain_intensity_mm_h)

    def to_dict(self) -> dict:
        return {"emergency_p_max": self.emergency_p_max, "stall_cost_s": self.stall_cost_s,
                "rain_intensity_mm_h": round(self.rain_intensity_mm_h, 2),
                "rain_speed_factor": round(self.speed_factor, 4),
                "storm_congestion_factor": self.storm_congestion_factor}


DEFAULT_OPTIONS = RoutingOptions()
STATUS_RULE_ONLY = RoutingOptions(emergency_p_max=None, stall_cost_s=0.0)
"""The rule of v1.2 and earlier: emergency vehicles are routed by status class only."""


def rain_intensity_from(assessments: Iterable) -> float:
    """Mean rain intensity (mm/h) of the wettest flood scenario among ``assessments``.

    Uses the scenario's design depth over its duration (the storm mean, not the peak burst);
    ``0`` if no flood scenario is present.
    """
    best = 0.0
    for a in assessments:
        sc = (getattr(a, "extras", None) or {}).get("scenario") or {}
        depth, duration = sc.get("design_depth_mm"), sc.get("duration_min")
        if depth and duration:
            best = max(best, float(depth) / (float(duration) / 60.0))
    return best


def link_time_s(link: RoadLink, vclass: VehicleClass, depth_m: float,
                options: RoutingOptions | None = None) -> float:
    """Travel time (s) of a passable link at water depth ``depth_m`` under ``options``.

    Depth-disruption (Pregnolato et al. 2017) and rain speed factor (FHWA), floored at
    :data:`MIN_SPEED_KMH`, times the storm congestion factor.
    """
    options = options or DEFAULT_OPTIONS
    speed = effective_speed_kmh(link.free_speed_kmh, depth_m, vclass) * options.speed_factor
    return link.length_m / (max(speed, MIN_SPEED_KMH) / 3.6) * options.storm_congestion_factor


def link_weight(
    link: RoadLink,
    vclass: VehicleClass,
    passability: PassabilityResult | None = None,
    congestion: Mapping[str, float] | None = None,
    options: RoutingOptions | None = None,
) -> tuple[float, LinkStatus] | None:
    """Routing weight (s) and status of one link for ``vclass``; ``None`` if it is closed."""
    options = options or DEFAULT_OPTIONS
    status = LinkStatus.NO_KNOWN_OBSTRUCTION
    depth = 0.0
    p_block: float | None = 0.0
    current = True
    if passability is not None:
        st = passability.state(link.link_id, vclass.key)
        status, depth, p_block, current = st.status, st.depth_p50_m, st.p_block, st.data_current
    if status is LinkStatus.CLOSED:
        return None
    risk_rule = vclass.emergency and options.emergency_p_max is not None and p_block is not None
    if risk_rule and p_block >= options.emergency_p_max:
        return None
    # A current probability below the emergency cut-off is priced by the expected delay; a
    # "likely closed" status that rests on missing or stale data keeps the status penalty.
    if status is LinkStatus.LIKELY_CLOSED and not (risk_rule and current):
        weight = link.free_travel_time_s * LIKELY_CLOSED_FACTOR + LIKELY_CLOSED_PENALTY_S
    else:
        weight = link_time_s(link, vclass, depth, options)
        if risk_rule:
            weight += p_block * options.stall_cost_s
    weight *= (congestion or {}).get(link.link_id, 1.0)
    return weight, status


def vehicle_graph(
    network: RoadNetwork,
    vehicle: str,
    passability: PassabilityResult | None = None,
    congestion: Mapping[str, float] | None = None,
    options: RoutingOptions | None = None,
) -> nx.DiGraph:
    """Build the directed routing graph of ``vehicle``.

    Args:
        network: Road network.
        vehicle: Vehicle class key.
        passability: Engine result; ``None`` gives the undisturbed baseline graph.
        congestion: Optional travel-time multipliers per link (civil traffic on emergency routes).
        options: Risk rule and storm settings (default :data:`DEFAULT_OPTIONS`).
    """
    vclass = get_vehicle(vehicle)
    congestion = congestion or {}
    g = nx.DiGraph()
    for node in network.nodes.values():
        g.add_node(node.node_id, district=node.district)
    for link in network.links.values():
        lw = link_weight(link, vclass, passability, congestion, options)
        if lw is None:
            continue
        weight, status = lw
        for a, b in link.arcs():
            if g.has_edge(a, b) and g[a][b]["weight"] <= weight:
                continue
            g.add_edge(a, b, weight=weight, link_id=link.link_id, status=status.value)
    return g


def travel_times_from(graph: nx.DiGraph, sources: Iterable[str]) -> dict[str, float]:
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
    reliability: float | None = None
    """Probability that every link of the route is passable (:func:`route_reliability`)."""
    unknown_links: int = 0
    """Links of the route whose blockage probability is unknown (missing or stale data)."""

    def to_dict(self) -> dict:
        return {
            "nodes": self.nodes,
            "link_ids": self.link_ids,
            "travel_time_s": round(self.travel_time_s, 1),
            "travel_time_min": round(self.travel_time_s / 60, 2),
            "length_m": round(self.length_m, 1),
            "reliability": None if self.reliability is None else round(self.reliability, 4),
            "unknown_links": self.unknown_links,
        }


def route_reliability(link_ids: Iterable[str], passability: PassabilityResult | None,
                      vehicle: str) -> tuple[float, int]:
    """Probability that a route is passable for ``vehicle``, and its count of unknown links.

    ``R = prod_i (1 - p_i)`` over the links with a known blockage probability. Flood blockages
    on one route are positively correlated (they share the rainfall and the sampled drainage
    state), and for positively associated events the product is a lower bound of the joint
    probability (Harris-FKG inequality); the Monte Carlo estimate of
    :func:`resiroute.access.expected.expected_coverage` uses the joint draws instead. Links
    with unknown probability are counted, not guessed.
    """
    if passability is None:
        return 1.0, 0
    r, unknown = 1.0, 0
    for lid in link_ids:
        p = passability.state(lid, vehicle).p_block
        if p is None:
            unknown += 1
        else:
            r *= 1.0 - p
    return r, unknown


def shortest_route(network: RoadNetwork, graph: nx.DiGraph, origin: str, destination: str,
                   passability: PassabilityResult | None = None, vehicle: str | None = None,
                   ) -> Route | None:
    """Dijkstra route between two nodes, or ``None`` if unreachable.

    With ``passability`` and ``vehicle`` the route carries its reliability.
    """
    try:
        time_s, path = nx.single_source_dijkstra(graph, origin, destination, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    link_ids = [graph[a][b]["link_id"] for a, b in zip(path, path[1:], strict=False)]
    length = sum(network.links[lid].length_m for lid in link_ids)
    route = Route(path, link_ids, time_s, length)
    if passability is not None and vehicle is not None:
        route.reliability, route.unknown_links = route_reliability(link_ids, passability, vehicle)
    return route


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

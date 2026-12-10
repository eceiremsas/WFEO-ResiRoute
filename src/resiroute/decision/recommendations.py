"""Closure, corridor and reopening recommendations (proposal, section 6.3).

* **Emergency corridor** — links closed (or likely closed) to civilian cars but open to an
  emergency vehicle class.
* **Civil closure (safety)** — links (likely) closed to passenger cars: recommend closing them to
  civil traffic and publishing them to navigation apps.
* **Civil closure (corridor priority)** — closing a link to civil traffic removes congestion for
  emergency vehicles; links are ranked by the coverage they add.
* **Reopening candidate** — links the model still marks closed but post-event imagery shows dry.

No recommendation is applied automatically.
"""

from __future__ import annotations

from collections.abc import Mapping

from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    UNREACHABLE,
    CoverageResult,
    DemandPoint,
    GraphCache,
    bounded_dijkstra,
    demand_points,
    evaluate_coverage,
    team_positions,
)
from resiroute.access.relocation import MIN_MOVE_GAIN
from resiroute.core.status import LinkStatus
from resiroute.core.vehicles import CIVILIAN_REFERENCE_VEHICLE, EMERGENCY_VEHICLES, get_vehicle
from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import RoutingOptions, link_weight
from resiroute.network.model import RoadNetwork

CIVIL_CONGESTION_FACTOR = 1.8
"""Travel-time multiplier for emergency vehicles on arterial/collector links shared with civil
traffic during an alert (assumption; to be calibrated with traffic counts)."""
CONGESTED_ROAD_CLASSES = {"arterial", "collector", "primary", "secondary", "trunk"}
BLOCKED = (LinkStatus.CLOSED, LinkStatus.LIKELY_CLOSED)


def emergency_corridors(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    out = []
    for lid, link in network.links.items():
        civ = passability.status(lid, CIVILIAN_REFERENCE_VEHICLE)
        if civ not in BLOCKED:
            continue
        open_for = [v for v in EMERGENCY_VEHICLES if v in passability.states
                    and passability.status(lid, v) is LinkStatus.NO_KNOWN_OBSTRUCTION]
        if open_for:
            out.append({
                "link_id": lid,
                "name": link.name,
                "district": link.district,
                "civil_status": civ.value,
                "open_for": open_for,
                "depth_p50_m": round(passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
                                     .depth_p50_m, 3),
            })
    return sorted(out, key=lambda x: (x["district"], x["link_id"]))


def safety_closures(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    out = []
    for lid in passability.links_with_status(CIVILIAN_REFERENCE_VEHICLE, *BLOCKED):
        st = passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
        link = network.links[lid]
        out.append({
            "link_id": lid,
            "name": link.name,
            "district": link.district,
            "status": st.status.value,
            "p_block": None if st.p_block is None else round(st.p_block, 3),
            "depth_p50_m": round(st.depth_p50_m, 3),
            "drivers": st.drivers,
        })
    # Closed before likely closed; within a status by P(block), unknown P (no flood data) last.
    return sorted(out, key=lambda x: (x["status"] != LinkStatus.CLOSED.value,
                                      x["p_block"] is None, -(x["p_block"] or 0.0),
                                      x["link_id"]))


def civil_congestion(network: RoadNetwork, passability: PassabilityResult) -> dict[str, float]:
    """Assumed emergency travel-time multipliers from civil traffic on open busy links."""
    return {
        lid: CIVIL_CONGESTION_FACTOR
        for lid, link in network.links.items()
        if link.road_class in CONGESTED_ROAD_CLASSES
        and passability.status(lid, CIVILIAN_REFERENCE_VEHICLE) is LinkStatus.NO_KNOWN_OBSTRUCTION
    }


LARGE_NETWORK_LINKS = 2_000
"""Networks with more links than this get the default candidate cap of
:func:`corridor_priority_closures` (city scale; the demonstration network has 296 links)."""
DEFAULT_MAX_PRIORITY_CANDIDATES = 200
"""Default number of corridor-priority candidates evaluated exactly on a large network."""
_BOUND_EPS_S = 1e-6
"""Slack on the travel-time lower bound so floating-point rounding never drops a candidate."""
AUTO = "auto"


def _priority_screen(
    network: RoadNetwork,
    passability: PassabilityResult,
    congestion: Mapping[str, float],
    cache: GraphCache,
    team_times: Mapping[str, Mapping[str, float]],
    team_vclass: Mapping[str, str],
    uncovered: list[DemandPoint],
    threshold: float,
) -> dict[str, float]:
    """Screening score of each congested link: weight of the uncovered demand it could cover.

    Relieving link ``(u, v)`` can only cover a demand point ``d`` through a path that crosses
    the relieved link, whose length is at least ``T(a) + w + R_d(b)`` for an orientation
    ``(a, b)``, where ``T`` is the fastest team arrival and ``R_d`` the distance to ``d`` on the
    congested graph and ``w`` the relieved link weight. Links whose bound exceeds the threshold
    for every uncovered point cannot change the coverage (score 0, not returned).
    """
    by_vclass: dict[str, dict[str, float]] = {}
    for team_id, times in team_times.items():
        best = by_vclass.setdefault(team_vclass[team_id], {})
        for node, t in times.items():
            if t < best.get(node, UNREACHABLE):
                best[node] = t
    to_demand = {(vc, d.demand_id): cache.times_to_within(vc, d.node, threshold)
                 for vc in by_vclass for d in uncovered}
    limit = threshold + _BOUND_EPS_S
    scores: dict[str, float] = {}
    for lid in congestion:
        link = network.links[lid]
        if link.u == link.v:
            continue
        reachable: set[str] = set()
        for vc, arrive in by_vclass.items():
            tu, tv = arrive.get(link.u, UNREACHABLE), arrive.get(link.v, UNREACHABLE)
            if tu > threshold and tv > threshold:
                continue
            lw = link_weight(link, get_vehicle(vc), passability, options=cache.options)
            if lw is None:
                continue
            w = lw[0]
            for d in uncovered:
                if d.demand_id in reachable:
                    continue
                back = to_demand[(vc, d.demand_id)]
                if (tu + w + back.get(link.v, UNREACHABLE) <= limit
                        or (not link.oneway
                            and tv + w + back.get(link.u, UNREACHABLE) <= limit)):
                    reachable.add(d.demand_id)
        if reachable:
            scores[lid] = sum(d.weight for d in uncovered if d.demand_id in reachable)
    return scores


def corridor_priority_closures(
    network: RoadNetwork,
    passability: PassabilityResult,
    positions: Mapping[str, str] | None = None,
    service: str = "ambulance",
    top_n: int = 5,
    surge: Mapping[str, float] | None = None,
    max_candidates: int | None | str = AUTO,
    options: RoutingOptions | None = None,
) -> list[dict]:
    """Rank busy links by the coverage gained when they are closed to civil traffic.

    Every congested link whose relief could cover an uncovered demand point (a lower bound on
    travel time, see :func:`_priority_screen`) is re-evaluated exactly; the others provably add
    no coverage. Only travel times within the service threshold matter, so bounded Dijkstra
    searches are rerun only for the teams that reach the relieved link within the threshold.

    ``max_candidates`` caps the exact evaluations to the candidates with the largest screening
    score (ties by link id, so the result is deterministic). ``"auto"`` (default) applies
    :data:`DEFAULT_MAX_PRIORITY_CANDIDATES` on networks with more than
    :data:`LARGE_NETWORK_LINKS` links and no cap otherwise; ``None`` never caps. With a cap
    the ranking is a screened approximation on city-scale networks.
    """
    if max_candidates == AUTO:
        max_candidates = (DEFAULT_MAX_PRIORITY_CANDIDATES
                          if len(network.links) > LARGE_NETWORK_LINKS else None)
    if max_candidates is not None and (not isinstance(max_candidates, int) or max_candidates < 0):
        raise ValueError("max_candidates must be an int >= 0, None or 'auto'")
    congestion = civil_congestion(network, passability)
    cache = GraphCache(network, passability, congestion, options)
    threshold = SERVICE_THRESHOLDS_S[service]
    positions = positions if positions is not None else team_positions(network, service)
    teams = {t: n for t, n in positions.items() if network.teams[t].service == service}
    vclass = {t: network.teams[t].vehicle_class for t in teams}
    demand = demand_points(network, surge)
    team_times = {t: cache.times_within(vclass[t], n, threshold) for t, n in teams.items()}

    def coverage(times: Mapping[str, Mapping[str, float]]) -> CoverageResult:
        best = {d.demand_id: UNREACHABLE for d in demand}
        for t in teams:
            tt = times[t]
            for d in demand:
                x = tt.get(d.node, UNREACHABLE)
                if x < best[d.demand_id]:
                    best[d.demand_id] = x
        return evaluate_coverage(service, demand, best, threshold)

    base = coverage(team_times)
    uncovered = [d for d in demand if not base.covered[d.demand_id]]
    scores = _priority_screen(network, passability, congestion, cache, team_times, vclass,
                              uncovered, threshold)
    order = sorted(scores, key=lambda lid: (-scores[lid], lid))
    if max_candidates is not None:
        order = order[:max_candidates]

    ranked = []
    for lid in sorted(order):
        link = network.links[lid]
        relieved_times = dict(team_times)
        for t, n in teams.items():
            if link.u not in team_times[t] and link.v not in team_times[t]:
                continue  # the link lies beyond the threshold: times within it are unchanged
            lw = link_weight(link, get_vehicle(vclass[t]), passability,
                             options=cache.options)
            adjacency = cache.adjacency(vclass[t])
            if lw is None or link.v not in {x for x, _ in adjacency.get(link.u, ())}:
                continue
            w = lw[0]
            adj = dict(adjacency)
            adj[link.u] = [(x, min(c, w) if x == link.v else c) for x, c in adjacency[link.u]]
            if not link.oneway:
                adj[link.v] = [(x, min(c, w) if x == link.u else c)
                               for x, c in adjacency[link.v]]
            relieved_times[t] = bounded_dijkstra(adj, n, threshold)
        cov = coverage(relieved_times)
        gain = cov.coverage - base.coverage
        if gain >= MIN_MOVE_GAIN:  # a closure costs drivers; propose it only for a full point
            ranked.append({
                "link_id": lid,
                "name": link.name,
                "district": link.district,
                "coverage_gain": round(gain, 4),
                "coverage_with_closure": round(cov.coverage, 4),
                "coverage_congested": round(base.coverage, 4),
            })
    ranked.sort(key=lambda x: (-x["coverage_gain"], x["link_id"]))
    return ranked[:top_n]


def reopening_candidates(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    """Links still (likely) closed for cars but observed dry by current post-event imagery."""
    dry: set[str] = set()
    for a in passability.assessments:
        if a.is_current(passability.computed_at):
            dry |= set(a.extras.get("observed_dry_links", []))
    out = []
    for lid in sorted(dry):
        st = passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
        if st.status in BLOCKED:
            out.append({"link_id": lid, "name": network.links[lid].name,
                        "district": network.links[lid].district, "model_status": st.status.value})
    return out

"""Expected coverage over the Monte Carlo draws (jury finding C5).

Deterministic coverage routes on one graph built from the link statuses. That collapses the
probability: a link 79 % likely to stop an ambulance still counts as routable at a penalty. This
module keeps the probability to the end by evaluating coverage in every sampled network state.

For draw ``k`` of the flood Monte Carlo sample a link is *blocked* for vehicle class ``v`` if the
sampled water state exceeds the class envelope (the same rule as
:meth:`resiroute.flood.montecarlo.FloodSimulation.exceedance`, whose mean over the draws is
``P_exceed``), or if an independent Bernoulli draw with the other hazards' probability says so.
Passable links take the travel time of the draw's depth (:func:`resiroute.engine.routing.
link_time_s`, which includes the storm speed factors).

Two expectations are reported, as bounds on what dispatch achieves:

* **expected coverage (re-routing)**: in each draw the teams route on the realised network, as
  if they knew every closure. This is an upper bound: ``E_k[C_k]``.
* **planned-route coverage**: each demand point is served by the team and route chosen on the
  deterministic risk-rule graph; it counts as covered in a draw only if every link of that route
  is passable and the realised travel time is within the threshold. No re-routing en route, so
  this is a lower bound. Per demand point this is the Monte Carlo route reliability.

Links without flood data stay at their dry travel time in the draws (no sample exists); they are
counted in ``unknown_links``. Draws are taken evenly spaced from the sample (``n_draws``).
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import count

import networkx as nx
import numpy as np

from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    UNREACHABLE,
    DemandPoint,
    GraphCache,
    demand_points,
    demand_times,
    evaluate_coverage,
    team_positions,
)
from resiroute.core.vehicles import VehicleClass, get_vehicle
from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import DEFAULT_OPTIONS, RoutingOptions, link_time_s, vehicle_graph
from resiroute.flood.montecarlo import FloodSimulation
from resiroute.network.model import RoadNetwork

DEFAULT_DRAWS = 100
DEFAULT_SEED = 2027


def exceedance_draws(sim: FloodSimulation, vehicle: VehicleClass, cols: np.ndarray) -> np.ndarray:
    """Boolean ``(n_links, len(cols))``: the sampled water state exceeds ``vehicle``'s envelope.

    Same rule as :meth:`FloodSimulation.exceedance` (whose mean over all draws it reproduces).
    """
    d, v = sim.depth_m[:, cols], sim.velocity_ms[:, cols]
    flowing = v > 0.0
    still_exceed = d > vehicle.still_depth_m
    flow_exceed = d > vehicle.flow_depth_m
    if vehicle.flow_dv_m2s is not None:
        flow_exceed |= d * v > vehicle.flow_dv_m2s
    if vehicle.flow_velocity_ms is not None:
        flow_exceed |= v > vehicle.flow_velocity_ms
    flow_exceed &= d > 0.0
    return np.where(flowing, flow_exceed, still_exceed)


def multi_source_bounded(adjacency: Mapping[str, list[tuple[str, float]]],
                         sources: Iterable[str], cutoff: float) -> dict[str, float]:
    """Dijkstra from several sources at distance 0, stopping beyond ``cutoff``."""
    dist: dict[str, float] = {}
    seen: dict[str, float] = {}
    tie = count()
    fringe: list[tuple[float, int, str]] = []
    for s in sources:
        if s in adjacency and s not in seen:
            seen[s] = 0.0
            fringe.append((0.0, next(tie), s))
    heapq.heapify(fringe)
    while fringe:
        d, _, v = heapq.heappop(fringe)
        if v in dist:
            continue
        dist[v] = d
        for u, cost in adjacency[v]:
            vu = d + cost
            if vu > cutoff or u in dist:
                continue
            if u not in seen or vu < seen[u]:
                seen[u] = vu
                heapq.heappush(fringe, (vu, next(tie), u))
    return dist


@dataclass
class _DrawState:
    """Per-vehicle sampled link states on the drawn columns."""

    blocked: dict[str, np.ndarray]
    """link_id -> bool per draw (only links that can be blocked)."""
    depth: dict[str, np.ndarray]
    """link_id -> depth per draw (only links with water in some draw)."""


@dataclass
class ExpectedCoverage:
    service: str
    threshold_s: float
    n_draws: int
    deterministic: float
    expected: float | None
    planned_route: float
    p_covered: dict[str, float] = field(default_factory=dict)
    """Per demand point: share of draws in which its planned route covers it."""
    by_district_expected: dict[str, float] = field(default_factory=dict)
    unknown_links: int = 0
    options: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "service": self.service,
            "threshold_min": self.threshold_s / 60,
            "n_draws": self.n_draws,
            "deterministic": round(self.deterministic, 4),
            "expected_rerouting": None if self.expected is None else round(self.expected, 4),
            "expected_planned_route": round(self.planned_route, 4),
            "by_district_expected": {k: round(v, 4)
                                     for k, v in self.by_district_expected.items()},
            "unknown_links": self.unknown_links,
            "routing": self.options,
            "method": "Monte Carlo draws of the flood sample; re-routing = teams know the "
                      "realised closures (upper bound); planned route = route fixed on the "
                      "risk-rule graph, covered only if passable in the draw (lower bound)",
        }


class DrawSampler:
    """Sampled network states of one passability result, shared by several evaluations."""

    def __init__(self, network: RoadNetwork, passability: PassabilityResult,
                 n_draws: int = DEFAULT_DRAWS, seed: int = DEFAULT_SEED) -> None:
        self.network = network
        self.passability = passability
        self.sims = [a.flood for a in passability.assessments if a.flood is not None]
        self.others = [a for a in passability.assessments if a.flood is None]
        n_samples = min((s.n_samples for s in self.sims), default=0) or n_draws
        self.cols = np.unique(np.linspace(0, n_samples - 1, min(n_draws, n_samples))
                              .round().astype(int))
        self.n = len(self.cols)
        self.uniform = np.random.default_rng(seed)
        self._u: dict[str, np.ndarray] = {}
        self._states: dict[str, _DrawState] = {}
        flood_ids = set().union(*(s.link_ids for s in self.sims)) if self.sims else set()
        self.unknown_links = (sum(1 for lid in network.links if lid not in flood_ids)
                              if self.sims else 0)

    def _uniform(self, link_id: str) -> np.ndarray:
        # Common random numbers: one uniform vector per link, shared by all vehicle classes.
        if link_id not in self._u:
            self._u[link_id] = self.uniform.random(self.n)
        return self._u[link_id]

    def state(self, vehicle: str) -> _DrawState:
        if vehicle in self._states:
            return self._states[vehicle]
        vclass = get_vehicle(vehicle)
        blocked: dict[str, np.ndarray] = {}
        depth: dict[str, np.ndarray] = {}
        for sim in self.sims:
            ex = exceedance_draws(sim, vclass, self.cols)
            d = sim.depth_m[:, self.cols]
            rows = np.flatnonzero(ex.any(axis=1) | (d > 0.0).any(axis=1))
            for i in rows:
                lid = sim.link_ids[i]
                if ex[i].any():
                    blocked[lid] = blocked[lid] | ex[i] if lid in blocked else ex[i].copy()
                if (d[i] > 0.0).any():
                    depth[lid] = np.maximum(depth[lid], d[i]) if lid in depth else d[i].copy()
        for lid in sorted(self.network.links):
            remaining = 1.0
            for a in self.others:
                remaining *= 1.0 - a.probability(lid, vclass)
            p = 1.0 - remaining
            if p > 0.0:
                hit = self._uniform(lid) < p
                blocked[lid] = blocked[lid] | hit if lid in blocked else hit
        self._states[vehicle] = _DrawState(blocked, depth)
        return self._states[vehicle]


def _draw_adjacencies(network: RoadNetwork, vehicle: str, state: _DrawState,
                      options: RoutingOptions, n: int) -> list[dict[str, list[tuple[str, float]]]]:
    """Adjacency lists of the realised network in each draw."""
    vclass = get_vehicle(vehicle)
    dry = vehicle_graph(network, vehicle, None, options=options)
    base = {v: [(u, e["weight"]) for u, e in nbrs.items()] for v, nbrs in dry.adj.items()}
    affected = set(state.blocked) | set(state.depth)
    arcs: dict[tuple[str, str], list[str]] = {}
    for lid, link in network.links.items():
        for arc in link.arcs():
            arcs.setdefault(arc, []).append(lid)
    hit_arcs = sorted({arc for arc, lids in arcs.items() if affected.intersection(lids)})
    by_node: dict[str, list[tuple[str, str]]] = {}
    for a, b in hit_arcs:
        by_node.setdefault(a, []).append((a, b))
    out = []
    for k in range(n):
        adj = dict(base)
        for a, node_arcs in by_node.items():
            changed = {b for _, b in node_arcs}
            lst = [(b, w) for b, w in base[a] if b not in changed]
            for _, b in node_arcs:
                best = UNREACHABLE
                for lid in arcs[(a, b)]:
                    blk = state.blocked.get(lid)
                    if blk is not None and blk[k]:
                        continue
                    dep = state.depth.get(lid)
                    w = link_time_s(network.links[lid], vclass,
                                    float(dep[k]) if dep is not None else 0.0, options)
                    best = min(best, w)
                if best < UNREACHABLE:
                    lst.append((b, best))
            adj[a] = lst
        out.append(adj)
    return out


def expected_coverage(
    network: RoadNetwork,
    passability: PassabilityResult,
    service: str = "ambulance",
    positions: Mapping[str, str] | None = None,
    surge: Mapping[str, float] | None = None,
    threshold_s: float | None = None,
    options: RoutingOptions | None = None,
    n_draws: int = DEFAULT_DRAWS,
    seed: int = DEFAULT_SEED,
    weight_scale: Mapping[str, float] | None = None,
    sampler: DrawSampler | None = None,
    rerouting: bool = True,
) -> ExpectedCoverage:
    """Deterministic, expected (re-routing) and planned-route coverage of ``service``.

    ``sampler`` shares the sampled states between calls on the same passability (sensitivity
    runs); ``rerouting=False`` skips the per-draw Dijkstra searches.
    """
    options = options or DEFAULT_OPTIONS
    sampler = sampler or DrawSampler(network, passability, n_draws, seed)
    threshold = threshold_s if threshold_s is not None else SERVICE_THRESHOLDS_S[service]
    positions = positions if positions is not None else team_positions(network, service)
    positions = {t: n for t, n in positions.items() if network.teams[t].service == service}
    demand: list[DemandPoint] = demand_points(network, surge, weight_scale)
    weights = np.array([d.weight for d in demand])
    total = math.fsum(weights)

    cache = GraphCache(network, passability, options=options)
    det = evaluate_coverage(service, demand,
                            demand_times(network, cache, service, positions, demand), threshold)

    by_class: dict[str, list[str]] = {}
    for team_id, node in sorted(positions.items()):
        by_class.setdefault(network.teams[team_id].vehicle_class, []).append(node)

    # --- planned routes on the deterministic risk-rule graph -----------------------------
    best_t = np.full(len(demand), UNREACHABLE)
    best_route: list[tuple[str, list[str]] | None] = [None] * len(demand)
    for team_id, node in sorted(positions.items()):
        vc = network.teams[team_id].vehicle_class
        g = cache.graph(vc)
        if node not in g:
            continue
        dist, paths = nx.single_source_dijkstra(g, node, cutoff=threshold, weight="weight")
        for i, d in enumerate(demand):
            t = dist.get(d.node, UNREACHABLE)
            if t < best_t[i]:
                path = paths[d.node]
                best_t[i] = t
                best_route[i] = (vc, [g[a][b]["link_id"] for a, b in zip(path, path[1:],
                                                                          strict=False)])
    n = sampler.n
    planned = np.zeros((len(demand), n), dtype=bool)
    for i, br in enumerate(best_route):
        if br is None:
            continue
        vc, link_ids = br
        state = sampler.state(vc)
        vclass = get_vehicle(vc)
        ok = np.ones(n, dtype=bool)
        times = np.zeros(n)
        for lid in link_ids:
            blk = state.blocked.get(lid)
            if blk is not None:
                ok &= ~blk
            dep = state.depth.get(lid)
            if dep is None:
                times += link_time_s(network.links[lid], vclass, 0.0, options)
            else:
                times += [link_time_s(network.links[lid], vclass, float(x), options)
                          for x in dep]
        planned[i] = ok & (times <= threshold)
    planned_cov = (float(np.mean([math.fsum(weights[planned[:, k]]) / total
                                  for k in range(n)])) if total and n else 0.0)

    # --- re-routing on the realised network of each draw ---------------------------------
    expected = None
    by_district: dict[str, float] = {}
    if rerouting and n:
        covered = np.zeros((len(demand), n), dtype=bool)
        for vc, sources in by_class.items():
            adjs = _draw_adjacencies(network, vc, sampler.state(vc), options, n)
            for k, adj in enumerate(adjs):
                times = multi_source_bounded(adj, sources, threshold)
                covered[:, k] |= np.fromiter((d.node in times for d in demand), dtype=bool,
                                             count=len(demand))
        expected = (float(np.mean([math.fsum(weights[covered[:, k]]) / total
                                   for k in range(n)])) if total else 0.0)
        share = covered.mean(axis=1)
        tot: dict[str, float] = {}
        cov: dict[str, float] = {}
        for d, s in zip(demand, share, strict=True):
            tot[d.district] = tot.get(d.district, 0.0) + d.weight
            cov[d.district] = cov.get(d.district, 0.0) + d.weight * float(s)
        by_district = {k: cov[k] / v for k, v in sorted(tot.items()) if v}

    return ExpectedCoverage(
        service=service,
        threshold_s=threshold,
        n_draws=n,
        deterministic=det.coverage,
        expected=expected,
        planned_route=planned_cov,
        p_covered={d.demand_id: float(planned[i].mean()) if n else 0.0
                   for i, d in enumerate(demand)},
        by_district_expected=by_district,
        unknown_links=sampler.unknown_links,
        options=options.to_dict(),
    )


def risk_rule_sensitivity(
    network: RoadNetwork,
    passability: PassabilityResult,
    service: str = "ambulance",
    p_max_values: Sequence[float | None] = (0.05, 0.1, 0.2, 0.3, 0.5, 0.8, None),
    stall_costs: Sequence[float] = (0.0, 300.0, 900.0, 1800.0),
    base: RoutingOptions | None = None,
    n_draws: int = DEFAULT_DRAWS,
    seed: int = DEFAULT_SEED,
) -> list[dict]:
    """Coverage under each emergency risk rule (cut-off x stall cost).

    ``None`` as cut-off is the v1.2 status rule (only "closed" removed, "likely closed"
    penalised). The planned-route coverage is the criterion: a stricter cut-off lengthens the
    planned routes, a looser one lets them fail in more draws.
    """
    base = base or DEFAULT_OPTIONS
    sampler = DrawSampler(network, passability, n_draws, seed)
    rows = []
    for p_max in p_max_values:
        for c in stall_costs:
            opts = RoutingOptions(emergency_p_max=p_max, stall_cost_s=c,
                                  rain_intensity_mm_h=base.rain_intensity_mm_h,
                                  storm_congestion_factor=base.storm_congestion_factor)
            r = expected_coverage(network, passability, service, options=opts, sampler=sampler,
                                  rerouting=False)
            rows.append({"emergency_p_max": p_max, "stall_cost_s": c,
                         "deterministic": round(r.deterministic, 4),
                         "expected_planned_route": round(r.planned_route, 4)})
    return rows

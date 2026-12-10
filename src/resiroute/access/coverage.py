"""Critical-access metric (proposal, section 6.1).

For each service, travel times from team positions to demand points are computed on the
vehicle-class graphs with Dijkstra. Weighted coverage::

    C = sum_i w_i * 1[t_i <= T] / sum_i w_i        T = 8 min ambulance, 10 min fire

Weights count people (``scheme="persons"``, default since v1.3, jury C4): a population cell
weighs its population times ``1 + (RR - 1) x share of 65+`` and a facility its occupants times a
per-kind multiplier (:data:`resiroute.network.model.PERSON_WEIGHTS`, each with its basis). The
v1.2 point weights (dialysis 5, care home 4, maternity and school 3, population cell
1 + share of 65+) remain available as ``scheme="points"``. During an event the call surge of a
district multiplies its demand weights.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import count

import networkx as nx
import numpy as np

from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import RoutingOptions, travel_times_from, vehicle_graph
from resiroute.network.model import RoadNetwork

SERVICE_THRESHOLDS_S: dict[str, float] = {"ambulance": 8 * 60.0, "fire": 10 * 60.0}
UNREACHABLE = float("inf")
SCHEMES = ("persons", "points")


@dataclass(frozen=True)
class DemandPoint:
    demand_id: str
    name: str
    kind: str
    node: str
    district: str
    weight: float


def demand_points(
    network: RoadNetwork,
    surge: Mapping[str, float] | None = None,
    weight_scale: Mapping[str, float] | None = None,
    scheme: str = "persons",
) -> list[DemandPoint]:
    """Weighted demand points, optionally scaled by district call surge and per-kind factors.

    ``weight_scale`` maps a facility kind, or a demand id, to a multiplier (both apply).
    """
    if scheme not in SCHEMES:
        raise ValueError(f"unknown demand scheme '{scheme}'; known: {', '.join(SCHEMES)}")
    surge = surge or {}
    weight_scale = weight_scale or {}
    return [
        DemandPoint(
            f.facility_id,
            f.name,
            f.kind,
            f.node,
            f.district,
            (f.person_weight if scheme == "persons" else f.weight)
            * weight_scale.get(f.kind, 1.0) * weight_scale.get(f.facility_id, 1.0)
            * surge.get(f.district, 1.0),
        )
        for f in network.facilities.values()
    ]


@dataclass
class CoverageResult:
    service: str
    threshold_s: float
    coverage: float
    by_district: dict[str, float]
    times_s: dict[str, float]
    covered: dict[str, bool]
    weights: dict[str, float] = field(default_factory=dict)
    by_kind: dict[str, float] = field(default_factory=dict)

    def uncovered(self) -> list[str]:
        return [d for d, ok in self.covered.items() if not ok]

    def to_dict(self) -> dict:
        return {
            "service": self.service,
            "threshold_min": self.threshold_s / 60,
            "coverage": round(self.coverage, 4),
            "by_district": {k: round(v, 4) for k, v in self.by_district.items()},
            "by_kind": {k: round(v, 4) for k, v in self.by_kind.items()},
            "uncovered": self.uncovered(),
        }


def evaluate_coverage(
    service: str,
    demand: list[DemandPoint],
    times_s: Mapping[str, float],
    threshold_s: float,
) -> CoverageResult:
    """Weighted coverage of ``demand`` given travel times per demand id."""
    # math.fsum: correctly rounded and identical on every Python version (sum() of floats is
    # compensated only from 3.12 on); relocation.py relies on the same arithmetic.
    total = math.fsum(d.weight for d in demand)
    covered = {d.demand_id: times_s.get(d.demand_id, UNREACHABLE) <= threshold_s for d in demand}
    covered_weight = math.fsum(d.weight for d in demand if covered[d.demand_id])
    by_d_total: dict[str, float] = {}
    by_d_cov: dict[str, float] = {}
    by_k_total: dict[str, float] = {}
    by_k_cov: dict[str, float] = {}
    for d in demand:
        by_d_total[d.district] = by_d_total.get(d.district, 0.0) + d.weight
        by_k_total[d.kind] = by_k_total.get(d.kind, 0.0) + d.weight
        if covered[d.demand_id]:
            by_d_cov[d.district] = by_d_cov.get(d.district, 0.0) + d.weight
            by_k_cov[d.kind] = by_k_cov.get(d.kind, 0.0) + d.weight
    return CoverageResult(
        service=service,
        threshold_s=threshold_s,
        coverage=covered_weight / total if total else 0.0,
        by_district={k: by_d_cov.get(k, 0.0) / v for k, v in sorted(by_d_total.items())},
        times_s={d.demand_id: times_s.get(d.demand_id, UNREACHABLE) for d in demand},
        covered=covered,
        weights={d.demand_id: d.weight for d in demand},
        by_kind={k: by_k_cov.get(k, 0.0) / v for k, v in sorted(by_k_total.items()) if v},
    )


class GraphCache:
    """Caches vehicle graphs and single-source travel times for one network state."""

    def __init__(
        self,
        network: RoadNetwork,
        passability: PassabilityResult | None,
        congestion: Mapping[str, float] | None = None,
        options: RoutingOptions | None = None,
    ) -> None:
        self.network = network
        self.passability = passability
        self.congestion = dict(congestion or {})
        self.options = options
        self._graphs: dict[str, nx.DiGraph] = {}
        self._times: dict[tuple[str, str], dict[str, float]] = {}
        self._bounded: dict[tuple[str, str], tuple[float, dict[str, float]]] = {}
        self._target_sets: dict[tuple[str, ...], int] = {}
        self._arrays: dict[tuple[str, str, int], tuple[float, np.ndarray]] = {}
        self._adjacency: dict[str, dict[str, list[tuple[str, float]]]] = {}
        self._reverse: dict[str, dict[str, list[tuple[str, float]]]] = {}
        self._bounded_to: dict[tuple[str, str], tuple[float, dict[str, float]]] = {}

    def graph(self, vehicle: str) -> nx.DiGraph:
        if vehicle not in self._graphs:
            self._graphs[vehicle] = vehicle_graph(
                self.network, vehicle, self.passability, self.congestion, self.options
            )
        return self._graphs[vehicle]

    def times_from(self, vehicle: str, node: str) -> dict[str, float]:
        key = (vehicle, node)
        if key not in self._times:
            self._times[key] = travel_times_from(self.graph(vehicle), [node])
        return self._times[key]

    def times_within(self, vehicle: str, node: str, cutoff_s: float) -> dict[str, float]:
        """Travel times from ``node`` that are exact for every node reached within ``cutoff_s``.

        Nodes farther than ``cutoff_s`` may be missing (a bounded Dijkstra stops there) or
        present with their true time. Callers must only compare the result against thresholds
        ``<= cutoff_s``; distances within the cutoff equal those of :meth:`times_from`.
        """
        key = (vehicle, node)
        full = self._times.get(key)
        if full is not None:
            return full
        hit = self._bounded.get(key)
        if hit is not None and hit[0] >= cutoff_s:
            return hit[1]
        adjacency = self.adjacency(vehicle)
        times = bounded_dijkstra(adjacency, node, cutoff_s)
        self._bounded[key] = (cutoff_s, times)
        return times

    def times_to_within(self, vehicle: str, node: str, cutoff_s: float) -> dict[str, float]:
        """Travel times *to* ``node`` (on the reversed graph), exact within ``cutoff_s``.

        Equal to :meth:`times_within` on networks without one-way links.
        """
        key = (vehicle, node)
        hit = self._bounded_to.get(key)
        if hit is not None and hit[0] >= cutoff_s:
            return hit[1]
        if vehicle not in self._reverse:
            rev: dict[str, list[tuple[str, float]]] = {v: [] for v in self.adjacency(vehicle)}
            for v, nbrs in self.adjacency(vehicle).items():
                for u, w in nbrs:
                    rev[u].append((v, w))
            self._reverse[vehicle] = rev
        times = bounded_dijkstra(self._reverse[vehicle], node, cutoff_s)
        self._bounded_to[key] = (cutoff_s, times)
        return times

    def adjacency(self, vehicle: str) -> dict[str, list[tuple[str, float]]]:
        """Plain adjacency lists ``{node: [(neighbour, weight), ...]}`` of the vehicle graph."""
        if vehicle not in self._adjacency:
            self._adjacency[vehicle] = {
                v: [(u, e.get("weight", 1)) for u, e in nbrs.items()]
                for v, nbrs in self.graph(vehicle).adj.items()
            }
        return self._adjacency[vehicle]

    def target_set(self, nodes: tuple[str, ...]) -> int:
        """Register an ordered tuple of target nodes; returns a key for :meth:`arrivals`."""
        return self._target_sets.setdefault(nodes, len(self._target_sets))

    def arrivals(self, vehicle: str, node: str, targets: int, cutoff_s: float) -> np.ndarray:
        """Travel times from ``node`` to the registered targets (``inf`` beyond ``cutoff_s``)."""
        key = (vehicle, node, targets)
        hit = self._arrays.get(key)
        if hit is not None and hit[0] >= cutoff_s:
            return hit[1]
        nodes = next(t for t, i in self._target_sets.items() if i == targets)
        times = self.times_within(vehicle, node, cutoff_s)
        arr = np.fromiter((times.get(n, UNREACHABLE) for n in nodes), dtype=float,
                          count=len(nodes))
        arr[arr > cutoff_s] = UNREACHABLE
        arr.setflags(write=False)
        self._arrays[key] = (cutoff_s, arr)
        return arr


def bounded_dijkstra(adjacency: Mapping[str, list[tuple[str, float]]], source: str,
                     cutoff: float) -> dict[str, float]:
    """Single-source Dijkstra with a cutoff on plain adjacency lists.

    Mirrors ``networkx.single_source_dijkstra_path_length`` step for step (same relaxation
    arithmetic and comparisons), without its per-edge call overhead, so the distances are equal.
    Returns only nodes within ``cutoff``; an unknown ``source`` reaches nothing.
    """
    if source not in adjacency:
        return {}
    dist: dict[str, float] = {}
    seen: dict[str, float] = {source: 0}
    tie = count()
    fringe: list[tuple[float, int, str]] = [(0, next(tie), source)]
    pop, push = heapq.heappop, heapq.heappush
    while fringe:
        d, _, v = pop(fringe)
        if v in dist:
            continue
        dist[v] = d
        for u, cost in adjacency[v]:
            vu = d + cost
            if vu > cutoff or u in dist:
                continue
            if u not in seen or vu < seen[u]:
                seen[u] = vu
                push(fringe, (vu, next(tie), u))
    return dist


_bounded_dijkstra = bounded_dijkstra  # former private name, kept for existing imports


def team_positions(network: RoadNetwork, service: str) -> dict[str, str]:
    return {t.team_id: t.node for t in network.teams.values() if t.service == service}


def demand_times(
    network: RoadNetwork,
    cache: GraphCache,
    service: str,
    positions: Mapping[str, str],
    demand: list[DemandPoint],
) -> dict[str, float]:
    """Fastest arrival time of any team of ``service`` at each demand point."""
    best = {d.demand_id: UNREACHABLE for d in demand}
    for team_id, node in positions.items():
        team = network.teams[team_id]
        if team.service != service:
            continue
        times = cache.times_from(team.vehicle_class, node)
        for d in demand:
            t = times.get(d.node, UNREACHABLE)
            if t < best[d.demand_id]:
                best[d.demand_id] = t
    return best


def service_coverage(
    network: RoadNetwork,
    passability: PassabilityResult | None,
    service: str = "ambulance",
    positions: Mapping[str, str] | None = None,
    surge: Mapping[str, float] | None = None,
    threshold_s: float | None = None,
    cache: GraphCache | None = None,
    weight_scale: Mapping[str, float] | None = None,
) -> CoverageResult:
    """Weighted coverage of ``service`` for the given (or current) team positions."""
    cache = cache or GraphCache(network, passability)
    positions = positions if positions is not None else team_positions(network, service)
    demand = demand_points(network, surge, weight_scale)
    threshold = threshold_s if threshold_s is not None else SERVICE_THRESHOLDS_S[service]
    times = demand_times(network, cache, service, positions, demand)
    return evaluate_coverage(service, demand, times, threshold)


def cut_off_facilities(
    network: RoadNetwork, baseline: CoverageResult, scenario: CoverageResult
) -> list[dict]:
    """Critical facilities (non-population) that lose coverage in the scenario."""
    out = []
    for fid, ok in baseline.covered.items():
        fac = network.facilities[fid]
        if fac.kind == "population" or not ok or scenario.covered[fid]:
            continue
        t = scenario.times_s[fid]
        out.append({
            "facility_id": fid,
            "name": fac.name,
            "kind": fac.kind,
            "district": fac.district,
            "baseline_min": round(baseline.times_s[fid] / 60, 1),
            "scenario_min": None if t == UNREACHABLE else round(t / 60, 1),
            "unreachable": t == UNREACHABLE,
        })
    return sorted(out, key=lambda x: (-network.facilities[x["facility_id"]].person_weight,
                                      x["name"]))

"""Critical-access metric (proposal, section 6.1).

For each service, travel times from team positions to demand points are computed on the
vehicle-class graphs with Dijkstra. Weighted coverage::

    C = sum_i w_i * 1[t_i <= T] / sum_i w_i        T = 8 min ambulance, 10 min fire

Weights: dialysis 5, care home 4, maternity and school 3, population cell 1 + share of 65+.
During an event the call surge of a district multiplies its demand weights.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import networkx as nx

from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import travel_times_from, vehicle_graph
from resiroute.network.model import RoadNetwork

SERVICE_THRESHOLDS_S: dict[str, float] = {"ambulance": 8 * 60.0, "fire": 10 * 60.0}
UNREACHABLE = float("inf")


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
) -> list[DemandPoint]:
    """Weighted demand points, optionally scaled by district call surge and per-kind factors."""
    surge = surge or {}
    weight_scale = weight_scale or {}
    return [
        DemandPoint(
            f.facility_id,
            f.name,
            f.kind,
            f.node,
            f.district,
            f.weight * weight_scale.get(f.kind, 1.0) * surge.get(f.district, 1.0),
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

    def uncovered(self) -> list[str]:
        return [d for d, ok in self.covered.items() if not ok]

    def to_dict(self) -> dict:
        return {
            "service": self.service,
            "threshold_min": self.threshold_s / 60,
            "coverage": round(self.coverage, 4),
            "by_district": {k: round(v, 4) for k, v in self.by_district.items()},
            "uncovered": self.uncovered(),
        }


def evaluate_coverage(
    service: str,
    demand: list[DemandPoint],
    times_s: Mapping[str, float],
    threshold_s: float,
) -> CoverageResult:
    """Weighted coverage of ``demand`` given travel times per demand id."""
    total = sum(d.weight for d in demand)
    covered = {d.demand_id: times_s.get(d.demand_id, UNREACHABLE) <= threshold_s for d in demand}
    by_d_total: dict[str, float] = {}
    by_d_cov: dict[str, float] = {}
    for d in demand:
        by_d_total[d.district] = by_d_total.get(d.district, 0.0) + d.weight
        if covered[d.demand_id]:
            by_d_cov[d.district] = by_d_cov.get(d.district, 0.0) + d.weight
    return CoverageResult(
        service=service,
        threshold_s=threshold_s,
        coverage=(sum(d.weight for d in demand if covered[d.demand_id]) / total) if total else 0.0,
        by_district={k: by_d_cov.get(k, 0.0) / v for k, v in sorted(by_d_total.items())},
        times_s={d.demand_id: times_s.get(d.demand_id, UNREACHABLE) for d in demand},
        covered=covered,
        weights={d.demand_id: d.weight for d in demand},
    )


class GraphCache:
    """Caches vehicle graphs and single-source travel times for one network state."""

    def __init__(
        self,
        network: RoadNetwork,
        passability: PassabilityResult | None,
        congestion: Mapping[str, float] | None = None,
    ) -> None:
        self.network = network
        self.passability = passability
        self.congestion = dict(congestion or {})
        self._graphs: dict[str, nx.Graph] = {}
        self._times: dict[tuple[str, str], dict[str, float]] = {}

    def graph(self, vehicle: str) -> nx.Graph:
        if vehicle not in self._graphs:
            self._graphs[vehicle] = vehicle_graph(
                self.network, vehicle, self.passability, self.congestion
            )
        return self._graphs[vehicle]

    def times_from(self, vehicle: str, node: str) -> dict[str, float]:
        key = (vehicle, node)
        if key not in self._times:
            self._times[key] = travel_times_from(self.graph(vehicle), [node])
        return self._times[key]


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
    return sorted(out, key=lambda x: (-network.facilities[x["facility_id"]].weight, x["name"]))

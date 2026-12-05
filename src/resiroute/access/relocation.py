"""Team relocation as a constrained maximal covering location problem (proposal, section 6.2).

On the scenario graph, K mobile teams are relocated greedily to maximise weighted coverage C,
subject to:

* every district that has a team keeps at least one team;
* the number of moves is limited (``M_max``); each team moves at most once;
* event call surge multiplies demand weights;
* candidate sites are only staging points reachable for that team's vehicle class.

The result lists which team moves where, with coverage before and after. A sensitivity analysis
varies weights by +/-50 % and thresholds by +/-20 % and reports how stable the recommendation is.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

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
from resiroute.engine.passability import PassabilityResult
from resiroute.network.model import RoadNetwork

MAX_REPOSITION_TIME_S = 30 * 60.0
MIN_GAIN = 1e-9


@dataclass
class Move:
    team_id: str
    vehicle_class: str
    from_node: str
    to_node: str
    from_district: str
    to_district: str
    travel_time_s: float
    gain: float

    def to_dict(self) -> dict:
        return {
            "team_id": self.team_id,
            "vehicle_class": self.vehicle_class,
            "from_node": self.from_node,
            "to_node": self.to_node,
            "from_district": self.from_district,
            "to_district": self.to_district,
            "travel_time_min": round(self.travel_time_s / 60, 1),
            "coverage_gain": round(self.gain, 4),
        }


@dataclass
class RelocationPlan:
    service: str
    threshold_s: float
    moves: list[Move]
    coverage_before: float
    coverage_after: float
    by_district_before: dict[str, float]
    by_district_after: dict[str, float]
    positions_after: dict[str, str]
    sensitivity: dict = field(default_factory=dict)

    @property
    def move_set(self) -> frozenset[tuple[str, str]]:
        return frozenset((m.team_id, m.to_node) for m in self.moves)

    def to_dict(self) -> dict:
        return {
            "service": self.service,
            "threshold_min": self.threshold_s / 60,
            "moves": [m.to_dict() for m in self.moves],
            "coverage_before": round(self.coverage_before, 4),
            "coverage_after": round(self.coverage_after, 4),
            "by_district_before": {k: round(v, 4) for k, v in self.by_district_before.items()},
            "by_district_after": {k: round(v, 4) for k, v in self.by_district_after.items()},
            "sensitivity": self.sensitivity,
        }


def _districts_with_teams(network: RoadNetwork, positions: Mapping[str, str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for node in positions.values():
        d = network.nodes[node].district
        counts[d] = counts.get(d, 0) + 1
    return counts


def plan_relocation(
    network: RoadNetwork,
    passability: PassabilityResult | None,
    service: str = "ambulance",
    max_moves: int = 3,
    surge: Mapping[str, float] | None = None,
    threshold_s: float | None = None,
    weight_scale: Mapping[str, float] | None = None,
    cache: GraphCache | None = None,
) -> RelocationPlan:
    """Greedy constrained MCLP relocation of ``service`` teams."""
    cache = cache or GraphCache(network, passability)
    threshold = threshold_s if threshold_s is not None else SERVICE_THRESHOLDS_S[service]
    demand: list[DemandPoint] = demand_points(network, surge, weight_scale)
    positions = team_positions(network, service)
    required = set(_districts_with_teams(network, positions))

    candidates: dict[str, list[tuple[str, float]]] = {}
    for team_id, node in positions.items():
        vclass = network.teams[team_id].vehicle_class
        reach = cache.times_from(vclass, node)
        candidates[team_id] = [
            (c, reach[c])
            for c in network.staging_nodes
            if c != node and reach.get(c, UNREACHABLE) <= MAX_REPOSITION_TIME_S
        ]

    def score(pos: Mapping[str, str]):
        return evaluate_coverage(service, demand, demand_times(network, cache, service, pos, demand),
                                 threshold)

    before = score(positions)
    current = dict(positions)
    current_cov = before.coverage
    moves: list[Move] = []
    moved: set[str] = set()
    for _ in range(max_moves):
        best: tuple[float, str, str, float] | None = None
        for team_id in sorted(current):
            if team_id in moved:
                continue
            for cand, t_move in candidates[team_id]:
                trial = dict(current)
                trial[team_id] = cand
                if not required <= set(_districts_with_teams(network, trial)):
                    continue
                gain = score(trial).coverage - current_cov
                if gain > MIN_GAIN and (best is None or gain > best[0] + MIN_GAIN):
                    best = (gain, team_id, cand, t_move)
        if best is None:
            break
        gain, team_id, cand, t_move = best
        team = network.teams[team_id]
        moves.append(Move(team_id, team.vehicle_class, current[team_id], cand,
                          network.nodes[current[team_id]].district,
                          network.nodes[cand].district, t_move, gain))
        current[team_id] = cand
        current_cov += gain
        moved.add(team_id)

    after = score(current)
    return RelocationPlan(service, threshold, moves, before.coverage, after.coverage,
                          before.by_district, after.by_district, current)


def sensitivity_analysis(
    network: RoadNetwork,
    passability: PassabilityResult | None,
    base: RelocationPlan,
    max_moves: int = 3,
    surge: Mapping[str, float] | None = None,
    weight_factors: tuple[float, ...] = (0.5, 1.5),
    threshold_factors: tuple[float, ...] = (0.8, 1.2),
) -> dict:
    """One-at-a-time perturbation of weights (+/-50 %) and threshold (+/-20 %).

    Returns the share of perturbed runs whose recommended move set equals the base plan and the
    mean Jaccard similarity of move sets.
    """
    cache = GraphCache(network, passability)
    kinds = sorted({f.kind for f in network.facilities.values()})
    runs: list[tuple[str, RelocationPlan]] = []
    for kind in kinds:
        for factor in weight_factors:
            plan = plan_relocation(network, passability, base.service, max_moves, surge,
                                   base.threshold_s, {kind: factor}, cache)
            runs.append((f"weight[{kind}] x{factor}", plan))
    for factor in threshold_factors:
        plan = plan_relocation(network, passability, base.service, max_moves, surge,
                               base.threshold_s * factor, None, cache)
        runs.append((f"threshold x{factor}", plan))

    def jaccard(a: frozenset, b: frozenset) -> float:
        if not a and not b:
            return 1.0
        return len(a & b) / len(a | b)

    identical = [label for label, p in runs if p.move_set == base.move_set]
    first_move_kept = [
        label for label, p in runs
        if base.moves and p.moves and (p.moves[0].team_id, p.moves[0].to_node)
        == (base.moves[0].team_id, base.moves[0].to_node)
    ]
    result = {
        "runs": len(runs),
        "identical_share": round(len(identical) / len(runs), 3) if runs else 1.0,
        "first_move_stable_share": round(len(first_move_kept) / len(runs), 3)
        if runs and base.moves else 1.0,
        "mean_jaccard": round(sum(jaccard(p.move_set, base.move_set) for _, p in runs) / len(runs),
                              3) if runs else 1.0,
        "unstable_cases": [label for label, p in runs if p.move_set != base.move_set],
    }
    base.sensitivity = result
    return result

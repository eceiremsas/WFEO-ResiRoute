"""Team relocation as a constrained maximal covering location problem (proposal, section 6.2).

On the scenario graph, K mobile teams are relocated greedily to maximise weighted coverage C,
subject to:

* every district that has a team keeps at least one team;
* the number of moves is limited (``M_max``); each team moves at most once;
* event call surge multiplies demand weights;
* candidate sites are only staging points reachable for that team's vehicle class.

The result lists which team moves where, with coverage before and after. A sensitivity analysis
varies weights by +/-50 % (per kind, and jointly per demand point) and thresholds by +/-20 % and
reports how stable the recommendation is; runs that cannot change the plan are skipped.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import compress

import numpy as np

from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    UNREACHABLE,
    DemandPoint,
    GraphCache,
    demand_points,
    evaluate_coverage,
    team_positions,
)
from resiroute.engine.passability import PassabilityResult
from resiroute.network.model import RoadNetwork

MAX_REPOSITION_TIME_S = 20 * 60.0
"""Longest drive a repositioning may take (assumption). A crew on the move is out of the
8-minute standard; a 20-minute limit keeps a move short enough to be worth it in a storm."""
MIN_GAIN = 1e-9
MIN_MOVE_GAIN = 0.01
"""A move is proposed only if it adds at least one percentage point of weighted coverage
(assumption). A repositioning takes a crew out of service for its drive through the storm;
a negligible gain is not worth that, and an operator should not have to read it."""
DEFAULT_RANDOM_WEIGHT_RUNS = 5
RANDOM_WEIGHT_SEED = 2027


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
    max_candidates: int | None = None,
) -> RelocationPlan:
    """Greedy constrained MCLP relocation of ``service`` teams.

    Args:
        max_candidates: Consider only the ``max_candidates`` staging sites nearest to each team
            (by travel time). ``None`` (default) considers every reachable staging site.
    """
    threshold = threshold_s if threshold_s is not None else SERVICE_THRESHOLDS_S[service]
    return _plan(network, cache or GraphCache(network, passability), service, max_moves, surge,
                 threshold, weight_scale, max_candidates, cutoff_s=threshold)


def _plan(
    network: RoadNetwork,
    cache: GraphCache,
    service: str,
    max_moves: int,
    surge: Mapping[str, float] | None,
    threshold: float,
    weight_scale: Mapping[str, float] | None,
    max_candidates: int | None,
    cutoff_s: float,
) -> RelocationPlan:
    """Greedy search; ``cutoff_s >= threshold`` bounds the Dijkstra searches.

    Only whether a demand point is reached within ``threshold`` affects the plan, so travel times
    are computed by Dijkstra searches bounded at ``cutoff_s`` and kept as one array per
    (vehicle, node). A trial move is scored against the precomputed best time of the other teams.
    The arithmetic (summation order, gain accumulation, tie-breaking) is that of the plain
    evaluation with :func:`evaluate_coverage`, so the plan is identical.
    """
    if max_candidates is not None and max_candidates < 0:
        raise ValueError("max_candidates must be >= 0 or None")
    demand: list[DemandPoint] = demand_points(network, surge, weight_scale)
    positions = team_positions(network, service)
    required = set(_districts_with_teams(network, positions))
    targets = cache.target_set(tuple(d.node for d in demand))
    weights = [d.weight for d in demand]
    total = math.fsum(weights)
    district_of = {n: network.nodes[n].district for n in network.nodes}

    def arrivals(team_id: str, node: str) -> np.ndarray:
        return cache.arrivals(network.teams[team_id].vehicle_class, node, targets, cutoff_s)

    def coverage_of(best: np.ndarray) -> float:
        # Correctly rounded sum of the covered weights, exactly as in evaluate_coverage.
        # math.fsum does not depend on the Python version (sum() of floats is compensated only
        # from 3.12 on) nor on the summation order, unlike numpy sums.
        if not total:
            return 0.0
        return math.fsum(compress(weights, (best <= threshold).tolist())) / total

    def best_times(pos: Mapping[str, str]) -> np.ndarray:
        best = np.full(len(demand), UNREACHABLE)
        for team_id, node in pos.items():
            np.minimum(best, arrivals(team_id, node), out=best)
        return best

    def score(pos: Mapping[str, str]):
        best = best_times(pos)
        times = {d.demand_id: float(t) for d, t in zip(demand, best, strict=True)}
        return evaluate_coverage(service, demand, times, threshold)

    candidates: dict[str, list[tuple[str, float]]] = {}
    for team_id, node in positions.items():
        vclass = network.teams[team_id].vehicle_class
        reach = cache.times_within(vclass, node, MAX_REPOSITION_TIME_S)
        cands = [
            (c, reach[c])
            for c in network.staging_nodes
            if c != node and reach.get(c, UNREACHABLE) <= MAX_REPOSITION_TIME_S
        ]
        if max_candidates is not None and len(cands) > max_candidates:
            order = sorted(range(len(cands)), key=lambda i: (cands[i][1], i))[:max_candidates]
            cands = [cands[i] for i in sorted(order)]
        candidates[team_id] = cands

    before = score(positions)
    current = dict(positions)
    current_cov = before.coverage
    moves: list[Move] = []
    moved: set[str] = set()
    for _ in range(max_moves):
        team_ids = sorted(current)
        arrs = [arrivals(t, current[t]) for t in team_ids]
        # best time of all teams except team k: min of prefix and suffix minima
        prefix = [np.full(len(demand), UNREACHABLE)]
        for a in arrs[:-1]:
            prefix.append(np.minimum(prefix[-1], a))
        suffix = [np.full(len(demand), UNREACHABLE)]
        for a in reversed(arrs[1:]):
            suffix.append(np.minimum(suffix[-1], a))
        suffix.reverse()
        counts: dict[str, int] = {}
        for node in current.values():
            counts[district_of[node]] = counts.get(district_of[node], 0) + 1

        best: tuple[float, str, str, float] | None = None
        for k, team_id in enumerate(team_ids):
            if team_id in moved:
                continue
            others = np.minimum(prefix[k], suffix[k])
            from_d = district_of[current[team_id]]
            for cand, t_move in candidates[team_id]:
                if (from_d in required and counts[from_d] == 1
                        and district_of[cand] != from_d):
                    continue  # the district would lose its last team
                trial = np.minimum(others, arrivals(team_id, cand))
                gain = coverage_of(trial) - current_cov
                if gain > MIN_GAIN and (best is None or gain > best[0] + MIN_GAIN):
                    best = (gain, team_id, cand, t_move)
        if best is None or best[0] < MIN_MOVE_GAIN:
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
    cache: GraphCache | None = None,
    max_candidates: int | None = None,
    n_random: int = DEFAULT_RANDOM_WEIGHT_RUNS,
    seed: int = RANDOM_WEIGHT_SEED,
) -> dict:
    """Perturb weights and threshold and report how stable the recommended move set is.

    Runs:

    * per facility kind, its weights x each of ``weight_factors`` (one at a time). A kind-level
      run is **skipped** when it cannot change the plan by construction: when only one kind
      carries weight, scaling it scales every weight and leaves all coverage ratios unchanged
      (the v1.2 Istanbul case, hospitals only; jury finding E2);
    * ``n_random`` joint perturbations: every demand point's weight x an independent factor
      drawn uniformly from ``[min(weight_factors), max(weight_factors)]`` (seeded), which can
      change the plan even when only one kind exists;
    * the threshold x each of ``threshold_factors``.

    Shares are over the informative (non-skipped) runs. ``cache`` may be the cache of the base
    plan (same network state); shortest-path trees are then shared between all perturbed runs.
    """
    cache = cache or GraphCache(network, passability)
    # One bounded search per node serves every perturbed threshold.
    cutoff = base.threshold_s * max((1.0, *threshold_factors))
    demand = demand_points(network, surge)
    weighted_kinds = sorted({d.kind for d in demand if d.weight > 0})
    runs: list[tuple[str, RelocationPlan]] = []
    skipped: list[dict] = []
    for kind in sorted({f.kind for f in network.facilities.values()}):
        for factor in weight_factors:
            label = f"weight[{kind}] x{factor}"
            if weighted_kinds == [kind] or kind not in weighted_kinds:
                skipped.append({"run": label, "reason": (
                    "only weighted kind: scaling it scales every weight, the plan cannot change"
                    if weighted_kinds == [kind] else "kind carries no weight")})
                continue
            plan = _plan(network, cache, base.service, max_moves, surge, base.threshold_s,
                         {kind: factor}, max_candidates, cutoff)
            runs.append((label, plan))
    if n_random and weight_factors:
        lo, hi = min(weight_factors), max(weight_factors)
        rng = np.random.default_rng(seed)
        for i in range(n_random):
            scale = {d.demand_id: float(x)
                     for d, x in zip(demand, rng.uniform(lo, hi, len(demand)), strict=True)}
            plan = _plan(network, cache, base.service, max_moves, surge, base.threshold_s,
                         scale, max_candidates, cutoff)
            runs.append((f"weights random #{i + 1} (each x U[{lo}, {hi}])", plan))
    for factor in threshold_factors:
        threshold = base.threshold_s * factor
        plan = _plan(network, cache, base.service, max_moves, surge, threshold, None,
                     max_candidates, max(cutoff, threshold))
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
    groups = {"kind_weight": [r for r in runs if r[0].startswith("weight[")],
              "random_weights": [r for r in runs if r[0].startswith("weights random")],
              "threshold": [r for r in runs if r[0].startswith("threshold")]}
    result = {
        "runs": len(runs),
        "informative_runs": len(runs),
        "skipped": skipped,
        "identical_share": round(len(identical) / len(runs), 3) if runs else 1.0,
        "first_move_stable_share": round(len(first_move_kept) / len(runs), 3)
        if runs and base.moves else 1.0,
        "mean_jaccard": round(sum(jaccard(p.move_set, base.move_set) for _, p in runs) / len(runs),
                              3) if runs else 1.0,
        "unstable_cases": [label for label, p in runs if p.move_set != base.move_set],
        "identical_by_group": {
            g: f"{sum(p.move_set == base.move_set for _, p in rs)} of {len(rs)}"
            for g, rs in groups.items() if rs},
    }
    base.sensitivity = result
    return result

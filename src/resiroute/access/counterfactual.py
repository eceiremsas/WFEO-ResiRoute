"""Counterfactual plans for the decision test (validation test B; jury finding E1).

Test B used to report only how much the forecast-based relocation raises coverage. Against no
alternative, that cannot show that the *flood information* has value: with synthetic,
unoptimised team positions almost any greedy move gains coverage. Every plan below is scored on
the same reference network state (the hindcast passability):

* ``no_moves``: teams stay at their stations;
* ``random``: ``n_random`` seeded random feasible plans with the same number of moves (mean,
  min, max);
* ``dry``: the plan made on the dry network (no flood information);
* ``forecast``: the plan made on the forecast passability (what the system recommends);
* ``hindcast``: the plan made on the reference passability itself (perfect information, the
  ceiling of the greedy planner).

The value of the forecast is ``(forecast - dry) / (hindcast - dry)``: 1 means the forecast
recovered all that perfect flood information could add to a flood-blind plan, 0 nothing,
negative that it did worse than ignoring the flood. It is ``None`` when the hindcast plan does
not beat the dry plan (no room to add value).
"""

from __future__ import annotations

import random
from collections.abc import Mapping

from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    GraphCache,
    demand_points,
    demand_times,
    evaluate_coverage,
    team_positions,
)
from resiroute.access.relocation import MAX_REPOSITION_TIME_S, RelocationPlan, plan_relocation
from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import RoutingOptions
from resiroute.network.model import RoadNetwork

DEFAULT_RANDOM_PLANS = 20
RANDOM_SEED = 14102026


def random_plans(network: RoadNetwork, service: str, max_moves: int, n: int,
                 seed: int = RANDOM_SEED, cache: GraphCache | None = None
                 ) -> list[dict[str, str]]:
    """``n`` random feasible plans: up to ``max_moves`` distinct teams to random staging sites
    reachable within the repositioning limit on the dry network; no district loses its last
    team."""
    cache = cache or GraphCache(network, None)
    home = team_positions(network, service)
    rng = random.Random(seed)
    district = {k: v.district for k, v in network.nodes.items()}
    reach = {t: sorted(c for c in network.staging_nodes if c != node and cache.times_within(
        network.teams[t].vehicle_class, node, MAX_REPOSITION_TIME_S).get(c, float("inf"))
        <= MAX_REPOSITION_TIME_S) for t, node in sorted(home.items())}
    plans = []
    for _ in range(n):
        pos = dict(home)
        movable = [t for t in sorted(home) if reach[t]]
        rng.shuffle(movable)
        moved = 0
        for t in movable:
            if moved == max_moves:
                break
            target = rng.choice(reach[t])
            from_d = district[pos[t]]
            left = sum(1 for x in pos.values() if district[x] == from_d)
            if left == 1 and district[target] != from_d:
                continue
            pos[t] = target
            moved += 1
        plans.append(pos)
    return plans


def plan_counterfactuals(
    network: RoadNetwork,
    reference: PassabilityResult,
    forecast: PassabilityResult,
    service: str = "ambulance",
    max_moves: int = 3,
    surge: Mapping[str, float] | None = None,
    options: RoutingOptions | None = None,
    n_random: int = DEFAULT_RANDOM_PLANS,
    seed: int = RANDOM_SEED,
    max_candidates: int | None = None,
    hindcast_plan: RelocationPlan | None = None,
) -> dict:
    """Coverage on ``reference`` of the five plans and the value of the forecast."""
    threshold = SERVICE_THRESHOLDS_S[service]
    ref_cache = GraphCache(network, reference, options=options)
    demand = demand_points(network, surge)

    def score(positions: Mapping[str, str]) -> float:
        times = demand_times(network, ref_cache, service, positions, demand)
        return evaluate_coverage(service, demand, times, threshold).coverage

    dry_cache = GraphCache(network, None, options=options)
    plans = {
        "dry": plan_relocation(network, None, service, max_moves, surge, cache=dry_cache,
                               max_candidates=max_candidates),
        "forecast": plan_relocation(network, forecast, service, max_moves, surge,
                                    cache=GraphCache(network, forecast, options=options),
                                    max_candidates=max_candidates),
        "hindcast": hindcast_plan or plan_relocation(network, reference, service, max_moves,
                                                     surge, cache=ref_cache,
                                                     max_candidates=max_candidates),
    }
    rows = {"no_moves": {"coverage": round(score(team_positions(network, service)), 4),
                         "moves": []}}
    rand = [score(p) for p in random_plans(network, service, max_moves, n_random, seed,
                                           dry_cache)]
    if rand:
        rows["random"] = {"coverage": round(sum(rand) / len(rand), 4),
                          "min": round(min(rand), 4), "max": round(max(rand), 4),
                          "n": len(rand)}
    for name, plan in plans.items():
        rows[name] = {"coverage": round(score(plan.positions_after), 4),
                      "moves": [f"{m.team_id}→{m.to_node}" for m in plan.moves]}
    dry, fc, hind = (rows[k]["coverage"] for k in ("dry", "forecast", "hindcast"))
    value = round((fc - dry) / (hind - dry), 3) if hind > dry else None
    return {
        "reference": "coverage of each plan on the reference (hindcast) passability",
        "plans": rows,
        "value_of_forecast": value,
        "value_definition": "(forecast - dry) / (hindcast - dry); None if hindcast <= dry",
    }

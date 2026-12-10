"""The fast relocation search returns exactly the plan of the plain greedy evaluation."""

from datetime import UTC, datetime, timedelta

import networkx as nx
import numpy as np
import pytest

from resiroute.access import plan_relocation, sensitivity_analysis
from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    UNREACHABLE,
    GraphCache,
    _bounded_dijkstra,
    demand_points,
    demand_times,
    evaluate_coverage,
    team_positions,
)
from resiroute.access.relocation import MAX_REPOSITION_TIME_S, MIN_GAIN, MIN_MOVE_GAIN
from resiroute.engine import assess_passability
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network
from resiroute.network.model import Facility, Node, RoadLink, RoadNetwork, Station, Team
from resiroute.provenance import Provenance

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


def reference_plan(network, passability, service, max_moves, surge=None, threshold_s=None,
                   weight_scale=None):
    """The greedy MCLP exactly as before the speed-up (full Dijkstra, full re-evaluation)."""
    cache = GraphCache(network, passability)
    threshold = threshold_s if threshold_s is not None else SERVICE_THRESHOLDS_S[service]
    demand = demand_points(network, surge, weight_scale)
    positions = team_positions(network, service)

    def districts(pos):
        return {network.nodes[n].district for n in pos.values()}

    required = districts(positions)
    candidates = {}
    for team_id, node in positions.items():
        reach = cache.times_from(network.teams[team_id].vehicle_class, node)
        candidates[team_id] = [(c, reach[c]) for c in network.staging_nodes
                               if c != node and reach.get(c, UNREACHABLE) <= MAX_REPOSITION_TIME_S]

    def score(pos):
        return evaluate_coverage(service, demand, demand_times(network, cache, service, pos,
                                                               demand), threshold)

    before = score(positions)
    current, cov, moves, moved = dict(positions), before.coverage, [], set()
    for _ in range(max_moves):
        best = None
        for team_id in sorted(current):
            if team_id in moved:
                continue
            for cand, t_move in candidates[team_id]:
                trial = dict(current)
                trial[team_id] = cand
                if not required <= districts(trial):
                    continue
                gain = score(trial).coverage - cov
                if gain > MIN_GAIN and (best is None or gain > best[0] + MIN_GAIN):
                    best = (gain, team_id, cand, t_move)
        if best is None or best[0] < MIN_MOVE_GAIN:
            break
        gain, team_id, cand, t_move = best
        moves.append((team_id, cand, t_move, gain))
        current[team_id] = cand
        cov += gain
        moved.add(team_id)
    after = score(current)
    return moves, before, after, current


def grid_network(n=24, block=8, team_every=12, staging_every=3):
    """Synthetic grid with teams clustered in each block so that moves pay off."""
    rng = np.random.default_rng(7)

    def nid(r, c):
        return f"g{r:03d}_{c:03d}"

    def dist(r, c):
        return f"D{r // block}{c // block}"

    nodes = [Node(nid(r, c), 41 + r * 0.0013, 29 + c * 0.0017, dist(r, c))
             for r in range(n) for c in range(n)]
    links = []
    for r in range(n):
        for c in range(n):
            for dr, dc, o in ((0, 1, "h"), (1, 0, "v")):
                if r + dr < n and c + dc < n:
                    speed = 50.0 if r % 5 == 0 or c % 5 == 0 else 30.0
                    links.append(RoadLink(f"L{o}{r:03d}_{c:03d}", nid(r, c),
                                          nid(r + dr, c + dc), float(rng.uniform(400, 900)),
                                          "secondary", speed, "street", dist(r, c)))
    kinds = ("population", "population", "school", "care_home")
    facilities = [Facility(f"F{r:03d}{c:03d}", "f", kinds[(r // 2 + c // 2) % 4], nid(r, c),
                           dist(r, c), population=int(rng.integers(1000, 5000)))
                  for r in range(0, n, 2) for c in range(1, n, 2)]
    stations, teams = [], []
    for k, (r, c) in enumerate((r, c) for r in range(team_every // 2, n, team_every)
                               for c in range(team_every // 2, n, team_every)):
        rr = (r // block) * block + 1
        stations.append(Station(f"S{k}", "s", "ambulance", nid(rr, c), dist(rr, c)))
        teams.append(Team(f"T{k:03d}", f"S{k}", "ambulance_2x4", nid(rr, c), dist(rr, c),
                          "ambulance"))
    staging = [nid(r, c) for r in range(1, n, staging_every) for c in range(1, n, staging_every)]
    return RoadNetwork("grid", nodes, links, facilities, stations, teams, staging,
                       provenance=Provenance.SYNTHETIC)


@pytest.fixture(scope="module")
def demo():
    net = build_demo_network()
    s = ScenarioLibrary().find(100, 60, "uniform", "pump_failure", "wet")
    a = FloodPlugin(s, NOW - timedelta(minutes=10), n_samples=200).assess(net, NOW)
    return net, assess_passability(net, [a], NOW)


@pytest.fixture(scope="module")
def grid():
    return grid_network()


def _assert_same(plan, reference):
    moves, before, after, current = reference
    assert [(m.team_id, m.to_node, m.travel_time_s, m.gain) for m in plan.moves] == moves
    assert plan.coverage_before == before.coverage
    assert plan.coverage_after == after.coverage
    assert plan.by_district_before == before.by_district
    assert plan.by_district_after == after.by_district
    assert plan.positions_after == current


@pytest.mark.parametrize("service", ["ambulance", "fire"])
def test_demo_plan_identical_to_plain_greedy(demo, service):
    net, passability = demo
    surge = {"Beykoz": 1.5}
    plan = plan_relocation(net, passability, service, 3, surge)
    _assert_same(plan, reference_plan(net, passability, service, 3, surge))
    assert plan_relocation(net, passability, service, 3, surge, max_candidates=None).to_dict() \
        == plan.to_dict()


def test_grid_plan_and_perturbations_identical_to_plain_greedy(grid):
    plan = plan_relocation(grid, None, "ambulance", 3)
    assert plan.moves                                  # the grid is built so that moves pay off
    _assert_same(plan, reference_plan(grid, None, "ambulance", 3))
    for kind, factor in (("school", 1.5), ("care_home", 0.5)):
        _assert_same(plan_relocation(grid, None, "ambulance", 3, weight_scale={kind: factor}),
                     reference_plan(grid, None, "ambulance", 3, weight_scale={kind: factor}))
    for factor in (0.8, 1.2):
        t = plan.threshold_s * factor
        _assert_same(plan_relocation(grid, None, "ambulance", 3, threshold_s=t),
                     reference_plan(grid, None, "ambulance", 3, threshold_s=t))


def test_sensitivity_identical_with_shared_cache(demo):
    net, passability = demo
    plan = plan_relocation(net, passability, "ambulance", 2)
    plain = sensitivity_analysis(net, passability, plan, 2)
    cache = GraphCache(net, passability)
    plan_relocation(net, passability, "ambulance", 2, cache=cache)
    assert sensitivity_analysis(net, passability, plan, 2, cache=cache) == plain


def test_max_candidates_limits_search_to_nearest_sites(grid):
    full = plan_relocation(grid, None, "ambulance", 3)
    assert plan_relocation(grid, None, "ambulance", 3, max_candidates=10_000).to_dict() \
        == full.to_dict()
    assert plan_relocation(grid, None, "ambulance", 3, max_candidates=0).moves == []
    k = 3
    limited = plan_relocation(grid, None, "ambulance", 3, max_candidates=k)
    cache = GraphCache(grid, None)
    for m in limited.moves:
        reach = cache.times_from(m.vehicle_class, m.from_node)
        ranked = sorted((reach[c], i) for i, c in enumerate(grid.staging_nodes)
                        if c != m.from_node and reach.get(c, UNREACHABLE)
                        <= MAX_REPOSITION_TIME_S)
        assert grid.staging_nodes.index(m.to_node) in [i for _, i in ranked[:k]]
    s = sensitivity_analysis(grid, None, limited, 3, max_candidates=k, n_random=0)
    assert s["runs"] == 2 * 3 + 2
    with pytest.raises(ValueError):
        plan_relocation(grid, None, "ambulance", 3, max_candidates=-1)


def test_bounded_dijkstra_equals_networkx_within_cutoff(grid):
    cache = GraphCache(grid, None)
    g = cache.graph("ambulance_2x4")
    adjacency = {v: [(u, e["weight"]) for u, e in nbrs.items()] for v, nbrs in g.adj.items()}
    for source in list(g.nodes)[::97]:
        full = nx.single_source_dijkstra_path_length(g, source, weight="weight")
        bounded = _bounded_dijkstra(adjacency, source, 480.0)
        assert bounded == {k: v for k, v in full.items() if v <= 480.0}


def test_no_move_below_the_minimum_gain():
    from resiroute.access.relocation import plan_relocation
    from resiroute.network.demo import build_demo_network

    plan = plan_relocation(build_demo_network(), None, "ambulance", max_moves=3)
    assert all(m.gain >= MIN_MOVE_GAIN for m in plan.moves)

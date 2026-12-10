"""Validation design (proposal, section 10).

======================  ===================================================  =====================================
Test                    Input                                                Metric
======================  ===================================================  =====================================
A. Model                observed rainfall of 14 Oct 2026, road network,      recall@20, missed points and reasons
                        16 flooded points
B. Decision             only the forecast and warnings known on 13 Oct       critical access protected by
                                                                             relocation
C. DEM correction       test A without OSM tunnel/bridge correction          contribution of the correction
D. Sensitivity          weights +/-50 %, thresholds +/-20 %                  stability of recommendations (%)
E. Transfer             wildfire data, same engine                           closed links and runtime
======================  ===================================================  =====================================

On the demonstration network the flooded-point list and the rainfall replay are **synthetic**
(labelled in the report). With real data the same functions run on the OSM network, the observed
H SAF field and the flooded-point list compiled from news reports — which may be biased; the
underpass inventory is prepared independently of that list.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np

from resiroute.access.counterfactual import plan_counterfactuals
from resiroute.access.coverage import GraphCache, demand_points, demand_times, evaluate_coverage
from resiroute.access.relocation import plan_relocation, sensitivity_analysis
from resiroute.core.status import LinkStatus
from resiroute.core.vehicles import get_vehicle
from resiroute.demo_data import (
    DEMO_SURGE,
    EVENT_TIME,
    FORECAST_3H_MM_2026_10_13,
    OBSERVED_3H_MM_2026_10_14,
    demo_field_reports,
    demo_library,
    demo_wildfire_hotspots,
)
from resiroute.engine.passability import assess_passability
from resiroute.engine.routing import RoutingOptions, rain_intensity_from
from resiroute.flood.montecarlo import simulate_depths
from resiroute.flood.scenarios import FloodScenario, ScenarioLibrary
from resiroute.flood.selection import select_scenario
from resiroute.hazards.field_reports import FieldReportPlugin
from resiroute.hazards.flood import FloodPlugin
from resiroute.hazards.wildfire import WildfirePlugin
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance

TOP_K = 20


def demo_flooded_links(network: RoadNetwork) -> list[str]:
    """Synthetic stand-in for the 16 flooded points reported on 14 Oct 2026.

    Composition (chosen independently of model output): 7 underpasses including the two that are
    missing from the inventory, 6 sags and 3 ordinary streets where local drain blockage — which
    the model does not represent — caused ponding.
    """
    links = sorted(network.links.values(), key=lambda lk: lk.link_id)
    north_first = sorted(links, key=lambda lk: (lk.district not in ("Beykoz", "Çekmeköy"),
                                                lk.link_id))
    underpasses = [lk.link_id for lk in north_first if lk.hydro and lk.hydro.kind == "underpass"]
    not_inventoried = [lk.link_id for lk in links if lk.hydro and lk.hydro.kind == "underpass"
                       and not lk.hydro.inventory_geometry]
    chosen = list(not_inventoried)
    chosen += [u for u in underpasses if u not in chosen][: 7 - len(chosen)]
    chosen += [lk.link_id for lk in north_first if lk.hydro and lk.hydro.kind == "sag"][:6]
    chosen += [lk.link_id for lk in north_first if lk.hydro and lk.hydro.kind == "street"
               and lk.road_class == "local"][:3]
    return chosen


MISS_REASONS = {
    "no_hydrology": ("no hydrological data", "hidrolojik veri yok"),
    "not_inventoried": ("underpass missing from inventory (30 m DEM cannot resolve it)",
                        "alt geçit envanterde yok (30 m DEM çözemez)"),
    "not_low_point": ("not a modelled low point (local drain blockage not represented)",
                      "modelde birikme noktası değil (yerel ızgara tıkanması temsil edilmiyor)"),
    "below_cutoff": ("simulated depth below ranking cut-off",
                     "simüle derinlik sıralama eşiğinin altında"),
}


def _miss_reason(network: RoadNetwork, link_id: str) -> str:
    h = network.links[link_id].hydro
    if h is None:
        return "no_hydrology"
    if h.kind == "underpass" and not h.inventory_geometry:
        return "not_inventoried"
    if h.kind == "street":
        return "not_low_point"
    return "below_cutoff"


@dataclass
class RankingResult:
    recall_at_k: float
    hits: list[str]
    missed: list[dict]
    top_k: list[str]


def rank_and_score(network: RoadNetwork, scenario: FloodScenario, observed: list[str],
                   rainfall_mm: dict[str, float] | None, dem_corrected: bool,
                   k: int = TOP_K, n_samples: int = 400) -> RankingResult:
    sim = simulate_depths(network.hydro_links(), scenario, n_samples=n_samples,
                          dem_corrected=dem_corrected, rainfall_override_mm=rainfall_mm)
    p = sim.exceedance(get_vehicle("car"))
    d90 = np.quantile(sim.depth_m, 0.9, axis=1)
    order = sorted(range(len(sim.link_ids)), key=lambda i: (-p[i], -d90[i], sim.link_ids[i]))
    top = [sim.link_ids[i] for i in order[:k]]
    hits = [lid for lid in observed if lid in top]
    missed = []
    for lid in observed:
        if lid in top:
            continue
        code = _miss_reason(network, lid)
        missed.append({"link_id": lid, "kind": network.links[lid].hydro.kind, "reason_code": code,
                       "reason": MISS_REASONS[code][0], "reason_tr": MISS_REASONS[code][1]})
    return RankingResult(len(hits) / len(observed) if observed else 0.0, hits, missed, top)


@dataclass
class ValidationReport:
    labels: dict = field(default_factory=dict)
    test_a: dict = field(default_factory=dict)
    test_b: dict = field(default_factory=dict)
    test_c: dict = field(default_factory=dict)
    test_d: dict = field(default_factory=dict)
    test_e: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"labels": self.labels, "A_model": self.test_a, "B_decision": self.test_b,
                "C_dem_correction": self.test_c, "D_sensitivity": self.test_d,
                "E_transfer": self.test_e}

    def to_markdown(self) -> str:
        a, b, c, d, e = self.test_a, self.test_b, self.test_c, self.test_d, self.test_e
        lines = [
            "# ResiRoute validation report",
            "",
            f"> Data labels: {self.labels['data']}",
            "",
            "| Test | Metric | Result |",
            "|---|---|---|",
            f"| A. Model | recall@{TOP_K} | {a['recall_at_20']:.0%} "
            f"({len(a['hits'])}/{a['observed_points']}) |",
            f"| B. Decision (forecast only) | critical access protected | "
            f"{b['protected_coverage']:+.1%} (coverage {b['coverage_without_moves']:.1%} → "
            f"{b['coverage_with_moves']:.1%}) |",
            f"| C. DEM correction | recall@{TOP_K} with vs without | "
            f"{c['recall_with_correction']:.0%} vs {c['recall_without_correction']:.0%} "
            f"(Δ {c['contribution']:+.0%}) |",
            f"| D. Sensitivity | identical recommendation share | "
            f"{d['identical_share']:.0%} (first move stable {d['first_move_stable_share']:.0%}, "
            f"mean Jaccard {d['mean_jaccard']:.2f}) |",
            f"| E. Transfer (wildfire) | closed + likely-closed links / runtime | "
            f"{e['closed_links']['car']} + {e['likely_closed_links']} (car), "
            f"{e['relocation_moves']} team moves, {e['runtime_s']:.2f} s |",
            "",
            "## A. Missed points",
            "",
        ]
        lines += [f"- `{m['link_id']}` ({m['kind']}): {m['reason']}" for m in a["missed"]] or [
            "- none"]
        lines += ["", "## B. Scenario chosen from the forecast", "",
                  f"- Selected: `{b['selected_scenario']}` — " + "; ".join(b["selection_reasons"]),
                  f"- Moves: {', '.join(b['moves']) or 'none'}", ""]
        cf = b.get("counterfactuals")
        if cf:
            lines += ["### B. Counterfactual plans (coverage on the hindcast state)", "",
                      "| Plan | Coverage |", "|---|---|"]
            lines += [f"| {name} | {row['coverage']:.1%} |" for name, row in cf["plans"].items()]
            v = cf["value_of_forecast"]
            lines += ["", "- Value of the forecast (forecast - dry) / (hindcast - dry): "
                      + ("n/a (hindcast plan does not beat the dry plan)" if v is None
                         else f"{v:.2f}"), ""]
        ds = b.get("dashboard_storm")
        if ds:
            lines += [f"### B. The same plans on the dashboard's storm (`{ds['scenario']}` with "
                      "field reports)", "",
                      "| Plan | Coverage |", "|---|---|"]
            lines += [f"| {name} | {row['coverage']:.1%} |" for name, row in ds["plans"].items()]
            lines += ["", "- hindcast = the plan made during the storm (the dashboard's "
                      "\"after moves\"); forecast = the plan made the day before.", ""]
        lines += ["## D. Unstable cases", ""]
        lines += [f"- {u}" for u in d["unstable_cases"]] or ["- none"]
        return "\n".join(lines) + "\n"


def run_validation(network: RoadNetwork, library: ScenarioLibrary | None = None,
                   now: datetime = EVENT_TIME, n_samples: int = 400) -> ValidationReport:
    library = library or demo_library()
    observed_points = demo_flooded_links(network)
    report = ValidationReport(labels={
        "data": "synthetic demonstration network, synthetic rainfall replay and flooded-point "
                "list; thresholds and methods as in the proposal",
        "data_tr": "sentetik demo ağı, sentetik yağış tekrarı ve su basan nokta listesi; eşikler "
                   "ve yöntemler teknik belgedeki gibidir",
        "network": network.provenance.value,
    })

    # --- A: model --------------------------------------------------------------------------
    observed_sel = select_scenario(library, OBSERVED_3H_MM_2026_10_14, duration_min=180)
    replay = observed_sel.matched
    a = rank_and_score(network, replay, observed_points, OBSERVED_3H_MM_2026_10_14, True,
                       n_samples=n_samples)
    report.test_a = {"scenario": replay.scenario_id, "observed_points": len(observed_points),
                     "recall_at_20": round(a.recall_at_k, 3), "hits": a.hits, "missed": a.missed}

    # --- C: DEM correction -----------------------------------------------------------------
    c = rank_and_score(network, replay, observed_points, OBSERVED_3H_MM_2026_10_14, False,
                       n_samples=n_samples)
    report.test_c = {"recall_with_correction": round(a.recall_at_k, 3),
                     "recall_without_correction": round(c.recall_at_k, 3),
                     "contribution": round(a.recall_at_k - c.recall_at_k, 3),
                     "lost_without_correction": sorted(set(a.hits) - set(c.hits))}

    # --- B: decision with forecast only ----------------------------------------------------
    forecast_sel = select_scenario(library, FORECAST_3H_MM_2026_10_13, duration_min=180,
                                   uncertain=True)
    fc_flood = FloodPlugin(forecast_sel.selected, now - timedelta(minutes=10),
                           n_samples=n_samples).assess(network, now)
    fc_pass = assess_passability(network, [fc_flood], now)
    plan = plan_relocation(network, fc_pass, "ambulance", max_moves=3)

    obs_flood = FloodPlugin(replay, now - timedelta(minutes=10), n_samples=n_samples,
                            rainfall_override_mm=OBSERVED_3H_MM_2026_10_14,
                            provenance=Provenance.SYNTHETIC).assess(network, now)
    obs_pass = assess_passability(network, [obs_flood], now)
    cache = GraphCache(network, obs_pass)
    demand = demand_points(network)
    home = {t.team_id: t.node for t in network.teams.values() if t.service == "ambulance"}
    without = evaluate_coverage("ambulance", demand,
                                demand_times(network, cache, "ambulance", home, demand), 480)
    with_moves = evaluate_coverage("ambulance", demand,
                                   demand_times(network, cache, "ambulance", plan.positions_after,
                                                demand), 480)
    report.test_b = {
        "selected_scenario": forecast_sel.selected.scenario_id,
        "selection_reasons": forecast_sel.reasons,
        "moves": [f"{m.team_id}→{m.to_node}" for m in plan.moves],
        "coverage_without_moves": round(without.coverage, 4),
        "coverage_with_moves": round(with_moves.coverage, 4),
        "protected_coverage": round(with_moves.coverage - without.coverage, 4),
    }
    obs_plan = plan_relocation(network, obs_pass, "ambulance", max_moves=3)
    report.test_b["counterfactuals"] = plan_counterfactuals(
        network, obs_pass, fc_pass, "ambulance", max_moves=3, hindcast_plan=obs_plan)

    # --- B on the dashboard's storm: the same plans, scored like for like ---------------------
    # The dashboard plans for the stepped-up scenario with field reports, demand surge and storm
    # speeds; its "after moves" figure is the plan made during that storm. Scoring the
    # day-ahead forecast plan on the same state keeps the comparison on one storm.
    step = select_scenario(library, OBSERVED_3H_MM_2026_10_14, duration_min=180,
                           uncertain=True).selected
    dash_assess = [
        FloodPlugin(step, now - timedelta(minutes=15), n_samples=n_samples,
                    provenance=Provenance.SYNTHETIC).assess(network, now),
        FieldReportPlugin(demo_field_reports(network, now),
                          provenance=Provenance.SYNTHETIC).assess(network, now),
    ]
    dash_pass = assess_passability(network, dash_assess, now)
    dash_opts = RoutingOptions(rain_intensity_mm_h=rain_intensity_from(dash_assess))
    dash_plan = plan_relocation(network, dash_pass, "ambulance", 3, DEMO_SURGE,
                                cache=GraphCache(network, dash_pass, options=dash_opts))
    report.test_b["dashboard_storm"] = {
        "scenario": step.scenario_id,
        "hazards": ["flood", "field_reports"],
        **plan_counterfactuals(network, dash_pass, fc_pass, "ambulance", max_moves=3,
                               surge=DEMO_SURGE, options=dash_opts, hindcast_plan=dash_plan),
    }

    # --- D: sensitivity --------------------------------------------------------------------
    report.test_d = sensitivity_analysis(network, obs_pass, obs_plan, max_moves=3)

    # --- E: transfer -----------------------------------------------------------------------
    started = time.perf_counter()
    fire = WildfirePlugin(demo_wildfire_hotspots(network, now),
                          provenance=Provenance.SYNTHETIC).assess(network, now)
    fire_pass = assess_passability(network, [fire], now)
    fire_plan = plan_relocation(network, fire_pass, "ambulance", max_moves=2)
    runtime = time.perf_counter() - started
    report.test_e = {
        "hazard": "wildfire (synthetic hotspots; stand-in for the 2025 İzmir fire data)",
        "closed_links": {v: len(fire_pass.links_with_status(v, LinkStatus.CLOSED))
                         for v in ("car", "ambulance_2x4", "fire_high_water")},
        "likely_closed_links": len(fire_pass.links_with_status("car", LinkStatus.LIKELY_CLOSED)),
        "relocation_moves": len(fire_plan.moves),
        "runtime_s": round(runtime, 3),
    }
    return report

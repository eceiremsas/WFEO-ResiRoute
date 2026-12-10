"""End-to-end orchestration: hazards -> passability -> access -> recommendations.

``run_scenario`` executes the complete decision chain for one network state and returns a
:class:`ScenarioRun` whose :meth:`ScenarioRun.brief` is the JSON-serialisable decision brief
used by the API, the dashboard and the printed decision book.
"""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from resiroute.access.coverage import (
    CoverageResult,
    GraphCache,
    cut_off_facilities,
    service_coverage,
)
from resiroute.access.equity import equity_report
from resiroute.access.expected import (
    DEFAULT_DRAWS,
    DrawSampler,
    ExpectedCoverage,
    expected_coverage,
)
from resiroute.access.relocation import RelocationPlan, plan_relocation, sensitivity_analysis
from resiroute.core.vehicles import VEHICLE_CLASSES
from resiroute.decision.recommendations import (
    corridor_priority_closures,
    emergency_corridors,
    reopening_candidates,
    safety_closures,
)
from resiroute.decision.workflow import DecisionRegister, Recommendation, RecommendationKind
from resiroute.engine.passability import PassabilityResult, assess_passability
from resiroute.engine.routing import RoutingOptions, rain_intensity_from, transit_line_status
from resiroute.hazards.base import HazardPlugin
from resiroute.network.model import RoadNetwork

SERVICES = ("ambulance", "fire")
STATUS_TR = {"closed": "kapalı", "likely_closed": "muhtemelen kapalı",
             "no_known_obstruction": "bilinen engel yok"}


@dataclass
class ScenarioRun:
    scenario_id: str
    label_tr: str
    network: RoadNetwork
    passability: PassabilityResult
    baseline: dict[str, CoverageResult]
    impacted: dict[str, CoverageResult]
    relocation: dict[str, RelocationPlan]
    corridors: list[dict]
    safety_closures: list[dict]
    priority_closures: list[dict]
    cut_off: dict[str, list[dict]]
    equity: dict[str, dict]
    transit: list[dict]
    reopening: list[dict]
    runtime_s: float
    scenario_meta: dict = field(default_factory=dict)
    options: RoutingOptions | None = None
    expected: dict[str, ExpectedCoverage] = field(default_factory=dict)

    def brief(self) -> dict:
        """JSON-serialisable decision brief."""
        p = self.passability
        return {
            "scenario_id": self.scenario_id,
            "label_tr": self.label_tr,
            "scenario": self.scenario_meta,
            "computed_at": p.computed_at.isoformat(),
            "runtime_s": round(self.runtime_s, 3),
            "provenance": p.provenance.value,
            "network": self.network.summary(),
            "hazards": [a.summary(p.computed_at) for a in p.assessments],
            "link_status_counts": {v: p.counts(v) for v in p.vehicles()},
            "differential": {
                "open_for_large_suv_closed_for_ambulance_2x4":
                    p.differential_links("large_suv", "ambulance_2x4")
                    if {"large_suv", "ambulance_2x4"} <= set(p.vehicles()) else [],
                # the same with one 0.10 threshold for both classes (no emergency label)
                "same_threshold":
                    p.differential_same_threshold("large_suv", "ambulance_2x4")
                    if {"large_suv", "ambulance_2x4"} <= set(p.vehicles()) else [],
            },
            "coverage": {
                s: {
                    "baseline": self.baseline[s].to_dict(),
                    "impacted": self.impacted[s].to_dict(),
                    "after_relocation": round(self.relocation[s].coverage_after, 4),
                    **({"expected": self.expected[s].to_dict()} if s in self.expected else {}),
                }
                for s in self.baseline
            },
            "relocation": {s: plan.to_dict() for s, plan in self.relocation.items()},
            "equity": self.equity,
            "cut_off_facilities": self.cut_off,
            "emergency_corridors": self.corridors,
            "safety_closures": self.safety_closures,
            "priority_closures": self.priority_closures,
            "transit": self.transit,
            "reopening_candidates": self.reopening,
            "routing": None if self.options is None else self.options.to_dict(),
        }


def run_scenario(
    network: RoadNetwork,
    plugins: Iterable[HazardPlugin],
    now: datetime,
    scenario_id: str,
    label_tr: str = "",
    max_moves: int = 3,
    surge: Mapping[str, float] | None = None,
    with_sensitivity: bool = False,
    services: Iterable[str] = SERVICES,
    scenario_meta: dict | None = None,
    max_candidates: int | None = None,
    options: RoutingOptions | None = None,
    expected_draws: int | None = DEFAULT_DRAWS,
) -> ScenarioRun:
    """Execute the full decision chain for one network state.

    ``max_candidates`` limits relocation to the nearest staging sites per team (``None``: all),
    for city-scale networks. ``options`` sets the routing risk rule and storm speeds of the
    event state; by default the rain speed factor follows the flood scenario's mean intensity.
    The baseline stays the dry, free-flow network. ``expected_draws`` Monte Carlo draws give
    the expected coverage next to the deterministic one (``None`` skips it).
    """
    started = time.perf_counter()
    assessments = [plugin.assess(network, now) for plugin in plugins]
    passability = assess_passability(network, assessments, now, VEHICLE_CLASSES)
    if options is None:
        options = RoutingOptions(rain_intensity_mm_h=rain_intensity_from(assessments))

    base_cache = GraphCache(network, None)
    hit_cache = GraphCache(network, passability, options=options)
    baseline, impacted, relocation, cut, equity = {}, {}, {}, {}, {}
    expected: dict[str, ExpectedCoverage] = {}
    sampler = DrawSampler(network, passability, expected_draws) if expected_draws else None
    for service in services:
        if not any(t.service == service for t in network.teams.values()):
            continue
        baseline[service] = service_coverage(network, None, service, surge=surge, cache=base_cache)
        impacted[service] = service_coverage(network, passability, service, surge=surge,
                                             cache=hit_cache)
        if sampler is not None:
            expected[service] = expected_coverage(network, passability, service, surge=surge,
                                                  options=options, sampler=sampler)
        plan = plan_relocation(network, passability, service, max_moves, surge, cache=hit_cache,
                               max_candidates=max_candidates)
        if with_sensitivity:
            sensitivity_analysis(network, passability, plan, max_moves, surge, cache=hit_cache,
                                 max_candidates=max_candidates)
        relocation[service] = plan
        cut[service] = cut_off_facilities(network, baseline[service], impacted[service])
        equity[service] = dict(equity_report(baseline[service], impacted[service]))

    return ScenarioRun(
        scenario_id=scenario_id,
        label_tr=label_tr or scenario_id,
        network=network,
        passability=passability,
        baseline=baseline,
        impacted=impacted,
        relocation=relocation,
        corridors=emergency_corridors(network, passability),
        safety_closures=safety_closures(network, passability),
        priority_closures=corridor_priority_closures(network, passability, surge=surge,
                                                     options=options),
        cut_off=cut,
        equity=equity,
        transit=transit_line_status(network, passability),
        reopening=reopening_candidates(network, passability),
        runtime_s=time.perf_counter() - started,
        scenario_meta=scenario_meta or {},
        options=options,
        expected=expected,
    )


def register_recommendations(run: ScenarioRun, register: DecisionRegister) -> list[Recommendation]:
    """Turn a run's findings into proposed recommendations awaiting human approval."""
    recs: list[Recommendation] = []
    sid = run.scenario_id
    for service, plan in run.relocation.items():
        for m in plan.moves:
            recs.append(register.propose(
                RecommendationKind.TEAM_MOVE,
                f"{m.team_id} ekibini {m.from_district} ({m.from_node}) → "
                f"{m.to_district} ({m.to_node}) kaydır",
                f"Move team {m.team_id} from {m.from_node} to {m.to_node}",
                f"{service} ağırlıklı kapsaması +%{m.gain * 100:.1f} (açgözlü MCLP).",
                m.to_dict() | {"service": service},
                sid,
                m.gain,
            ))
    for c in run.safety_closures:
        recs.append(register.propose(
            RecommendationKind.CIVIL_CLOSURE,
            f"{c['name']} ({c['link_id']}) sivil trafiğe kapatılsın",
            f"Close {c['link_id']} to civil traffic",
            f"Binek araç durumu: {STATUS_TR[c['status']]}, P(engel)={c['p_block']}.",
            c | {"reason": "safety"},
            sid,
            c["p_block"] if c["p_block"] is not None else float(c["status"] == "closed"),
        ))
    for c in run.priority_closures:
        recs.append(register.propose(
            RecommendationKind.CIVIL_CLOSURE,
            f"{c['name']} ({c['link_id']}) acil ulaşım için sivil trafiğe kapatılsın",
            f"Close {c['link_id']} to civil traffic to free an emergency corridor",
            f"Sivil trafik çekilirse ambulans kapsaması +%{c['coverage_gain'] * 100:.1f}.",
            c | {"reason": "corridor_priority"},
            sid,
            c["coverage_gain"],
        ))
    for c in run.corridors:
        recs.append(register.propose(
            RecommendationKind.EMERGENCY_CORRIDOR,
            f"{c['name']} ({c['link_id']}) acil koridor: yalnız {', '.join(c['open_for'])}",
            f"Emergency corridor {c['link_id']} for {', '.join(c['open_for'])}",
            "Binek araca kapalı; listelenen acil araç sınıfları için bilinen engel yok.",
            c,
            sid,
            0.5,
        ))
    for c in run.reopening:
        recs.append(register.propose(
            RecommendationKind.REOPEN_CANDIDATE,
            f"{c['name']} ({c['link_id']}) yeniden açılabilir (saha teyidi gerekli)",
            f"Reopening candidate {c['link_id']} (field confirmation required)",
            "Olay sonrası uydu görüntüsünde kuru gözlendi.",
            c,
            sid,
            0.3,
        ))
    if run.safety_closures or any(cut for cut in run.cut_off.values()):
        districts = sorted({c["district"] for c in run.safety_closures})
        recs.append(register.propose(
            RecommendationKind.PUBLIC_ALERT,
            f"Vatandaş uyarısı: {', '.join(districts) or 'etkilenen ilçeler'}",
            f"Public alert for {', '.join(districts) or 'affected districts'}",
            "Sel kaynaklı yol kapanmaları; zorunlu olmayan yolculukların ertelenmesi önerilir.",
            {"districts": districts, "closed_links": [c["link_id"] for c in run.safety_closures]},
            sid,
            1.0,
        ))
    return recs

"""Live scenario selection during an event (proposal, section 4.4).

==============  ===============================================  ===================================
Mode            Trigger                                          Action
==============  ===============================================  ===================================
Preparedness    ECMWF ensemble exceedance probability,           Prepare candidate scenarios and
                MeteoUyarı warning level                         decision-book pages
Watch           Increase in lightning density                    Flag where convection has started
Apply           Rainfall field observed by H60B / H90            Match nearest library scenario;
                                                                 step up one level when uncertain;
                                                                 refresh every 15-30 minutes
Recovery        GFM, OPERA, Black Marble                         Reopening list and outage layer
==============  ===============================================  ===================================

Satellite rainfall is used to *select* a scenario, not to compute millimetres: infrared
estimates can underestimate short convective bursts.

Matching is by spatial pattern: the observed district depths are compared with each scenario's
district depths (design depth times the pattern's district multiplier) and the scenario with
the smallest root-mean-square difference across districts is the match. The comparison is made
for one storm duration. :func:`select_scenario_by_duration` matches the 30-, 60- and 180-minute
maxima separately and keeps the most severe selection, so that a short burst is not read as a
long, weaker storm.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from resiroute.flood.scenarios import FloodScenario, ScenarioLibrary

UNCERTAINTY_RELATIVE_ERROR = 0.15
ENSEMBLE_PREPAREDNESS_PROBABILITY = 0.2
LIGHTNING_WATCH_RATIO = 2.0


class OperatingMode(StrEnum):
    NORMAL = "normal"
    PREPAREDNESS = "preparedness"
    WATCH = "watch"
    APPLY = "apply"
    RECOVERY = "recovery"


@dataclass
class ModeDecision:
    mode: OperatingMode
    reasons: list[str] = field(default_factory=list)
    flagged_districts: list[str] = field(default_factory=list)


def determine_mode(
    ensemble_exceedance_probability: float = 0.0,
    warning_level: str = "green",
    lightning_density: Mapping[str, float] | None = None,
    lightning_baseline: Mapping[str, float] | None = None,
    observed_rainfall_available: bool = False,
    post_event_imagery_available: bool = False,
) -> ModeDecision:
    """Determine the operating mode from the available signals (highest applicable wins)."""
    if post_event_imagery_available:
        return ModeDecision(OperatingMode.RECOVERY, ["Post-event imagery (GFM/OPERA) available."])
    if observed_rainfall_available:
        return ModeDecision(OperatingMode.APPLY, ["Observed rainfall field (H60B/H90) available."])

    flagged: list[str] = []
    for district, density in (lightning_density or {}).items():
        base = (lightning_baseline or {}).get(district, 0.0)
        if density > 0 and (base == 0 or density / base >= LIGHTNING_WATCH_RATIO):
            flagged.append(district)
    if flagged:
        return ModeDecision(
            OperatingMode.WATCH,
            [f"Lightning density increase in {', '.join(sorted(flagged))}."],
            sorted(flagged),
        )
    reasons = []
    if ensemble_exceedance_probability >= ENSEMBLE_PREPAREDNESS_PROBABILITY:
        reasons.append(
            f"ECMWF ensemble exceedance probability {ensemble_exceedance_probability:.0%}."
        )
    if warning_level in ("yellow", "orange", "red"):
        reasons.append(f"MeteoUyarı level: {warning_level}.")
    if reasons:
        return ModeDecision(OperatingMode.PREPAREDNESS, reasons)
    return ModeDecision(OperatingMode.NORMAL, ["No trigger active."])


@dataclass
class SelectionResult:
    matched: FloodScenario
    selected: FloodScenario
    rmse_mm: float
    relative_error: float
    stepped_up: bool
    reasons: list[str]
    capped: bool = False
    """True if the observation exceeds the library or the step-up hit the top of the library."""
    observed_mm: Mapping[str, float] = field(default_factory=dict)

    @property
    def duration_min(self) -> int:
        return self.matched.duration_min

    def district_table(self) -> list[dict]:
        """Observed against matched and selected scenario depth, per district."""
        return [{"district": d, "observed_mm": round(v, 1),
                 "matched_mm": round(self.matched.depth_for_district_mm(d), 1),
                 "selected_mm": round(self.selected.depth_for_district_mm(d), 1)}
                for d, v in self.observed_mm.items()]

    def to_dict(self) -> dict:
        return {
            "method": "spatial_rmse",
            "duration_min": self.duration_min,
            "districts": self.district_table(),
            "matched": self.matched.scenario_id,
            "selected": self.selected.scenario_id,
            "rmse_mm": round(self.rmse_mm, 2),
            "relative_error": round(self.relative_error, 3),
            "stepped_up": self.stepped_up,
            "capped": self.capped,
            "reasons": self.reasons,
        }


def select_scenario(
    library: ScenarioLibrary,
    observed_district_mm: Mapping[str, float],
    drainage: str = "working",
    soil: str = "wet",
    duration_min: int | None = None,
    uncertain: bool = False,
) -> SelectionResult:
    """Match an observed rainfall field to the nearest library scenario.

    The nearest scenario minimises the root-mean-square difference between observed and scenario
    district depths. One higher scenario is selected when the observation is flagged uncertain,
    the match error exceeds 15 %, or the matched scenario under-predicts any district.
    """
    if not observed_district_mm:
        raise ValueError("observed rainfall field is empty")
    districts = list(observed_district_mm)
    candidates = [
        s
        for s in library
        if s.drainage == drainage
        and s.soil == soil
        and (duration_min is None or s.duration_min == duration_min)
    ]
    if not candidates:
        raise ValueError("no scenario matches the requested drainage/soil/duration")

    def rmse(s: FloodScenario) -> float:
        return math.sqrt(
            sum((s.depth_for_district_mm(d) - observed_district_mm[d]) ** 2 for d in districts)
            / len(districts)
        )

    matched = min(candidates, key=lambda s: (rmse(s), s.return_period_years))
    error = rmse(matched)
    mean_obs = sum(observed_district_mm.values()) / len(districts)
    relative = error / mean_obs if mean_obs > 0 else 0.0

    reasons = [f"Nearest scenario {matched.scenario_id} (RMSE {error:.1f} mm)."]
    under = [
        d
        for d in districts
        if matched.depth_for_district_mm(d)
        < (1.0 - UNCERTAINTY_RELATIVE_ERROR) * observed_district_mm[d]
    ]
    step = False
    if uncertain:
        reasons.append("Observation flagged uncertain (infrared underestimation risk).")
        step = True
    if relative > UNCERTAINTY_RELATIVE_ERROR:
        reasons.append(f"Relative match error {relative:.0%} exceeds 15%.")
        step = True
    if under:
        reasons.append(f"Scenario under-predicts: {', '.join(sorted(under))}.")
        step = True

    above = sorted(d for d in districts if library.exceeds_library(
        observed_district_mm[d], matched.duration_min, matched.pattern.key, d))
    capped = bool(above)
    if above:
        reasons.append(f"WARNING: observed rainfall exceeds the top of the library "
                       f"(T{library.top_return_period}) in {', '.join(above)}; depths are "
                       "under-estimated there.")
    if step and matched.return_period_years == library.top_return_period:
        selected = matched
        capped = True
        reasons.append("WARNING: already at the highest return period in the library; step-up "
                       "capped.")
    else:
        selected = library.next_higher(matched) if step else matched
    stepped = selected is not matched
    if stepped:
        reasons.append(f"Stepped up to {selected.scenario_id} (conservative choice).")
    return SelectionResult(matched, selected, error, relative, stepped, reasons, capped,
                           dict(observed_district_mm))


def select_scenario_by_duration(
    library: ScenarioLibrary,
    observed_by_duration: Mapping[int, Mapping[str, float]],
    drainage: str = "working",
    soil: str = "wet",
    uncertain: bool = False,
) -> SelectionResult:
    """Match each duration's observed maxima (e.g. 30, 60 and 180 min) and keep the most severe.

    Severity is the selected return period; ties go to the smaller relative match error, then
    to the shorter duration. A 43 mm burst in 30 minutes then selects a 30-minute scenario of
    its own return period instead of the 2-year 3-hour storm a 3-hour total would match.
    """
    if not observed_by_duration:
        raise ValueError("no observed duration given")
    results = [select_scenario(library, obs, drainage, soil, duration_min=d, uncertain=uncertain)
               for d, obs in sorted(observed_by_duration.items())]
    best = max(results, key=lambda r: (r.selected.return_period_years, -r.relative_error,
                                       -r.duration_min))
    others = ", ".join(f"{r.duration_min} min -> {r.selected.scenario_id}"
                       for r in results if r is not best)
    if others:
        best.reasons.append(f"Most severe of the durations matched (others: {others}).")
    return best

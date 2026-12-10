"""Pre-event scenario library (proposal, section 4.1).

Each scenario is the combination of four axes:

1. rainfall intensity and duration — design storm for 2-500 year return periods and
   30/60/180 minute durations with a 5-minute hyetograph; longer events (6-24 h) use the same
   engine constants through ``ScenarioLibrary(durations=(180, 360, 720, 1440), ...)``
   (contract C7), with identifiers such as ``T100-D1440-uniform-working-wet``;
2. spatial pattern — district multipliers. They are illustrative: set by hand on the demo
   (``north_convective``, ``south_frontal``) and uniform on Istanbul; none is derived from
   IMERG, gauges or any past event yet;
3. drainage state — pumps working or failed;
4. soil moisture — dry or wet antecedent conditions (ERA5-Land).
"""

from __future__ import annotations

import itertools
import warnings
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from resiroute.flood.rainfall import (
    BLOCK_MIN,
    DEFAULT_IDF,
    DURATIONS_MIN,
    RETURN_PERIODS_YEARS,
    IDFCurve,
    design_depth_mm,
    hyetograph,
)

DRAINAGE_STATES = ("working", "pump_failure")
SOIL_STATES = ("dry", "wet")


@dataclass(frozen=True)
class SpatialPattern:
    """District rainfall multipliers relative to the design depth."""

    key: str
    description: str
    district_factor: dict[str, float] = field(default_factory=dict)
    default_factor: float = 1.0

    def factor(self, district: str) -> float:
        return self.district_factor.get(district, self.default_factor)


UNIFORM = SpatialPattern("uniform", "Spatially uniform design storm")


@dataclass(frozen=True)
class FloodScenario:
    return_period_years: int
    duration_min: int
    pattern: SpatialPattern
    drainage: str
    soil: str
    idf: IDFCurve = DEFAULT_IDF

    def __post_init__(self) -> None:
        if self.drainage not in DRAINAGE_STATES:
            raise ValueError(f"unknown drainage state '{self.drainage}'")
        if self.soil not in (*SOIL_STATES, "normal"):
            raise ValueError(f"unknown soil state '{self.soil}'")

    @property
    def scenario_id(self) -> str:
        return (
            f"T{self.return_period_years:03d}-D{self.duration_min:03d}-"
            f"{self.pattern.key}-{self.drainage}-{self.soil}"
        )

    @property
    def design_depth_mm(self) -> float:
        return design_depth_mm(self.return_period_years, self.duration_min, self.idf)

    def depth_for_district_mm(self, district: str) -> float:
        return self.design_depth_mm * self.pattern.factor(district)

    def hyetograph_mm(self):
        return hyetograph(self.return_period_years, self.duration_min, self.idf)

    @property
    def pumps_failed(self) -> bool:
        return self.drainage == "pump_failure"

    def describe_tr(self) -> str:
        drainage = "pompalar arızalı" if self.pumps_failed else "pompalar çalışıyor"
        soil = "ıslak zemin" if self.soil == "wet" else "kuru zemin"
        return (
            f"{self.return_period_years} yıllık, {self.duration_min} dk yağış "
            f"({self.design_depth_mm:.0f} mm), desen: {self.pattern.description}, "
            f"{drainage}, {soil}"
        )

    def to_dict(self) -> dict:
        return {
            "id": self.scenario_id,
            "return_period_years": self.return_period_years,
            "duration_min": self.duration_min,
            "pattern": self.pattern.key,
            "pattern_description": self.pattern.description,
            "drainage": self.drainage,
            "soil": self.soil,
            "design_depth_mm": round(self.design_depth_mm, 1),
            # District depths after the spatial pattern (what the live selection compares).
            "district_depths_mm": {d: round(self.depth_for_district_mm(d), 1)
                                   for d in sorted(self.pattern.district_factor)},
            "description_tr": self.describe_tr(),
        }


class ScenarioLibrary:
    """The full factorial scenario library."""

    def __init__(
        self,
        patterns: Iterable[SpatialPattern] = (UNIFORM,),
        return_periods: Iterable[int] = RETURN_PERIODS_YEARS,
        durations: Iterable[int] = DURATIONS_MIN,
        drainage_states: Iterable[str] = DRAINAGE_STATES,
        soil_states: Iterable[str] = SOIL_STATES,
        idf: IDFCurve = DEFAULT_IDF,
    ) -> None:
        self.patterns = {p.key: p for p in patterns}
        self.return_periods = tuple(sorted(return_periods))
        self.durations = tuple(sorted(durations))
        for d in self.durations:
            if d <= 0 or d % BLOCK_MIN:
                raise ValueError(
                    f"duration {d} min must be a positive multiple of {BLOCK_MIN} min")
        self.drainage_states = tuple(drainage_states)
        self.soil_states = tuple(soil_states)
        self.idf = idf
        self._scenarios = {
            s.scenario_id: s
            for s in (
                FloodScenario(t, d, p, dr, so, idf)
                for t, d, p, dr, so in itertools.product(
                    self.return_periods,
                    self.durations,
                    self.patterns.values(),
                    self.drainage_states,
                    self.soil_states,
                )
            )
        }

    def __len__(self) -> int:
        return len(self._scenarios)

    def __iter__(self) -> Iterator[FloodScenario]:
        return iter(self._scenarios.values())

    def __contains__(self, scenario_id: object) -> bool:
        return scenario_id in self._scenarios

    def get(self, scenario_id: str) -> FloodScenario:
        try:
            return self._scenarios[scenario_id]
        except KeyError as exc:
            raise KeyError(f"unknown scenario '{scenario_id}'") from exc

    def find(
        self,
        return_period_years: int,
        duration_min: int,
        pattern: str,
        drainage: str,
        soil: str,
    ) -> FloodScenario:
        return self.get(
            FloodScenario(
                return_period_years, duration_min, self.patterns[pattern], drainage, soil, self.idf
            ).scenario_id
        )

    @property
    def top_return_period(self) -> int:
        return self.return_periods[-1]

    def exceeds_library(self, depth_mm: float, duration_min: int, pattern: str = "uniform",
                        district: str | None = None) -> bool:
        """True if ``depth_mm`` over ``duration_min`` is above the top scenario's design depth."""
        top = FloodScenario(self.top_return_period, duration_min, self.patterns[pattern],
                            self.drainage_states[0], self.soil_states[0], self.idf)
        ref = top.depth_for_district_mm(district) if district else top.design_depth_mm
        return depth_mm > ref

    def next_higher(self, scenario: FloodScenario) -> FloodScenario:
        """Scenario one return period above ``scenario``.

        At the top of the library ``scenario`` itself is returned with a ``UserWarning``: the
        step-up is capped and the caller must not read the result as conservative.
        """
        idx = self.return_periods.index(scenario.return_period_years)
        if idx + 1 >= len(self.return_periods):
            warnings.warn(f"scenario {scenario.scenario_id} is the top of the library; step-up "
                          "capped", UserWarning, stacklevel=2)
            return scenario
        return self.find(
            self.return_periods[idx + 1],
            scenario.duration_min,
            scenario.pattern.key,
            scenario.drainage,
            scenario.soil,
        )

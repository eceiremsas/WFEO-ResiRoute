"""Flood plug-in (main case).

Inputs (operational): EUMETSAT H SAF H60B instantaneous precipitation and H90 hourly accumulation,
Meteosat-12 Lightning Imager, ECMWF open ensemble forecast. Resolution ~4-5 km, 15-30 min latency.
Output: a Monte Carlo water-depth sample per link.

Satellite rainfall selects the scenario; the hydrological model computes depths.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from resiroute.flood.montecarlo import DEFAULT_SAMPLES, simulate_depths
from resiroute.flood.scenarios import FloodScenario
from resiroute.hazards.base import HazardAssessment, HazardPlugin
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance, combine


class FloodPlugin(HazardPlugin):
    key = "flood"
    hazard = "flood"
    data_source = "EUMETSAT H SAF H60B/H90, MTG Lightning Imager, ECMWF open ensemble"
    resolution = "~4-5 km, 15-30 min"
    max_age = timedelta(minutes=45)

    def __init__(
        self,
        scenario: FloodScenario,
        observed_at: datetime | None,
        n_samples: int = DEFAULT_SAMPLES,
        seed: int = 2027,
        dem_corrected: bool = True,
        rainfall_override_mm: dict[str, float] | None = None,
        provenance: Provenance = Provenance.SIMULATED,
    ) -> None:
        """``provenance`` labels the rainfall input (design storm: simulated; demonstration
        replay: synthetic; gauge totals: measured). Depths are always simulated, so the
        assessment carries the weaker of ``SIMULATED`` and ``provenance``."""
        self.scenario = scenario
        self.observed_at = observed_at
        self.n_samples = n_samples
        self.seed = seed
        self.dem_corrected = dem_corrected
        self.rainfall_override_mm = rainfall_override_mm
        self.provenance = provenance

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        hydro = network.hydro_links()
        sim = simulate_depths(
            hydro,
            self.scenario,
            n_samples=self.n_samples,
            seed=self.seed,
            dem_corrected=self.dem_corrected,
            rainfall_override_mm=self.rainfall_override_mm,
        )
        notes = [
            "Satellite rainfall is used for scenario selection, not millimetre accuracy.",
            "Free satellites cannot see water in a single underpass; depths are simulated.",
        ]
        if not self.dem_corrected:
            notes.append("DEM correction (OSM tunnels/bridges) disabled.")
        missing = [lk for lk in network.links if network.links[lk].hydro is None]
        if missing:
            notes.append(f"{len(missing)} links lack hydrological data (treated as likely closed).")
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=combine(Provenance.SIMULATED, self.provenance),
            observed_at=self.observed_at,
            max_age=self.max_age,
            flood=sim,
            covered_links={lk.link_id for lk in hydro},
            notes=notes,
            extras={"scenario": self.scenario.to_dict()},
        )

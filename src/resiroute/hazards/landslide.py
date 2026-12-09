"""Landslide plug-in.

Input (operational): NASA LHASA v2 nowcast probability layer, 1 km, latency >= 5 h.
Output: risk probability on sloped links.

    p = P_LHASA(cell) * min(1, slope / SLOPE_FULL)      for slope >= SLOPE_MIN, else 0
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from resiroute.hazards.base import HazardAssessment, HazardPlugin
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance

SLOPE_MIN = 0.05
SLOPE_FULL = 0.15


@dataclass(frozen=True)
class GridCell:
    lat_min: float
    lat_max: float
    lon_min: float
    lon_max: float
    value: float

    def contains(self, lat: float, lon: float) -> bool:
        return self.lat_min <= lat < self.lat_max and self.lon_min <= lon < self.lon_max


class LandslidePlugin(HazardPlugin):
    key = "landslide"
    hazard = "landslide"
    data_source = "NASA LHASA v2"
    resolution = "1 km, >= 5 h"
    max_age = timedelta(hours=8)

    def __init__(self, cells: list[GridCell], observed_at: datetime | None,
                 provenance: Provenance = Provenance.SYNTHETIC):
        """``provenance`` labels the nowcast cells; a real LHASA layer passes ``MEASURED``."""
        self.cells = list(cells)
        self.observed_at = observed_at
        self.provenance = provenance

    def _cell_value(self, lat: float, lon: float) -> float:
        for cell in self.cells:
            if cell.contains(lat, lon):
                return cell.value
        return 0.0

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        probs: dict[str, float] = {}
        for link in network.links.values():
            if link.slope < SLOPE_MIN:
                continue
            lat, lon = network.link_midpoint(link.link_id)
            p = self._cell_value(lat, lon) * min(1.0, link.slope / SLOPE_FULL)
            if p > 0:
                probs[link.link_id] = p
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=self.provenance,
            observed_at=self.observed_at,
            max_age=self.max_age,
            block_probability=probs,
            notes=["Only links with slope >= 5% are exposed."],
        )

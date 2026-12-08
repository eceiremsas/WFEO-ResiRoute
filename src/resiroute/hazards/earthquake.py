"""Earthquake plug-in.

Inputs (operational): AFAD event data, shaking intensity (ShakeMap), bridge and viaduct inventory.
Output: probable closure by structure type.

Ground motion: when no ShakeMap is supplied, peak ground acceleration is estimated with a
simplified Campbell-type attenuation relationship

    ln PGA[g] = -3.512 + 0.904 M - 1.328 ln( sqrt(R^2 + (0.149 e^(0.647 M))^2) )

Closure probability uses lognormal fragility curves per structure type

    p = Phi( ln(PGA / median) / beta )

Fragility parameters are indicative (HAZUS-style, extensive damage) and must be replaced by the
national bridge inventory where available.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from resiroute.hazards.base import HazardAssessment, HazardPlugin
from resiroute.network.model import RoadNetwork, haversine_m
from resiroute.provenance import Provenance, combine

FRAGILITY: dict[str, tuple[float, float]] = {
    # structure: (median PGA [g], lognormal beta)
    "bridge": (0.45, 0.6),
    "viaduct": (0.50, 0.6),
    "tunnel": (0.90, 0.6),
    "road": (1.20, 0.7),
}


@dataclass(frozen=True)
class EarthquakeEvent:
    event_id: str
    lat: float
    lon: float
    depth_km: float
    magnitude: float
    origin_time: datetime
    source: str = "AFAD"


def estimate_pga_g(magnitude: float, distance_km: float) -> float:
    r = math.sqrt(distance_km**2 + (0.149 * math.exp(0.647 * magnitude)) ** 2)
    return math.exp(-3.512 + 0.904 * magnitude - 1.328 * math.log(r))


def fragility_probability(pga_g: float, structure: str) -> float:
    median, beta = FRAGILITY.get(structure, FRAGILITY["road"])
    if pga_g <= 0:
        return 0.0
    z = math.log(pga_g / median) / beta
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


class EarthquakePlugin(HazardPlugin):
    key = "earthquake"
    hazard = "earthquake"
    data_source = "AFAD event service, ShakeMap, bridge/viaduct inventory"
    resolution = "minutes"
    max_age = timedelta(hours=72)

    def __init__(self, event: EarthquakeEvent, shakemap_pga_g: dict[str, float] | None = None,
                 provenance: Provenance = Provenance.SYNTHETIC):
        """``provenance`` labels the event and ShakeMap input; it defaults to ``SYNTHETIC`` so
        that a real feed (e.g. AFAD) must be declared ``MEASURED`` explicitly."""
        self.event = event
        self.shakemap = shakemap_pga_g or {}
        self.provenance = provenance

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        probs: dict[str, float] = {}
        for link in network.links.values():
            if link.link_id in self.shakemap:
                pga = self.shakemap[link.link_id]
            else:
                lat, lon = network.link_midpoint(link.link_id)
                epi_km = haversine_m(lat, lon, self.event.lat, self.event.lon) / 1000.0
                hypo_km = math.hypot(epi_km, self.event.depth_km)
                pga = estimate_pga_g(self.event.magnitude, hypo_km)
            p = fragility_probability(pga, link.structure)
            if p >= 1e-4:
                probs[link.link_id] = p
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=combine(
                Provenance.MEASURED if self.shakemap else Provenance.SIMULATED, self.provenance
            ),
            observed_at=self.event.origin_time,
            max_age=self.max_age,
            block_probability=probs,
            notes=[
                f"M{self.event.magnitude:.1f} event {self.event.event_id}.",
                "Fragility curves are indicative; calibrate with the national bridge inventory.",
            ],
        )

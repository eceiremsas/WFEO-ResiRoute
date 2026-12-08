"""Wildfire plug-in.

Inputs (operational): LSA SAF Meteosat fire radiative power (3 km / 15 min MSG; 1 km / 10 min MTG
trial) and NASA FIRMS active fire detections. Output: blockage probability by distance to and
intensity of the fire.

    p_h = (1 - exp(-FRP / FRP_ref)) * exp(-d / L)
    p   = 1 - prod_h (1 - p_h)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from resiroute.hazards.base import HazardAssessment, HazardPlugin, combine_independent
from resiroute.network.model import RoadNetwork, haversine_m
from resiroute.provenance import Provenance

FRP_REFERENCE_MW = 50.0
DECAY_LENGTH_M = 600.0
INFLUENCE_RADIUS_M = 3000.0


@dataclass(frozen=True)
class FireHotspot:
    lat: float
    lon: float
    frp_mw: float
    observed_at: datetime
    source: str = "FIRMS"
    confidence: str = "nominal"


def hotspot_probability(frp_mw: float, distance_m: float) -> float:
    if distance_m > INFLUENCE_RADIUS_M or frp_mw <= 0:
        return 0.0
    return (1.0 - math.exp(-frp_mw / FRP_REFERENCE_MW)) * math.exp(-distance_m / DECAY_LENGTH_M)


class WildfirePlugin(HazardPlugin):
    key = "wildfire"
    hazard = "wildfire"
    data_source = "LSA SAF Meteosat FRP, NASA FIRMS"
    resolution = "3 km / 15 min (MSG), 1 km / 10 min (MTG trial)"
    max_age = timedelta(minutes=60)

    def __init__(self, hotspots: list[FireHotspot],
                 provenance: Provenance = Provenance.SYNTHETIC):
        """``provenance`` labels the hotspots; a real FIRMS/LSA SAF feed passes ``MEASURED``."""
        self.hotspots = list(hotspots)
        self.provenance = provenance

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        probs: dict[str, float] = {}
        for link_id in network.links:
            lat, lon = network.link_midpoint(link_id)
            p = combine_independent(
                hotspot_probability(h.frp_mw, haversine_m(lat, lon, h.lat, h.lon))
                for h in self.hotspots
                if h.confidence != "low"
            )
            if p > 0.0:
                probs[link_id] = p
        newest = max((h.observed_at for h in self.hotspots), default=None)
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=self.provenance,
            observed_at=newest,
            max_age=self.max_age,
            block_probability=probs,
            notes=[f"{len(self.hotspots)} hotspots; low-confidence detections ignored."],
        )

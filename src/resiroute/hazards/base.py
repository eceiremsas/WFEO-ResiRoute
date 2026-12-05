"""Hazard plug-in interface (proposal, sections 2-3).

Every plug-in produces, for each road link, either a water-depth sample (flood) or a direct
blockage probability. Plug-ins connect to the shared engine through this interface; adding a new
hazard type does not change the engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from resiroute.core.vehicles import VehicleClass
from resiroute.flood.montecarlo import FloodSimulation
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance


@dataclass
class HazardAssessment:
    """Output of one hazard plug-in.

    Attributes:
        plugin: Plug-in key.
        hazard: Hazard type (``flood``, ``wildfire``, ...).
        provenance: Provenance of the assessment.
        observed_at: Timestamp of the newest input data; ``None`` if unknown.
        max_age: Age after which the data is considered stale.
        flood: Sampled water state (flood plug-ins only).
        block_probability: Vehicle-independent blockage probability per link.
        vehicle_overrides: Optional per-vehicle blockage probabilities per link.
        covered_links: Links for which the plug-in has data; ``None`` means all links.
        notes: Human-readable caveats that travel with the assessment.
        extras: Plug-in specific structured output (e.g. reopening candidates).
    """

    plugin: str
    hazard: str
    provenance: Provenance
    observed_at: datetime | None
    max_age: timedelta
    flood: FloodSimulation | None = None
    block_probability: dict[str, float] = field(default_factory=dict)
    vehicle_overrides: dict[str, dict[str, float]] = field(default_factory=dict)
    covered_links: set[str] | None = None
    notes: list[str] = field(default_factory=list)
    extras: dict = field(default_factory=dict)

    def is_current(self, now: datetime) -> bool:
        if self.observed_at is None:
            return False
        return now - self.observed_at <= self.max_age

    def probability(self, link_id: str, vehicle: VehicleClass) -> float:
        """Direct blockage probability for ``link_id`` (flood exceedance handled by the engine)."""
        override = self.vehicle_overrides.get(vehicle.key)
        if override is not None and link_id in override:
            return override[link_id]
        return self.block_probability.get(link_id, 0.0)

    def summary(self, now: datetime) -> dict:
        affected = sum(1 for p in self.block_probability.values() if p >= 0.3)
        return {
            "plugin": self.plugin,
            "hazard": self.hazard,
            "provenance": self.provenance.value,
            "observed_at": self.observed_at.isoformat() if self.observed_at else None,
            "current": self.is_current(now),
            "links_with_probability_ge_0_3": affected,
            "notes": self.notes,
        }


class HazardPlugin(ABC):
    """Base class of all hazard plug-ins."""

    key: str = "base"
    hazard: str = "generic"
    data_source: str = ""
    resolution: str = ""
    max_age: timedelta = timedelta(minutes=60)

    @abstractmethod
    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        """Assess every link of ``network`` at time ``now``."""

    @classmethod
    def describe(cls) -> dict:
        return {
            "key": cls.key,
            "hazard": cls.hazard,
            "data_source": cls.data_source,
            "resolution": cls.resolution,
            "max_age_minutes": int(cls.max_age.total_seconds() // 60),
        }


def combine_independent(probabilities) -> float:
    """``1 - prod(1 - p_i)`` for independent blockage mechanisms."""
    remaining = 1.0
    for p in probabilities:
        remaining *= 1.0 - min(max(p, 0.0), 1.0)
    return 1.0 - remaining

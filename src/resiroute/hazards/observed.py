"""Post-event observation plug-in (recovery mode).

Inputs (operational): Copernicus GFM (Sentinel-1), NASA OPERA DSWx and NASA Black Marble.
Outputs: confirmation of flooded links, a reopening-candidate list and a power-outage layer.

Radar cannot see water in dense urban canyons or underpasses, and Black Marble cannot resolve a
single building; a link observed "dry" is therefore only a *candidate* for reopening that still
requires human confirmation.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from resiroute.hazards.base import HazardAssessment, HazardPlugin
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance

OBSERVED_WET_PROBABILITY = 0.95


class ObservedFloodPlugin(HazardPlugin):
    key = "observed_flood"
    hazard = "flood_observed"
    data_source = "Copernicus GFM (Sentinel-1), NASA OPERA DSWx, NASA Black Marble"
    resolution = "hours"
    max_age = timedelta(hours=24)

    def __init__(
        self,
        wet_link_ids: set[str],
        dry_link_ids: set[str],
        observed_at: datetime,
        outage_districts: set[str] | None = None,
        provenance: Provenance = Provenance.SYNTHETIC,
    ) -> None:
        """``provenance`` labels the observations; real GFM/OPERA products pass ``MEASURED``."""
        overlap = wet_link_ids & dry_link_ids
        if overlap:
            raise ValueError(f"links observed both wet and dry: {sorted(overlap)}")
        self.wet = set(wet_link_ids)
        self.dry = set(dry_link_ids)
        self.observed_at = observed_at
        self.outage_districts = set(outage_districts or ())
        self.provenance = provenance

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        wet = {lid for lid in self.wet if lid in network.links}
        dry = {lid for lid in self.dry if lid in network.links}
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=self.provenance,
            observed_at=self.observed_at,
            max_age=self.max_age,
            block_probability=dict.fromkeys(wet, OBSERVED_WET_PROBABILITY),
            covered_links=wet | dry,
            notes=["Dry observations are reopening candidates, not clearance."],
            extras={
                "observed_dry_links": sorted(dry),
                "power_outage_districts": sorted(self.outage_districts),
            },
        )

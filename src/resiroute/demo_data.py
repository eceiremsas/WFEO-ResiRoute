"""Demonstration inputs for the synthetic Istanbul network.

Everything here is labelled. The 14 October 2026 replay uses the reported Beykoz daily total
(277.1 mm, İBB — measured) only as context; the short-duration district accumulations that drive
the model are **synthetic reconstructions** consistent with the reported spatial contrast (very
heavy in Beykoz, light on the south-western side).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from resiroute.flood.scenarios import UNIFORM, ScenarioLibrary, SpatialPattern
from resiroute.hazards.field_reports import FieldReport
from resiroute.hazards.landslide import GridCell
from resiroute.hazards.wildfire import FireHotspot
from resiroute.network.model import RoadNetwork

NORTH_CONVECTIVE = SpatialPattern(
    "north_convective",
    "Kuzeyde konvektif hücre (Beykoz ağırlıklı)",
    {"Beykoz": 1.6, "Çekmeköy": 1.2, "Ümraniye": 0.8, "Üsküdar": 0.5},
)
SOUTH_FRONTAL = SpatialPattern(
    "south_frontal",
    "Güneyde cephesel yağış (Üsküdar ağırlıklı)",
    {"Beykoz": 0.7, "Çekmeköy": 0.8, "Ümraniye": 1.1, "Üsküdar": 1.4},
)
DEMO_PATTERNS = (UNIFORM, NORTH_CONVECTIVE, SOUTH_FRONTAL)

EVENT_TIME = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)
"""Reference time of the demonstration event (UTC)."""

OBSERVED_3H_MM_2026_10_14 = {"Beykoz": 118.0, "Çekmeköy": 82.0, "Ümraniye": 47.0,
                             "Üsküdar": 21.0}
"""Synthetic 3-hour accumulations used to replay 14 October 2026 (see module docstring)."""

FORECAST_3H_MM_2026_10_13 = {"Beykoz": 85.0, "Çekmeköy": 64.0, "Ümraniye": 42.0,
                             "Üsküdar": 26.0}
"""Synthetic ensemble-median forecast issued on 13 October (validation test B)."""

DEMO_SURGE = {"Beykoz": 1.5, "Çekmeköy": 1.2}
"""Synthetic call-surge multipliers during the event."""


def demo_library() -> ScenarioLibrary:
    return ScenarioLibrary(patterns=DEMO_PATTERNS)


def demo_field_reports(network: RoadNetwork, now: datetime = EVENT_TIME) -> list[FieldReport]:
    """Synthetic field reports: a verified fallen tree and a fresh driver report."""
    ids = sorted(network.links)
    return [
        FieldReport("FR-001", ids[40], "tree", now - timedelta(minutes=50), "crew",
                    verified_at=now - timedelta(minutes=30)),
        FieldReport("FR-002", ids[120], "accident", now - timedelta(minutes=20), "112"),
        FieldReport("FR-003", ids[200], "flooding", now - timedelta(hours=4), "driver"),
    ]


def demo_wildfire_hotspots(network: RoadNetwork, now: datetime = EVENT_TIME) -> list[FireHotspot]:
    """Synthetic FIRMS-like hotspots over the demo area (stand-in for the 2025 İzmir fire)."""
    lat, lon = network.link_midpoint("L1005h")
    front = [
        # (d_lat, d_lon, FRP MW, minutes ago, source, confidence) — a NE-SW fire front
        (0.000, 0.000, 140.0, 12, "FIRMS VIIRS (synthetic)", "high"),
        (0.006, 0.009, 110.0, 12, "FIRMS VIIRS (synthetic)", "high"),
        (0.011, 0.018, 85.0, 12, "FIRMS VIIRS (synthetic)", "nominal"),
        (-0.005, -0.008, 95.0, 27, "LSA SAF FRP (synthetic)", "nominal"),
        (-0.010, -0.017, 60.0, 27, "LSA SAF FRP (synthetic)", "nominal"),
        (0.004, -0.004, 4.0, 27, "LSA SAF FRP (synthetic)", "low"),
    ]
    return [
        FireHotspot(lat + dlat, lon + dlon, frp, now - timedelta(minutes=ago), src, conf)
        for dlat, dlon, frp, ago, src, conf in front
    ]


def demo_landslide_cells(network: RoadNetwork) -> list[GridCell]:
    """Synthetic LHASA-like nowcast: elevated probability on the northern slopes."""
    min_lon, min_lat, max_lon, max_lat = network.bounds()
    mid_lat = (min_lat + max_lat) / 2
    return [GridCell(mid_lat + 0.02, max_lat + 0.01, min_lon - 0.01, max_lon + 0.01, 0.35)]

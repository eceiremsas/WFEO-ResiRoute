"""Hazard plug-ins. Each plug-in connects to the shared engine through :class:`HazardPlugin`."""

from resiroute.hazards.base import HazardAssessment, HazardPlugin, combine_independent
from resiroute.hazards.earthquake import EarthquakeEvent, EarthquakePlugin
from resiroute.hazards.field_reports import REPORT_TYPES, FieldReport, FieldReportPlugin
from resiroute.hazards.flood import FloodPlugin
from resiroute.hazards.landslide import GridCell, LandslidePlugin
from resiroute.hazards.observed import ObservedFloodPlugin
from resiroute.hazards.wildfire import FireHotspot, WildfirePlugin

PLUGIN_REGISTRY: dict[str, type[HazardPlugin]] = {
    cls.key: cls
    for cls in (
        FloodPlugin,
        WildfirePlugin,
        LandslidePlugin,
        EarthquakePlugin,
        FieldReportPlugin,
        ObservedFloodPlugin,
    )
}

__all__ = [
    "PLUGIN_REGISTRY",
    "REPORT_TYPES",
    "EarthquakeEvent",
    "EarthquakePlugin",
    "FieldReport",
    "FieldReportPlugin",
    "FireHotspot",
    "FloodPlugin",
    "GridCell",
    "HazardAssessment",
    "HazardPlugin",
    "LandslidePlugin",
    "ObservedFloodPlugin",
    "WildfirePlugin",
    "combine_independent",
]

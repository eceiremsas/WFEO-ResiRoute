"""Core domain model: vehicle classes, link status and speed reduction."""

from resiroute.core.speed import depth_speed_factor, pregnolato_speed_kmh
from resiroute.core.status import (
    CLOSED_THRESHOLD,
    LIKELY_CLOSED_THRESHOLD,
    LinkStatus,
    classify_status,
)
from resiroute.core.vehicles import VEHICLE_CLASSES, VehicleClass, get_vehicle

__all__ = [
    "CLOSED_THRESHOLD",
    "LIKELY_CLOSED_THRESHOLD",
    "LinkStatus",
    "VEHICLE_CLASSES",
    "VehicleClass",
    "classify_status",
    "depth_speed_factor",
    "get_vehicle",
    "pregnolato_speed_kmh",
]

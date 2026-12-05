"""Depth-dependent speed reduction (Pregnolato et al., 2017).

    v(w) = 0.0009 w^2 - 0.5529 w + 86.9448      (w in mm, v in km/h)

The function is calibrated for passenger cars, for which v reaches ~0 at w = 300 mm. For other
vehicle classes the depth is scaled to the class's still-water threshold so that the speed reaches
zero at that class's own limit.
"""

from __future__ import annotations

from resiroute.core.vehicles import VehicleClass

PREGNOLATO_A = 0.0009
PREGNOLATO_B = -0.5529
PREGNOLATO_C = 86.9448
CAR_REFERENCE_DEPTH_MM = 300.0


def pregnolato_speed_kmh(depth_mm: float) -> float:
    """Maximum safe speed for a passenger car at the given water depth.

    Returns 0 at and above the passenger car reference depth (300 mm).
    """
    if depth_mm <= 0.0:
        return PREGNOLATO_C
    if depth_mm >= CAR_REFERENCE_DEPTH_MM:
        return 0.0
    v = PREGNOLATO_A * depth_mm**2 + PREGNOLATO_B * depth_mm + PREGNOLATO_C
    return max(0.0, v)


def depth_speed_factor(depth_m: float, vehicle: VehicleClass) -> float:
    """Fraction (0-1) of free-flow speed that remains at ``depth_m`` for ``vehicle``.

    The Pregnolato curve is rescaled so that it reaches zero at the vehicle's still-water
    threshold.
    """
    if depth_m <= 0.0:
        return 1.0
    if depth_m >= vehicle.still_depth_m:
        return 0.0
    scaled_mm = depth_m / vehicle.still_depth_m * CAR_REFERENCE_DEPTH_MM
    return pregnolato_speed_kmh(scaled_mm) / PREGNOLATO_C


def effective_speed_kmh(free_flow_kmh: float, depth_m: float, vehicle: VehicleClass) -> float:
    """Expected travel speed on a link with the given water depth."""
    speed = free_flow_kmh * depth_speed_factor(depth_m, vehicle)
    if depth_m > 0.0 and vehicle.max_speed_in_water_kmh is not None:
        speed = min(speed, vehicle.max_speed_in_water_kmh)
    return speed

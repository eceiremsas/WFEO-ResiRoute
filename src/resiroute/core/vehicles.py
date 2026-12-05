"""Vehicle classes and their water-passability thresholds (proposal, section 5).

Thresholds:

=========================  ==============  =====================================  =======================
Vehicle class              Still water     Flowing water                          Source
=========================  ==============  =====================================  =======================
Passenger car (<1250 kg)   0.30 m          0.10 m and d*v <= 0.30 m2/s            ARR Project 10
Large passenger car        0.40 m          0.15 m and d*v <= 0.45 m2/s            ARR Project 10
Large SUV (>2000 kg)       0.50 m          0.20 m and d*v <= 0.60 m2/s            ARR Project 10
Ambulance (2x4 panel van)  0.20 m, 10 km/h impassable                             Ford Transit manual
Ambulance (4x4)            0.61 m          conservative 0.20 m                    Mercedes Sprinter 4x4
Fire / high-water vehicle  0.76 m          up to ~1.3 m/s                         High-water vehicle std.
Bus / public transport     line-based      —                                      GTFS
Pedestrian                 d*v <= 0.22-0.4 lower for children                     Cox et al. 2010
=========================  ==============  =====================================  =======================
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class VehicleClass:
    """Passability envelope of a vehicle class.

    Attributes:
        key: Stable identifier used across APIs and outputs.
        label_tr / label_en: Human readable names.
        still_depth_m: Maximum depth of still (ponded) water.
        flow_depth_m: Maximum depth of flowing water; ``0.0`` means any flowing water closes the link.
        flow_dv_m2s: Maximum depth x velocity product in flowing water; ``None`` if not defined.
        flow_velocity_ms: Maximum flow velocity; ``None`` if not defined.
        max_speed_in_water_kmh: Speed cap when wading (e.g. 10 km/h for the 2x4 ambulance).
        emergency: True for emergency-service vehicles.
        source: Bibliographic source of the threshold.
        assumption: True where the proposal leaves the value open and a conservative value is used.
    """

    key: str
    label_tr: str
    label_en: str
    still_depth_m: float
    flow_depth_m: float
    flow_dv_m2s: float | None = None
    flow_velocity_ms: float | None = None
    max_speed_in_water_kmh: float | None = None
    emergency: bool = False
    line_based: bool = False
    source: str = ""
    assumption: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    def exceeds(self, depth_m: float, velocity_ms: float = 0.0) -> bool:
        """Return True if the given water state exceeds this class's passability envelope."""
        if depth_m <= 0.0:
            return False
        if velocity_ms <= 0.0:
            return depth_m > self.still_depth_m
        if depth_m > self.flow_depth_m:
            return True
        if self.flow_dv_m2s is not None and depth_m * velocity_ms > self.flow_dv_m2s:
            return True
        return self.flow_velocity_ms is not None and velocity_ms > self.flow_velocity_ms


VEHICLE_CLASSES: dict[str, VehicleClass] = {
    v.key: v
    for v in (
        VehicleClass(
            key="car",
            label_tr="Binek araç (<1.250 kg)",
            label_en="Passenger car (<1,250 kg)",
            still_depth_m=0.30,
            flow_depth_m=0.10,
            flow_dv_m2s=0.30,
            source="ARR Project 10",
        ),
        VehicleClass(
            key="large_car",
            label_tr="Büyük binek",
            label_en="Large passenger car",
            still_depth_m=0.40,
            flow_depth_m=0.15,
            flow_dv_m2s=0.45,
            source="ARR Project 10",
        ),
        VehicleClass(
            key="large_suv",
            label_tr="Büyük SUV (>2.000 kg)",
            label_en="Large SUV (>2,000 kg)",
            still_depth_m=0.50,
            flow_depth_m=0.20,
            flow_dv_m2s=0.60,
            source="ARR Project 10",
        ),
        VehicleClass(
            key="ambulance_2x4",
            label_tr="Ambulans (2x4 panelvan)",
            label_en="Ambulance (2x4 panel van)",
            still_depth_m=0.20,
            flow_depth_m=0.0,
            max_speed_in_water_kmh=10.0,
            emergency=True,
            source="Ford Transit owner's manual",
            notes=("Flowing water: impassable.",),
        ),
        VehicleClass(
            key="ambulance_4x4",
            label_tr="Ambulans (4x4)",
            label_en="Ambulance (4x4)",
            still_depth_m=0.61,
            flow_depth_m=0.20,
            emergency=True,
            source="Mercedes Sprinter 4x4",
            notes=("Flowing water: conservative 0.20 m.",),
        ),
        VehicleClass(
            key="fire_high_water",
            label_tr="İtfaiye, yüksek su aracı",
            label_en="Fire / high-water vehicle",
            still_depth_m=0.76,
            flow_depth_m=0.76,
            flow_dv_m2s=round(0.76 * 1.3, 2),
            emergency=True,
            source="High-water vehicle standards",
            assumption=True,
            notes=(
                "Flowing-water limit '~1.3 m/s' is interpreted at full wading depth as "
                "d*v <= 0.76 m x 1.3 m/s = 0.99 m2/s, consistent with the ARR d*v approach.",
            ),
        ),
        VehicleClass(
            key="bus",
            label_tr="Otobüs ve toplu taşıma",
            label_en="Bus and public transport",
            still_depth_m=0.30,
            flow_depth_m=0.10,
            flow_dv_m2s=0.30,
            line_based=True,
            source="GTFS (line-based suspension)",
            assumption=True,
            notes=(
                "Proposal defines bus outages per GTFS line; link envelope equals passenger car "
                "as a conservative assumption.",
            ),
        ),
        VehicleClass(
            key="pedestrian",
            label_tr="Yaya",
            label_en="Pedestrian",
            still_depth_m=0.50,
            flow_depth_m=0.50,
            flow_dv_m2s=0.22,
            source="Cox et al. 2010",
            assumption=True,
            notes=(
                "d*v limit uses the conservative (child) end of 0.22-0.4 m2/s.",
                "Still-water depth limit of 0.50 m is a conservative assumption.",
            ),
        ),
    )
}

EMERGENCY_VEHICLES: tuple[str, ...] = tuple(k for k, v in VEHICLE_CLASSES.items() if v.emergency)
CIVILIAN_REFERENCE_VEHICLE = "car"


def get_vehicle(key: str) -> VehicleClass:
    """Return a vehicle class by key.

    Raises:
        KeyError: If the key is unknown.
    """
    try:
        return VEHICLE_CLASSES[key]
    except KeyError as exc:
        known = ", ".join(sorted(VEHICLE_CLASSES))
        raise KeyError(f"unknown vehicle class '{key}'; known classes: {known}") from exc

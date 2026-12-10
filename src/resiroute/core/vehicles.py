"""Vehicle classes and their water-passability limits (proposal, section 5).

Two different kinds of limit are kept apart, because they describe different failure modes:

* **Stability limits** (ARR Project 10, Shand et al. 2011): the vehicle floats or slides. The
  envelope of a class is ``d <= d_still`` in still water and, in flowing water,
  ``d * v <= DV`` and ``v <= 3.0 m/s``. The "limiting high-velocity flow depth" of the ARR table
  (0.10 / 0.15 / 0.20 m) is the depth at which ``d * v = DV`` meets ``v = 3.0 m/s``; it is not a
  separate rule and is not applied as one.
* **Wading limits** (manufacturer): the engine air intake or the electrics take in water and the
  vehicle stalls. A wading limit is a still-water depth; manufacturers advise against flowing
  water, which the classes without a stability envelope carry as a flowing-water depth rule.

A link is impassable when any limit of the class is exceeded. The still-water limit used for
display (``still_depth_m``) is the lower of the two.

**Flow-hazard floor.** Flowing water shallower than ``FLOW_HAZARD_FLOOR_M`` (0.10 m) does not
trigger a flowing-water *depth* rule: a few centimetres of sheet flow on a steep street is judged
against the still-water and ARR limits only. The ARR ``d * v`` and velocity limits apply at every
depth. The measured validation preregistered the same 0.10 m floor
(``passability.flow_hazard_floor_m``), so the deployed and the validated rule are one rule.

====================  ========  ===========  ======================  ===============================
Vehicle class         Wading    Stability    Flowing water           Source
                      (stall)   (float)      (slide)
====================  ========  ===========  ======================  ===============================
Passenger car         —         0.30 m       DV 0.30, v 3.0 m/s      ARR P10 (Shand et al. 2011)
Large passenger car   —         0.40 m       DV 0.45, v 3.0 m/s      ARR P10 (Shand et al. 2011)
Large SUV / 4WD       —         0.50 m       DV 0.60, v 3.0 m/s      ARR P10 (Shand et al. 2011)
Ambulance 4x2 van     0.20 m    0.40 m*      >0.10 m closes;         Ford Transit owner's manual;
                                             DV 0.45, v 3.0*         *ARR large-car class (assumed)
Ambulance 4x4 van     0.61 m    —            >0.20 m closes*;        Mercedes-Benz Sprinter 4x4
                                             DV 0.60, v 3.0*         press release (2013 model);
                                                                     *assumption
Fire / high-water     0.76 m*   —          DV 0.60, v 3.0*         *assumption (see notes)
Bus                   —         0.30 m*      DV 0.30, v 3.0*         *assumption (car envelope)
Pedestrian            —         0.50 m*      DV 0.22                 Cox et al. 2010; *assumption
====================  ========  ===========  ======================  ===============================

ARR values as tabulated in Smith, Modra, Tucker and Cox (2017), WRL Technical Report 2017/07,
Table 2-1 ("after Shand et al., 2011"): still-water depth at v = 0, high-velocity flow depth at
v = 3 m/s, limiting velocity 3.0 m/s at low depth.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FLOW_HAZARD_FLOOR_M = 0.10
"""Flowing water shallower than this does not trigger a flowing-water depth rule (see above)."""
ARR_LIMITING_VELOCITY_MS = 3.0
ARR_SOURCE = ("ARR Project 10 (Shand et al. 2011), as tabulated in WRL TR 2017/07 Table 2-1: "
              "https://www.unsw.edu.au/content/dam/pdfs/engineering/civil-environmental/"
              "water-research-laboratory/publications/"
              "WRL-TR2017-07-Vehicle-Stability-Testing-for-Flood-Flows.pdf")
SPRINTER_4X4_SOURCE = ("Mercedes-Benz Sprinter 4x4 press release (2013 model; 'fording depth 610 mm, "
                       "Sprinter 4x2: 500 mm'), read in a reposted copy: "
                       "https://forums.mbclub.co.uk/threads/sprinter-4x4-press-release.163367/")
ATEGO_SOURCE = ("Mercedes-Benz Special Trucks, Atego: 'fording capability up to 800 mm' as an option: "
                "https://special.mercedes-benz-trucks.com/en/atego.html")


@dataclass(frozen=True)
class VehicleClass:
    """Passability envelope of a vehicle class.

    Attributes:
        key: Stable identifier used across APIs and outputs.
        label_tr / label_en: Human readable names.
        wading_depth_m: Manufacturer wading (fording) depth; failure mode: stall or water ingress.
            ``None`` if no manufacturer limit is used.
        stability_depth_m: Still-water stability depth (ARR); failure mode: floating.
        flow_depth_m: Flowing-water depth rule (manufacturer advice against flowing water);
            ``0.0`` means any flowing water deeper than ``FLOW_HAZARD_FLOOR_M`` closes the link;
            ``None`` means no such rule (the ARR envelope governs).
        flow_dv_m2s: Maximum depth x velocity product (ARR stability; failure mode: sliding).
        flow_velocity_ms: Maximum flow velocity (ARR: 3.0 m/s at low depth).
        max_speed_in_water_kmh: Speed cap when wading (e.g. 10 km/h for the 4x2 ambulance).
        emergency: True for emergency-service vehicles.
        source: Bibliographic source of the limits.
        assumption: True where a limit is not taken from a source for this vehicle.
    """

    key: str
    label_tr: str
    label_en: str
    wading_depth_m: float | None = None
    stability_depth_m: float | None = None
    flow_depth_m: float | None = None
    flow_dv_m2s: float | None = None
    flow_velocity_ms: float | None = None
    max_speed_in_water_kmh: float | None = None
    emergency: bool = False
    line_based: bool = False
    source: str = ""
    assumption: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.wading_depth_m is None and self.stability_depth_m is None:
            raise ValueError(f"vehicle class '{self.key}' needs a wading or stability depth")

    @property
    def still_depth_m(self) -> float:
        """Governing still-water depth: the lower of the wading and stability depths."""
        return min(d for d in (self.wading_depth_m, self.stability_depth_m) if d is not None)

    @property
    def failure_modes(self) -> dict[str, str]:
        """Failure mode of each limit (shown next to the threshold table)."""
        modes = {}
        if self.wading_depth_m is not None:
            modes["wading_depth_m"] = "stall / water ingress (manufacturer)"
        if self.stability_depth_m is not None:
            modes["stability_depth_m"] = "floating (ARR stability)"
        if self.flow_dv_m2s is not None or self.flow_velocity_ms is not None:
            modes["flow"] = "sliding (ARR stability)"
        if self.flow_depth_m is not None:
            modes["flow_depth_m"] = "manufacturer advice against flowing water"
        return modes

    def exceeds(self, depth_m: float, velocity_ms: float = 0.0) -> bool:
        """Return True if the given water state exceeds this class's passability envelope."""
        if depth_m <= 0.0:
            return False
        if depth_m > self.still_depth_m:
            return True
        if velocity_ms <= 0.0:
            return False
        if self.flow_dv_m2s is not None and depth_m * velocity_ms > self.flow_dv_m2s:
            return True
        if self.flow_velocity_ms is not None and velocity_ms > self.flow_velocity_ms:
            return True
        return (self.flow_depth_m is not None
                and depth_m > max(self.flow_depth_m, FLOW_HAZARD_FLOOR_M))


def _arr(key: str, tr: str, en: str, depth: float, dv: float) -> VehicleClass:
    return VehicleClass(key=key, label_tr=tr, label_en=en, stability_depth_m=depth,
                        flow_dv_m2s=dv, flow_velocity_ms=ARR_LIMITING_VELOCITY_MS,
                        source=ARR_SOURCE)


VEHICLE_CLASSES: dict[str, VehicleClass] = {
    v.key: v
    for v in (
        _arr("car", "Binek araç (<1.250 kg)", "Passenger car (<1,250 kg)", 0.30, 0.30),
        _arr("large_car", "Büyük binek", "Large passenger car", 0.40, 0.45),
        _arr("large_suv", "Büyük SUV (>2.000 kg)", "Large SUV (>2,000 kg)", 0.50, 0.60),
        VehicleClass(
            key="ambulance_2x4",
            label_tr="Ambulans (4x2 panelvan)",
            label_en="Ambulance (4x2 panel van)",
            wading_depth_m=0.20,
            stability_depth_m=0.40,
            flow_depth_m=0.0,
            flow_dv_m2s=0.45,
            flow_velocity_ms=ARR_LIMITING_VELOCITY_MS,
            max_speed_in_water_kmh=10.0,
            emergency=True,
            source="Ford Transit owner's manual (wading); " + ARR_SOURCE + " (stability)",
            assumption=True,
            notes=(
                "Wading 0.20 m: Ford Transit owner's manual (no public URL recorded).",
                "Flowing water deeper than the 0.10 m flow-hazard floor: impassable.",
                "Stability: ARR large-passenger-car envelope (> 4.3 m, > 1,250 kg) assumed for a "
                "4x2 panel van.",
            ),
        ),
        VehicleClass(
            key="ambulance_4x4",
            label_tr="Ambulans (4x4)",
            label_en="Ambulance (4x4)",
            wading_depth_m=0.61,
            flow_depth_m=0.20,
            flow_dv_m2s=0.60,
            flow_velocity_ms=ARR_LIMITING_VELOCITY_MS,
            emergency=True,
            source=SPRINTER_4X4_SOURCE,
            assumption=True,
            notes=(
                "Wading 0.61 m: Mercedes-Benz figure for the 2013 Sprinter 4x4 (610 mm); the "
                "current model and the Turkish 112 fleet mix are not verified.",
                "Flowing water: 0.20 m depth rule and the ARR large-4WD stability envelope "
                "(DV 0.60 m2/s, 3.0 m/s) are conservative assumptions for a heavier van.",
            ),
        ),
        VehicleClass(
            key="fire_high_water",
            label_tr="İtfaiye, yüksek su aracı",
            label_en="Fire / high-water vehicle",
            wading_depth_m=0.76,
            flow_dv_m2s=0.60,
            flow_velocity_ms=ARR_LIMITING_VELOCITY_MS,
            emergency=True,
            source="assumption; context: " + ATEGO_SOURCE,
            assumption=True,
            notes=(
                "Wading 0.76 m is an assumption: no fording depth of the İBB İtfaiye fleet was "
                "found. Mercedes-Benz offers fording packages 'up to 800 mm' for the Atego as an "
                "option, so 0.76 m is below that optional figure, not a confirmed fleet value.",
                "Flowing water: the ARR large-4WD envelope (DV 0.60 m2/s, 3.0 m/s) is used as a "
                "conservative lower bound for a much heavier truck (assumption); it replaces the "
                "earlier unsourced 0.99 m2/s.",
            ),
        ),
        VehicleClass(
            key="bus",
            label_tr="Otobüs ve toplu taşıma",
            label_en="Bus and public transport",
            stability_depth_m=0.30,
            flow_dv_m2s=0.30,
            flow_velocity_ms=ARR_LIMITING_VELOCITY_MS,
            line_based=True,
            source="GTFS (line-based suspension); car envelope " + ARR_SOURCE,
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
            stability_depth_m=0.50,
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

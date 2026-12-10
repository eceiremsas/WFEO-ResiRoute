"""Corrected class-default hydrology for links that carry the frozen network-build defaults.

The committed Istanbul network shards (``data/istanbul/network-*.json.gz``) are frozen: the
measured validation pins their content. Their sag and street links carry flat class defaults
that cannot hold water (jury finding A3):

* **street**: drain 0.2 m3/s on a 5,000 m2 catchment (144 mm/h) and a 15,000 m2 "pond", three times
  the catchment it drains;
* **sag**: a 3,300 m2 flat pond growing by 1,500 m2 per metre of depth, about ten times the
  carriageway area that actually ponds in a road dip.

Instead of rebuilding the shards, :func:`apply_class_defaults` replaces exactly these default
values at model input (every call of :func:`~resiroute.flood.montecarlo.simulate_depths`). A link
whose attributes differ from the frozen defaults in any field (demo network, municipal data, a
future rebuild with the corrected constants) is returned unchanged. The network object and its
fingerprint are not modified.

Corrected values (all assumptions unless stated):

* **Inlet capacity per area** (street and sag): ``D = C * i(T_d, t_d) * A_catchment`` with runoff
  coefficient ``C = 0.9`` (paved) and duration ``t_d = 10`` min on the library's IDF curve
  (rainfall.py; illustrative, not fitted). Design return period ``T_d``: 2 years for on-grade
  street inlets and 10 years for sag inlets. İSKİ's design standard was not found. The ODOT
  Hydraulics Manual (2014, Appendix D, Table A) designs on-grade inlets for 10 years, local sag
  points for 25 years and main-line sag points for 50 years; the values used here keep its order
  (sag above on-grade) one step lower, as an assumption for Istanbul practice.
* **Sag kerb storage**: water ponds on the carriageway of the dip. Plan area
  ``A(h) = W (L0 + 2 h / g)`` with carriageway width ``W = 12 m``, flat bottom ``L0 = 10 m`` and
  approach grade ``g = 0.03`` (the network build marks a sag where the DEM dips >= 1.5 m over a
  >= 60 m link, i.e. about 1.5 m / 50 m). So ``pond_area = W L0 = 120 m2`` and
  ``side_slope = 2 W / g = 800 m2/m`` in ``V(h) = A h + s h^2 / 2``.
* **Street**: the pond is not used (streets convey their bypass flow along the kerbs, see
  :func:`~resiroute.flood.hydrology.gutter_flow`); only the inlet capacity changes.
"""

from __future__ import annotations

import dataclasses

from resiroute.flood.hydrology import HydroLink
from resiroute.flood.rainfall import design_intensity_mm_h

DESIGN_RUNOFF_COEFFICIENT = 0.9
DESIGN_RETURN_PERIOD_YEARS = {"street": 2, "sag": 10}
DESIGN_DURATION_MIN = 10
SAG_CARRIAGEWAY_WIDTH_M = 12.0
SAG_FLAT_LENGTH_M = 10.0
SAG_APPROACH_GRADE = 0.03

FROZEN_CLASS_DEFAULTS: dict[str, dict[str, float | bool]] = {
    "sag": {"catchment_m2": 16000.0, "cn": 88.0, "drain_capacity_m3s": 0.18,
            "pond_area_m2": 3300.0, "side_slope": 1500.0, "pumped": False},
    "street": {"catchment_m2": 5000.0, "cn": 88.0, "drain_capacity_m3s": 0.2,
               "pond_area_m2": 15000.0, "side_slope": 0.0, "pumped": False},
}
"""Class defaults written into the frozen shards by scripts/build_istanbul_network.py (v1.2.0)."""


def inlet_capacity_m3s(catchment_m2: float, kind: str) -> float:
    """Design inlet capacity of a catchment: ``C * i(T_d, t_d) * A`` (rational method)."""
    i_mm_h = design_intensity_mm_h(DESIGN_RETURN_PERIOD_YEARS[kind], DESIGN_DURATION_MIN)
    return DESIGN_RUNOFF_COEFFICIENT * i_mm_h / 3.6e6 * catchment_m2


def corrected_defaults(kind: str) -> dict[str, float]:
    """Corrected attribute values for a link of ``kind`` that carries the frozen defaults."""
    base = FROZEN_CLASS_DEFAULTS[kind]
    out = {"drain_capacity_m3s": round(inlet_capacity_m3s(float(base["catchment_m2"]), kind), 4)}
    if kind == "sag":
        out["pond_area_m2"] = SAG_CARRIAGEWAY_WIDTH_M * SAG_FLAT_LENGTH_M
        out["side_slope"] = 2.0 * SAG_CARRIAGEWAY_WIDTH_M / SAG_APPROACH_GRADE
    return out


def has_frozen_defaults(link: HydroLink) -> bool:
    base = FROZEN_CLASS_DEFAULTS.get(link.kind)
    return base is not None and all(getattr(link, k) == v for k, v in base.items())


def apply_class_defaults(link: HydroLink) -> HydroLink:
    """``link`` with corrected class defaults if it carries the frozen ones, else ``link``."""
    if not has_frozen_defaults(link):
        return link
    return dataclasses.replace(link, **corrected_defaults(link.kind))

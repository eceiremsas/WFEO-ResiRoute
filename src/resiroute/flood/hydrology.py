"""Runoff, drainage and ponding (proposal, section 4.2).

Surface runoff (SCS Curve Number)::

    S = 25400 / CN - 254                      [mm]
    Q = (P - 0.2 S)^2 / (P + 0.8 S)           if P > 0.2 S, otherwise 0

Ponding at underpasses and sags is routed in 5-minute steps (level pool, see
:func:`resiroute.flood.montecarlo.route_storage`)::

    S_k = max(0, S_{k-1} + (Q_in,k - D_capacity) dt)
    h   = g(max_k S_k)

where ``g`` is the volume-depth relationship of the low point. A prismatic basin with optional
side slopes is used: ``V(h) = A h + s h^2 / 2``.

Ordinary street links do not pond: the runoff their inlets cannot take (bypass flow) runs along
the kerbs. The depth at the kerb follows from the gutter-flow equation for a straight cross slope
(:func:`gutter_flow`).

Steep links next to waterways ("torrent" flag) convey water instead of storing it. Their depth
and velocity follow from the peak 5-minute excess discharge with Manning's equation for a wide
street section (:func:`sheet_flow`).

A 30 m DEM cannot resolve an underpass (GLO-30 absolute vertical error up to 4 m). Underpass
geometry is therefore taken from OSM tags (``tunnel``, ``layer=-1``), municipal records and
street imagery (``HydroLink.inventory_geometry``), and bridges are burned into the DEM to remove
spurious dams (``HydroLink.dem_artifact``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

LINK_KINDS = ("underpass", "sag", "street", "torrent")
MANNING_N_ROAD = 0.02
STREET_FLOW_WIDTH_M = 7.0
GUTTER_MANNING_N = 0.016
GUTTER_CROSS_SLOPE = 0.02
GUTTER_KU_SI = 0.377
"""Gutter flow ``Q = (Ku / (n Sx)) S_L^0.5 d^(8/3)``: the ODOT Hydraulics Manual (2014, Appendix D)
gives ``Ku = 0.56`` in US units with ``n = 0.016`` (asphalt) and ``Sx = 0.02``
(https://www.oregon.gov/odot/hydraulics/Docs_Hydraulics_Manual/Hydraulics-13-D.pdf). The SI
conversion (cfs -> m3/s and ft -> m) gives 0.56 x 0.3048^3 / 0.3048^(8/3) = 0.377, the value
used here; HEC-22 prints the SI constant rounded as 0.376."""
GUTTERS_PER_STREET = 2
WHEEL_PATH_OFFSET_M = 0.75
"""Distance from the kerb face to the nearside wheel track of a vehicle driven in the kerb lane
(assumption: a 2.0–2.3 m wide vehicle centred in a 3.5 m lane). Vehicles are exposed to the
water depth there, which on a straight cross slope is the kerb depth minus ``Sx`` times this
offset; the kerb depth itself overstates what a wheel meets."""
DEM_CELL_AREA_M2 = 30.0 * 30.0
UNCORRECTED_POND_AREA_M2 = 4 * DEM_CELL_AREA_M2
"""Pond area of an underpass that the 30 m DEM smears into its neighbourhood."""
BRIDGE_DAM_EXTRA_CATCHMENT = 3.0
"""Catchment multiplier for links upstream of a bridge that the uncorrected DEM sees as a dam."""


@dataclass(frozen=True)
class HydroLink:
    """Hydrological attributes of one road link.

    Attributes:
        link_id: Identifier of the road link.
        district: Administrative district (used for spatial rainfall patterns).
        kind: ``underpass``, ``sag``, ``street`` or ``torrent`` (steep link near a waterway).
        catchment_m2: Contributing catchment area.
        cn: Curve number under average antecedent moisture (AMC II).
        drain_capacity_m3s: Drainage capacity of the low point.
        pond_area_m2: Plan area of the low point.
        side_slope: Increase of plan area per metre of depth (m^2 / m).
        pumped: True if drainage depends on a pump (lost under pump failure).
        slope: Longitudinal slope (m/m) used for flow velocity on torrent links.
        inventory_geometry: True if the low-point geometry was digitised from OSM tags, municipal
            records or street imagery rather than the DEM.
        dem_artifact: ``"bridge_dam"`` if the uncorrected DEM creates a spurious dam upstream.
    """

    link_id: str
    district: str
    kind: str
    catchment_m2: float
    cn: float
    drain_capacity_m3s: float
    pond_area_m2: float
    side_slope: float = 0.0
    pumped: bool = False
    slope: float = 0.01
    inventory_geometry: bool = False
    dem_artifact: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in LINK_KINDS:
            raise ValueError(f"unknown link kind '{self.kind}'")
        if not 1.0 <= self.cn <= 100.0:
            raise ValueError("curve number must be within [1, 100]")
        if self.pond_area_m2 <= 0:
            raise ValueError("pond area must be positive")


def scs_cn_runoff_mm(p_mm: np.ndarray | float, cn: np.ndarray | float) -> np.ndarray:
    """SCS Curve Number direct runoff depth (vectorised)."""
    p = np.asarray(p_mm, dtype=float)
    cn_arr = np.clip(np.asarray(cn, dtype=float), 1.0, 100.0)
    s = 25400.0 / cn_arr - 254.0
    ia = 0.2 * s
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(p > ia, (p - ia) ** 2 / (p + 0.8 * s), 0.0)
    return np.nan_to_num(q)


def adjust_cn_for_moisture(cn: np.ndarray | float, soil: str) -> np.ndarray:
    """Convert an AMC II curve number to dry (AMC I) or wet (AMC III) conditions."""
    cn_arr = np.asarray(cn, dtype=float)
    if soil == "dry":
        return 4.2 * cn_arr / (10.0 - 0.058 * cn_arr)
    if soil == "wet":
        return 23.0 * cn_arr / (10.0 + 0.13 * cn_arr)
    if soil == "normal":
        return cn_arr
    raise ValueError(f"unknown soil moisture state '{soil}'")


def ponding_depth_m(
    volume_m3: np.ndarray | float, pond_area_m2: np.ndarray | float, side_slope: np.ndarray | float
) -> np.ndarray:
    """Invert ``V(h) = A h + s h^2 / 2`` for ``h`` (vectorised)."""
    v = np.maximum(np.asarray(volume_m3, dtype=float), 0.0)
    a = np.asarray(pond_area_m2, dtype=float)
    s = np.asarray(side_slope, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        quadratic = (-a + np.sqrt(a * a + 2.0 * s * v)) / s
    linear = v / a
    return np.where(s > 1e-9, quadratic, linear)


def manning_velocity_ms(depth_m: np.ndarray | float, slope: np.ndarray | float) -> np.ndarray:
    """Wide-channel Manning velocity ``v = h^(2/3) S^(1/2) / n``."""
    h = np.maximum(np.asarray(depth_m, dtype=float), 0.0)
    return h ** (2.0 / 3.0) * np.sqrt(np.maximum(np.asarray(slope, dtype=float), 0.0)) / MANNING_N_ROAD


def sheet_flow(
    discharge_m3s: np.ndarray | float,
    slope: np.ndarray | float,
    width_m: float = STREET_FLOW_WIDTH_M,
) -> tuple[np.ndarray, np.ndarray]:
    """Normal depth and velocity of flow conveyed along a street (wide-channel Manning).

    ``q = W h^(5/3) S^(1/2) / n``  ->  ``h = (q n / (W S^(1/2)))^(3/5)``, ``v = q / (W h)``.
    """
    q = np.maximum(np.asarray(discharge_m3s, dtype=float), 0.0)
    s = np.maximum(np.asarray(slope, dtype=float), 1e-4)
    h = (q * MANNING_N_ROAD / (width_m * np.sqrt(s))) ** 0.6
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.where(h > 0, q / (width_m * h), 0.0)
    return h, np.nan_to_num(v)


def gutter_flow(
    discharge_m3s: np.ndarray | float,
    slope: np.ndarray | float,
    gutters: int = GUTTERS_PER_STREET,
) -> tuple[np.ndarray, np.ndarray]:
    """Kerb depth and mean velocity of bypass flow along a crowned street.

    The discharge is shared by ``gutters`` kerbs; each carries a triangular section
    ``Q = (Ku / (n Sx)) S^0.5 d^(8/3)`` (area ``d^2 / (2 Sx)``). Returns ``(depth_m, velocity_ms)``.
    """
    q = np.maximum(np.asarray(discharge_m3s, dtype=float), 0.0) / gutters
    s = np.maximum(np.asarray(slope, dtype=float), 1e-4)
    d = (q * GUTTER_MANNING_N * GUTTER_CROSS_SLOPE / (GUTTER_KU_SI * np.sqrt(s))) ** 0.375
    area = d * d / (2.0 * GUTTER_CROSS_SLOPE)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.where(d > 0, q / area, 0.0)
    return d, np.nan_to_num(v)


def wheel_path_depth(kerb_depth_m: np.ndarray | float,
                     offset_m: float = WHEEL_PATH_OFFSET_M) -> np.ndarray:
    """Water depth at the nearside wheel track: ``max(0, d_kerb - Sx * offset)``.

    On a straight cross slope ``Sx`` the gutter-flow surface is level across the street, so the
    depth falls linearly from the kerb. The nearside wheel is the deeper of the two tracks.
    """
    d = np.asarray(kerb_depth_m, dtype=float)
    return np.maximum(d - GUTTER_CROSS_SLOPE * offset_m, 0.0)


def effective_geometry(link: HydroLink, dem_corrected: bool) -> tuple[float, float, float]:
    """Return ``(catchment_m2, pond_area_m2, side_slope)`` honouring the DEM correction switch.

    Without correction an inventoried underpass is invisible to the DEM and its water spreads over
    several DEM cells; links upstream of bridges receive extra inflow from the spurious dam.
    """
    catchment, area, slope = link.catchment_m2, link.pond_area_m2, link.side_slope
    if not dem_corrected:
        if link.kind == "underpass" and link.inventory_geometry:
            area = max(area, UNCORRECTED_POND_AREA_M2)
            slope = 0.0
        if link.dem_artifact == "bridge_dam":
            catchment *= BRIDGE_DAM_EXTRA_CATCHMENT
            area = min(area, UNCORRECTED_POND_AREA_M2)
    return catchment, area, slope


def runoff_volume_m3(q_mm: float, catchment_m2: float) -> float:
    return q_mm / 1000.0 * catchment_m2


def describe(link: HydroLink) -> str:
    """One-line description used in reports."""
    return (
        f"{link.link_id} [{link.kind}] A_c={link.catchment_m2:.0f} m2 CN={link.cn:.0f} "
        f"D={link.drain_capacity_m3s:.2f} m3/s A_p={link.pond_area_m2:.0f} m2"
        + (" pumped" if link.pumped else "")
    )

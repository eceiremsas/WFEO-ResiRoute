"""Monte Carlo uncertainty propagation with 5-minute storage routing (proposal, sections 4.2-4.3).

For every link and Monte Carlo sample the scenario's 5-minute rainfall profile (alternating-block
hyetograph; an observed total is spread with the same profile shape) is routed through the link:

* cumulative rain ``P_k`` per 5-minute step -> cumulative SCS-CN runoff ``Q(P_k)``; the step's
  runoff is the increment ``Q(P_k) - Q(P_{k-1})``;
* inflow ``Q_in,k = increment * A_catchment / dt``;
* storage ``S_k = max(0, S_{k-1} + (Q_in,k - D) dt)`` (level-pool routing against the drain or
  pump capacity ``D``);
* ponded depth ``h = g(max_k S_k)`` from the volume-depth relation of the low point;
* torrent links convey the peak 5-minute excess ``max_k Q_in,k - D`` as sheet flow (Manning);
* street links convey the same peak bypass flow along their kerbs (gutter flow); the depth
  reported is the depth at the nearside wheel track, not at the kerb face.

For every link and vehicle class the exceedance probability is

    P_exceed = (1/N) * sum_k 1[sample k exceeds the vehicle envelope]

i.e. ``P(exceed | scenario)``: conditional on the scenario, not a calibrated frequency.

Sampled uncertainties (``UNCERTAINTIES`` lists each with its basis; most are assumptions):

* rainfall: a city-wide lognormal factor (shared by all links of a sample) times a per-link
  lognormal factor (gauge-to-link representativeness);
* curve number, catchment area, pond plan area and side slope (sump geometry);
* drainage: a city-wide common-mode factor (one draw per sample: leaf-clogged inlets in autumn,
  surcharged trunk sewers, power supply to pumps) times per-link noise, and an inlet-blockage
  Bernoulli per link that halves the capacity.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from resiroute.core.vehicles import FLOW_HAZARD_FLOOR_M, VehicleClass
from resiroute.flood.defaults import apply_class_defaults
from resiroute.flood.hydrology import (
    HydroLink,
    adjust_cn_for_moisture,
    effective_geometry,
    gutter_flow,
    ponding_depth_m,
    sheet_flow,
    wheel_path_depth,
)
from resiroute.flood.rainfall import BLOCK_MIN
from resiroute.flood.scenarios import FloodScenario

DEFAULT_SAMPLES = 400
CHUNK_LINKS = 4096
ROUTING_BLOCK = 16384
"""Elements routed together inside :func:`route_storage` (keeps the buffers in cache)."""
"""Links routed per chunk (bounds memory; the random draws are made per chunk in link order)."""

RAIN_CITY_SIGMA_LN = 0.15
RAIN_LOCAL_SIGMA_LN = 0.15
CN_RANGE = (0.92, 1.08)
CATCHMENT_SIGMA_LN = 0.30
STORAGE_RANGE = (0.8, 1.2)
SIDE_SLOPE_RANGE = (0.5, 1.5)
DRAIN_CITY_RANGE = (0.6, 1.1)
DRAIN_LOCAL_RANGE = (0.8, 1.2)
INLET_BLOCKAGE_PROBABILITY = 0.2
INLET_BLOCKAGE_FACTOR = 0.5

UNCERTAINTIES: dict[str, dict[str, str]] = {
    "rain_city": {
        "distribution": f"lognormal, median 1, sigma_ln {RAIN_CITY_SIGMA_LN}, one draw per sample",
        "basis": "assumption: error of the scenario / zone rainfall (gauge catch, peak share); "
                 "same order as the 15 % match criterion of scenario selection"},
    "rain_local": {
        "distribution": f"lognormal, median 1, sigma_ln {RAIN_LOCAL_SIGMA_LN}, per link",
        "basis": "assumption: point-to-link representativeness of a zone gauge"},
    "curve_number": {
        "distribution": f"x U{CN_RANGE}, per link, then AMC adjustment",
        "basis": "assumption (unchanged from v1.2.0)"},
    "catchment": {
        "distribution": f"lognormal, median 1, sigma_ln {CATCHMENT_SIGMA_LN}, per link",
        "basis": "assumption: class-default catchments are not derived per link"},
    "pond_area": {
        "distribution": f"x U{STORAGE_RANGE}, per link", "basis": "assumption"},
    "side_slope": {
        "distribution": f"x U{SIDE_SLOPE_RANGE}, per link",
        "basis": "assumption: sump geometry not surveyed"},
    "drain_city": {
        "distribution": f"x U{DRAIN_CITY_RANGE}, one draw per sample (common mode)",
        "basis": "assumption: city-wide drain performance (autumn leaf litter, surcharged "
                 "trunk sewers, pump power)"},
    "drain_local": {
        "distribution": f"x U{DRAIN_LOCAL_RANGE}, per link", "basis": "assumption"},
    "inlet_blockage": {
        "distribution": f"Bernoulli p = {INLET_BLOCKAGE_PROBABILITY} per link, capacity x "
                        f"{INLET_BLOCKAGE_FACTOR} when blocked",
        "basis": "factor 0.5: the 50 % clogging design factor for sag inlets in the ODOT "
                 "Hydraulics Manual (2014), Appendix D, Table A "
                 "(https://www.oregon.gov/odot/hydraulics/Docs_Hydraulics_Manual/"
                 "Hydraulics-13-D.pdf); probability 0.2: assumption"},
}



def exceeds_envelope(vehicle: VehicleClass, depth_m: np.ndarray,
                     velocity_ms: np.ndarray) -> np.ndarray:
    """Boolean array: the water state exceeds ``vehicle``'s envelope (vectorised ``exceeds``).

    The single vectorised form of :meth:`VehicleClass.exceeds`, shared by the exceedance
    probability and by the per-draw expected coverage so the two cannot drift apart.
    """
    d, v = depth_m, velocity_ms
    flowing = (v > 0.0) & (d > 0.0)
    exceed = d > vehicle.still_depth_m
    flow_exceed = np.zeros_like(exceed)
    if vehicle.flow_dv_m2s is not None:
        flow_exceed |= d * v > vehicle.flow_dv_m2s
    if vehicle.flow_velocity_ms is not None:
        flow_exceed |= v > vehicle.flow_velocity_ms
    if vehicle.flow_depth_m is not None:
        flow_exceed |= d > max(vehicle.flow_depth_m, FLOW_HAZARD_FLOOR_M)
    return exceed | (flowing & flow_exceed)

@dataclass
class FloodSimulation:
    """Sampled water state per link.

    Attributes:
        link_ids: Link identifiers, aligned with the first axis of the arrays.
        depth_m: Array of shape (n_links, n_samples).
        velocity_ms: Array of shape (n_links, n_samples); zero for still water.
    """

    scenario_id: str
    link_ids: list[str]
    depth_m: np.ndarray
    velocity_ms: np.ndarray
    dem_corrected: bool = True

    def __post_init__(self) -> None:
        self._index = {lid: i for i, lid in enumerate(self.link_ids)}

    @property
    def n_samples(self) -> int:
        return self.depth_m.shape[1]

    def index(self, link_id: str) -> int:
        return self._index[link_id]

    def exceedance(self, vehicle: VehicleClass) -> np.ndarray:
        """Exceedance probability per link for ``vehicle`` (vectorised :meth:`VehicleClass.exceeds`).

        The flow-hazard floor of :mod:`resiroute.core.vehicles` is part of the rule.
        """
        return exceeds_envelope(vehicle, self.depth_m, self.velocity_ms).mean(axis=1)

    def depth_quantile(self, q: float) -> np.ndarray:
        return np.quantile(self.depth_m, q, axis=1)

    def link_summary(self, link_id: str) -> dict:
        i = self.index(link_id)
        d = self.depth_m[i]
        return {
            "depth_p10_m": float(np.quantile(d, 0.1)),
            "depth_p50_m": float(np.quantile(d, 0.5)),
            "depth_p90_m": float(np.quantile(d, 0.9)),
            "velocity_p50_ms": float(np.quantile(self.velocity_ms[i], 0.5)),
        }


def _profile_fractions(scenario: FloodScenario) -> np.ndarray:
    """Cumulative fraction of the storm total at the end of every 5-minute step."""
    blocks = np.asarray(scenario.hyetograph_mm(), dtype=float)
    total = blocks.sum()
    if total <= 0:
        return np.ones(len(blocks))
    return np.cumsum(blocks) / total


def route_storage(
    rain_total_mm: np.ndarray,
    cum_fraction: np.ndarray,
    cn: np.ndarray,
    catchment_m2: np.ndarray,
    drain_m3s: np.ndarray,
    dt_s: float = BLOCK_MIN * 60.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Level-pool routing of SCS-CN runoff against a constant outflow capacity.

    All array arguments broadcast together (e.g. links x samples). Returns ``(max_storage_m3,
    peak_inflow_m3s)``: the largest stored volume and the largest 5-minute inflow rate.

    The cumulative runoff uses the SCS-CN formula in the form ``Q = x^2 / (x + S)`` with
    ``x = max(P - 0.2 S, 0)`` (identical to ``(P - Ia)^2 / (P + 0.8 S)``), evaluated in place.
    """
    rain, cn_a, catch, drain = (np.ascontiguousarray(a, dtype=float).ravel() for a in
                                np.broadcast_arrays(rain_total_mm, cn, catchment_m2, drain_m3s))
    shape = np.broadcast_shapes(np.shape(rain_total_mm), np.shape(cn), np.shape(catchment_m2),
                                np.shape(drain_m3s))
    retention = 25400.0 / np.clip(cn_a, 1.0, 100.0) - 254.0
    ia = 0.2 * retention
    to_m3 = catch / 1000.0
    out_m3 = drain * dt_s
    max_storage = np.zeros(rain.size)
    max_increment = np.zeros(rain.size)
    # Cache-sized blocks: the time loop touches every buffer 36+ times.
    for lo in range(0, rain.size, ROUTING_BLOCK):
        b = slice(lo, min(rain.size, lo + ROUTING_BLOCK))
        r, s_ret, i_a, v_in, v_out = rain[b], retention[b], ia[b], to_m3[b], out_m3[b]
        storage = np.zeros(r.size)
        smax, inc_max = max_storage[b], max_increment[b]
        q_prev = np.zeros(r.size)
        x = np.empty(r.size)
        q = np.empty(r.size)
        x2 = np.empty(r.size)
        for frac in cum_fraction:
            np.multiply(r, frac, out=x)
            x -= i_a
            np.maximum(x, 0.0, out=x)
            np.add(x, s_ret, out=q)
            np.square(x, out=x2)
            np.divide(x2, q, out=q, where=q > 0)  # cumulative runoff (mm)
            np.subtract(q, q_prev, out=x)  # step runoff (mm)
            q_prev, q = q, q_prev
            np.maximum(inc_max, x, out=inc_max)
            x *= v_in
            x -= v_out
            storage += x
            np.maximum(storage, 0.0, out=storage)
            np.maximum(smax, storage, out=smax)
    return (max_storage.reshape(shape),
            (max_increment * to_m3 / dt_s).reshape(shape))


def simulate_depths(
    links: Sequence[HydroLink],
    scenario: FloodScenario,
    n_samples: int = DEFAULT_SAMPLES,
    seed: int = 2027,
    dem_corrected: bool = True,
    rainfall_override_mm: dict[str, float] | None = None,
    correct_class_defaults: bool = True,
) -> FloodSimulation:
    """Sample water depths and velocities for every link under ``scenario``.

    Args:
        links: Hydrological link attributes.
        scenario: Scenario from the library; its 5-minute hyetograph sets the temporal profile.
        n_samples: Number of Monte Carlo draws.
        seed: Random seed (results are reproducible).
        dem_corrected: Apply OSM tunnel/bridge DEM correction (validation test C switches it off).
        rainfall_override_mm: Observed rainfall per district over the scenario duration; replaces
            the scenario depth where given and is spread with the scenario's profile shape.
        correct_class_defaults: Replace the frozen network-build sag/street defaults by the
            corrected ones (:mod:`resiroute.flood.defaults`); ``False`` only for comparisons.
    """
    if correct_class_defaults:
        links = [apply_class_defaults(link) for link in links]
    n = len(links)
    if n == 0:
        empty = np.zeros((0, n_samples))
        return FloodSimulation(scenario.scenario_id, [], empty, empty.copy(), dem_corrected)
    rng = np.random.default_rng(seed)

    geometry = np.array([effective_geometry(link, dem_corrected) for link in links])
    catchment, pond_area, side_slope = geometry[:, 0], geometry[:, 1], geometry[:, 2]
    cn = np.array([link.cn for link in links])
    drain = np.array([link.drain_capacity_m3s for link in links])
    if scenario.pumps_failed:
        drain = np.where([link.pumped for link in links], 0.0, drain)
    torrent = np.array([link.kind == "torrent" for link in links])
    street = np.array([link.kind == "street" for link in links])
    slope = np.array([link.slope for link in links])
    override = rainfall_override_mm or {}
    rain = np.array([override.get(link.district, scenario.depth_for_district_mm(link.district))
                     for link in links])
    cum_fraction = _profile_fractions(scenario)

    # Common-mode draws: one per sample, shared by every link.
    rain_city = rng.lognormal(0.0, RAIN_CITY_SIGMA_LN, n_samples)
    drain_city = rng.uniform(*DRAIN_CITY_RANGE, n_samples)

    depth = np.empty((n, n_samples))
    velocity = np.zeros((n, n_samples))
    for lo in range(0, n, CHUNK_LINKS):
        sl = slice(lo, min(n, lo + CHUNK_LINKS))
        shape = (sl.stop - sl.start, n_samples)
        rain_s = rain[sl, None] * rain_city * rng.lognormal(0.0, RAIN_LOCAL_SIGMA_LN, shape)
        cn_s = adjust_cn_for_moisture(cn[sl, None] * rng.uniform(*CN_RANGE, shape),
                                      scenario.soil)
        cn_s = np.clip(cn_s, 30.0, 99.0)
        catch_s = catchment[sl, None] * rng.lognormal(0.0, CATCHMENT_SIGMA_LN, shape)
        blocked = rng.random(shape) < INLET_BLOCKAGE_PROBABILITY
        drain_s = (drain[sl, None] * drain_city * rng.uniform(*DRAIN_LOCAL_RANGE, shape)
                   * np.where(blocked, INLET_BLOCKAGE_FACTOR, 1.0))
        area_s = pond_area[sl, None] * rng.uniform(*STORAGE_RANGE, shape)
        side_s = side_slope[sl, None] * rng.uniform(*SIDE_SLOPE_RANGE, shape)

        max_storage, peak_inflow = route_storage(rain_s, cum_fraction, cn_s, catch_s, drain_s)
        pond_depth = ponding_depth_m(max_storage, area_s, side_s)
        bypass = np.maximum(peak_inflow - drain_s, 0.0)
        flow_depth, flow_velocity = sheet_flow(bypass, slope[sl, None])
        kerb_depth, kerb_velocity = gutter_flow(bypass, slope[sl, None])
        is_torrent, is_street = torrent[sl, None], street[sl, None]
        flow_depth = np.where(is_street, wheel_path_depth(kerb_depth), flow_depth)
        flow_velocity = np.where(is_street, kerb_velocity, flow_velocity)
        conveys = is_torrent | is_street
        depth[sl] = np.where(conveys, flow_depth, pond_depth)
        velocity[sl] = np.where(conveys & (flow_depth > 0.0), flow_velocity, 0.0)
    return FloodSimulation(
        scenario_id=scenario.scenario_id,
        link_ids=[link.link_id for link in links],
        depth_m=depth,
        velocity_ms=velocity,
        dem_corrected=dem_corrected,
    )

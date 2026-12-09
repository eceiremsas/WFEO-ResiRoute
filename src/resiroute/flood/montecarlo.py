"""Monte Carlo uncertainty propagation (proposal, section 4.3).

Curve number, drainage capacity and low-point storage are sampled within plausible ranges. For
every link and vehicle class the exceedance probability is

    P_exceed = (1/N) * sum_k 1[h_k > h_threshold(vehicle)]
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from resiroute.core.vehicles import FLOW_HAZARD_FLOOR_M, VehicleClass
from resiroute.flood.hydrology import (
    PEAK_TO_MEAN_RUNOFF,
    HydroLink,
    adjust_cn_for_moisture,
    effective_geometry,
    ponding_depth_m,
    scs_cn_runoff_mm,
    sheet_flow,
)
from resiroute.flood.scenarios import FloodScenario

DEFAULT_SAMPLES = 400
CN_RANGE = (0.92, 1.08)
DRAIN_RANGE = (0.5, 1.2)
STORAGE_RANGE = (0.8, 1.2)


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
        d, v = self.depth_m, self.velocity_ms
        flowing = (v > 0.0) & (d > 0.0)
        exceed = d > vehicle.still_depth_m
        flow_exceed = np.zeros_like(exceed)
        if vehicle.flow_dv_m2s is not None:
            flow_exceed |= d * v > vehicle.flow_dv_m2s
        if vehicle.flow_velocity_ms is not None:
            flow_exceed |= v > vehicle.flow_velocity_ms
        if vehicle.flow_depth_m is not None:
            flow_exceed |= d > max(vehicle.flow_depth_m, FLOW_HAZARD_FLOOR_M)
        exceed |= flowing & flow_exceed
        return exceed.mean(axis=1)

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


def simulate_depths(
    links: Sequence[HydroLink],
    scenario: FloodScenario,
    n_samples: int = DEFAULT_SAMPLES,
    seed: int = 2027,
    dem_corrected: bool = True,
    rainfall_override_mm: dict[str, float] | None = None,
) -> FloodSimulation:
    """Sample water depths and velocities for every link under ``scenario``.

    Args:
        links: Hydrological link attributes.
        scenario: Scenario from the library.
        n_samples: Number of Monte Carlo draws.
        seed: Random seed (results are reproducible).
        dem_corrected: Apply OSM tunnel/bridge DEM correction (validation test C switches it off).
        rainfall_override_mm: Observed rainfall per district; replaces the scenario depth where
            given (used for replaying observed events).
    """
    n = len(links)
    if n == 0:
        empty = np.zeros((0, n_samples))
        return FloodSimulation(scenario.scenario_id, [], empty, empty.copy(), dem_corrected)
    rng = np.random.default_rng(seed)

    geometry = np.array([effective_geometry(link, dem_corrected) for link in links])
    catchment, pond_area, side_slope = geometry[:, 0], geometry[:, 1], geometry[:, 2]
    cn = np.array([link.cn for link in links])
    drain = np.array([link.drain_capacity_m3s for link in links])
    pumped = np.array([link.pumped for link in links])
    torrent = np.array([link.kind == "torrent" for link in links])
    slope = np.array([link.slope for link in links])

    override = rainfall_override_mm or {}
    rain = np.array(
        [
            override.get(link.district, scenario.depth_for_district_mm(link.district))
            for link in links
        ]
    )

    shape = (n, n_samples)
    cn_s = adjust_cn_for_moisture(cn[:, None] * rng.uniform(*CN_RANGE, shape), scenario.soil)
    cn_s = np.clip(cn_s, 30.0, 99.0)
    q_mm = scs_cn_runoff_mm(rain[:, None], cn_s)

    drain_s = drain[:, None] * rng.uniform(*DRAIN_RANGE, shape)
    if scenario.pumps_failed:
        drain_s = np.where(pumped[:, None], 0.0, drain_s)
    duration_s = scenario.duration_min * 60.0

    runoff_m3 = q_mm / 1000.0 * catchment[:, None]
    v_in = runoff_m3 - drain_s * duration_s
    area_s = pond_area[:, None] * rng.uniform(*STORAGE_RANGE, shape)
    pond_depth = ponding_depth_m(np.maximum(v_in, 0.0), area_s, side_slope[:, None])

    peak_excess = np.maximum(runoff_m3 / duration_s * PEAK_TO_MEAN_RUNOFF - drain_s, 0.0)
    flow_depth, flow_velocity = sheet_flow(peak_excess, slope[:, None])

    depth = np.where(torrent[:, None], flow_depth, pond_depth)
    velocity = np.where(torrent[:, None] & (flow_depth > 0.0), flow_velocity, 0.0)
    return FloodSimulation(
        scenario_id=scenario.scenario_id,
        link_ids=[link.link_id for link in links],
        depth_m=depth,
        velocity_ms=velocity,
        dem_corrected=dem_corrected,
    )

"""Flood model: design rainfall, SCS-CN runoff, ponding and Monte Carlo uncertainty."""

from resiroute.flood.hydrology import HydroLink, ponding_depth_m, scs_cn_runoff_mm
from resiroute.flood.montecarlo import FloodSimulation, simulate_depths
from resiroute.flood.rainfall import design_depth_mm, design_intensity_mm_h, hyetograph
from resiroute.flood.scenarios import FloodScenario, ScenarioLibrary, SpatialPattern
from resiroute.flood.selection import (
    OperatingMode,
    SelectionResult,
    determine_mode,
    select_scenario,
)

__all__ = [
    "FloodScenario",
    "FloodSimulation",
    "HydroLink",
    "OperatingMode",
    "ScenarioLibrary",
    "SelectionResult",
    "SpatialPattern",
    "design_depth_mm",
    "design_intensity_mm_h",
    "determine_mode",
    "hyetograph",
    "ponding_depth_m",
    "scs_cn_runoff_mm",
    "select_scenario",
    "simulate_depths",
]

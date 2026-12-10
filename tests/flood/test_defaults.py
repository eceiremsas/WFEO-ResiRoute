import dataclasses

import numpy as np
import pytest

from resiroute.flood.defaults import (
    FROZEN_CLASS_DEFAULTS,
    apply_class_defaults,
    corrected_defaults,
    has_frozen_defaults,
    inlet_capacity_m3s,
)
from resiroute.flood.hydrology import HydroLink
from resiroute.flood.montecarlo import simulate_depths
from resiroute.flood.rainfall import design_intensity_mm_h
from resiroute.flood.scenarios import ScenarioLibrary


def _frozen(kind: str) -> HydroLink:
    return HydroLink("x", "A", kind, slope=0.01, **FROZEN_CLASS_DEFAULTS[kind])


def test_frozen_defaults_match_the_build_script_values():
    """The values the shards carry (metadata.json 'sag attributes', 'street attributes')."""
    assert FROZEN_CLASS_DEFAULTS["sag"]["drain_capacity_m3s"] == 0.18
    assert FROZEN_CLASS_DEFAULTS["sag"]["pond_area_m2"] == 3300.0
    assert FROZEN_CLASS_DEFAULTS["street"]["pond_area_m2"] == 15000.0


def test_inlet_capacity_is_per_area():
    i = design_intensity_mm_h(2, 10)
    assert inlet_capacity_m3s(5000.0, "street") == pytest.approx(0.9 * i / 3.6e6 * 5000.0)
    assert inlet_capacity_m3s(10000.0, "street") == pytest.approx(
        2 * inlet_capacity_m3s(5000.0, "street"))
    assert inlet_capacity_m3s(1000.0, "sag") > inlet_capacity_m3s(1000.0, "street")


def test_only_links_with_the_frozen_defaults_are_corrected():
    sag = _frozen("sag")
    fixed = apply_class_defaults(sag)
    assert has_frozen_defaults(sag) and not has_frozen_defaults(fixed)
    assert fixed.pond_area_m2 == 120.0 and fixed.side_slope == 800.0
    assert fixed.drain_capacity_m3s == corrected_defaults("sag")["drain_capacity_m3s"]
    measured = dataclasses.replace(sag, catchment_m2=12345.0)
    assert apply_class_defaults(measured) is measured
    bridge_dam = dataclasses.replace(_frozen("street"), drain_capacity_m3s=0.08)
    assert apply_class_defaults(bridge_dam) is bridge_dam
    under = HydroLink("u", "A", "underpass", 20000, 92, 0.15, 1200, pumped=True)
    assert apply_class_defaults(under) is under


def test_default_sags_and_streets_can_hold_water():
    """Jury A3: with the frozen defaults neither class could exceed a vehicle limit."""
    s = ScenarioLibrary().find(100, 180, "uniform", "working", "wet")
    links = [_frozen("sag"), dataclasses.replace(_frozen("street"), link_id="y")]
    new = simulate_depths(links, s, n_samples=200, seed=1)
    old = simulate_depths(links, s, n_samples=200, seed=1, correct_class_defaults=False)
    assert np.median(new.depth_m[0]) > 0.3 > np.quantile(old.depth_m[0], 0.9)
    assert np.median(new.depth_m[1]) > np.median(old.depth_m[1])

import numpy as np
import pytest

from resiroute.flood.hydrology import (
    HydroLink,
    adjust_cn_for_moisture,
    effective_geometry,
    manning_velocity_ms,
    ponding_depth_m,
    scs_cn_runoff_mm,
)
from resiroute.flood.rainfall import IDFCurve, design_depth_mm, hyetograph


def test_scs_cn_matches_textbook_formula():
    # CN=80 -> S = 63.5 mm, Ia = 12.7 mm; P = 50 mm -> Q = 37.3^2 / 100.8
    q = scs_cn_runoff_mm(50.0, 80.0)
    assert float(q) == pytest.approx(37.3**2 / 100.8, rel=1e-6)


def test_scs_cn_zero_below_initial_abstraction():
    assert float(scs_cn_runoff_mm(10.0, 80.0)) == 0.0


def test_scs_cn_runoff_never_exceeds_rainfall():
    p = np.linspace(0, 300, 31)
    for cn in (40, 70, 90, 99):
        q = scs_cn_runoff_mm(p, cn)
        assert np.all(q <= p + 1e-9)
        assert np.all(np.diff(q) >= -1e-12)


def test_moisture_adjustment_direction():
    assert float(adjust_cn_for_moisture(75, "wet")) > 75
    assert float(adjust_cn_for_moisture(75, "dry")) < 75
    with pytest.raises(ValueError):
        adjust_cn_for_moisture(75, "soggy")


def test_ponding_depth_linear_and_quadratic():
    assert float(ponding_depth_m(500.0, 1000.0, 0.0)) == pytest.approx(0.5)
    h = float(ponding_depth_m(500.0, 1000.0, 400.0))
    assert 1000 * h + 400 * h * h / 2 == pytest.approx(500.0)
    assert h < 0.5
    assert float(ponding_depth_m(-5.0, 1000.0, 0.0)) == 0.0


def test_manning_velocity_increases_with_depth_and_slope():
    assert manning_velocity_ms(0.2, 0.05) > manning_velocity_ms(0.1, 0.05)
    assert manning_velocity_ms(0.2, 0.08) > manning_velocity_ms(0.2, 0.02)


def _underpass(**kw):
    base = dict(
        link_id="u1",
        district="A",
        kind="underpass",
        catchment_m2=20000,
        cn=92,
        drain_capacity_m3s=0.15,
        pond_area_m2=1200,
        pumped=True,
        inventory_geometry=True,
    )
    base.update(kw)
    return HydroLink(**base)


def test_dem_correction_switch_spreads_underpass_water():
    link = _underpass()
    _, area_ok, _ = effective_geometry(link, dem_corrected=True)
    _, area_raw, _ = effective_geometry(link, dem_corrected=False)
    assert area_raw > area_ok


def test_dem_bridge_dam_artifact_adds_catchment():
    link = _underpass(kind="sag", dem_artifact="bridge_dam", inventory_geometry=False)
    c_ok, _, _ = effective_geometry(link, True)
    c_raw, _, _ = effective_geometry(link, False)
    assert c_raw == pytest.approx(3 * c_ok)


def test_hydrolink_validation():
    with pytest.raises(ValueError):
        _underpass(kind="lake")
    with pytest.raises(ValueError):
        _underpass(cn=120)
    with pytest.raises(ValueError):
        _underpass(pond_area_m2=0)


def test_idf_monotonic():
    assert design_depth_mm(100, 60) > design_depth_mm(2, 60)
    assert design_depth_mm(10, 180) > design_depth_mm(10, 30)
    with pytest.raises(ValueError):
        IDFCurve().intensity_mm_h(0, 60)


def test_hyetograph_conserves_depth_and_peaks_in_centre():
    blocks = hyetograph(25, 60)
    assert len(blocks) == 12
    assert blocks.sum() == pytest.approx(design_depth_mm(25, 60))
    assert int(np.argmax(blocks)) == 5
    with pytest.raises(ValueError):
        hyetograph(25, 62)


def test_gutter_flow_matches_the_odot_equation():
    """Kerb depth of a 0.1 m3/s gutter on a 1 % grade (ODOT Appendix D, n 0.016, Sx 0.02)."""
    from resiroute.flood.hydrology import gutter_flow

    d, v = gutter_flow(0.2, 0.01)  # two gutters, 0.1 m3/s each
    q_check = 0.377 / (0.016 * 0.02) * 0.01**0.5 * float(d) ** (8 / 3)
    assert q_check == pytest.approx(0.1, rel=1e-3)
    assert 0.05 < float(d) < 0.15 and float(v) > 0
    deeper, _ = gutter_flow(0.2, 0.001)
    assert float(deeper) > float(d)
    assert float(gutter_flow(0.0, 0.01)[0]) == 0.0


def test_streets_convey_bypass_flow_along_the_kerb():
    from resiroute.flood.montecarlo import simulate_depths
    from resiroute.flood.scenarios import ScenarioLibrary

    street = HydroLink("s", "A", "street", 5000, 90, 0.02, 15000, slope=0.01)
    sim = simulate_depths([street], ScenarioLibrary().find(50, 60, "uniform", "working", "wet"),
                          n_samples=100, seed=1)
    assert sim.depth_m.max() > 0.02 and sim.velocity_ms.max() > 0


def test_wheel_path_depth_is_kerb_depth_less_the_cross_slope_drop():
    from resiroute.flood.hydrology import GUTTER_CROSS_SLOPE, WHEEL_PATH_OFFSET_M, wheel_path_depth

    drop = GUTTER_CROSS_SLOPE * WHEEL_PATH_OFFSET_M
    assert float(wheel_path_depth(0.12)) == pytest.approx(0.12 - drop)
    assert float(wheel_path_depth(drop / 2)) == 0.0

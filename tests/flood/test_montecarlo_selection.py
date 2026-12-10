import numpy as np
import pytest

from resiroute.core.vehicles import get_vehicle
from resiroute.flood.hydrology import HydroLink
from resiroute.flood.montecarlo import simulate_depths
from resiroute.flood.scenarios import ScenarioLibrary, SpatialPattern
from resiroute.flood.selection import (
    OperatingMode,
    determine_mode,
    select_scenario,
    select_scenario_by_duration,
)

NORTH = SpatialPattern("north", "Northern convective cell", {"A": 1.5, "B": 0.5})
LIB = ScenarioLibrary(patterns=[SpatialPattern("uniform", "Uniform"), NORTH])


def _links():
    return [
        HydroLink("u1", "A", "underpass", 20000, 92, 0.15, 1200, pumped=True,
                  inventory_geometry=True),
        HydroLink("s1", "A", "street", 5000, 85, 0.3, 20000),
        HydroLink("t1", "B", "torrent", 40000, 80, 0.05, 3000, slope=0.06),
    ]


def test_library_is_full_factorial():
    assert len(LIB) == 8 * 3 * 2 * 2 * 2
    s = LIB.find(500, 60, "north", "pump_failure", "wet")
    assert s.scenario_id in LIB
    assert LIB.next_higher(LIB.find(50, 60, "north", "working", "wet")).return_period_years == 100
    with pytest.warns(UserWarning, match="capped"):
        assert LIB.next_higher(s) is s


def test_library_holds_the_october_beykoz_peak():
    """102.4 mm in 3 h (Beykoz, preregistered peak rule) is inside the library, not capped."""
    assert not ScenarioLibrary().exceeds_library(102.4, 180)
    assert ScenarioLibrary(return_periods=(2, 5, 10, 25, 50, 100)).exceeds_library(102.4, 180)


def test_selection_warns_when_the_observation_exceeds_the_library():
    lib = ScenarioLibrary(return_periods=(2, 5, 10, 25, 50, 100))
    sel = select_scenario(lib, {"A": 102.4, "B": 95.0}, duration_min=180)
    assert sel.capped and sel.selected.return_period_years == 100
    assert any("exceeds the top of the library" in r for r in sel.reasons)
    assert sel.to_dict()["capped"]
    ok = select_scenario(ScenarioLibrary(), {"A": 60.0, "B": 55.0}, duration_min=180)
    assert not ok.capped


def test_simulation_is_reproducible_and_shaped():
    s = LIB.find(50, 60, "uniform", "working", "wet")
    a = simulate_depths(_links(), s, n_samples=200, seed=1)
    b = simulate_depths(_links(), s, n_samples=200, seed=1)
    assert a.depth_m.shape == (3, 200)
    np.testing.assert_array_equal(a.depth_m, b.depth_m)


def test_pump_failure_raises_underpass_depth():
    ok = simulate_depths(_links(), LIB.find(25, 60, "uniform", "working", "wet"), seed=3)
    fail = simulate_depths(_links(), LIB.find(25, 60, "uniform", "pump_failure", "wet"), seed=3)
    i = ok.index("u1")
    assert fail.depth_m[i].mean() > ok.depth_m[i].mean()


def test_exceedance_is_vehicle_specific():
    sim = simulate_depths(_links(), LIB.find(25, 60, "uniform", "working", "wet"), seed=5)
    i = sim.index("u1")
    p_amb = sim.exceedance(get_vehicle("ambulance_2x4"))[i]
    p_suv = sim.exceedance(get_vehicle("large_suv"))[i]
    p_fire = sim.exceedance(get_vehicle("fire_high_water"))[i]
    assert p_amb >= p_suv >= p_fire
    assert p_amb > p_suv


def test_torrent_links_carry_velocity():
    sim = simulate_depths(_links(), LIB.find(100, 60, "uniform", "working", "wet"), seed=5)
    assert sim.velocity_ms[sim.index("t1")].max() > 0
    assert sim.velocity_ms[sim.index("u1")].max() == 0
    # Flowing water deeper than the flow-hazard floor closes the 2x4 ambulance; thinner sheet
    # flow is judged against the still-water and ARR limits only.
    t = sim.index("t1")
    amb = get_vehicle("ambulance_2x4")
    d, v = sim.depth_m[t], sim.velocity_ms[t]
    expected = [amb.exceeds(float(a), float(b)) for a, b in zip(d, v, strict=True)]
    assert sim.exceedance(amb)[t] == pytest.approx(np.mean(expected))


def test_rainfall_override_replays_observed_event():
    s = LIB.find(2, 60, "uniform", "working", "wet")
    dry = simulate_depths(_links(), s, rainfall_override_mm={"A": 0.0, "B": 0.0})
    assert dry.depth_m.max() == 0.0


def test_mode_determination_priority():
    assert determine_mode().mode is OperatingMode.NORMAL
    assert determine_mode(ensemble_exceedance_probability=0.4).mode is OperatingMode.PREPAREDNESS
    assert determine_mode(warning_level="orange").mode is OperatingMode.PREPAREDNESS
    watch = determine_mode(lightning_density={"A": 12, "B": 1}, lightning_baseline={"A": 2, "B": 1})
    assert watch.mode is OperatingMode.WATCH and watch.flagged_districts == ["A"]
    assert determine_mode(observed_rainfall_available=True).mode is OperatingMode.APPLY
    assert determine_mode(post_event_imagery_available=True).mode is OperatingMode.RECOVERY


def test_selection_matches_pattern_and_steps_up_when_uncertain():
    target = LIB.find(25, 60, "north", "working", "wet")
    observed = {d: target.depth_for_district_mm(d) for d in ("A", "B")}
    exact = select_scenario(LIB, observed, duration_min=60)
    assert exact.matched is target
    assert exact.selected is target
    assert not exact.stepped_up

    unsure = select_scenario(LIB, observed, duration_min=60, uncertain=True)
    assert unsure.selected.return_period_years == 50
    assert unsure.stepped_up


def test_selection_rejects_empty_observation():
    with pytest.raises(ValueError):
        select_scenario(LIB, {})


def test_long_duration_library_uses_existing_parameters():
    """Contract C7: 6-24 h events without changing engine constants."""
    import re

    from resiroute.flood import rainfall

    constants = (rainfall.DURATIONS_MIN, rainfall.RETURN_PERIODS_YEARS, rainfall.BLOCK_MIN)
    lib = ScenarioLibrary(durations=(180, 360, 720, 1440), patterns=LIB.patterns.values())
    assert (rainfall.DURATIONS_MIN, rainfall.RETURN_PERIODS_YEARS, rainfall.BLOCK_MIN) == constants
    assert lib.durations == (180, 360, 720, 1440)
    assert len(lib) == 8 * 4 * 2 * 2 * 2
    assert all(re.fullmatch(r"T\d{3}-D\d{3,4}-.+", s.scenario_id) for s in lib)
    day = lib.find(100, 1440, "north", "working", "wet")
    assert day.scenario_id == "T100-D1440-north-working-wet"
    assert lib.get(day.scenario_id) is day
    assert lib.next_higher(lib.find(50, 720, "uniform", "working", "wet")).scenario_id == \
        "T100-D720-uniform-working-wet"
    # Longer storms hold more water; the hyetograph conserves the design depth.
    depths = [lib.find(10, d, "uniform", "working", "wet").design_depth_mm
              for d in lib.durations]
    assert depths == sorted(depths)
    assert day.hyetograph_mm().sum() == pytest.approx(day.design_depth_mm)
    sim = simulate_depths(_links(), day, n_samples=20, seed=1)
    assert np.isfinite(sim.depth_m).all()
    sel = select_scenario(lib, {"A": 300.0, "B": 120.0}, duration_min=1440)
    assert sel.selected.duration_min == 1440
    with pytest.raises(ValueError):
        ScenarioLibrary(durations=(1442,))


def test_storage_routing_reproduces_the_hand_calculation():
    """Underpass defaults routed through the T010-D180 profile (jury report A2 table)."""
    from resiroute.flood.hydrology import adjust_cn_for_moisture, ponding_depth_m
    from resiroute.flood.montecarlo import _profile_fractions, route_storage

    s = LIB.find(10, 180, "uniform", "working", "wet")
    cn = float(np.clip(adjust_cn_for_moisture(92, "wet"), 30, 99))
    depths = []
    for p in (40.0, 57.2, 78.3, 102.4):
        smax, _ = route_storage(np.array(p), _profile_fractions(s), np.array(cn),
                                np.array(20000.0), np.array(0.15))
        depths.append(float(ponding_depth_m(smax, 1200.0, 0.0)))
    assert depths == pytest.approx([0.10, 0.23, 0.43, 0.69], abs=0.005)


def test_routing_peak_exceeds_the_whole_storm_balance():
    """The peak storage is never below the lumped storm-total balance."""
    from resiroute.flood.hydrology import scs_cn_runoff_mm
    from resiroute.flood.montecarlo import _profile_fractions, route_storage

    s = LIB.find(10, 180, "uniform", "working", "wet")
    for p, d in ((60.0, 0.05), (100.0, 0.15), (150.0, 0.3)):
        smax, qpk = route_storage(np.array(p), _profile_fractions(s), np.array(95.0),
                                  np.array(20000.0), np.array(d))
        lumped = max(0.0, float(scs_cn_runoff_mm(p, 95.0)) / 1000 * 20000 - d * 180 * 60)
        assert float(smax) >= lumped - 1e-6
        assert float(qpk) > float(scs_cn_runoff_mm(p, 95.0)) / 1000 * 20000 / (180 * 60)


def test_override_is_spread_with_the_profile_shape():
    """An observed total over the scenario duration is routed like the design storm."""
    s = LIB.find(10, 60, "uniform", "working", "wet")
    design = simulate_depths(_links(), s, n_samples=100, seed=2)
    same = simulate_depths(_links(), s, n_samples=100, seed=2,
                           rainfall_override_mm={"A": s.design_depth_mm, "B": s.design_depth_mm})
    np.testing.assert_allclose(design.depth_m, same.depth_m)


def test_drain_performance_has_a_city_wide_common_mode():
    """Underpass depths of two identical, distant links are correlated across samples."""
    links = [HydroLink(f"u{i}", "A", "underpass", 20000, 92, 0.15, 1200, pumped=True)
             for i in range(2)]
    sim = simulate_depths(links, LIB.find(10, 60, "uniform", "working", "wet"), n_samples=800,
                          seed=4)
    assert np.corrcoef(sim.depth_m)[0, 1] > 0.2


def test_selection_reports_the_duration_and_the_district_table():
    lib = ScenarioLibrary()
    sel = select_scenario(lib, {"A": 60.0, "B": 55.0}, duration_min=180).to_dict()
    assert sel["method"] == "spatial_rmse" and sel["duration_min"] == 180
    assert [r["district"] for r in sel["districts"]] == ["A", "B"]
    row = sel["districts"][0]
    assert row["observed_mm"] == 60.0 and row["matched_mm"] > 0 and row["selected_mm"] > 0


def test_a_short_burst_is_matched_on_its_own_duration():
    lib = ScenarioLibrary()
    # 43 mm in 30 minutes is a rare burst; as a 3-hour total it is an ordinary storm.
    three_hour = select_scenario(lib, {"A": 43.0}, duration_min=180)
    burst = select_scenario_by_duration(lib, {30: {"A": 43.0}, 180: {"A": 43.0}})
    assert burst.duration_min == 30
    assert burst.selected.return_period_years > three_hour.selected.return_period_years
    assert any("Most severe" in r for r in burst.reasons)
    with pytest.raises(ValueError):
        select_scenario_by_duration(lib, {})


def test_live_selection_states_its_duration():
    from resiroute.service import LIVE_DURATION_MIN, ResiRouteService

    svc = ResiRouteService(n_samples=20)
    assert svc.live_selection()["duration_min"] == LIVE_DURATION_MIN == 180
    obs = {"Beykoz": 40.0, "Çekmeköy": 30.0, "Ümraniye": 25.0, "Üsküdar": 20.0}
    assert svc.live_selection(obs, duration_min=60)["duration_min"] == 60
    multi = svc.live_selection(observed_by_duration={30: obs, 180: obs})
    assert multi["duration_min"] == 30

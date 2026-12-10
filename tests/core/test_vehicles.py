import pytest

from resiroute.core.vehicles import (
    EMERGENCY_VEHICLES,
    FLOW_HAZARD_FLOOR_M,
    VEHICLE_CLASSES,
    get_vehicle,
)


def test_distinctive_finding_same_road_open_for_suv_closed_for_ambulance():
    """Proposal headline: 0.20 m ambulance limit vs 0.50 m large SUV limit."""
    depth = 0.30
    assert get_vehicle("ambulance_2x4").exceeds(depth)
    assert not get_vehicle("large_suv").exceeds(depth)


@pytest.mark.parametrize(
    ("key", "still"),
    [
        ("car", 0.30),
        ("large_car", 0.40),
        ("large_suv", 0.50),
        ("ambulance_2x4", 0.20),
        ("ambulance_4x4", 0.61),
        ("fire_high_water", 0.76),
    ],
)
def test_still_water_thresholds_match_proposal(key, still):
    v = get_vehicle(key)
    assert v.still_depth_m == pytest.approx(still)
    assert not v.exceeds(still)
    assert v.exceeds(still + 0.001)


def test_flowing_water_closes_2x4_ambulance_above_the_flow_hazard_floor():
    amb = get_vehicle("ambulance_2x4")
    assert amb.exceeds(FLOW_HAZARD_FLOOR_M + 0.01, velocity_ms=0.5)
    # Thin sheet flow below the floor is judged against the still-water and ARR limits only.
    assert not amb.exceeds(0.05, velocity_ms=0.5)
    assert amb.exceeds(0.05, velocity_ms=3.5)  # ARR limiting velocity


@pytest.mark.parametrize(("key", "dv"), [("car", 0.30), ("large_car", 0.45), ("large_suv", 0.60)])
def test_arr_envelope_still_depth_dv_and_velocity_limit(key, dv):
    """ARR P10: d <= d_still, d*v <= DV and v <= 3.0 m/s; no separate flow-depth rule."""
    v = get_vehicle(key)
    assert v.flow_depth_m is None and v.flow_velocity_ms == 3.0 and v.flow_dv_m2s == dv
    high_velocity_depth = dv / 3.0  # the tabulated "high-velocity flow depth"
    assert not v.exceeds(high_velocity_depth - 0.01, velocity_ms=2.99)
    assert v.exceeds(high_velocity_depth + 0.01, velocity_ms=3.0)  # d*v > DV
    assert v.exceeds(0.02, velocity_ms=3.1)  # velocity limit at low depth
    # Deeper than the old 0.10/0.15/0.20 m rule but slow: passable under ARR.
    assert not v.exceeds(high_velocity_depth + 0.05, velocity_ms=0.2)


def test_car_depth_velocity_product():
    car = get_vehicle("car")
    assert not car.exceeds(0.10, velocity_ms=2.9)  # d*v = 0.29
    assert car.exceeds(0.11, velocity_ms=2.9)  # d*v = 0.32


def test_stability_and_wading_limits_are_separate():
    amb = get_vehicle("ambulance_2x4")
    assert amb.wading_depth_m == 0.20 and amb.stability_depth_m == 0.40
    assert amb.still_depth_m == 0.20
    assert "stall" in amb.failure_modes["wading_depth_m"]
    assert "floating" in amb.failure_modes["stability_depth_m"]
    car = get_vehicle("car")
    assert car.wading_depth_m is None and "wading_depth_m" not in car.failure_modes


def test_unsourced_limits_are_labelled_assumptions():
    for key in ("ambulance_4x4", "fire_high_water", "bus", "pedestrian"):
        assert get_vehicle(key).assumption
    for key in ("car", "large_car", "large_suv"):
        assert not get_vehicle(key).assumption and "Shand" in get_vehicle(key).source


def test_fire_vehicle_flow_limit_uses_conservative_arr_envelope():
    fire = get_vehicle("fire_high_water")
    assert not fire.exceeds(0.76, velocity_ms=0.75)  # d*v = 0.57
    assert fire.exceeds(0.76, velocity_ms=0.80)  # d*v = 0.61 > 0.60
    assert not fire.exceeds(0.10, velocity_ms=2.0)  # shallow fast flow is passable
    assert fire.exceeds(0.10, velocity_ms=3.2)  # ARR limiting velocity
    assert fire.assumption


def test_dry_link_never_exceeds():
    for v in VEHICLE_CLASSES.values():
        assert not v.exceeds(0.0)


def test_emergency_vehicles_listed():
    assert set(EMERGENCY_VEHICLES) == {"ambulance_2x4", "ambulance_4x4", "fire_high_water"}


def test_unknown_vehicle_raises_with_helpful_message():
    with pytest.raises(KeyError, match="known classes"):
        get_vehicle("tank")


def test_ambulance_labels_use_wheels_by_driven_wheels():
    from resiroute.core.vehicles import get_vehicle

    amb = get_vehicle("ambulance_2x4")
    assert "4x2" in amb.label_tr and "4x2" in amb.label_en and "2x4" not in amb.label_en

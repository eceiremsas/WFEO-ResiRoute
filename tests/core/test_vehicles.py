import pytest

from resiroute.core.vehicles import EMERGENCY_VEHICLES, VEHICLE_CLASSES, get_vehicle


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


def test_flowing_water_closes_2x4_ambulance_at_any_depth():
    assert get_vehicle("ambulance_2x4").exceeds(0.01, velocity_ms=0.5)


def test_flowing_water_depth_velocity_product():
    car = get_vehicle("car")
    assert not car.exceeds(0.10, velocity_ms=2.9)  # d*v = 0.29
    assert car.exceeds(0.10, velocity_ms=3.1)  # d*v = 0.31
    assert car.exceeds(0.11, velocity_ms=0.1)  # flow depth > 0.10


def test_fire_vehicle_flow_limit_interpreted_as_depth_velocity_product():
    fire = get_vehicle("fire_high_water")
    assert not fire.exceeds(0.76, velocity_ms=1.3)
    assert fire.exceeds(0.76, velocity_ms=1.4)
    assert not fire.exceeds(0.10, velocity_ms=2.0)  # shallow fast flow is passable
    assert fire.assumption


def test_dry_link_never_exceeds():
    for v in VEHICLE_CLASSES.values():
        assert not v.exceeds(0.0)


def test_emergency_vehicles_listed():
    assert set(EMERGENCY_VEHICLES) == {"ambulance_2x4", "ambulance_4x4", "fire_high_water"}


def test_unknown_vehicle_raises_with_helpful_message():
    with pytest.raises(KeyError, match="known classes"):
        get_vehicle("tank")

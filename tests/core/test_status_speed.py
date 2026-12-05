import pytest

from resiroute.core.speed import (
    depth_speed_factor,
    effective_speed_kmh,
    pregnolato_speed_kmh,
)
from resiroute.core.status import LinkStatus, classify_status
from resiroute.core.vehicles import get_vehicle
from resiroute.provenance import Provenance, combine


@pytest.mark.parametrize(
    ("p", "current", "expected"),
    [
        (0.95, True, LinkStatus.CLOSED),
        (0.80, True, LinkStatus.CLOSED),
        (0.79, True, LinkStatus.LIKELY_CLOSED),
        (0.30, True, LinkStatus.LIKELY_CLOSED),
        (0.29, True, LinkStatus.NO_KNOWN_OBSTRUCTION),
        (0.00, True, LinkStatus.NO_KNOWN_OBSTRUCTION),
        (0.00, False, LinkStatus.LIKELY_CLOSED),
        (None, True, LinkStatus.LIKELY_CLOSED),
    ],
)
def test_status_classes(p, current, expected):
    assert classify_status(p, data_current=current) is expected


def test_status_never_safe():
    assert all("safe" not in s.value for s in LinkStatus)


def test_status_rejects_invalid_probability():
    with pytest.raises(ValueError):
        classify_status(1.5)


def test_pregnolato_curve():
    assert pregnolato_speed_kmh(0) == pytest.approx(86.9448)
    assert pregnolato_speed_kmh(100) == pytest.approx(0.0009 * 1e4 - 55.29 + 86.9448)
    assert pregnolato_speed_kmh(300) == 0.0
    assert pregnolato_speed_kmh(150) < pregnolato_speed_kmh(50)


def test_speed_factor_scales_to_vehicle_threshold():
    amb = get_vehicle("ambulance_2x4")
    suv = get_vehicle("large_suv")
    assert depth_speed_factor(0.2, amb) == 0.0
    assert depth_speed_factor(0.2, suv) > 0.0
    assert depth_speed_factor(0.0, amb) == 1.0


def test_ambulance_capped_at_10kmh_in_water():
    amb = get_vehicle("ambulance_2x4")
    assert effective_speed_kmh(50, 0.05, amb) <= 10.0
    assert effective_speed_kmh(50, 0.0, amb) == 50


def test_provenance_combine_returns_weakest():
    assert combine(Provenance.MEASURED, Provenance.SIMULATED) is Provenance.SIMULATED
    assert combine(Provenance.MEASURED, Provenance.SYNTHETIC) is Provenance.SYNTHETIC
    with pytest.raises(ValueError):
        combine()

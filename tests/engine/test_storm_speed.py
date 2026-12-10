"""Storm-time speeds: rain factor (FHWA) and depth-disruption (Pregnolato et al. 2017)."""

from datetime import UTC, datetime, timedelta

import pytest

from resiroute.core.vehicles import get_vehicle
from resiroute.engine.routing import (
    RoutingOptions,
    link_time_s,
    rain_intensity_from,
    rain_speed_factor,
    vehicle_graph,
)
from resiroute.hazards.base import HazardAssessment
from resiroute.network.demo import build_demo_network
from resiroute.network.model import RoadLink
from resiroute.provenance import Provenance


def test_rain_speed_factor_follows_fhwa_figure_es3():
    assert rain_speed_factor(0.0) == 1.0
    assert rain_speed_factor(1e-6) == pytest.approx(0.98)
    assert rain_speed_factor(8.0) == pytest.approx(0.96)
    assert rain_speed_factor(16.0) == pytest.approx(0.94)
    assert rain_speed_factor(90.0) == pytest.approx(0.94)
    with pytest.raises(ValueError):
        rain_speed_factor(-1.0)


def test_link_time_combines_depth_rain_and_congestion():
    link = RoadLink("x", "a", "b", 1000.0, "local", 36.0, "x", "D")
    car = get_vehicle("car")
    assert link_time_s(link, car, 0.0) == pytest.approx(100.0)
    wet = RoutingOptions(rain_intensity_mm_h=16.0)
    assert link_time_s(link, car, 0.0, wet) == pytest.approx(100.0 / 0.94)
    jam = RoutingOptions(rain_intensity_mm_h=16.0, storm_congestion_factor=1.5)
    assert link_time_s(link, car, 0.0, jam) == pytest.approx(150.0 / 0.94)
    assert link_time_s(link, car, 0.1, wet) > link_time_s(link, car, 0.0, wet)
    with pytest.raises(ValueError):
        RoutingOptions(storm_congestion_factor=0.9)


def test_rain_slows_every_link_of_the_graph():
    net = build_demo_network()
    dry = vehicle_graph(net, "ambulance_2x4")
    wet = vehicle_graph(net, "ambulance_2x4", options=RoutingOptions(rain_intensity_mm_h=30.0))
    for u, v, d in dry.edges(data=True):
        assert wet[u][v]["weight"] == pytest.approx(d["weight"] / 0.94)


def test_rain_intensity_from_flood_scenario():
    a = HazardAssessment(plugin="flood", hazard="flood", provenance=Provenance.SIMULATED,
                         observed_at=datetime(2026, 10, 14, tzinfo=UTC),
                         max_age=timedelta(minutes=45),
                         extras={"scenario": {"design_depth_mm": 90.0, "duration_min": 180}})
    assert rain_intensity_from([a]) == pytest.approx(30.0)
    assert rain_intensity_from([]) == 0.0

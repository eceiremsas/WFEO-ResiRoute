from datetime import UTC, datetime, timedelta

import pytest

from resiroute.core.vehicles import get_vehicle
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import (
    PLUGIN_REGISTRY,
    EarthquakeEvent,
    EarthquakePlugin,
    FieldReport,
    FieldReportPlugin,
    FireHotspot,
    FloodPlugin,
    GridCell,
    LandslidePlugin,
    ObservedFloodPlugin,
    WildfirePlugin,
    combine_independent,
)
from resiroute.hazards.earthquake import estimate_pga_g, fragility_probability
from resiroute.hazards.field_reports import report_probability
from resiroute.hazards.wildfire import hotspot_probability
from resiroute.network.demo import build_demo_network
from resiroute.provenance import Provenance

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


def test_registry_lists_all_plugins():
    assert set(PLUGIN_REGISTRY) == {
        "flood", "wildfire", "landslide", "earthquake", "field_reports", "observed_flood"
    }
    for cls in PLUGIN_REGISTRY.values():
        assert cls.data_source


def test_combine_independent():
    assert combine_independent([]) == 0.0
    assert combine_independent([0.5, 0.5]) == pytest.approx(0.75)
    assert combine_independent([1.0, 0.2]) == 1.0


def test_flood_plugin_produces_samples_and_freshness(net):
    s = ScenarioLibrary().find(50, 60, "uniform", "working", "wet")
    a = FloodPlugin(s, observed_at=NOW - timedelta(minutes=20), n_samples=100).assess(net, NOW)
    assert a.flood is not None and a.flood.depth_m.shape[1] == 100
    assert a.provenance is Provenance.SIMULATED
    assert a.is_current(NOW)
    stale = FloodPlugin(s, observed_at=NOW - timedelta(hours=3), n_samples=10).assess(net, NOW)
    assert not stale.is_current(NOW)
    missing = FloodPlugin(s, observed_at=None, n_samples=10).assess(net, NOW)
    assert not missing.is_current(NOW)


def test_wildfire_probability_decays_with_distance(net):
    assert hotspot_probability(100, 0) > hotspot_probability(100, 500) > 0
    assert hotspot_probability(100, 5000) == 0
    lat, lon = net.link_midpoint("L0902h")
    a = WildfirePlugin([FireHotspot(lat, lon, 120, NOW)]).assess(net, NOW)
    assert a.block_probability["L0902h"] > 0.7
    assert max(a.block_probability, key=a.block_probability.get) == "L0902h"
    ignored = WildfirePlugin([FireHotspot(lat, lon, 120, NOW, confidence="low")]).assess(net, NOW)
    assert not ignored.block_probability


def test_landslide_only_on_slopes(net):
    min_lon, min_lat, max_lon, max_lat = net.bounds()
    cell = GridCell(min_lat - 1, max_lat + 1, min_lon - 1, max_lon + 1, 0.6)
    a = LandslidePlugin([cell], NOW).assess(net, NOW)
    for lid, p in a.block_probability.items():
        assert net.links[lid].slope >= 0.05
        assert p <= 0.6
    assert a.block_probability


def test_earthquake_fragility_orders_structures(net):
    assert estimate_pga_g(7.0, 10) > estimate_pga_g(7.0, 50)
    pga = 0.4
    assert fragility_probability(pga, "bridge") > fragility_probability(pga, "tunnel")
    assert fragility_probability(pga, "tunnel") > fragility_probability(pga, "road")
    lat, lon = net.link_midpoint("L0806h")
    ev = EarthquakeEvent("demo", lat, lon, 8.0, 6.8, NOW)
    a = EarthquakePlugin(ev).assess(net, NOW)
    bridges = [lid for lid, lk in net.links.items() if lk.structure == "bridge"]
    roads = [lid for lid, lk in net.links.items() if lk.structure == "road"]
    assert max(a.block_probability.get(b, 0) for b in bridges) > max(
        a.block_probability.get(r, 0) for r in roads
    )
    shake = EarthquakePlugin(ev, shakemap_pga_g={"L0806h": 2.0},
                             provenance=Provenance.MEASURED).assess(net, NOW)
    assert shake.provenance is Provenance.MEASURED
    assert EarthquakePlugin(ev, provenance=Provenance.MEASURED).assess(
        net, NOW).provenance is Provenance.SIMULATED


def test_field_report_decay_and_reset():
    t0 = NOW - timedelta(hours=3)
    r = FieldReport("r1", "L0000h", "tree", t0, source="crew")
    assert report_probability(r, NOW) == pytest.approx(0.7 * 0.5, rel=1e-6)
    verified = FieldReport("r1", "L0000h", "tree", t0, source="crew", verified_at=NOW)
    assert report_probability(verified, NOW) == pytest.approx(1.0)
    cleared = FieldReport("r1", "L0000h", "tree", t0, cleared=True)
    assert report_probability(cleared, NOW) == 0.0


def test_field_report_plugin_combines_reports(net):
    reports = [
        FieldReport("a", "L0000h", "accident", NOW, source="crew"),
        FieldReport("b", "L0000h", "tree", NOW, source="crew"),
        FieldReport("c", "unknown-link", "tree", NOW),
    ]
    a = FieldReportPlugin(reports).assess(net, NOW)
    assert a.block_probability["L0000h"] == pytest.approx(1 - 0.4 * 0.3)
    assert list(a.block_probability) == ["L0000h"]
    with pytest.raises(ValueError):
        FieldReportPlugin([FieldReport("x", "L0000h", "alien", NOW)])


def test_observed_flood_plugin(net):
    a = ObservedFloodPlugin({"L0000h"}, {"L0001h"}, NOW, {"Beykoz"}).assess(net, NOW)
    assert a.block_probability == {"L0000h": 0.95}
    assert a.extras["observed_dry_links"] == ["L0001h"]
    assert a.extras["power_outage_districts"] == ["Beykoz"]
    with pytest.raises(ValueError):
        ObservedFloodPlugin({"x"}, {"x"}, NOW)


def test_vehicle_override(net):
    a = WildfirePlugin([]).assess(net, NOW)
    a.block_probability["L0000h"] = 0.5
    a.vehicle_overrides["fire_high_water"] = {"L0000h": 0.1}
    assert a.probability("L0000h", get_vehicle("car")) == 0.5
    assert a.probability("L0000h", get_vehicle("fire_high_water")) == 0.1


def _instances(net):
    lat, lon = net.link_midpoint("L0902h")
    cell = GridCell(-90, 90, -180, 180, 0.5)
    scenario = ScenarioLibrary().find(50, 60, "uniform", "working", "wet")
    return {
        "flood": lambda **kw: FloodPlugin(scenario, NOW, n_samples=10, **kw),
        "wildfire": lambda **kw: WildfirePlugin([FireHotspot(lat, lon, 120, NOW)], **kw),
        "landslide": lambda **kw: LandslidePlugin([cell], NOW, **kw),
        "earthquake": lambda **kw: EarthquakePlugin(
            EarthquakeEvent("e", lat, lon, 8.0, 6.8, NOW), {"L0806h": 2.0}, **kw),
        "field_reports": lambda **kw: FieldReportPlugin(
            [FieldReport("a", "L0000h", "tree", NOW)], **kw),
        "observed_flood": lambda **kw: ObservedFloodPlugin({"L0000h"}, set(), NOW, **kw),
    }


def test_every_plugin_accepts_provenance_and_never_defaults_to_measured(net):
    """Contract C6."""
    makers = _instances(net)
    assert set(makers) == set(PLUGIN_REGISTRY)
    for key, make in makers.items():
        assert make().assess(net, NOW).provenance is not Provenance.MEASURED, key
        synthetic = make(provenance=Provenance.SYNTHETIC).assess(net, NOW)
        assert synthetic.provenance is Provenance.SYNTHETIC, key
        assert synthetic.summary(NOW)["provenance"] == "synthetic", key


def test_measured_inputs_keep_their_label(net):
    makers = _instances(net)
    for key in ("wildfire", "landslide", "earthquake", "field_reports", "observed_flood"):
        a = makers[key](provenance=Provenance.MEASURED).assess(net, NOW)
        assert a.provenance is Provenance.MEASURED, key
    # Flood depths are simulated even from measured rainfall.
    flood = makers["flood"](provenance=Provenance.MEASURED).assess(net, NOW)
    assert flood.provenance is Provenance.SIMULATED

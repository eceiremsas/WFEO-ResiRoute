import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.observed import (
    HourlyRain,
    SchemaError,
    forecast_peak_by_zone,
    load_flooded_points,
    load_hourly,
    load_rain_stations,
    peak_rainfall_by_zone,
    peak_sum,
    point_to_polyline_m,
    snap_points,
    thiessen_zones,
)

FIX = Path(__file__).resolve().parent.parent / "fixtures" / "istanbul"


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def stations():
    return load_rain_stations(FIX / "rain_stations.csv")


def _geojson(tmp_path, **override):
    data = json.loads((FIX / "flooded_points.geojson").read_text(encoding="utf-8"))
    data["features"][0]["properties"].update(override)
    path = tmp_path / "points.geojson"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_fixture_points_load():
    pts = load_flooded_points(FIX / "flooded_points.geojson")
    assert [p.point_id for p in pts][:2] == ["FX01", "FX02"]
    assert pts[0].reported_at.tzinfo is not None


@pytest.mark.parametrize("override, message", [
    ({"source_url": ""}, "missing source_url"),
    ({"kind": "tunnel"}, "kind"),
    ({"location_precision_m": 400}, "precision"),
    ({"reported_at": "2026-10-14T06:30:00"}, "UTC offset"),
    ({"link_id": "L0201v"}, "filled by code"),
    ({"id": "FX02"}, "duplicate"),
    ({"archive_url": "TODO"}, "web archive"),
    ({"verified_by": "PENDING"}, "not verified"),
])
def test_point_schema_errors_are_explicit(tmp_path, override, message):
    with pytest.raises(SchemaError, match=message):
        load_flooded_points(_geojson(tmp_path, **override))


def test_station_schema(tmp_path, stations):
    assert len(stations) == 3 and stations[0].provenance == "measured"
    text = (FIX / "rain_stations.csv").read_text(encoding="utf-8").replace("measured", "guess", 1)
    bad = tmp_path / "s.csv"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(SchemaError, match="provenance"):
        load_rain_stations(bad)


def test_hourly_rejects_negative(tmp_path):
    bad = tmp_path / "h.csv"
    bad.write_text("station_id,time,precipitation_mm,source_url,provenance\n"
                   "A,2026-10-14T00:00:00Z,-1,u,simulated\n", encoding="utf-8")
    with pytest.raises(SchemaError, match="negative"):
        load_hourly(bad)


def test_point_to_polyline_distance():
    line = [(41.0, 29.0), (41.0, 29.01)]
    assert point_to_polyline_m(41.0, 29.005, line) == pytest.approx(0.0, abs=0.01)
    # 0.001 deg latitude is about 111 m
    assert point_to_polyline_m(41.001, 29.005, line) == pytest.approx(111.2, rel=0.01)


def test_snapping_finds_the_link_and_flags_off_network(net):
    pts = load_flooded_points(FIX / "flooded_points.geojson")
    cands = snap_points(net, pts, 150)
    assert cands["FX01"][0] == "L0201v"
    assert cands["FX03"][0] == "L0707h"
    assert cands["FX05"] == []


def test_thiessen_changes_only_the_rainfall_zone(net, stations):
    zoned = thiessen_zones(net, stations)
    ids = {s.station_id for s in stations}
    for lid, link in zoned.links.items():
        original = net.links[lid]
        assert link.district == original.district
        if link.hydro:
            assert link.hydro.district in ids
            assert original.hydro.district not in ids
    assert zoned.links["L0707h"].hydro.district == "FX-BYK"
    assert zoned.links["L0201v"].hydro.district == "FX-USK"


def test_peak_sum():
    assert peak_sum([1, 5, 2, 7, 1], 3) == 14
    assert peak_sum([2, 3], 3) == 5
    assert peak_sum([], 3) == 0


def test_peak_rainfall_matches_hand_calculation(stations):
    profile = load_hourly(FIX / "rain_profile_hourly.csv")
    peak = peak_rainfall_by_zone(stations, profile, hours=3)
    assert peak.share["FX-USK"] == pytest.approx(12 / 30)
    assert peak.peak_mm["FX-USK"] == pytest.approx(120 * 12 / 30)
    assert peak.share["FX-BYK"] == pytest.approx(3 / 21)
    # zero profile -> median of the other shares, with a note
    assert peak.share["FX-CKM"] == pytest.approx((12 / 30 + 3 / 21) / 2)
    assert any("FX-CKM" in n for n in peak.notes)


def test_fixed_share_override(stations):
    peak = peak_rainfall_by_zone(stations, [], hours=3, fixed_share=0.5)
    assert peak.peak_mm == {"FX-USK": 60.0, "FX-BYK": 125.0, "FX-CKM": 70.0}
    assert peak.notes == []


def test_forecast_peak_fills_missing_gauges(stations):
    start = datetime(2026, 10, 13, 20, tzinfo=UTC)
    fc = [HourlyRain("FX-USK", start + timedelta(hours=h), mm, "u", "simulated")
          for h, mm in enumerate([1, 9, 9, 9, 1])]
    fc.append(HourlyRain("FX-BYK", start, 4.0, "u", "simulated"))
    out = forecast_peak_by_zone(stations, fc, start, start + timedelta(hours=21), hours=3)
    assert out["FX-USK"] == 27 and out["FX-BYK"] == 4
    assert out["FX-CKM"] == pytest.approx(15.5)


def test_forecast_issue_time_is_read():
    rows = load_hourly(FIX / "forecast_day1_hourly.csv")
    assert rows[0].issued_at is not None and rows[0].issued_at.tzinfo is not None
    assert all(r.issued_at is None for r in load_hourly(FIX / "rain_profile_hourly.csv"))

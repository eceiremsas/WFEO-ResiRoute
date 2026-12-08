import dataclasses
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.observed import (
    HourlyRain,
    SchemaError,
    colocated_notes,
    district_mean_zones,
    district_rainfall,
    forecast_peak_by_zone,
    gauge_zones,
    hour_end_series,
    load_flooded_points,
    load_hourly,
    load_peak_measured,
    load_rain_stations,
    peak_rainfall_by_zone,
    peak_sum,
    point_to_polyline_m,
    snap_points,
    thiessen_zones,
    zone_rainfall,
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
    # Hour-end labels: the 20:00 row is the hour before the window, the 17:00 hour is missing.
    assert peak.share["FX-BYK"] == pytest.approx(3 / 20)
    # zero profile -> median of the other shares, with a note
    assert peak.share["FX-CKM"] == pytest.approx((12 / 30 + 3 / 20) / 2)
    assert any("FX-CKM" in n for n in peak.notes)


def test_fixed_share_override(stations):
    peak = peak_rainfall_by_zone(stations, [], hours=3, fixed_share=0.5)
    assert peak.peak_mm == {"FX-USK": 60.0, "FX-BYK": 125.0, "FX-CKM": 70.0}
    assert peak.notes == []
    assert set(peak.rule.values()) == {"fixed_share"}


def test_forecast_peak_fills_missing_gauges(stations):
    start = datetime(2026, 10, 13, 20, tzinfo=UTC)
    fc = [HourlyRain("FX-USK", start + timedelta(hours=h), mm, "u", "simulated")
          for h, mm in enumerate([1, 9, 9, 9, 1])]
    fc.append(HourlyRain("FX-BYK", start + timedelta(hours=1), 4.0, "u", "simulated"))
    # The row labelled 20:00 holds 19:00-20:00 rain, before the window: FX-CKM has no rows.
    fc.append(HourlyRain("FX-CKM", start, 99.0, "u", "simulated"))
    out = forecast_peak_by_zone(stations, fc, start, start + timedelta(hours=21), hours=3)
    assert out["FX-USK"] == 27 and out["FX-BYK"] == 4
    assert out["FX-CKM"] == pytest.approx(15.5)


def _rows(start, values):
    return [HourlyRain("S", start + timedelta(hours=h), mm, "u", "simulated")
            for h, mm in enumerate(values)]


def test_hour_end_labels_cover_the_preceding_hour():
    t0 = datetime(2026, 10, 14, 0, tzinfo=UTC)
    rows = _rows(t0, [1, 2, 4, 8])  # labels 00:00 .. 03:00
    # [00:00, 03:00) is covered by the rows labelled 01:00, 02:00 and 03:00.
    assert hour_end_series(rows, t0, t0 + timedelta(hours=3)) == [2, 4, 8]


def test_partial_hours_are_weighted_not_truncated():
    t0 = datetime(2026, 10, 12, 21, tzinfo=UTC)
    rows = _rows(t0, [100] + [2] * 60)
    end = t0 + timedelta(hours=55, minutes=30)  # 21:00 -> 04:30 two days later
    series = hour_end_series(rows, t0, end)
    assert len(series) == 56 and series[-1] == pytest.approx(1.0)
    assert sum(series) == pytest.approx(2 * 55.5)
    # A window starting mid-hour takes the matching fraction of the first labelled hour.
    assert hour_end_series(rows, t0 + timedelta(minutes=45), t0 + timedelta(hours=2)) == [
        pytest.approx(0.5), 2]


def test_forecast_issue_time_is_read():
    rows = load_hourly(FIX / "forecast_day1_hourly.csv")
    assert rows[0].issued_at is not None and rows[0].issued_at.tzinfo is not None
    assert all(r.issued_at is None for r in load_hourly(FIX / "rain_profile_hourly.csv"))


PEAK_HEADER = "station_id,peak_hours,peak_mm,source_url,provenance\n"


def _peak_file(tmp_path, body):
    path = tmp_path / "rain_peak_measured.csv"
    path.write_text(PEAK_HEADER + body, encoding="utf-8")
    return path


def test_measured_peaks_override_per_gauge(tmp_path, stations):
    measured = load_peak_measured(_peak_file(tmp_path, "FX-BYK,3,90,https://e.org/x,measured\n"))
    profile = load_hourly(FIX / "rain_profile_hourly.csv")
    peak = peak_rainfall_by_zone(stations, profile, hours=3, measured=measured)
    assert peak.peak_mm["FX-BYK"] == 90 and peak.share["FX-BYK"] == pytest.approx(90 / 250)
    assert peak.rule == {"FX-USK": "profile", "FX-BYK": "measured", "FX-CKM": "profile_median"}
    # The median fallback uses profile shares only, not the measured one.
    assert peak.share["FX-CKM"] == pytest.approx(12 / 30)
    fixed = peak_rainfall_by_zone(stations, profile, hours=3, fixed_share=0.5, measured=measured)
    assert fixed.rule["FX-USK"] == "fixed_share" and fixed.peak_mm["FX-BYK"] == 90


@pytest.mark.parametrize("body, message", [
    ("FX-BYK,2.5,90,u,measured\n", "whole number"),
    ("FX-BYK,3,-1,u,measured\n", "negative"),
    ("FX-BYK,3,90,u,guess\n", "provenance"),
    ("FX-BYK,3,90,u,measured\nFX-BYK,3,80,u,measured\n", "duplicate"),
    ("FX-BYK,3,90,,measured\n", "missing source_url"),
])
def test_measured_peak_schema(tmp_path, body, message):
    with pytest.raises(SchemaError, match=message):
        load_peak_measured(_peak_file(tmp_path, body))


def test_measured_peaks_must_match_stations_and_hours(tmp_path, stations):
    unknown = load_peak_measured(_peak_file(tmp_path, "XX,3,90,u,measured\n"))
    with pytest.raises(SchemaError, match="unknown stations"):
        peak_rainfall_by_zone(stations, [], hours=3, measured=unknown)
    six = load_peak_measured(_peak_file(tmp_path, "FX-BYK,6,90,u,measured\n"))
    with pytest.raises(SchemaError, match="6 h"):
        peak_rainfall_by_zone(stations, [], hours=3, measured=six)


def _colocated(stations):
    """FX-CKM moved onto FX-USK's coordinates."""
    usk = next(s for s in stations if s.station_id == "FX-USK")
    return [dataclasses.replace(s, lat=usk.lat, lon=usk.lon) if s.station_id == "FX-CKM" else s
            for s in stations]


def test_colocated_gauges_form_one_zone(net, stations):
    assert gauge_zones(stations) == {s.station_id: [s.station_id] for s in stations}
    moved = _colocated(stations)
    zones = gauge_zones(moved)
    assert zones == {"FX-CKM+FX-USK": ["FX-CKM", "FX-USK"], "FX-BYK": ["FX-BYK"]}
    assert colocated_notes(zones) == [
        "FX-CKM and FX-USK have identical coordinates; merged into rainfall zone FX-CKM+FX-USK "
        "(rainfall = mean of their peaks)"]
    rain = zone_rainfall({"FX-USK": 40.0, "FX-BYK": 10.0, "FX-CKM": 20.0}, zones)
    assert rain["FX-CKM+FX-USK"] == 30.0 and rain["FX-BYK"] == 10.0
    zoned = thiessen_zones(net, moved)
    used = {lk.hydro.district for lk in zoned.links.values() if lk.hydro}
    assert used <= {"FX-CKM+FX-USK", "FX-BYK"} and "FX-CKM+FX-USK" in used


def test_district_mean_zoning(net, stations):
    zoned = district_mean_zones(net, stations)
    gauged = {s.district for s in stations}
    thiessen = thiessen_zones(net, stations)
    for lid, link in zoned.links.items():
        if link.hydro is None:
            continue
        if link.district in gauged:
            assert link.hydro.district == f"district:{link.district}"
        else:
            assert link.hydro.district == thiessen.links[lid].hydro.district
    rain = district_rainfall({"FX-USK": 40.0, "FX-BYK": 10.0, "FX-CKM": 20.0}, stations)
    assert rain["district:Beykoz"] == 10.0 and rain["FX-USK"] == 40.0
    two = [dataclasses.replace(s, district="Beykoz") if s.station_id == "FX-USK" else s
           for s in stations]
    assert district_rainfall({"FX-USK": 40.0, "FX-BYK": 10.0, "FX-CKM": 20.0},
                             two)["district:Beykoz"] == 25.0

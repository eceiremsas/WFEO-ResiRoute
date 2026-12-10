"""Live ECMWF forecast reader (resiroute.feeds.open_meteo), tested without network access."""

import csv
import io
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from resiroute.feeds.open_meteo import (
    CSV_FIELDS,
    Gauge,
    build_url,
    parse_forecast,
    read_gauges,
    to_csv,
)

DATA = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "data" / "istanbul"
NOW = datetime(2026, 12, 11, 9, 40, tzinfo=UTC)


def _loc(lat, lon, start_hour=0, values=None):
    values = values if values is not None else [0.5] * 72
    times = [f"2026-12-{11 + (start_hour + i) // 24:02d}T{(start_hour + i) % 24:02d}:00"
             for i in range(len(values))]
    return {"latitude": lat, "longitude": lon,
            "hourly": {"time": times, "precipitation": values}}


def test_url_asks_once_per_position():
    gauges = [Gauge("A", 41.1, 29.0), Gauge("B", 41.1, 29.0), Gauge("C", 41.2, 29.1)]
    url = build_url(gauges)
    assert "latitude=41.1000,41.2000&longitude=29.0000,29.1000" in url
    assert "models=ecmwf_ifs025" in url and "timezone=GMT" in url
    with pytest.raises(ValueError):
        build_url([])


def test_rows_start_at_current_hour_and_are_labelled_simulated():
    gauges = [Gauge("A", 41.1, 29.0), Gauge("B", 41.1, 29.0), Gauge("C", 41.2, 29.1)]
    text = json.dumps([_loc(41.0, 29.0), _loc(41.25, 29.0)])
    res = parse_forecast(text, gauges, NOW, horizon_h=48)
    assert len(res.rows) == 3 * 48
    assert res.rows[0]["time"] == "2026-12-11T09:00:00Z"
    assert res.rows[47]["time"] == "2026-12-13T08:00:00Z"
    assert {r["provenance"] for r in res.rows} == {"simulated"}
    assert {r["issued_at"] for r in res.rows} == {"2026-12-11T09:40:00Z"}
    assert res.missing_hours == {}


def test_missing_and_invalid_values_are_not_written_as_dry():
    values = [1.0] * 72
    values[10], values[11], values[12] = None, -1.0, float("nan")
    values[13] = -0.03                       # de-accumulation rounding: read as 0 mm
    gauges = [Gauge("A", 41.1, 29.0)]
    res = parse_forecast(json.dumps(_loc(41.0, 29.0, values=values)), gauges, NOW, horizon_h=24)
    times = {r["time"] for r in res.rows}
    assert "2026-12-11T10:00:00Z" not in times and "2026-12-11T12:00:00Z" not in times
    assert res.missing_hours == {"A": 3}
    assert {r["time"]: r["precipitation_mm"] for r in res.rows}["2026-12-11T13:00:00Z"] == "0"
    assert all(float(r["precipitation_mm"]) == 1.0 for r in res.rows
               if r["time"] != "2026-12-11T13:00:00Z")


def test_single_location_object_and_count_mismatch():
    g = [Gauge("A", 41.1, 29.0)]
    assert len(parse_forecast(json.dumps(_loc(41, 29)), g, NOW, horizon_h=5).rows) == 5
    with pytest.raises(ValueError, match="expected 2"):
        parse_forecast(json.dumps(_loc(41, 29)), g + [Gauge("B", 40.0, 28.0)], NOW)
    with pytest.raises(ValueError, match="timezone"):
        parse_forecast(json.dumps(_loc(41, 29)), g, datetime(2026, 12, 11, 9))


def test_csv_matches_the_frozen_forecast_file_format():
    frozen = (DATA / "forecast_day1_hourly.csv").read_text(encoding="utf-8").splitlines()[0]
    assert tuple(frozen.split(",")) == CSV_FIELDS
    res = parse_forecast(json.dumps(_loc(41, 29)), [Gauge("A", 41.1, 29.0)], NOW, horizon_h=2)
    rows = list(csv.DictReader(io.StringIO(to_csv(res.rows))))
    assert [r["precipitation_mm"] for r in rows] == ["0.5", "0.5"]


def test_reads_the_istanbul_gauges():
    gauges = read_gauges(DATA / "rain_stations.csv")
    assert len(gauges) >= 10
    assert all(40.5 < g.lat < 41.6 and 27.9 < g.lon < 29.95 for g in gauges)

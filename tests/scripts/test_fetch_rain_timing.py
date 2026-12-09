"""Offline tests for scripts/fetch_rain_timing.py (no network)."""

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from resiroute.validation.observed import load_hourly

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "fetch_rain_timing.py"
_spec = importlib.util.spec_from_file_location("fetch_rain_timing", SCRIPT)
frt = importlib.util.module_from_spec(_spec)
sys.modules["fetch_rain_timing"] = frt
_spec.loader.exec_module(frt)

STATIONS_CSV = (
    "station_id,name,lat,lon,district,window_start,window_end,total_mm,source_url,provenance\n"
    "S2,Two,41.05,29.01,Besiktas,2026-10-14T00:00:00Z,2026-10-15T00:00:00Z,4,https://x/2,measured\n"
    "S1,One,41.01,28.97,Fatih,2026-10-14T00:00:00Z,2026-10-15T00:00:00Z,50,https://x/1,measured\n"
)


def canned(variable, values, start_hour=0):
    return {
        "latitude": 41.0, "longitude": 29.0, "utc_offset_seconds": 0, "timezone": "GMT",
        "hourly_units": {"time": "iso8601", variable: "mm"},
        "hourly": {
            "time": [f"2026-10-14T{h:02d}:00" for h in range(start_hour, start_hour + len(values))],
            variable: values,
        },
    }


def test_parse_response_rows():
    rows = frt.parse_response(canned("precipitation", [0.0, 0.2, 4.6]), "S1", "precipitation",
                              "https://u")
    assert [r["time"] for r in rows] == ["2026-10-14T00:00:00Z", "2026-10-14T01:00:00Z",
                                         "2026-10-14T02:00:00Z"]
    assert [r["precipitation_mm"] for r in rows] == ["0.0", "0.2", "4.6"]
    assert all(r["provenance"] == "simulated" and r["source_url"] == "https://u" for r in rows)
    assert tuple(rows[0]) == frt.HEADER


def test_parse_response_missing_variable():
    with pytest.raises(frt.FetchError, match="missing"):
        frt.parse_response(canned("precipitation", [1.0]), "S1", "precipitation_previous_day1",
                           "u")


def test_parse_response_all_null():
    with pytest.raises(frt.FetchError, match="all null"):
        frt.parse_response(canned("precipitation", [None, None]), "S1", "precipitation", "u")


def test_parse_response_gaps():
    payload = canned("precipitation", [1.0, None, 2.0])
    with pytest.raises(frt.FetchError, match="null hours"):
        frt.parse_response(payload, "S1", "precipitation", "u")
    rows = frt.parse_response(payload, "S1", "precipitation", "u", allow_gaps=True)
    assert len(rows) == 2


def test_parse_response_api_error():
    with pytest.raises(frt.FetchError, match="No data"):
        frt.parse_response({"error": True, "reason": "No data"}, "S1", "precipitation", "u")


def test_build_url_sends_only_coordinates_and_dates():
    url = frt.build_url(frt.PREVIOUS_RUNS_URL, 41.01, 28.97, "2026-10-13", "2026-10-15",
                        frt.FORECAST_VARIABLE, frt.FORECAST_MODEL)
    q = parse_qs(urlparse(url).query)
    assert set(q) == {"latitude", "longitude", "start_date", "end_date", "hourly", "models",
                      "timezone"}
    assert q["hourly"] == ["precipitation_previous_day1"]
    assert q["models"] == ["ecmwf_ifs025"]
    assert q["timezone"] == ["GMT"]


def test_main_writes_sorted_csvs(tmp_path, monkeypatch):
    stations = tmp_path / "rain_stations.csv"
    stations.write_text(STATIONS_CSV, encoding="utf-8", newline="")
    calls = []

    def fake_get(url):
        calls.append(url)
        q = parse_qs(urlparse(url).query)
        variable = q["hourly"][0]
        base = 1.0 if q["latitude"] == ["41.0100"] else 2.0
        # hours deliberately out of order to check sorting
        payload = canned(variable, [base, base + 1])
        payload["hourly"]["time"].reverse()
        return payload

    monkeypatch.setattr(frt, "http_get_json", fake_get)
    monkeypatch.setattr(frt, "DELAY_S", 0.0)
    monkeypatch.setattr(frt.time, "sleep", lambda s: None)
    out = tmp_path / "out"
    assert frt.main(["--stations", str(stations), "--out-dir", str(out)]) == 0
    assert len(calls) == 4  # one request per station per API

    for name in ("rain_profile_hourly.csv", "forecast_day1_hourly.csv"):
        raw = (out / name).read_bytes()
        assert b"\r\n" not in raw
        assert raw.startswith(b"station_id,time,precipitation_mm,source_url,provenance\n")
        rows = load_hourly(out / name)
        assert [(r.station_id, r.time.hour) for r in rows] == [("S1", 0), ("S1", 1), ("S2", 0),
                                                               ("S2", 1)]
        assert rows[0].time == datetime(2026, 10, 14, 0, tzinfo=UTC)
        assert rows[0].source_url in calls
        assert {r.provenance for r in rows} == {"simulated"}


def test_main_reports_missing_variable(tmp_path, monkeypatch, capsys):
    stations = tmp_path / "rain_stations.csv"
    stations.write_text(STATIONS_CSV, encoding="utf-8", newline="")
    monkeypatch.setattr(frt, "http_get_json", lambda url: canned("other", [1.0]))
    monkeypatch.setattr(frt.time, "sleep", lambda s: None)
    assert frt.main(["--stations", str(stations), "--out-dir", str(tmp_path / "o")]) == 1
    assert "missing" in capsys.readouterr().err


def test_single_run_rows_carry_issue_time(tmp_path):
    stations_csv = tmp_path / "rain_stations.csv"
    stations_csv.write_text(STATIONS_CSV, encoding="utf-8", newline="")
    from resiroute.validation.observed import load_rain_stations

    urls = []

    def fake_get(url):
        urls.append(url)
        return canned("precipitation", [None, 1.0, 2.0])  # step 0 has no accumulation

    rows = frt.fetch_run(load_rain_stations(stations_csv), "2026-10-14T00:00", "ecmwf_ifs025",
                         "2026-10-14", "2026-10-14", get=fake_get, delay_s=0)
    assert len(rows) == 4 and {r["issued_at"] for r in rows} == {"2026-10-14T00:00:00Z"}
    q = parse_qs(urlparse(urls[0]).query)
    assert q["run"] == ["2026-10-14T00:00"] and q["models"] == ["ecmwf_ifs025"]
    assert set(q) == {"latitude", "longitude", "hourly", "models", "run", "forecast_days",
                      "timezone"}
    out = tmp_path / "f.csv"
    frt.write_rows(out, rows)
    loaded = load_hourly(out)
    assert loaded[0].issued_at == datetime(2026, 10, 14, 0, tzinfo=UTC)

"""Live ECMWF rain forecast for the gauge positions, through Open-Meteo.

The dashboard reads the same forecast in the browser (``web/live-forecast.js``). This module is
the command-line counterpart: it writes the forecast as an hourly CSV in the format of
``forecast_day1_hourly.csv`` (contract C5), so the scenario selection can be run on today's
forecast exactly as on the frozen October 2026 one.

* The forecast is a model output: every row is labelled ``simulated``, never ``measured``.
* A missing hourly value is left out (and counted), never written as 0 mm. Small negative
  values (de-accumulation rounding, down to -0.1 mm) are read as 0 mm; larger ones as missing.
* Standard library only, so it runs where the rest of the engine is not installed.

The parser is a pure function on text, like ``hazards/adapters.py``, so it is tested without
network access.
"""

from __future__ import annotations

import csv
import io
import json
import math
import urllib.request
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

ENDPOINT = "https://api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs025"
PROVENANCE = "simulated"
# ECMWF hourly totals are de-accumulated from running sums, which leaves small negative values
# (Open-Meteo returned -0.03 mm on 11 Dec 2026). Down to this limit they are read as 0 mm;
# anything more negative is treated as missing.
NEG_TOLERANCE_MM = 0.1
CSV_FIELDS = ("station_id", "time", "precipitation_mm", "source_url", "provenance", "issued_at")


@dataclass(frozen=True)
class Gauge:
    station_id: str
    lat: float
    lon: float


@dataclass(frozen=True)
class ForecastResult:
    rows: list[dict[str, str]]
    issued_at: datetime
    missing_hours: dict[str, int]
    url: str


def read_gauges(path: str | Path) -> list[Gauge]:
    """Station id and position from a ``rain_stations.csv`` (only these three columns)."""
    with open(path, encoding="utf-8", newline="") as f:
        out = []
        for i, row in enumerate(csv.DictReader(f), start=2):
            try:
                lat, lon = float(row["lat"]), float(row["lon"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path} line {i}: lat/lon missing or not a number") from exc
            if not (math.isfinite(lat) and math.isfinite(lon)):
                raise ValueError(f"{path} line {i}: lat/lon not finite")
            out.append(Gauge(row["station_id"], lat, lon))
    if not out:
        raise ValueError(f"{path}: no gauges")
    return out


def _key(g: Gauge) -> str:
    return f"{g.lat:.4f},{g.lon:.4f}"


def _positions(gauges: Sequence[Gauge]) -> list[str]:
    keys: list[str] = []
    for g in gauges:
        if _key(g) not in keys:
            keys.append(_key(g))
    return keys


def build_url(gauges: Sequence[Gauge], days: int = 3) -> str:
    """One request for all gauges; gauges sharing a position are asked for once."""
    if not gauges:
        raise ValueError("no gauges")
    if not 1 <= days <= 16:
        raise ValueError("days must be 1-16")
    keys = _positions(gauges)
    lat = ",".join(k.split(",")[0] for k in keys)
    lon = ",".join(k.split(",")[1] for k in keys)
    return (f"{ENDPOINT}?latitude={lat}&longitude={lon}&hourly=precipitation"
            f"&models={MODEL}&forecast_days={days}&timezone=GMT")


def _time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_forecast(text: str, gauges: Sequence[Gauge], now: datetime, url: str = "",
                   horizon_h: int = 48) -> ForecastResult:
    """Rows for ``[current hour, current hour + horizon_h)``, one per gauge and hour.

    ``now`` is the fetch time; the first row is the hour that contains it. Rows are stamped
    with ``issued_at = now`` because Open-Meteo does not state the model run of its default
    endpoint; the run is at most a few hours older than that.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    data = json.loads(text)
    locations = data if isinstance(data, list) else [data]
    keys = _positions(gauges)
    if len(locations) != len(keys):
        raise ValueError(f"expected {len(keys)} forecast locations, got {len(locations)}")
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=horizon_h)
    by_key: dict[str, dict[datetime, float]] = {}
    for key, loc in zip(keys, locations, strict=True):
        hourly = (loc or {}).get("hourly") or {}
        times, values = hourly.get("time") or [], hourly.get("precipitation") or []
        if len(times) != len(values):
            raise ValueError("hourly time and precipitation lengths differ")
        series = {}
        for t, v in zip(times, values, strict=True):
            if isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v):
                if v >= 0:
                    series[_time(t)] = float(v)
                elif v >= -NEG_TOLERANCE_MM:
                    series[_time(t)] = 0.0
        by_key[key] = series
    rows: list[dict[str, str]] = []
    missing: dict[str, int] = {}
    for g in gauges:
        series = by_key[_key(g)]
        t = start
        while t < end:
            if t in series:
                rows.append({
                    "station_id": g.station_id, "time": _iso(t),
                    "precipitation_mm": f"{series[t]:g}", "source_url": url or build_url(gauges),
                    "provenance": PROVENANCE, "issued_at": _iso(now),
                })
            else:
                missing[g.station_id] = missing.get(g.station_id, 0) + 1
            t += timedelta(hours=1)
    return ForecastResult(rows, now.astimezone(UTC), missing, url or build_url(gauges))


def to_csv(rows: Iterable[dict[str, str]]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def fetch_forecast(gauges: Sequence[Gauge], timeout_s: float = 15.0,
                   now: datetime | None = None, horizon_h: int = 48) -> ForecastResult:
    """Download and parse the forecast (network access needed)."""
    url = build_url(gauges, days=max(2, math.ceil(horizon_h / 24) + 1))
    req = urllib.request.Request(url, headers={"User-Agent": "ResiRoute (open-source)"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310 (fixed https URL)
        text = resp.read().decode("utf-8")
    return parse_forecast(text, gauges, now or datetime.now(UTC), url, horizon_h)

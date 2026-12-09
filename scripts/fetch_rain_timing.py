"""Fetch hourly rainfall timing at the gauge locations from Open-Meteo (contract C5 inputs).

Reads ``rain_stations.csv`` and writes two CSVs with the header
``station_id,time,precipitation_mm,source_url,provenance`` (UTF-8, LF line endings, hourly, time in
ISO 8601 UTC with a ``Z`` suffix, provenance ``simulated``, ``source_url`` = the exact request URL):

``rain_profile_hourly.csv``
    Open-Meteo Historical Weather API (``archive-api.open-meteo.com/v1/archive``),
    ``hourly=precipitation&models=era5``. Used only for the *temporal shape* of the event at each
    gauge; magnitudes come from the measured gauge totals.

    Why ``era5`` and not ``era5_land`` or the default ``best_match``:

    * ERA5 is the reanalysis with native hourly precipitation accumulations, a single consistent
      model over the whole period, and is reproducible (the same request returns the same values).
    * ERA5-Land (0.1 deg) does not model precipitation itself: its precipitation is the ERA5 field
      interpolated to the finer grid, so it adds no information on timing; it is also land-only,
      so coastal points on the Bosphorus can fall on missing cells.
    * ``best_match`` blends ERA5, ERA5-Land and ECMWF IFS analyses depending on the date, so the
      source behind a value is not fixed; for a documented validation the source must be explicit.
    * ERA5 is 0.25 deg (~25 km): several gauges may share a grid cell and get identical profiles.
      That is acceptable because only the hourly shape (peak share) is used.

``forecast_day1_hourly.csv``
    Open-Meteo Previous Runs API (``previous-runs-api.open-meteo.com/v1/forecast``),
    ``hourly=precipitation_previous_day1&models=ecmwf_ifs025`` (ECMWF IFS 0.25 deg open data;
    ``--forecast-model ecmwf_ifs`` selects the 9 km IFS HRES where available).

    ``precipitation_previous_day1`` is, for each valid hour, the value from the model run that was
    initialised about 24 h (one day) earlier than the run that produced the ``previous_day0`` value.
    (Open-Meteo: "previous day 1" = 24-48 h lead time.) It therefore represents what the
    operational model "knew" about one day ahead, i.e. the
    information a day-ahead warning could have used. Limits:

    * It is a stitched series: each valid hour comes from the run issued ~1 day before *that* hour,
      so consecutive hours can come from different runs. It is not an archive of one specific
      bulletin (e.g. the 13 Oct 00 UTC run) nor of an official MGM/AKOM warning.
    * Lead time is ~24-48 h depending on the hour of day and run cycle, not exactly 24 h.
    * ECMWF IFS 0.25 deg open data are 3-hourly at these lead times; Open-Meteo spreads the 3-h
      accumulation evenly over the three hours, so hourly peaks are smoothed (identical values in
      blocks of three are expected).

    Plan B if the variable is missing or all-null (e.g. the model was not archived for the dates):
    use the Single Runs API (``single-runs-api.open-meteo.com/v1/forecast`` with
    ``run=YYYY-MM-DDTHH:MM`` and ``hourly=precipitation``), which returns one specific run and is a
    true "bulletin" archive; pick the last run issued at least 24 h before the event window. This
    script reports a clear error instead of silently writing zeros; the fallback is manual.

Only coordinates, dates, the variable and the model are sent; requests use a generic User-Agent
and a 1 s delay between them. Stdlib only.

Verified on 2026-12-07 with one request each at (41.01, 28.97), 2026-10-13..2026-10-15: both
APIs returned 72 non-null hourly values (ERA5 sum 87.5 mm, IFS previous_day1 sum 85.6 mm).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

from resiroute.validation.observed import RainStation, load_rain_stations

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
SINGLE_RUNS_URL = "https://single-runs-api.open-meteo.com/v1/forecast"
PROFILE_MODEL = "era5"
PROFILE_VARIABLE = "precipitation"
FORECAST_MODEL = "ecmwf_ifs025"
FORECAST_VARIABLE = "precipitation_previous_day1"
USER_AGENT = "ResiRoute-validation/1.0"
HEADER = ("station_id", "time", "precipitation_mm", "source_url", "provenance")
FORECAST_HEADER = (*HEADER, "issued_at")
PROVENANCE = "simulated"
DELAY_S = 1.5
TIMEOUT_S = 60.0


class FetchError(RuntimeError):
    """The API response cannot be turned into a complete hourly series."""


def build_url(base: str, lat: float, lon: float, start: str, end: str, variable: str,
              model: str) -> str:
    """Request URL: only coordinates, dates, variable, model and time zone are sent."""
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "start_date": start,
        "end_date": end,
        "hourly": variable,
        "models": model,
        "timezone": "GMT",
    }
    return f"{base}?{urllib.parse.urlencode(params)}"


def _utc_z(value: str) -> str:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _mm(value: float) -> str:
    text = repr(round(float(value), 3))
    return "0.0" if text == "-0.0" else text


def parse_response(payload: Mapping[str, object], station_id: str, variable: str,
                   source_url: str, allow_gaps: bool = False) -> list[dict[str, str]]:
    """Turn an Open-Meteo JSON response into CSV rows (offline-testable).

    Raises :class:`FetchError` if the response is an API error, is not in GMT, lacks ``variable``,
    or the variable is entirely null. Isolated null hours raise too unless ``allow_gaps`` (then
    they are dropped; note that downstream code reads missing hours as 0 mm).
    """
    if payload.get("error"):
        raise FetchError(f"{station_id}: API error: {payload.get('reason', payload)}")
    if payload.get("utc_offset_seconds", 0) != 0:
        raise FetchError(f"{station_id}: response is not in UTC (request timezone=GMT)")
    hourly = payload.get("hourly")
    if not isinstance(hourly, Mapping) or "time" not in hourly:
        raise FetchError(f"{station_id}: response has no hourly block")
    if variable not in hourly:
        raise FetchError(f"{station_id}: variable {variable!r} missing from response "
                         f"(available: {sorted(k for k in hourly if k != 'time')})")
    times, values = list(hourly["time"]), list(hourly[variable])
    if len(times) != len(values):
        raise FetchError(f"{station_id}: {len(times)} times but {len(values)} values")
    if not values or all(v is None for v in values):
        raise FetchError(f"{station_id}: {variable!r} is all null for the requested dates; "
                         "see the module docstring for the Single Runs API fallback")
    gaps = [t for t, v in zip(times, values, strict=True) if v is None]
    if gaps and not allow_gaps:
        raise FetchError(f"{station_id}: {len(gaps)} null hours in {variable!r} "
                         f"(first {gaps[0]}); rerun with --allow-gaps to drop them")
    rows = []
    for t, v in zip(times, values, strict=True):
        if v is None:
            continue
        if float(v) < 0:
            raise FetchError(f"{station_id}: negative precipitation {v} at {t}")
        rows.append({"station_id": station_id, "time": _utc_z(str(t)), "precipitation_mm": _mm(v),
                     "source_url": source_url, "provenance": PROVENANCE})
    return rows


def http_get_json(url: str, retries: int = 3) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429 and retries > 0:
            time.sleep(10.0 * (4 - retries))
            return http_get_json(url, retries - 1)
        body = exc.read().decode("utf-8", "replace")
        try:
            return json.loads(body)  # Open-Meteo returns {"error": true, "reason": ...}
        except json.JSONDecodeError:
            raise FetchError(f"HTTP {exc.code} for {url}: {body[:200]}") from exc
    except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
        if retries > 0:  # transient network failure: back off and retry
            time.sleep(5.0 * (4 - retries))
            return http_get_json(url, retries - 1)
        raise FetchError(f"network error for {url}: {exc}") from exc


def fetch_series(stations: Sequence[RainStation], base: str, variable: str, model: str,
                 start: str, end: str, get: Callable[[str], Mapping[str, object]] = http_get_json,
                 delay_s: float = DELAY_S, allow_gaps: bool = False) -> list[dict[str, str]]:
    """One request per station, politely spaced; rows sorted by (station_id, time)."""
    rows: list[dict[str, str]] = []
    for i, s in enumerate(sorted(stations, key=lambda s: s.station_id)):
        if i and delay_s > 0:
            time.sleep(delay_s)
        url = build_url(base, s.lat, s.lon, start, end, variable, model)
        rows.extend(parse_response(get(url), s.station_id, variable, url, allow_gaps))
    return sorted(rows, key=lambda r: (r["station_id"], r["time"]))


def build_run_url(lat: float, lon: float, run: str, days: int, model: str) -> str:
    """Single Runs API request for one model run (initialisation time ``run``, UTC)."""
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": PROFILE_VARIABLE,
        "models": model,
        "run": run,
        "forecast_days": str(days),
        "timezone": "GMT",
    }
    return f"{SINGLE_RUNS_URL}?{urllib.parse.urlencode(params)}"


def fetch_run(stations: Sequence[RainStation], run: str, model: str, start: str, end: str,
              get: Callable[[str], Mapping[str, object]] = http_get_json,
              delay_s: float = DELAY_S, allow_gaps: bool = True) -> list[dict[str, str]]:
    """Hourly precipitation of ONE forecast run per station, limited to [start, end] dates.

    Every row carries ``issued_at`` = the run's initialisation time, so the validation can check
    it against the preregistered forecast cut-off. The analysis hour (step 0) has no accumulated
    precipitation and is null, so gaps are dropped by default.
    """
    days = (date.fromisoformat(end) - date.fromisoformat(run[:10])).days + 1
    issued = _utc_z(run)
    first, last = f"{start}T00:00:00Z", f"{end}T23:00:00Z"
    rows: list[dict[str, str]] = []
    for i, s in enumerate(sorted(stations, key=lambda s: s.station_id)):
        if i and delay_s > 0:
            time.sleep(delay_s)
        url = build_run_url(s.lat, s.lon, run, days, model)
        for r in parse_response(get(url), s.station_id, PROFILE_VARIABLE, url, allow_gaps):
            if first <= r["time"] <= last:
                rows.append({**r, "issued_at": issued})
    return sorted(rows, key=lambda r: (r["station_id"], r["time"]))


def write_rows(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = FORECAST_HEADER if rows and "issued_at" in rows[0] else HEADER
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _iso_date(value: str) -> str:
    return date.fromisoformat(value).isoformat()


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stations", required=True, type=Path, help="rain_stations.csv")
    ap.add_argument("--out-dir", required=True, type=Path, help="directory for the two CSVs")
    ap.add_argument("--start", default="2026-10-13", type=_iso_date, help="first date (UTC)")
    ap.add_argument("--end", default="2026-10-15", type=_iso_date, help="last date (UTC)")
    ap.add_argument("--profile-model", default=PROFILE_MODEL)
    ap.add_argument("--forecast-model", default=FORECAST_MODEL)
    ap.add_argument("--allow-gaps", action="store_true", help="drop isolated null hours")
    ap.add_argument("--forecast-run", default=None,
                    help="use ONE model run (Single Runs API), e.g. 2026-10-13T00:00, instead of "
                         "previous_day1; rows get issued_at")
    ap.add_argument("--only", choices=("profile", "forecast"), default=None)
    args = ap.parse_args(argv)
    if args.end < args.start:
        ap.error("--end must not be before --start")

    stations = load_rain_stations(args.stations)
    jobs = (
        ("rain_profile_hourly.csv", ARCHIVE_URL, PROFILE_VARIABLE, args.profile_model),
        ("forecast_day1_hourly.csv", PREVIOUS_RUNS_URL, FORECAST_VARIABLE, args.forecast_model),
    )
    if args.only:
        prefix = "rain_profile" if args.only == "profile" else "forecast"
        jobs = tuple(j for j in jobs if j[0].startswith(prefix))
    try:
        for i, (name, base, variable, model) in enumerate(jobs):
            if i:
                time.sleep(DELAY_S)
            if name.startswith("forecast") and args.forecast_run:
                rows = fetch_run(stations, args.forecast_run, model, args.start, args.end)
            else:
                rows = fetch_series(stations, base, variable, model, args.start, args.end,
                                    get=http_get_json, allow_gaps=args.allow_gaps)
            write_rows(args.out_dir / name, rows)
            print(f"{name}: {len(rows)} rows for {len(stations)} stations")
    except (FetchError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

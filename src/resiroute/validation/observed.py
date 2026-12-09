"""Observed event data for the measured validation (contracts C4 and C5).

* Flooded points reported for the event (GeoJSON, compiled from official statements and news).
* Event rainfall totals measured by the AKOM gauge network (CSV).
* Hourly temporal profiles and the day-ahead forecast at the gauge locations (CSV, simulated).

Gauges report event totals only. Feeding a 20-hour total into the 180-minute ponding model with a
constant drainage rate would let the drains remove almost all water, so the total is distributed in
time with the hourly profile at the same location and the wettest ``peak_hours`` are used:

    f_s       = max_{peak_hours}(profile_s) / sum_window(profile_s)
    peak_mm_s = total_mm_s * f_s

Rainfall reaches the road links through Thiessen zones: every link takes the gauge nearest to its
midpoint. Only ``HydroLink.district`` (used by the flood model for rainfall alone) is replaced by the
gauge identifier; administrative districts used for coverage, equity and alerts are unchanged.
"""

from __future__ import annotations

import csv
import dataclasses
import json
import math
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from resiroute.network.model import EARTH_RADIUS_M, RoadNetwork, haversine_m

POINT_KINDS = ("underpass", "sag", "street", "unknown")
MAX_LOCATION_PRECISION_M = 250.0
PROVENANCES = ("measured", "simulated", "synthetic", "estimate")
ARCHIVE_PREFIXES = ("https://web.archive.org/", "http://web.archive.org/", "https://archive.ph/",
                    "https://archive.today/")
UNVERIFIED = {"", "PENDING", "TODO", "UNVERIFIED"}


class SchemaError(ValueError):
    """An input file does not follow its contract."""


@dataclass(frozen=True)
class FloodedPoint:
    point_id: str
    name: str
    kind: str
    lat: float
    lon: float
    reported_at: datetime
    source_url: str
    archive_url: str
    publisher: str
    location_precision_m: float
    verified_by: str


@dataclass(frozen=True)
class RainStation:
    station_id: str
    name: str
    lat: float
    lon: float
    district: str
    window_start: datetime
    window_end: datetime
    total_mm: float
    source_url: str
    provenance: str
    location_note: str = ""


@dataclass(frozen=True)
class HourlyRain:
    station_id: str
    time: datetime
    precipitation_mm: float
    source_url: str
    provenance: str
    issued_at: datetime | None = None
    """Issue time of the forecast run (forecast files only); ``None`` if not recorded."""


@dataclass(frozen=True)
class MeasuredPeak:
    """Measured peak rainfall of one gauge (``rain_peak_measured.csv``, optional)."""

    station_id: str
    peak_hours: int
    peak_mm: float
    source_url: str
    provenance: str


# --------------------------------------------------------------------------------- parsing
def _time(value: str, where: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise SchemaError(f"{where}: invalid ISO 8601 time {value!r}") from exc
    if dt.tzinfo is None:
        raise SchemaError(f"{where}: time {value!r} has no UTC offset")
    return dt


def _number(value: object, where: str) -> float:
    try:
        x = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise SchemaError(f"{where}: not a number: {value!r}") from exc
    if math.isnan(x) or math.isinf(x):
        raise SchemaError(f"{where}: not a finite number: {value!r}")
    return x


def _require(row: Mapping[str, object], fields: Iterable[str], where: str) -> None:
    missing = [f for f in fields if row.get(f) in (None, "")]
    if missing:
        raise SchemaError(f"{where}: missing {', '.join(missing)}")


def _provenance(value: str, where: str) -> str:
    if value not in PROVENANCES:
        raise SchemaError(f"{where}: provenance {value!r} not in {PROVENANCES}")
    return value


def load_flooded_points(path: str | Path) -> list[FloodedPoint]:
    """Read and validate ``flooded_points.geojson`` (contract C4)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("type") != "FeatureCollection":
        raise SchemaError(f"{path}: not a GeoJSON FeatureCollection")
    points: list[FloodedPoint] = []
    seen: set[str] = set()
    required = ("id", "name", "kind", "reported_at", "source_url", "archive_url", "publisher",
                "location_precision_m", "verified_by")
    for i, feature in enumerate(data.get("features", [])):
        props = feature.get("properties") or {}
        where = f"{path} feature {i} ({props.get('id', '?')})"
        _require(props, required, where)
        geom = feature.get("geometry") or {}
        if geom.get("type") != "Point" or len(geom.get("coordinates", [])) < 2:
            raise SchemaError(f"{where}: geometry must be a Point [lon, lat]")
        lon, lat = (_number(v, where) for v in geom["coordinates"][:2])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise SchemaError(f"{where}: coordinates out of range")
        if props["kind"] not in POINT_KINDS:
            raise SchemaError(f"{where}: kind {props['kind']!r} not in {POINT_KINDS}")
        precision = _number(props["location_precision_m"], where)
        if precision > MAX_LOCATION_PRECISION_M:
            raise SchemaError(f"{where}: location precision {precision} m exceeds "
                              f"{MAX_LOCATION_PRECISION_M:.0f} m (inclusion rule)")
        if props["id"] in seen:
            raise SchemaError(f"{where}: duplicate id")
        if not str(props["archive_url"]).startswith(ARCHIVE_PREFIXES):
            raise SchemaError(f"{where}: archive_url must be a web archive snapshot "
                              f"({', '.join(ARCHIVE_PREFIXES)}), got {props['archive_url']!r}")
        if str(props["verified_by"]).strip().upper() in UNVERIFIED:
            raise SchemaError(f"{where}: not verified by hand (verified_by="
                              f"{props['verified_by']!r})")
        if props.get("link_id"):
            raise SchemaError(f"{where}: link_id is filled by code at run time, never by hand")
        seen.add(props["id"])
        points.append(FloodedPoint(
            point_id=str(props["id"]), name=str(props["name"]), kind=str(props["kind"]),
            lat=lat, lon=lon, reported_at=_time(props["reported_at"], where),
            source_url=str(props["source_url"]), archive_url=str(props["archive_url"]),
            publisher=str(props["publisher"]), location_precision_m=precision,
            verified_by=str(props["verified_by"]),
        ))
    return points


def _read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_rain_stations(path: str | Path) -> list[RainStation]:
    """Read and validate ``rain_stations.csv`` (contract C5)."""
    stations: list[RainStation] = []
    seen: set[str] = set()
    required = ("station_id", "name", "lat", "lon", "district", "window_start", "window_end",
                "total_mm", "source_url", "provenance")
    for i, row in enumerate(_read_csv(path), start=2):
        where = f"{path} line {i}"
        _require(row, required, where)
        start, end = _time(row["window_start"], where), _time(row["window_end"], where)
        if end <= start:
            raise SchemaError(f"{where}: window_end must be after window_start")
        total = _number(row["total_mm"], where)
        if total < 0:
            raise SchemaError(f"{where}: negative rainfall")
        if row["station_id"] in seen:
            raise SchemaError(f"{where}: duplicate station_id {row['station_id']}")
        seen.add(row["station_id"])
        stations.append(RainStation(
            station_id=row["station_id"], name=row["name"], lat=_number(row["lat"], where),
            lon=_number(row["lon"], where), district=row["district"], window_start=start,
            window_end=end, total_mm=total, source_url=row["source_url"],
            provenance=_provenance(row["provenance"], where),
            location_note=row.get("location_note", "") or "",
        ))
    if not stations:
        raise SchemaError(f"{path}: no stations")
    return stations


def load_hourly(path: str | Path) -> list[HourlyRain]:
    """Read and validate an hourly profile or forecast CSV (contract C5)."""
    rows: list[HourlyRain] = []
    required = ("station_id", "time", "precipitation_mm", "source_url", "provenance")
    for i, row in enumerate(_read_csv(path), start=2):
        where = f"{path} line {i}"
        _require(row, required, where)
        mm = _number(row["precipitation_mm"], where)
        if mm < 0:
            raise SchemaError(f"{where}: negative rainfall")
        issued = _time(row["issued_at"], where) if row.get("issued_at") else None
        rows.append(HourlyRain(row["station_id"], _time(row["time"], where), mm, row["source_url"],
                               _provenance(row["provenance"], where), issued))
    return rows


def load_peak_measured(path: str | Path) -> dict[str, MeasuredPeak]:
    """Read ``rain_peak_measured.csv``: measured peak rainfall per gauge (optional input).

    Columns ``station_id, peak_hours, peak_mm, source_url, provenance``. Used by the
    ``measured`` peak rule, where a row overrides the gauge's profile-derived peak.
    """
    out: dict[str, MeasuredPeak] = {}
    required = ("station_id", "peak_hours", "peak_mm", "source_url", "provenance")
    for i, row in enumerate(_read_csv(path), start=2):
        where = f"{path} line {i}"
        _require(row, required, where)
        hours = _number(row["peak_hours"], where)
        if hours <= 0 or hours != int(hours):
            raise SchemaError(f"{where}: peak_hours must be a positive whole number")
        mm = _number(row["peak_mm"], where)
        if mm < 0:
            raise SchemaError(f"{where}: negative rainfall")
        if row["station_id"] in out:
            raise SchemaError(f"{where}: duplicate station_id {row['station_id']}")
        out[row["station_id"]] = MeasuredPeak(row["station_id"], int(hours), mm, row["source_url"],
                                              _provenance(row["provenance"], where))
    return out


# --------------------------------------------------------------------------------- geometry
def _to_xy(lat: float, lon: float, lat0: float, lon0: float) -> tuple[float, float]:
    """Local equirectangular projection in metres around (lat0, lon0)."""
    k = math.pi / 180.0 * EARTH_RADIUS_M
    return (lon - lon0) * k * math.cos(math.radians(lat0)), (lat - lat0) * k


def point_to_polyline_m(lat: float, lon: float, polyline: Sequence[tuple[float, float]]) -> float:
    """Shortest distance (m) from a point to a polyline of ``(lat, lon)`` vertices."""
    if len(polyline) == 1:
        return haversine_m(lat, lon, *polyline[0])
    best = math.inf
    for (alat, alon), (blat, blon) in zip(polyline, polyline[1:], strict=False):
        ax, ay = _to_xy(alat, alon, lat, lon)
        bx, by = _to_xy(blat, blon, lat, lon)
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        t = 0.0 if seg2 == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / seg2))
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def snap_points(network: RoadNetwork, points: Sequence[FloodedPoint],
                radius_m: float | Mapping[str, float]) -> dict[str, list[str]]:
    """Candidate links within the snapping radius of each point, nearest first (empty if none).

    ``radius_m`` is one radius for all points or a radius per point identifier.
    """
    out: dict[str, list[str]] = {}
    for p in points:
        radius = radius_m[p.point_id] if isinstance(radius_m, Mapping) else radius_m
        dists = []
        for lid, link in network.links.items():
            d = point_to_polyline_m(p.lat, p.lon, link.geometry)
            if d <= radius:
                dists.append((d, lid))
        out[p.point_id] = [lid for _, lid in sorted(dists)]
    return out


def nearest_station(lat: float, lon: float, stations: Sequence[RainStation]) -> RainStation:
    return min(stations, key=lambda s: (haversine_m(lat, lon, s.lat, s.lon), s.station_id))


COORD_DECIMALS = 6
DISTRICT_ZONE_PREFIX = "district:"


def gauge_zones(stations: Sequence[RainStation]) -> dict[str, list[str]]:
    """Rainfall zones: zone id -> member gauge ids.

    Gauges at identical coordinates (to ``COORD_DECIMALS`` decimals) cannot be told apart by a
    Thiessen partition, so they form one zone whose id joins the sorted member ids with ``+``
    (e.g. ``AKOM-CRS+AKOM-CTL``); its rainfall is the mean of the members' peaks
    (:func:`zone_rainfall`). Every other gauge is its own zone.
    """
    groups: dict[tuple[float, float], list[str]] = {}
    for s in stations:
        groups.setdefault((round(s.lat, COORD_DECIMALS), round(s.lon, COORD_DECIMALS)),
                          []).append(s.station_id)
    return {"+".join(sorted(ids)): sorted(ids) for ids in groups.values()}


def colocated_notes(zones: Mapping[str, Sequence[str]]) -> list[str]:
    return [f"{' and '.join(members)} have identical coordinates; merged into rainfall zone "
            f"{zid} (rainfall = mean of their peaks)"
            for zid, members in zones.items() if len(members) > 1]


def zone_rainfall(peak_mm: Mapping[str, float], zones: Mapping[str, Sequence[str]]
                  ) -> dict[str, float]:
    """Per-gauge peaks plus the mean peak of every merged zone (keyed by zone id)."""
    out = dict(peak_mm)
    for zid, members in zones.items():
        known = [peak_mm[m] for m in members if m in peak_mm]
        if len(members) > 1 and known:
            out[zid] = float(statistics.fmean(known))
    return out


def _zone_points(stations: Sequence[RainStation]) -> list[tuple[str, float, float]]:
    by_id = {s.station_id: s for s in stations}
    return [(zid, by_id[m[0]].lat, by_id[m[0]].lon) for zid, m in gauge_zones(stations).items()]


def _nearest_zone(lat: float, lon: float, points: Sequence[tuple[str, float, float]]) -> str:
    return min(points, key=lambda z: (haversine_m(lat, lon, z[1], z[2]), z[0]))[0]


def thiessen_zones(network: RoadNetwork, stations: Sequence[RainStation]) -> RoadNetwork:
    """Copy of ``network`` whose hydrological links take rainfall from the nearest gauge zone.

    ``HydroLink.district`` becomes the zone identifier (a gauge id, or the joint id of co-located
    gauges, see :func:`gauge_zones`); ``RoadLink.district`` and node districts (used for coverage,
    equity and alerts) are left unchanged.
    """
    if not stations:
        raise ValueError("at least one rain station is required")
    points = _zone_points(stations)
    copy = RoadNetwork.from_dict(network.to_dict())
    for lid, link in copy.links.items():
        if link.hydro is None:
            continue
        lat, lon = copy.link_midpoint(lid)
        link.hydro = dataclasses.replace(link.hydro, district=_nearest_zone(lat, lon, points))
    return copy


def district_mean_zones(network: RoadNetwork, stations: Sequence[RainStation]) -> RoadNetwork:
    """Sensitivity zoning: a hydrological link takes the mean peak of the gauges in its
    administrative district (zone ``district:<name>``, see :func:`district_rainfall`); links in a
    district without a gauge fall back to the nearest gauge zone."""
    if not stations:
        raise ValueError("at least one rain station is required")
    points = _zone_points(stations)
    gauged = {s.district for s in stations}
    copy = RoadNetwork.from_dict(network.to_dict())
    for lid, link in copy.links.items():
        if link.hydro is None:
            continue
        if link.district in gauged:
            zone = DISTRICT_ZONE_PREFIX + link.district
        else:
            zone = _nearest_zone(*copy.link_midpoint(lid), points)
        link.hydro = dataclasses.replace(link.hydro, district=zone)
    return copy


def district_rainfall(peak_mm: Mapping[str, float], stations: Sequence[RainStation]
                      ) -> dict[str, float]:
    """Zone rainfall for :func:`district_mean_zones`: gauge zones plus district means."""
    out = zone_rainfall(peak_mm, gauge_zones(stations))
    by_district: dict[str, list[float]] = {}
    for s in stations:
        by_district.setdefault(s.district, []).append(peak_mm[s.station_id])
    out.update({DISTRICT_ZONE_PREFIX + d: float(statistics.fmean(v))
                for d, v in by_district.items()})
    return out


# --------------------------------------------------------------------------------- rainfall
HOUR = timedelta(hours=1)


def hour_end_series(rows: Iterable[HourlyRain], start: datetime, end: datetime) -> list[float]:
    """Hourly rainfall inside ``[start, end)`` from rows labelled at the END of their hour.

    Open-Meteo (ERA5 reanalysis and ECMWF single runs) reports hourly precipitation as the sum over
    the PRECEDING hour: the row labelled ``T`` holds the rain of ``(T - 1 h, T]``. Each labelled
    hour that overlaps the window contributes its value weighted by the fraction of the hour that
    lies inside the window, so a window ending at 04:30 takes half of the 05:00 row and nothing is
    lost to truncation. Missing hours count as 0. Values are returned in time order.
    """
    by_label = {r.time: r.precipitation_mm for r in rows}
    t = start.replace(minute=0, second=0, microsecond=0) + HOUR
    out: list[float] = []
    while t - HOUR < end:
        weight = (min(t, end) - max(t - HOUR, start)) / HOUR
        if weight > 0:
            out.append(by_label.get(t, 0.0) * weight)
        t += HOUR
    return out


def _overlaps(row: HourlyRain, start: datetime, end: datetime) -> bool:
    """Whether the hour ending at ``row.time`` overlaps ``[start, end)``."""
    return row.time > start and row.time - HOUR < end


def peak_sum(values: Sequence[float], hours: int) -> float:
    """Largest sum of ``hours`` consecutive hourly values (all values if fewer)."""
    if not values:
        return 0.0
    if len(values) <= hours:
        return float(sum(values))
    return float(max(sum(values[i:i + hours]) for i in range(len(values) - hours + 1)))


@dataclass
class PeakRainfall:
    peak_mm: dict[str, float]
    share: dict[str, float]
    notes: list[str]
    rule: dict[str, str] = dataclasses.field(default_factory=dict)
    """Rule that produced each gauge's peak: ``profile``, ``profile_median`` (profile sums to zero,
    median share of the other gauges), ``fixed_share`` or ``measured``."""


def peak_rainfall_by_zone(
    stations: Sequence[RainStation],
    profile: Sequence[HourlyRain],
    hours: int = 3,
    fixed_share: float | None = None,
    measured: Mapping[str, MeasuredPeak] | None = None,
) -> PeakRainfall:
    """Peak ``hours`` rainfall per gauge: measured total times the profile's peak share.

    The profile is read with the hour-end convention of :func:`hour_end_series` over the gauge's
    own accumulation window.

    ``fixed_share`` replaces the profile-derived share for every gauge. ``measured`` (from
    :func:`load_peak_measured`) overrides the result per gauge with a measured peak where one is
    given; its share is then ``peak_mm / total_mm``. A gauge whose profile sums to zero takes the
    median profile share of the other gauges, and a note records it.
    """
    measured = dict(measured or {})
    ids = {s.station_id for s in stations}
    unknown = sorted(set(measured) - ids)
    if unknown:
        raise SchemaError(f"measured peaks for unknown stations: {', '.join(unknown)}")
    for m in measured.values():
        if m.peak_hours != hours:
            raise SchemaError(f"measured peak of {m.station_id} covers {m.peak_hours} h, the "
                              f"preregistration uses {hours} h")
    shares: dict[str, float | None] = {}
    rule: dict[str, str] = {}
    notes: list[str] = []
    for s in stations:
        sid = s.station_id
        if sid in measured:
            peak = measured[sid].peak_mm
            shares[sid] = peak / s.total_mm if s.total_mm > 0 else 0.0
            rule[sid] = "measured"
            if peak > s.total_mm:
                notes.append(f"{sid}: measured {hours} h peak {peak:.1f} mm exceeds the event "
                             f"total {s.total_mm:.1f} mm")
            continue
        if fixed_share is not None:
            shares[sid], rule[sid] = fixed_share, "fixed_share"
            continue
        rows = [r for r in profile if r.station_id == sid]
        series = hour_end_series(rows, s.window_start, s.window_end)
        total = sum(series)
        shares[sid] = peak_sum(series, hours) / total if total > 0 else None
        rule[sid] = "profile"
    known = [v for sid, v in shares.items() if v is not None and rule[sid] == "profile"]
    fallback = statistics.median(known) if known else 1.0
    for sid, v in shares.items():
        if v is None:
            shares[sid], rule[sid] = fallback, "profile_median"
            notes.append(f"{sid}: profile sums to zero in the event window; median share "
                         f"{fallback:.3f} used")
    final = {sid: float(v) for sid, v in shares.items()}  # type: ignore[arg-type]
    peak_mm = {s.station_id: (measured[s.station_id].peak_mm if s.station_id in measured
                              else s.total_mm * final[s.station_id]) for s in stations}
    return PeakRainfall(peak_mm, final, notes, rule)


def forecast_peak_by_zone(
    stations: Sequence[RainStation],
    forecast: Sequence[HourlyRain],
    start: datetime,
    end: datetime,
    hours: int = 3,
) -> dict[str, float]:
    """Peak ``hours`` forecast rainfall per gauge within ``[start, end)`` (hour-end labels).

    Gauges without forecast rows take the median of the others.
    """
    out: dict[str, float | None] = {}
    for s in stations:
        rows = [r for r in forecast if r.station_id == s.station_id and _overlaps(r, start, end)]
        out[s.station_id] = peak_sum(hour_end_series(rows, start, end), hours) if rows else None
    known = [v for v in out.values() if v is not None]
    fallback = statistics.median(known) if known else 0.0
    return {k: (fallback if v is None else float(v)) for k, v in out.items()}

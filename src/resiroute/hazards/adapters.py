"""Parsers for open-data feeds.

* NASA FIRMS active-fire CSV (``latitude, longitude, frp, acq_date, acq_time, confidence``)
* AFAD earthquake event JSON (``eventID, latitude, longitude, depth, magnitude, date``)
* Field reports JSON (ResiRoute schema)

Parsers are pure functions on text so that they can be tested and reused with any transport
(HTTP download, message queue, file drop).
"""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime

from resiroute.hazards.earthquake import EarthquakeEvent
from resiroute.hazards.field_reports import FieldReport
from resiroute.hazards.wildfire import FireHotspot

FIRMS_CONFIDENCE = {"l": "low", "n": "nominal", "h": "high"}


def _firms_confidence(raw: str) -> str:
    raw = (raw or "").strip().lower()
    if raw in FIRMS_CONFIDENCE:
        return FIRMS_CONFIDENCE[raw]
    if raw.isdigit():  # MODIS numeric confidence 0-100
        value = int(raw)
        return "low" if value < 30 else "high" if value >= 80 else "nominal"
    return "nominal"


def parse_firms_csv(text: str, source: str = "FIRMS") -> list[FireHotspot]:
    """Parse a NASA FIRMS CSV export (VIIRS or MODIS)."""
    hotspots = []
    for row in csv.DictReader(io.StringIO(text)):
        acq_time = row.get("acq_time", "0000").zfill(4)
        observed = datetime.strptime(f"{row['acq_date']} {acq_time}", "%Y-%m-%d %H%M").replace(
            tzinfo=UTC
        )
        hotspots.append(
            FireHotspot(
                lat=float(row["latitude"]),
                lon=float(row["longitude"]),
                frp_mw=float(row.get("frp") or 0.0),
                observed_at=observed,
                source=source,
                confidence=_firms_confidence(row.get("confidence", "")),
            )
        )
    return hotspots


def _parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def parse_afad_events(text: str) -> list[EarthquakeEvent]:
    """Parse the AFAD event service JSON (list of events)."""
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("events", [data])
    return [
        EarthquakeEvent(
            event_id=str(e.get("eventID") or e.get("eventId") or e.get("id")),
            lat=float(e["latitude"]),
            lon=float(e["longitude"]),
            depth_km=float(e.get("depth", 10.0)),
            magnitude=float(e["magnitude"]),
            origin_time=_parse_time(e["date"]),
            source="AFAD",
        )
        for e in data
    ]


def parse_field_reports(text: str) -> list[FieldReport]:
    """Parse ResiRoute field-report JSON."""
    return [
        FieldReport(
            report_id=r["id"],
            link_id=r["link_id"],
            kind=r["kind"],
            reported_at=_parse_time(r["reported_at"]),
            source=r.get("source", "driver"),
            verified_at=_parse_time(r["verified_at"]) if r.get("verified_at") else None,
            cleared=bool(r.get("cleared", False)),
        )
        for r in json.loads(text)
    ]

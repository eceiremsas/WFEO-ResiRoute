"""Waze Closure and Incident Feed Specification (CIFS) output (proposal, section 7).

Approved civil closures are published as ``ROAD_CLOSED`` incidents with polyline, direction and
validity window. Waze and Google Maps then offer alternative routes. The feed is submitted by the
authority through the official Waze for Cities partnership.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from resiroute.decision.workflow import Recommendation, RecommendationKind, require_approved
from resiroute.network.model import RoadNetwork

EXERCISE_MARK = "TATBİKAT / EXERCISE (ResiRoute): "
"""Prefix of every incident description: the feed comes from a demonstrator exercise."""


def _polyline(network: RoadNetwork, link_id: str) -> str:
    return " ".join(f"{lat:.6f} {lon:.6f}" for lat, lon in network.links[link_id].geometry)


def build_cifs_incidents(
    closures: list[Recommendation],
    network: RoadNetwork,
    start: datetime,
    duration: timedelta = timedelta(hours=6),
) -> list[dict]:
    require_approved(closures)
    return [cifs_incident_draft(rec, network, start, duration) for rec in closures]


def cifs_incident_draft(
    rec: Recommendation,
    network: RoadNetwork,
    start: datetime,
    duration: timedelta = timedelta(hours=6),
) -> dict:
    """One CIFS incident for a closure, without the approval check.

    Only for a client that applies the approval itself and publishes the incident once the
    closure is approved (static dashboard). Dissemination uses :func:`build_cifs_incidents`.
    """
    if rec.kind is not RecommendationKind.CIVIL_CLOSURE:
        raise ValueError(f"{rec.rec_id} is not a civil closure")
    lid = rec.payload["link_id"]
    link = network.links[lid]
    reason = rec.payload.get("reason", "safety")
    return {
        "id": f"resiroute-{rec.scenario_id}-{lid}",
        "type": "ROAD_CLOSED",
        "subtype": "ROAD_CLOSED_HAZARD",
        "polyline": _polyline(network, lid),
        "street": link.name,
        "direction": "BOTH_DIRECTIONS",
        "starttime": start.replace(microsecond=0).isoformat(),
        "endtime": (start + duration).replace(microsecond=0).isoformat(),
        # Waze shows the description to drivers: it carries the exercise mark and the source.
        "description": EXERCISE_MARK + (
            "Sel riski nedeniyle kapalı / Closed due to flood risk"
            if reason == "safety"
            else "Acil koridor: araç trafiğine kapalı, acil araçlar hariç / "
                 "Emergency corridor: closed to traffic except emergency vehicles"
        ),
        "reference": rec.rec_id,
    }


def build_cifs_json(closures: list[Recommendation], network: RoadNetwork, start: datetime,
                    duration: timedelta = timedelta(hours=6)) -> str:
    return json.dumps({"incidents": build_cifs_incidents(closures, network, start, duration)},
                      ensure_ascii=False, indent=2)


def build_cifs_xml(closures: list[Recommendation], network: RoadNetwork, start: datetime,
                   duration: timedelta = timedelta(hours=6)) -> str:
    return incidents_to_xml(build_cifs_incidents(closures, network, start, duration))


def incidents_to_xml(incidents: list[dict]) -> str:
    """Serialise CIFS incident dictionaries as a CIFS XML document."""
    root = ET.Element("incidents")
    for inc in incidents:
        el = ET.SubElement(root, "incident", id=inc["id"])
        for key in ("type", "subtype", "description", "street", "reference"):
            ET.SubElement(el, key).text = inc[key]
        loc = ET.SubElement(el, "location")
        ET.SubElement(loc, "street").text = inc["street"]
        ET.SubElement(loc, "polyline").text = inc["polyline"]
        ET.SubElement(loc, "direction").text = inc["direction"]
        ET.SubElement(el, "starttime").text = inc["starttime"]
        ET.SubElement(el, "endtime").text = inc["endtime"]
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")

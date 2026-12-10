"""OASIS Common Alerting Protocol 1.2 (proposal, section 7).

One ``alert`` with one ``info`` block per language (TR, EN, AR, FA). Suitable for mobile alert
channels (cell broadcast, LBS-SMS) without requiring an app. Only approved public-alert decisions
can be serialised.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from resiroute.decision.roles import approving_roles, role_label
from resiroute.decision.workflow import Recommendation, RecommendationKind, require_approved
from resiroute.dissemination.i18n import LANGUAGES, render
from resiroute.dissemination.places import link_place
from resiroute.dissemination.sms import local_time
from resiroute.network.model import RoadNetwork

CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"
DEFAULT_SENDER = "resiroute-demo@example.org"
#: Public page of the demonstrator (CAP ``web``); exercise material only.
DEFAULT_WEB = "https://eceiremsas.github.io/WFEO-ResiRoute/"
VALID_STATUS = {"Actual", "Exercise", "System", "Test", "Draft"}
#: Message kinds: CAP msgType, text-key suffix (i18n) and responseType.
MESSAGE_KINDS: dict[str, tuple[str, str, str]] = {
    "alert": ("Alert", "", "Avoid"),
    "update": ("Update", "", "Avoid"),
    "clear": ("Update", "_clear", "AllClear"),
    "cancel": ("Cancel", "_cancel", "None"),
}
TEMPLATE_PLACEHOLDERS = ("{{identifier}}", "{{sent}}", "{{expires}}", "{{references}}",
                         "{{approver}}", "{{n}}", "{{districts}}", "{{roads}}", "{{areas}}")
_AREAS_MARK = "__RESIROUTE_AREAS__"


def _cap_time(dt: datetime) -> str:
    """CAP DateTime in Turkish local time (+03:00), without fractional seconds."""
    if dt.tzinfo is None:
        raise ValueError("CAP timestamps must be timezone-aware")
    return local_time(dt).replace(microsecond=0).isoformat()


def _hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Convex hull (Andrew's monotone chain), counter-clockwise, not closed."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    upper: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def district_polygon(network: RoadNetwork, district: str) -> str:
    """Closed ring (``lat,lon`` pairs) around one district: the convex hull of its road nodes.

    Limitation: no official district boundary is bundled (the demonstration network is a
    synthetic lattice), so the hull of the district's own nodes stands in for it. Unlike the
    earlier bounding box of all alert districts, it does not reach into neighbouring
    districts' interiors; a real deployment should load the boundary polygons (for example
    OpenStreetMap ``admin_level=6``) and use them here.
    """
    pts = [(n.lat, n.lon) for n in network.nodes.values() if n.district == district]
    pts = pts or [(n.lat, n.lon) for n in network.nodes.values()]
    ring = _hull(pts)
    if len(ring) < 3:  # degenerate: a small box around the point(s)
        lat, lon = pts[0]
        ring = [(lat - 0.002, lon - 0.002), (lat - 0.002, lon + 0.002),
                (lat + 0.002, lon + 0.002), (lat + 0.002, lon - 0.002)]
    ring.append(ring[0])
    return " ".join(f"{lat:.5f},{lon:.5f}" for lat, lon in ring)


def district_polygons(network: RoadNetwork, districts: list[str]) -> dict[str, str]:
    return {d: district_polygon(network, d) for d in districts}


def road_names(network: RoadNetwork, link_ids: list[str]) -> list[str]:
    """Street names of the closed links, each once, in order."""
    names: list[str] = []
    for lid in link_ids:
        if lid in network.links:
            name = link_place(network, lid)["name"]
            if name not in names:
                names.append(name)
    return names


def approver_label(alert: Recommendation) -> str:
    """English label of the role that approved ``alert`` (its competent role if none was
    recorded). Public CAP messages name this body, not the operator."""
    role = alert.decided_role or approving_roles(alert.kind.value, alert.payload)[0]
    return role_label(role, "en")


def build_cap_alert(
    alert: Recommendation,
    network: RoadNetwork,
    sent: datetime | None = None,
    status: str = "Exercise",
    valid_for: timedelta = timedelta(hours=6),
    sender: str = DEFAULT_SENDER,
    languages: tuple[str, ...] = tuple(LANGUAGES),
    kind: str = "alert",
    references: tuple[str, ...] = (),
) -> str:
    """Serialise an approved public alert as CAP 1.2 XML.

    ``sent`` defaults to the approval time of the alert (printed in +03:00). ``kind`` is
    ``alert``, ``update``, ``clear`` (all clear: Update with responseType AllClear) or
    ``cancel``; the last three need ``references`` (``sender,identifier,sent`` of earlier
    messages, as CAP 1.2 prescribes).
    """
    require_approved([alert])
    sent = sent or alert.decided_at
    if sent is None:
        raise ValueError("an approved alert carries its approval time")
    if kind != "alert" and not references:
        raise ValueError(f"a CAP {kind} message must reference the message it replaces")
    districts = list(alert.payload.get("districts", []))
    links = list(alert.payload.get("closed_links", []))
    msg_type = MESSAGE_KINDS[kind][0]
    return _cap_document(
        alert, sent, status, sender, languages, kind,
        identifier=f"RESIROUTE-{alert.scenario_id}-{alert.rec_id}-{msg_type}-"
                   f"{local_time(sent):%Y%m%dT%H%M%S}",
        sent_text=_cap_time(sent), expires_text=_cap_time(sent + valid_for),
        references=" ".join(references), approver=approver_label(alert),
        district_text=", ".join(districts) or "—", n_text=str(len(links)),
        roads_text=", ".join(road_names(network, links)) or "—",
        areas=district_polygons(network, districts))


def build_cap_template(
    alert: Recommendation,
    network: RoadNetwork,
    status: str = "Exercise",
    sender: str = DEFAULT_SENDER,
    languages: tuple[str, ...] = tuple(LANGUAGES),
    kind: str = "alert",
) -> str:
    """CAP 1.2 skeleton for a client that applies the approval itself (static dashboard).

    The template is *not* a dissemination and carries no approval. The client fills the
    placeholders (:data:`TEMPLATE_PLACEHOLDERS`) from the approved items only, XML-escaping
    the values, and publishes nothing while the alert itself is unapproved (contract C10):
    ``{{sent}}`` and ``{{expires}}`` from the issue time, ``{{references}}`` (the element is
    dropped when empty), the approving role, the count, districts and street names of the ticked
    closures, and ``{{areas}}`` with one ``area`` per district (polygons shipped separately,
    :func:`district_polygons`). ``kind`` as in :func:`build_cap_alert`; the message type is
    fixed in the template.
    """
    return _cap_document(
        alert, None, status, sender, languages, kind,
        identifier="{{identifier}}", sent_text="{{sent}}", expires_text="{{expires}}",
        references="{{references}}", approver="{{approver}}", district_text="{{districts}}",
        n_text="{{n}}", roads_text="{{roads}}", areas=None)


def area_xml(district: str, polygon: str, indent: str = "    ") -> str:
    """One CAP ``area`` element as the template expects it (the browser builds the same)."""
    esc = district.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (f"{indent}<area>\n{indent}  <areaDesc>{esc}</areaDesc>\n"
            f"{indent}  <polygon>{polygon}</polygon>\n{indent}</area>")


def _cap_document(
    alert: Recommendation,
    sent: datetime | None,
    status: str,
    sender: str,
    languages: tuple[str, ...],
    kind: str,
    *,
    identifier: str,
    sent_text: str,
    expires_text: str,
    references: str,
    approver: str,
    district_text: str,
    n_text: str,
    roads_text: str,
    areas: dict[str, str] | None,
) -> str:
    if alert.kind is not RecommendationKind.PUBLIC_ALERT:
        raise ValueError("CAP alerts are built from public-alert recommendations")
    if status not in VALID_STATUS:
        raise ValueError(f"invalid CAP status '{status}'")
    if kind not in MESSAGE_KINDS:
        raise ValueError(f"unknown CAP message kind '{kind}'")
    msg_type, suffix, response = MESSAGE_KINDS[kind]

    ET.register_namespace("", CAP_NS)
    q = lambda tag: f"{{{CAP_NS}}}{tag}"  # noqa: E731
    root = ET.Element(q("alert"))

    def sub(parent, tag, text):
        el = ET.SubElement(parent, q(tag))
        el.text = text
        return el

    sub(root, "identifier", identifier)
    sub(root, "sender", sender)
    sub(root, "sent", sent_text)
    sub(root, "status", status)
    sub(root, "msgType", msg_type)
    sub(root, "scope", "Public")
    # The approving body, never the person: the message is public (KVKK); the name of the
    # operator stays in the internal audit trail. In the demonstrator the body is a role the
    # operator selected in an exercise, not the authority itself.
    sub(root, "note", f"Approved by {approver} (exercise role; decision {alert.rec_id}). "
                      "Generated by ResiRoute decision support. Exercise material from a "
                      "demonstrator; not issued by any authority.")
    if references:
        sub(root, "references", references)
    for lang in languages:
        info = ET.SubElement(root, q("info"))
        sub(info, "language", LANGUAGES[lang])
        sub(info, "category", "Met")
        sub(info, "category", "Transport")
        sub(info, "event", render(lang, "event"))
        sub(info, "responseType", response)
        sub(info, "urgency", "Immediate" if suffix == "" else "Past")
        sub(info, "severity", "Severe" if suffix == "" else "Minor")
        sub(info, "certainty", "Likely" if suffix == "" else "Observed")
        code = ET.SubElement(info, q("eventCode"))
        sub(code, "valueName", "ResiRouteEvent")
        sub(code, "value", "flood-road-closure")
        sub(info, "effective", sent_text)
        sub(info, "expires", expires_text)
        sub(info, "senderName", render(lang, "sender"))
        mark = f"{render(lang, 'exercise')}: " if status == "Exercise" else ""
        sub(info, "headline", mark + render(lang, "headline" + suffix, districts=district_text))
        sub(info, "description", mark + render(lang, "description" + suffix, n=n_text,
                                               roads=roads_text))
        sub(info, "instruction", render(lang, "instruction" + suffix))
        sub(info, "web", DEFAULT_WEB)
        sub(info, "contact", render(lang, "contact"))
        param = ET.SubElement(info, q("parameter"))
        sub(param, "valueName", "ResiRouteScenario")
        sub(param, "value", alert.scenario_id)
        if areas is None:
            sub(ET.SubElement(info, q("area")), "areaDesc", _AREAS_MARK)
        else:
            for district, polygon in areas.items():
                area = ET.SubElement(info, q("area"))
                sub(area, "areaDesc", district)
                sub(area, "polygon", polygon)
    ET.indent(root)
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
    if areas is None:
        xml = re.sub(rf"    <area>\s*<areaDesc>{_AREAS_MARK}</areaDesc>\s*</area>",
                     "{{areas}}", xml)
    return xml


def validate_cap(xml_text: str) -> list[str]:
    """Lightweight structural validation of a CAP 1.2 document; returns a list of problems."""
    problems: list[str] = []
    root = ET.fromstring(xml_text.split("?>", 1)[-1])
    ns = {"cap": CAP_NS}
    if root.tag != f"{{{CAP_NS}}}alert":
        return ["root element is not cap:alert"]
    for tag in ("identifier", "sender", "sent", "status", "msgType", "scope"):
        if root.find(f"cap:{tag}", ns) is None:
            problems.append(f"missing alert/{tag}")
    infos = root.findall("cap:info", ns)
    if not infos:
        problems.append("no info block")
    for info in infos:
        for tag in ("category", "event", "urgency", "severity", "certainty"):
            if info.find(f"cap:{tag}", ns) is None:
                problems.append(f"missing info/{tag}")
        for area in info.findall("cap:area", ns):
            poly = area.findtext("cap:polygon", default="", namespaces=ns).split()
            if poly and (len(poly) < 4 or poly[0] != poly[-1]):
                problems.append("polygon is not a closed ring of >= 4 points")
    return problems

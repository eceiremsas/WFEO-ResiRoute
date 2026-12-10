"""160-character SMS for outage mode (proposal, section 7).

Turkish letters such as ş, ğ, ı are not part of the GSM 03.38 default alphabet; a single such
letter switches the message to UCS-2 and cuts the limit to 70 characters. Messages are therefore
transliterated to the GSM-7 alphabet so that a full 160-character segment is available.

Every text names places a crew or a resident can act on (street, junction, district, landmark;
see :mod:`resiroute.dissemination.places`), never an engine id alone. Times are Turkish local
time (TRT, UTC+03:00, no daylight saving since 2016).

Public safety advice. "Do not enter water by car or on foot" and "do not pass the barriers"
follow the US National Weather Service: "It is NEVER safe to drive or walk into flood waters"
and "Never drive around the barriers blocking a flooded road"
(https://www.weather.gov/safety/flood-turn-around-dont-drown). The public text gives no transit
advice (no "use the metro"): ResiRoute does not know which line runs in a district at a given
hour, and several districts have no metro at all.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

from resiroute.decision.workflow import (
    VALID_FOR,
    Recommendation,
    RecommendationKind,
    require_approved,
)
from resiroute.dissemination.places import link_place, link_text, node_place, node_text
from resiroute.network.model import RoadNetwork

SMS_LIMIT = 160
#: Public texts are exercise material from a demonstrator, never an agency's alert: they
#: carry an exercise marker and the tool's own name, not the name of a real authority.
PUBLIC_PREFIX = "TATBIKAT-ResiRoute"
#: Turkish local time. Türkiye has kept UTC+03:00 all year since 2016.
TRT = timezone(timedelta(hours=3), "TRT")
#: Default validity of a public alert (hours); the operator can choose another.
DEFAULT_VALID_HOURS = 6

#: Short vehicle names for crew SMS, in Turkish/European usage (4x2 = two-wheel drive).
VEHICLE_SMS_TR = {
    "ambulance_2x4": "4x2 ambulans",
    "ambulance_4x4": "4x4 ambulans",
    "fire_high_water": "itfaiye yuksek su araci",
}

GSM7_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM7_EXTENDED = set("^{}\\[~]|€")

TRANSLITERATION = str.maketrans({
    "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G", "ı": "i", "İ": "I", "ç": "c",
    "â": "a", "î": "i", "û": "u", "→": ">", "–": "-", "—": "-", "’": "'", "“": '"', "”": '"',
})


def to_gsm7(text: str) -> str:
    """Transliterate to the GSM-7 alphabet; unknown characters become '?'."""
    out = text.translate(TRANSLITERATION)
    return "".join(ch if ch in GSM7_BASIC or ch in GSM7_EXTENDED else "?" for ch in out)


def gsm7_length(text: str) -> int:
    """Septet count (extension characters count twice)."""
    return sum(2 if ch in GSM7_EXTENDED else 1 for ch in text)


def fit(text: str, limit: int = SMS_LIMIT) -> str:
    text = to_gsm7(" ".join(text.split()))
    if gsm7_length(text) <= limit:
        return text
    while gsm7_length(text) > limit - 2:
        text = text[:-1]
    return text.rstrip() + ".."


def _first_fit(candidates: list[str], limit: int = SMS_LIMIT) -> str:
    """The first (most informative) candidate that fits one SMS; the last one is cut."""
    for text in candidates:
        text = to_gsm7(" ".join(text.split()))
        if gsm7_length(text) <= limit:
            return text
    return fit(candidates[-1], limit)


def local_time(dt: datetime | None) -> datetime:
    """An aware time in TRT (naive times are taken as UTC)."""
    dt = dt or datetime.now(UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(TRT)


def sms_time(dt: datetime | None) -> str:
    """``09:12`` in Turkish local time (an alert is read on the day it is sent)."""
    return f"{local_time(dt):%H:%M}"


# ---------------------------------------------------------------------------- public SMS

#: Public SMS. ``{{time}}`` is the issue time (TRT), ``{{hours}}`` the validity, ``{{districts}}``
#: and ``{{roads}}`` the districts and street names of the approved safety closures. The server
#: fills it in :func:`public_alert_text`; the offline dashboard fills the same template in the
#: browser (static-api.js, ``publicSms``) with the same rules (:func:`fill_public_sms`).
PUBLIC_SMS_TEMPLATE = (
    f"{PUBLIC_PREFIX} {{{{time}}}}, {{{{hours}}}} sa gecerli. Sel: {{{{districts}}}}. "
    "Kapali: {{roads}}. Suya aracla/yaya girmeyin, gereksiz yola cikmayin. Acil 112"
)
#: District text when no district name fits (or none is known).
NO_DISTRICT = "ilceniz"
#: Road text when no street name fits.
NO_ROAD = "bolgedeki yollar"
#: Printed in place of the issue time in the pre-printed decision book (filled in by hand).
BLANK_TIME = "__:__"


def _shorten(names: list[str], suffix) -> list[str]:
    """All names, then fewer names plus a marker (``+2`` or ``+2 ilce``), as candidates."""
    out = [", ".join(names)] if names else []
    for k in range(len(names) - 1, 0, -1):
        out.append(", ".join(names[:k]) + suffix(len(names) - k))
    return out


def fill_public_sms(template: str, districts: list[str], roads: list[str], time: str,
                    hours: int = DEFAULT_VALID_HOURS) -> str:
    """Fill the public SMS template (GSM-7 names, in order) so that it fits one SMS.

    Roads give way first (``+2`` = two more roads), then districts (``+2 ilce`` = two more
    districts; a marker that ends in a full stop would double the template's own);
    at least one street is kept whenever one fits. The issue time, the validity and the safety
    advice are never cut off the end.
    """
    base = template.replace("{{time}}", time).replace("{{hours}}", str(hours))
    district_opts = [*_shorten(districts, lambda k: f" +{k} ilce"), NO_DISTRICT]
    for road_opts in (_shorten(roads, lambda k: f" +{k}"), [NO_ROAD]):
        for d in district_opts:
            for r in road_opts:
                text = base.replace("{{districts}}", d).replace("{{roads}}", r)
                if gsm7_length(text) <= SMS_LIMIT:
                    return text
    return fit(base.replace("{{districts}}", NO_DISTRICT).replace("{{roads}}", NO_ROAD))


def sms_district(name: str) -> str:
    """A district or street name as it appears in an SMS (GSM-7, single spaces)."""
    return to_gsm7(" ".join(name.split()))


def unique(items: list[str]) -> list[str]:
    seen: list[str] = []
    for x in items:
        if x and x not in seen:
            seen.append(x)
    return seen


def alert_roads(alert: Recommendation, network: RoadNetwork | None) -> list[str]:
    """GSM-7 street names of the alert's closed links (each street once, in order)."""
    if network is None:
        return []
    return unique([sms_district(link_place(network, lid)["name"])
                   for lid in alert.payload.get("closed_links", []) if lid in network.links])


def public_alert_sms(alert: Recommendation, network: RoadNetwork | None = None,
                     hours: int = DEFAULT_VALID_HOURS) -> str:
    """Public SMS of an approved alert, issued at its approval time."""
    require_approved([alert])
    return public_alert_text(alert, network, issued=alert.decided_at, hours=hours)


def public_alert_text(alert: Recommendation, network: RoadNetwork | None = None,
                      issued: datetime | None = None, hours: int = DEFAULT_VALID_HOURS,
                      time_text: str | None = None) -> str:
    """Public SMS text without the approval check (draft for a client that applies it).

    ``issued`` is the approval time (printed in TRT); ``time_text`` overrides it, e.g. with
    :data:`BLANK_TIME` in the printed book.
    """
    if alert.kind is not RecommendationKind.PUBLIC_ALERT:
        raise ValueError("public SMS requires a public-alert recommendation")
    names = [sms_district(d) for d in alert.payload.get("districts", [])]
    time = time_text if time_text is not None else sms_time(issued)
    return fill_public_sms(PUBLIC_SMS_TEMPLATE, names, alert_roads(alert, network), time, hours)


def public_sms_template(alert: Recommendation) -> str:
    """Public SMS draft with its placeholders left for the browser to fill.

    The browser fills them from the approved safety closures only, with
    :func:`fill_public_sms`'s rules, so the text never names a district or a road that nobody
    approved; the snapshot ships the GSM-7 names (``sms_districts``, ``sms_roads``).
    """
    if alert.kind is not RecommendationKind.PUBLIC_ALERT:
        raise ValueError("public SMS requires a public-alert recommendation")
    shortest = (PUBLIC_SMS_TEMPLATE.replace("{{time}}", "00:00").replace("{{hours}}", "24")
                .replace("{{districts}}", NO_DISTRICT).replace("{{roads}}", NO_ROAD))
    if gsm7_length(shortest) > SMS_LIMIT:
        raise ValueError("public SMS template does not fit one SMS")
    return PUBLIC_SMS_TEMPLATE


# ------------------------------------------------------------------------------ crew SMS

def team_move_sms(move: Recommendation, network: RoadNetwork | None = None) -> str:
    require_approved([move])
    return team_move_text(move, network, issued=f"{local_time(move.decided_at):%H:%M}")


def move_destination(move: Recommendation, network: RoadNetwork | None, lang: str = "tr"
                     ) -> str:
    """Where a moved team goes, as a crew reads it (junction, district, landmark)."""
    p = move.payload
    node = p.get("to_node")
    if network is not None and node in network.nodes:
        return node_text(node_place(network, node, lang), lang)
    return f"{p.get('to_district') or '-'} ({'kavşak' if lang == 'tr' else 'junction'} {node})"


TEAM_TIME_PLACEHOLDER = "{{time}}"
"""Placeholder for the approval time in team SMS drafts; the static dashboard fills it."""


def team_move_text(move: Recommendation, network: RoadNetwork | None = None,
                   issued: str = TEAM_TIME_PLACEHOLDER) -> str:
    """Team SMS text without the approval check (draft for a client that applies it).

    ``EKIP T-USK-1 (4x2 ambulans): Uskudar > Beykoz. Hedef: A / B kavsagi (Okul S3 yakini)
    41.1234,29.0567. ~16 dk. Karar R0012 03:12, 3 sa gecerli.`` ``issued`` is the approval
    time (``HH:MM``, TRT) or :data:`TEAM_TIME_PLACEHOLDER`; the validity is the proposal's
    (:data:`~resiroute.decision.workflow.VALID_FOR`). Less important parts give way when it is
    too long; the decision, time and validity never do.
    """
    if move.kind is not RecommendationKind.TEAM_MOVE:
        raise ValueError("team SMS requires a team-move recommendation")
    p = move.payload
    vehicle = VEHICLE_SMS_TR.get(p.get("vehicle_class", ""), "")
    head = f"EKIP {p['team_id']}" + (f" ({vehicle})" if vehicle else "")
    route = f"{p.get('from_district') or '-'} > {p['to_district']}"
    minutes = f"~{round(float(p['travel_time_min']))} dk"
    hours = round(VALID_FOR.total_seconds() / 3600)
    tail = f"Karar {move.rec_id} {issued}, {hours} sa gecerli."
    node = p.get("to_node")
    if network is None or node not in network.nodes:
        return _first_fit([f"{head}: {route}, kavsak {node}. {minutes}. {tail}"])
    place = node_place(network, node)
    coords = f"{place['lat']:.4f},{place['lon']:.4f}"
    near = f" ({place['landmark']} yakini)" if place["landmark"] else ""
    return _first_fit([
        f"{head}: {route}. Hedef: {place['junction']}{near} {coords}. {minutes}. {tail}",
        f"{head}: {route}. Hedef: {place['junction']} {coords}. {minutes}. {tail}",
        f"{head} > {place['district']}: {place['junction']} {coords}. {minutes}. {tail}",
    ])


def closure_sms(closures: list[Recommendation], network: RoadNetwork | None = None
                ) -> list[str]:
    """One SMS per approved closure, so that each barrier crew gets one site it can act on."""
    require_approved(closures)
    return [closure_text(c, network, i, len(closures)) for i, c in enumerate(closures, 1)]


def closure_text(closure: Recommendation, network: RoadNetwork | None = None,
                 index: int = 1, total: int = 1) -> str:
    """Barrier-crew SMS without the approval check (draft for a client that applies it).

    ``KAPATMA 1/3 R0003: A, Beykoz (B ile C arasi) 41.1012,29.0871. Arac trafigine kapatin.``
    """
    p = closure.payload
    lid = p.get("link_id")
    action = ("Arac trafigine kapatin, acil araclar haric."
              if p.get("reason") == "corridor_priority" else "Arac trafigine kapatin.")
    head = f"KAPATMA {index}/{total} {closure.rec_id}:"
    if network is None or lid not in network.links:
        return _first_fit([f"{head} {p.get('name') or lid}, {p.get('district') or '-'}. {action}"])
    place = link_place(network, lid)
    coords = f"{place['lat']:.4f},{place['lon']:.4f}"
    short = {**place, "between": []}
    return _first_fit([
        f"{head} {link_text(place)} {coords}. {action}",
        f"{head} {link_text(short)} {coords}. {action}",
        f"{head} {link_text(short)}. {action}",
    ])

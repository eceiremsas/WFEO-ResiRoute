"""160-character SMS for outage mode (proposal, section 7).

Turkish letters such as ş, ğ, ı are not part of the GSM 03.38 default alphabet; a single such
letter switches the message to UCS-2 and cuts the limit to 70 characters. Messages are therefore
transliterated to the GSM-7 alphabet so that a full 160-character segment is available.
"""

from __future__ import annotations

import dataclasses

from resiroute.core.vehicles import VEHICLE_CLASSES
from resiroute.decision.workflow import Recommendation, RecommendationKind, require_approved

SMS_LIMIT = 160
#: Public texts are exercise material from a demonstrator, never an agency's alert: they
#: carry an exercise marker and the tool's own name, not the name of a real authority.
PUBLIC_PREFIX = "TATBIKAT - ResiRoute:"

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


def public_alert_sms(alert: Recommendation) -> str:
    require_approved([alert])
    return public_alert_text(alert)


def public_alert_text(alert: Recommendation) -> str:
    """Public SMS text without the approval check (draft for a client that applies it)."""
    if alert.kind is not RecommendationKind.PUBLIC_ALERT:
        raise ValueError("public SMS requires a public-alert recommendation")
    names = list(alert.payload.get("districts", []))
    n = len(alert.payload.get("closed_links", []))

    def render(shown: list[str], more: bool) -> str:
        districts = ", ".join(shown) + (" vd." if more else "") if shown else "ilceniz"
        return to_gsm7(" ".join((
            f"{PUBLIC_PREFIX} {districts} bolgesinde sel. {n} yol kapali. Yolculugu erteleyin, "
            f"metro kullanin, alt gecide girmeyin. Acil: 112").split()))

    # Drop trailing districts ("vd." = and others) rather than cutting the closure count or
    # the safety advice off the end of the message.
    for k in range(len(names), 0, -1):
        text = render(names[:k], k < len(names))
        if gsm7_length(text) <= SMS_LIMIT:
            return text
    return fit(render([], False))


def public_sms_template(alert: Recommendation) -> str:
    """Public SMS draft with ``{{n}}`` in place of the closure count (filled by the browser).

    The count is filled from the approved closures only; the text is otherwise identical to
    :func:`public_alert_text`.
    """
    # Rendered with a three-digit count so that any filled-in count still fits the SMS limit.
    draft = dataclasses.replace(alert, payload={**alert.payload, "closed_links": [""] * 100})
    template = public_alert_text(draft).replace(" 100 yol kapali", " {{n}} yol kapali", 1)
    if "{{n}}" not in template:
        raise ValueError("public SMS template lost its {{n}} placeholder")
    return template


def team_move_sms(move: Recommendation) -> str:
    require_approved([move])
    return team_move_text(move)


def team_move_text(move: Recommendation) -> str:
    """Team SMS text without the approval check (draft for a client that applies it)."""
    if move.kind is not RecommendationKind.TEAM_MOVE:
        raise ValueError("team SMS requires a team-move recommendation")
    p = move.payload
    vehicle = VEHICLE_CLASSES.get(p.get("vehicle_class", ""))
    label = f" - {vehicle.label_tr}" if vehicle else ""
    origin = p.get("from_district") or "-"
    return fit(
        f"EKIP {p['team_id']}{label}: {origin} > {p['to_district']}, kavsak {p['to_node']} "
        f"konuslanin. Sure ~{p['travel_time_min']} dk. Karar {move.rec_id}."
    )


def closure_sms(closures: list[Recommendation]) -> str:
    require_approved(closures)
    names = ", ".join(c.payload["link_id"] for c in closures[:8])
    more = f" +{len(closures) - 8}" if len(closures) > 8 else ""
    return fit(f"KAPATMA ({len(closures)}): {names}{more}. Bariyer ekipleri sevk edilsin.")

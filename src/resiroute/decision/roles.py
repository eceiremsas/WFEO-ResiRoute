"""Who may approve what: the competent body for each kind of recommendation in Istanbul.

The roles follow the institutional map of the submission (FEASIBILITY section 2.1):

=========================  ===========================================================
Recommendation             Approving role
=========================  ===========================================================
Ambulance team move        İl Sağlık SKKM (112) -- the provincial health EMS command
Fire team move             İBB İtfaiye
Closure on a city road     Emniyet (traffic police) together with İBB Ulaşım
Closure on a KGM road      KGM (motorways and trunk roads)
Public alert               Valilik / AFAD
=========================  ===========================================================

AKOM coordinates and sees everything but approves nothing. The 112 call centre has no approval
role either; the SKKM decides ambulance moves.

A role is a claim the operator makes in the demonstrator (there is no sign-in): the API and the
dashboard refuse an approval when the claimed role is not competent for the item, and the audit
records the role.
"""

from __future__ import annotations

from collections.abc import Mapping

ROLES: dict[str, dict[str, str]] = {
    "skkm": {"tr": "İl Sağlık SKKM (112)", "en": "Provincial Health EMS command (SKKM, 112)"},
    "itfaiye": {"tr": "İBB İtfaiye", "en": "IBB Fire Brigade"},
    "emniyet": {"tr": "Emniyet (Trafik)", "en": "Police (traffic)"},
    "ibb_ulasim": {"tr": "İBB Ulaşım", "en": "IBB Transport Department"},
    "kgm": {"tr": "KGM", "en": "Highways (KGM)"},
    "valilik": {"tr": "Valilik / AFAD", "en": "Governorship / AFAD"},
    "akom": {"tr": "AKOM (yalnız koordinasyon)", "en": "AKOM (coordination only)"},
}
"""Role keys and their labels, in the order the dashboard lists them."""

COORDINATION_ONLY = frozenset({"akom"})
"""Roles that see the queue but approve nothing."""

KGM_ROAD_CLASSES = frozenset({"motorway", "trunk"})
"""Road classes managed by KGM (Karayolları Genel Müdürlüğü); every other road is a city road."""

_ROAD_KINDS = frozenset({"civil_closure", "emergency_corridor", "reopen_candidate"})


def approving_roles(kind: str, payload: Mapping, road_class: str | None = None
                    ) -> tuple[str, ...]:
    """Roles competent to approve a recommendation of ``kind`` (empty: nobody may).

    ``road_class`` is the class of the recommendation's road link, if it has one.
    """
    if kind == "team_move":
        return ("itfaiye",) if payload.get("service") == "fire" else ("skkm",)
    if kind == "public_alert":
        return ("valilik",)
    if kind in _ROAD_KINDS:
        return ("kgm",) if road_class in KGM_ROAD_CLASSES else ("emniyet", "ibb_ulasim")
    return ()


def role_label(role: str, lang: str = "tr") -> str:
    """Label of a role key; an unknown key is returned unchanged."""
    labels = ROLES.get(role)
    return labels.get(lang, labels["en"]) if labels else role


class RoleError(ValueError):
    """The claimed role is unknown or not competent for the recommendation."""


def check_role(role: str, allowed: tuple[str, ...], rec_id: str = "") -> None:
    """Raise :class:`RoleError` unless ``role`` is a known role in ``allowed``."""
    if role not in ROLES:
        raise RoleError(f"unknown role '{role}'; known roles: {', '.join(ROLES)}")
    if role not in allowed:
        who = " or ".join(role_label(r, "en") for r in allowed) or "nobody"
        raise RoleError(f"{role_label(role, 'en')} may not approve {rec_id or 'this item'}; "
                        f"the competent role is {who}")

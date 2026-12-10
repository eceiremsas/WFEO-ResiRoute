"""Names a crew can act on: streets, junctions, landmarks and districts instead of engine ids.

Ambulance crews and barrier crews cannot drive to ``n0901`` or ``L0803h``. Every output that
names a place (team SMS, closure SMS, queue cards, decision book) uses these helpers:

* a **junction** is named after the streets that meet there (``A / B kavşağı``);
* a **road link** is named with its street name and, where known, the cross streets at both
  ends (``A, Beykoz (B ile C arası)``);
* a **landmark** is the nearest named facility or station within :data:`LANDMARK_RADIUS_M`.

OpenStreetMap links without a ``name`` tag fall back to ``isimsiz yol`` / ``unnamed road`` and
the coordinates, so a place is never described by an engine id alone.
"""

from __future__ import annotations

from functools import lru_cache

from resiroute.network.model import RoadNetwork, haversine_m

LANDMARK_RADIUS_M = 400.0
#: Higher classes name a junction first (an arterial is easier to find than a lane).
CLASS_RANK = {"motorway": 0, "trunk": 1, "arterial": 2, "primary": 2, "secondary": 3,
              "collector": 3, "tertiary": 4, "local": 5, "residential": 5}
UNNAMED = {"tr": "isimsiz yol", "en": "unnamed road"}


# OSM ``highway`` values that some imports copy into the name of an unnamed road.
OSM_ROAD_TYPES = frozenset(CLASS_RANK) | {"unclassified", "service", "living_street", "road",
                                          "track", "busway"}


def _named(name: str | None) -> str | None:
    name = (name or "").strip()
    if not name or name in OSM_ROAD_TYPES or name.removesuffix("_link") in OSM_ROAD_TYPES:
        return None
    return name


@lru_cache(maxsize=8)
def _incident(network: RoadNetwork) -> dict[str, list[tuple[int, str]]]:
    out: dict[str, list[tuple[int, str]]] = {}
    for link in network.links.values():
        rank = CLASS_RANK.get(link.road_class, 6)
        for node in (link.u, link.v):
            out.setdefault(node, []).append((rank, link.name))
    return out


def streets_at(network: RoadNetwork, node_id: str, exclude: str | None = None) -> list[str]:
    """Distinct street names meeting at a node, most important class first."""
    seen: list[str] = []
    for _, name in sorted(_incident(network).get(node_id, [])):
        name = _named(name)
        if name and name != exclude and name not in seen:
            seen.append(name)
    return seen


def junction_name(network: RoadNetwork, node_id: str, lang: str = "tr") -> str:
    """``A / B kavşağı`` (``A / B junction``); a single street, or coordinates as fallback."""
    streets = streets_at(network, node_id)[:2]
    if len(streets) == 2:
        return f"{streets[0]} / {streets[1]} " + ("kavşağı" if lang == "tr" else "junction")
    if streets:
        return streets[0]
    n = network.nodes[node_id]
    return f"{n.lat:.4f}, {n.lon:.4f}"


def landmark(network: RoadNetwork, node_id: str,
             radius_m: float = LANDMARK_RADIUS_M) -> str | None:
    """Nearest named facility or station (not a population cell) within ``radius_m``."""
    here = network.nodes[node_id]
    best: tuple[float, str] | None = None
    places = [(f.node, f.name) for f in network.facilities.values() if f.kind != "population"]
    places += [(s.node, s.name) for s in network.stations.values()]
    for node, name in places:
        n = network.nodes[node]
        d = haversine_m(here.lat, here.lon, n.lat, n.lon)
        if d <= radius_m and (best is None or d < best[0]):
            best = (d, name)
    return best[1] if best else None


def node_place(network: RoadNetwork, node_id: str, lang: str = "tr") -> dict:
    """Junction name, landmark, district and coordinates of a node."""
    n = network.nodes[node_id]
    return {"node": node_id, "junction": junction_name(network, node_id, lang),
            "landmark": landmark(network, node_id), "district": n.district,
            "lat": round(n.lat, 5), "lon": round(n.lon, 5)}


def link_place(network: RoadNetwork, link_id: str, lang: str = "tr") -> dict:
    """Street name, district, cross streets at both ends and midpoint of a road link."""
    link = network.links[link_id]
    name = _named(link.name)
    ends = []
    for node in (link.u, link.v):
        cross = streets_at(network, node, exclude=name)
        ends.append(cross[0] if cross else None)
    lat, lon = network.link_midpoint(link_id)
    return {"link": link_id, "name": name or UNNAMED.get(lang, UNNAMED["en"]),
            "named": name is not None, "district": link.district,
            "between": [e for e in ends if e] if all(ends) and ends[0] != ends[1] else [],
            "lat": round(lat, 5), "lon": round(lon, 5)}


def link_text(place: dict, lang: str = "tr") -> str:
    """``A, Beykoz (B ile C arası)`` / ``A, Beykoz (between B and C)``."""
    text = f"{place['name']}, {place['district']}"
    if place["between"]:
        a, b = place["between"]
        text += f" ({a} ile {b} arası)" if lang == "tr" else f" (between {a} and {b})"
    elif not place["named"]:
        text += f" ({place['lat']:.4f}, {place['lon']:.4f})"
    return text


def node_text(place: dict, lang: str = "tr") -> str:
    """``A / B kavşağı, Beykoz (Okul S3 yakını)``."""
    text = f"{place['junction']}, {place['district']}"
    if place["landmark"]:
        text += f" ({place['landmark']} yakını)" if lang == "tr" else f" (near {place['landmark']})"
    return text

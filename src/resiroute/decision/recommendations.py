"""Closure, corridor and reopening recommendations (proposal, section 6.3).

* **Emergency corridor** — links closed (or likely closed) to civilian cars but open to an
  emergency vehicle class.
* **Civil closure (safety)** — links (likely) closed to passenger cars: recommend closing them to
  civil traffic and publishing them to navigation apps.
* **Civil closure (corridor priority)** — closing a link to civil traffic removes congestion for
  emergency vehicles; links are ranked by the coverage they add.
* **Reopening candidate** — links the model still marks closed but post-event imagery shows dry.

No recommendation is applied automatically.
"""

from __future__ import annotations

from collections.abc import Mapping

from resiroute.access.coverage import GraphCache, service_coverage
from resiroute.core.status import LinkStatus
from resiroute.core.vehicles import CIVILIAN_REFERENCE_VEHICLE, EMERGENCY_VEHICLES
from resiroute.engine.passability import PassabilityResult
from resiroute.network.model import RoadNetwork

CIVIL_CONGESTION_FACTOR = 1.8
"""Travel-time multiplier for emergency vehicles on arterial/collector links shared with civil
traffic during an alert (assumption; to be calibrated with traffic counts)."""
CONGESTED_ROAD_CLASSES = {"arterial", "collector", "primary", "secondary", "trunk"}
BLOCKED = (LinkStatus.CLOSED, LinkStatus.LIKELY_CLOSED)


def emergency_corridors(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    out = []
    for lid, link in network.links.items():
        civ = passability.status(lid, CIVILIAN_REFERENCE_VEHICLE)
        if civ not in BLOCKED:
            continue
        open_for = [v for v in EMERGENCY_VEHICLES if v in passability.states
                    and passability.status(lid, v) is LinkStatus.NO_KNOWN_OBSTRUCTION]
        if open_for:
            out.append({
                "link_id": lid,
                "name": link.name,
                "district": link.district,
                "civil_status": civ.value,
                "open_for": open_for,
                "depth_p50_m": round(passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
                                     .depth_p50_m, 3),
            })
    return sorted(out, key=lambda x: (x["district"], x["link_id"]))


def safety_closures(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    out = []
    for lid in passability.links_with_status(CIVILIAN_REFERENCE_VEHICLE, *BLOCKED):
        st = passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
        link = network.links[lid]
        out.append({
            "link_id": lid,
            "name": link.name,
            "district": link.district,
            "status": st.status.value,
            "p_block": None if st.p_block is None else round(st.p_block, 3),
            "depth_p50_m": round(st.depth_p50_m, 3),
            "drivers": st.drivers,
        })
    return sorted(out, key=lambda x: (-(x["p_block"] or 0.0), x["link_id"]))


def civil_congestion(network: RoadNetwork, passability: PassabilityResult) -> dict[str, float]:
    """Assumed emergency travel-time multipliers from civil traffic on open busy links."""
    return {
        lid: CIVIL_CONGESTION_FACTOR
        for lid, link in network.links.items()
        if link.road_class in CONGESTED_ROAD_CLASSES
        and passability.status(lid, CIVILIAN_REFERENCE_VEHICLE) is LinkStatus.NO_KNOWN_OBSTRUCTION
    }


def corridor_priority_closures(
    network: RoadNetwork,
    passability: PassabilityResult,
    positions: Mapping[str, str] | None = None,
    service: str = "ambulance",
    top_n: int = 5,
    surge: Mapping[str, float] | None = None,
) -> list[dict]:
    """Rank busy links by the coverage gained when they are closed to civil traffic."""
    congestion = civil_congestion(network, passability)
    base_cache = GraphCache(network, passability, congestion)
    base = service_coverage(network, passability, service, positions, surge, cache=base_cache)
    ranked = []
    for lid in sorted(congestion):
        relieved = dict(congestion)
        relieved.pop(lid)
        cov = service_coverage(network, passability, service, positions, surge,
                               cache=GraphCache(network, passability, relieved))
        gain = cov.coverage - base.coverage
        if gain > 1e-9:
            link = network.links[lid]
            ranked.append({
                "link_id": lid,
                "name": link.name,
                "district": link.district,
                "coverage_gain": round(gain, 4),
                "coverage_with_closure": round(cov.coverage, 4),
                "coverage_congested": round(base.coverage, 4),
            })
    ranked.sort(key=lambda x: (-x["coverage_gain"], x["link_id"]))
    return ranked[:top_n]


def reopening_candidates(network: RoadNetwork, passability: PassabilityResult) -> list[dict]:
    """Links still (likely) closed for cars but observed dry by current post-event imagery."""
    dry: set[str] = set()
    for a in passability.assessments:
        if a.is_current(passability.computed_at):
            dry |= set(a.extras.get("observed_dry_links", []))
    out = []
    for lid in sorted(dry):
        st = passability.state(lid, CIVILIAN_REFERENCE_VEHICLE)
        if st.status in BLOCKED:
            out.append({"link_id": lid, "name": network.links[lid].name,
                        "district": network.links[lid].district, "model_status": st.status.value})
    return out

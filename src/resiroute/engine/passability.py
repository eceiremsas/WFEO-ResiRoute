"""Shared passability engine: which link is closed to which vehicle class?

For every link and vehicle class the engine combines

* the flood exceedance probability ``P_exceed`` from the Monte Carlo sample, and
* the direct blockage probabilities of all other plug-ins

as independent mechanisms::

    P_block = 1 - (1 - P_exceed) * prod_i (1 - p_i)

and maps the result to a status class. Data that is missing or stale never produces
"no known obstruction": flood-exposed links (underpasses, sags, torrent links) fall back to
"likely closed" when flood data is stale, links without hydrological data fall back to
"likely closed" whenever a flood assessment is active (unless the other hazards alone already
close them; ``p_block`` then stays ``None``), and any link whose blockage evidence comes from a
stale feed is marked not current.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from resiroute.core.status import LIKELY_CLOSED_THRESHOLD, LinkStatus, classify_status
from resiroute.core.vehicles import VEHICLE_CLASSES, VehicleClass, get_vehicle
from resiroute.hazards.base import HazardAssessment
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance, combine

FLOOD_EXPOSED_KINDS = {"underpass", "sag", "torrent"}
EVIDENCE_THRESHOLD = 0.05


@dataclass
class LinkState:
    link_id: str
    vehicle: str
    p_block: float | None
    status: LinkStatus
    data_current: bool
    depth_p50_m: float = 0.0
    depth_p90_m: float = 0.0
    velocity_p50_ms: float = 0.0
    drivers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "link_id": self.link_id,
            "vehicle": self.vehicle,
            "p_block": None if self.p_block is None else round(self.p_block, 4),
            "status": self.status.value,
            "data_current": self.data_current,
            "depth_p50_m": round(self.depth_p50_m, 3),
            "depth_p90_m": round(self.depth_p90_m, 3),
            "velocity_p50_ms": round(self.velocity_p50_ms, 3),
            "drivers": self.drivers,
        }


@dataclass
class PassabilityResult:
    """Per-vehicle link states produced by :func:`assess_passability`."""

    states: dict[str, dict[str, LinkState]]
    assessments: list[HazardAssessment]
    computed_at: datetime
    provenance: Provenance

    def state(self, link_id: str, vehicle: str) -> LinkState:
        return self.states[vehicle][link_id]

    def status(self, link_id: str, vehicle: str) -> LinkStatus:
        return self.states[vehicle][link_id].status

    def vehicles(self) -> list[str]:
        return list(self.states)

    def counts(self, vehicle: str) -> dict[str, int]:
        out = {s.value: 0 for s in LinkStatus}
        for st in self.states[vehicle].values():
            out[st.status.value] += 1
        return out

    def links_with_status(self, vehicle: str, *statuses: LinkStatus) -> list[str]:
        wanted = set(statuses)
        return [lid for lid, st in self.states[vehicle].items() if st.status in wanted]

    def differential_links(self, open_for: str, closed_for: str) -> list[str]:
        """Links with no known obstruction for ``open_for`` but (likely) closed for ``closed_for``.

        This is the proposal's distinctive finding: e.g. open for a large SUV, closed for a
        4x2 ambulance.
        """
        return [
            lid
            for lid, st in self.states[open_for].items()
            if st.status is LinkStatus.NO_KNOWN_OBSTRUCTION
            and self.states[closed_for][lid].status is not LinkStatus.NO_KNOWN_OBSTRUCTION
        ]

    def differential_same_threshold(self, open_for: str, closed_for: str,
                                    threshold: float = LIKELY_CLOSED_THRESHOLD) -> list[str]:
        """The differential with one probability threshold for both classes.

        :meth:`differential_links` compares status labels, and emergency classes are labelled
        "likely closed" from a lower probability (0.05) than civilian ones (0.10). Here both
        classes face ``threshold`` on current data, so the count reflects the vehicles'
        water limits alone.
        """
        out = []
        for lid, st in self.states[open_for].items():
            other = self.states[closed_for][lid]
            if not (st.data_current and other.data_current):
                continue
            if st.p_block is None or other.p_block is None:
                continue
            if st.p_block < threshold <= other.p_block:
                out.append(lid)
        return out


def assess_passability(
    network: RoadNetwork,
    assessments: Iterable[HazardAssessment],
    now: datetime,
    vehicles: Iterable[str] | None = None,
) -> PassabilityResult:
    """Combine hazard assessments into per-vehicle link states."""
    assessments = list(assessments)
    vehicle_objs: list[VehicleClass] = [
        get_vehicle(k) for k in (vehicles if vehicles is not None else VEHICLE_CLASSES)
    ]
    flood_assessments = [a for a in assessments if a.flood is not None]
    other_assessments = [a for a in assessments if a.flood is None]

    flood_exceed: dict[str, np.ndarray] = {}
    flood_rows: list[tuple[HazardAssessment, dict[str, int]]] = []
    for a in flood_assessments:
        index = {lid: i for i, lid in enumerate(a.flood.link_ids)}
        flood_rows.append((a, index))
        for v in vehicle_objs:
            ex = a.flood.exceedance(v)
            prev = flood_exceed.get((a.plugin, v.key))
            flood_exceed[(a.plugin, v.key)] = ex if prev is None else np.maximum(prev, ex)

    flood_p50 = {a.plugin: np.quantile(a.flood.depth_m, 0.5, axis=1) for a in flood_assessments}
    flood_p90 = {a.plugin: np.quantile(a.flood.depth_m, 0.9, axis=1) for a in flood_assessments}
    flood_v50 = {a.plugin: np.quantile(a.flood.velocity_ms, 0.5, axis=1)
                 for a in flood_assessments}

    states: dict[str, dict[str, LinkState]] = {}
    for v in vehicle_objs:
        per_link: dict[str, LinkState] = {}
        for link_id, link in network.links.items():
            remaining = 1.0
            drivers: list[str] = []
            current = True
            unknown = False
            d50 = d90 = v50 = 0.0
            for a, index in flood_rows:
                i = index.get(link_id)
                if i is None:
                    unknown = True
                    continue
                p = float(flood_exceed[(a.plugin, v.key)][i])
                remaining *= 1.0 - p
                d50 = max(d50, float(flood_p50[a.plugin][i]))
                d90 = max(d90, float(flood_p90[a.plugin][i]))
                v50 = max(v50, float(flood_v50[a.plugin][i]))
                if p >= EVIDENCE_THRESHOLD:
                    drivers.append(a.hazard)
                exposed = link.hydro is not None and link.hydro.kind in FLOOD_EXPOSED_KINDS
                if exposed and not a.is_current(now):
                    current = False
            other_remaining = 1.0
            for a in other_assessments:
                p = a.probability(link_id, v)
                if p <= 0.0:
                    continue
                remaining *= 1.0 - p
                other_remaining *= 1.0 - p
                if p >= EVIDENCE_THRESHOLD:
                    drivers.append(a.hazard)
                    if not a.is_current(now):
                        current = False
            p_block = None if unknown else 1.0 - remaining
            status = classify_status(p_block, data_current=current, emergency=v.emergency)
            if unknown and classify_status(1.0 - other_remaining, current,
                                           v.emergency) is LinkStatus.CLOSED:
                # Missing flood data can only add to the blockage: evidence from the other
                # hazards (e.g. a verified field report) that already closes the link stands.
                status = LinkStatus.CLOSED
            per_link[link_id] = LinkState(
                link_id=link_id,
                vehicle=v.key,
                p_block=p_block,
                status=status,
                data_current=current and not unknown,
                depth_p50_m=d50,
                depth_p90_m=d90,
                velocity_p50_ms=v50,
                drivers=sorted(set(drivers)),
            )
        states[v.key] = per_link

    provenance = combine(network.provenance, *(a.provenance for a in assessments)) if assessments \
        else network.provenance
    return PassabilityResult(states, assessments, now, provenance)

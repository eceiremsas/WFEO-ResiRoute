"""Pre-computed snapshot that lets the dashboard run without a server.

The dashboard normally talks to the FastAPI service. When it is opened straight from disk
(``file://``) or hosted on a static site such as GitHub Pages, it loads the snapshot written by
:func:`build_snapshot` instead and answers the same requests from it. Every number in the
snapshot comes from the same service code that the API uses; only the set of runs is fixed in
advance. Approvals, rejections and the hash-chained audit trail still happen in the browser.

The snapshot is stored as a compact JavaScript file (``window.RESIROUTE_SNAPSHOT = {...}``)
because browsers refuse ``fetch`` of local JSON files under ``file://``.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path

from resiroute import __version__
from resiroute.decision.workflow import RecommendationKind
from resiroute.dissemination.cap import MESSAGE_KINDS, build_cap_template, district_polygons
from resiroute.dissemination.decision_book import build_decision_book, decision_book_scenarios
from resiroute.dissemination.geojson import facilities_layer, links_layer, stations_layer
from resiroute.dissemination.places import link_place
from resiroute.dissemination.sms import (
    closure_text,
    public_sms_template,
    sms_district,
    team_move_text,
)
from resiroute.dissemination.waze import cifs_incident_draft, incidents_to_xml
from resiroute.service import ResiRouteService

WEB_DEMO_DIR = Path(__file__).resolve().parent / "web" / "demo"

STATUS_CODES = ("no_known_obstruction", "likely_closed", "closed")
OPTIONAL_HAZARDS = ("field_reports", "landslide", "wildfire")
DEFAULT_HAZARDS = ("field_reports", "flood")
#: Further scenarios offered in the static dashboard besides the live selection.
EXTRA_SCENARIOS = (
    "T025-D180-north_convective-working-wet",
    "T100-D180-north_convective-pump_failure-wet",
    "T050-D180-south_frontal-working-wet",
    "T010-D180-uniform-working-wet",
)
STATIC_PROPS = ("name", "road_class", "district", "structure", "hydro_kind")


def _hazard_sets() -> list[tuple[str, ...]]:
    sets = []
    for k in range(len(OPTIONAL_HAZARDS) + 1):
        for combo in combinations(OPTIONAL_HAZARDS, k):
            sets.append(tuple(sorted(("flood", *combo))))
    return sets


def _compact_links(layer: dict) -> list[list]:
    rows = []
    for f in layer["features"]:
        p = f["properties"]
        rows.append([
            STATUS_CODES.index(p["status"]),
            round(p["p_block"], 3),
            round(p["depth_p50_m"] or 0.0, 3),
            round(p["depth_p90_m"] or 0.0, 3),
            round(p["velocity_p50_ms"] or 0.0, 3),
            1 if p["data_current"] else 0,
            "|".join(p["drivers"] or []),
        ])
    return rows


def build_snapshot(n_samples: int = 400) -> tuple[dict, list[dict]]:
    """Compute every run offered by the static dashboard.

    Returns the snapshot and the briefs of the printed decision book (:func:`book_briefs`).
    """
    svc = ResiRouteService(n_samples=n_samples)
    live = svc.live_selection()
    vehicles = list(svc.meta()["vehicles"])
    vehicle_keys = [v["key"] for v in vehicles]

    plan: list[tuple[str, tuple[str, ...]]] = [(live["selected"], h) for h in _hazard_sets()]
    plan += [(sid, DEFAULT_HAZARDS) for sid in EXTRA_SCENARIOS if sid != live["selected"]]

    runs: dict[str, dict] = {}
    run_objects = {}
    for sid, hazards in plan:
        run = svc.run(sid, hazards)
        rid = run.scenario_meta["run_id"]
        run_objects[rid] = run
        positions_after: dict[str, str] = {}
        for service in run.relocation:
            positions_after |= run.relocation[service].positions_after
        cov = run.impacted["ambulance"]
        runs[rid] = {
            "scenario_id": sid,
            "hazards": list(hazards),
            "brief": run.brief(),
            "facilities": facilities_layer(svc.network, cov.covered, cov.times_s),
            "teams": stations_layer(svc.network, positions_after),
            "links": {v: _compact_links(links_layer(svc.network, run.passability, v))
                      for v in vehicle_keys},
            # Build-time clocks mean nothing in a replay: no proposal time, no expiry.
            "recommendations": [{k: v for k, v in r.items()
                                 if k not in ("created_at", "valid_until")}
                                for r in svc.recommendation_dicts(rid)],
        }

    # Audit trail as the engine left it: proposals only, no decisions yet.
    audit = copy.deepcopy(svc.register.audit.to_list())

    # Nothing is approved here. Outputs are per-recommendation drafts and a CAP template; the
    # browser publishes only the parts whose recommendations the operator has approved and
    # fills the CAP placeholders {{operator}}, {{n}} and {{districts}} from them (contract C10).
    for rid, data in runs.items():
        recs = svc.recommendations(rid)
        by_kind = {k: [r for r in recs if r.kind is k] for k in RecommendationKind}
        out: dict[str, object] = {"team_sms": {}}
        if by_kind[RecommendationKind.PUBLIC_ALERT]:
            alert = by_kind[RecommendationKind.PUBLIC_ALERT][0]
            # One template per CAP message kind (alert, update, all clear, cancel); the
            # browser fills sent/expires/references from the issue it logs.
            out["cap_templates"] = {k: build_cap_template(alert, svc.network, kind=k)
                                    for k in MESSAGE_KINDS}
            out["cap_template"] = out["cap_templates"]["alert"]
            out["cap_alert_id"] = alert.rec_id
            out["cap_closed_links"] = list(alert.payload.get("closed_links", []))
            out["cap_areas"] = district_polygons(svc.network,
                                                 list(alert.payload.get("districts", [])))
            # Public SMS as a template: {{n}} and {{districts}} are filled from the approved
            # safety closures only, so the text never announces a closure or names a district
            # nobody approved. sms_districts lists [district, GSM-7 name] in the server's order.
            out["sms_public_template"] = public_sms_template(alert)
            safety = set(out["cap_closed_links"])
            names = sorted({c.payload["district"] for c in by_kind[RecommendationKind.CIVIL_CLOSURE]
                            if c.payload.get("link_id") in safety and c.payload.get("district")})
            out["sms_districts"] = [[d, sms_district(d)] for d in names]
            # [link id, GSM-7 street name]: the browser names approved closures only.
            out["sms_roads"] = [[lid, sms_district(link_place(svc.network, lid)["name"])]
                                for lid in out["cap_closed_links"] if lid in svc.network.links]
        # One Waze CIFS incident per closure, so the browser can publish exactly the approved set.
        out["closures"] = {}
        for c in by_kind[RecommendationKind.CIVIL_CLOSURE]:
            incident = cifs_incident_draft(c, svc.network, svc.now)
            xml = incidents_to_xml([incident])
            block = xml.split("<incidents>\n", 1)[1].rsplit("</incidents>", 1)[0]
            # Barrier-crew SMS; the browser numbers the approved ones ({{i}}/{{n}}).
            sms = closure_text(c, svc.network).replace("KAPATMA 1/1 ", "KAPATMA {{i}}/{{n}} ", 1)
            out["closures"][c.rec_id] = {"link_id": c.payload["link_id"],
                                         "district": c.payload.get("district"),
                                         "name": link_place(svc.network, c.payload["link_id"])
                                         ["name"],
                                         "cifs": incident, "cifs_xml": block, "sms": sms}
        for m in by_kind[RecommendationKind.TEAM_MOVE]:
            out["team_sms"][m.rec_id] = team_move_text(m, svc.network)
        data["outputs"] = out

    first_vehicle = links_layer(svc.network, run_objects[next(iter(runs))].passability,
                                vehicle_keys[0])
    geometry = [
        {"id": f["properties"]["link_id"], "c": f["geometry"]["coordinates"],
         **{k: f["properties"][k] for k in STATIC_PROPS}}
        for f in first_vehicle["features"]
    ]

    offered = {sid for sid, _ in plan}
    snapshot = {
        "version": __version__,
        # When this snapshot was computed; the dashboard labels it as such (not live data).
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "provenance": "synthetic demonstration inputs; computed with the ResiRoute engine",
        "status_codes": list(STATUS_CODES),
        "meta": svc.meta(),
        "scenarios": [s for s in svc.scenarios() if s["id"] in offered],
        "live": live,
        "geometry": geometry,
        "runs": runs,
        "audit": audit,
        "validation": svc.validation(),
        "wallet": svc.wallet_demo(),
    }
    return snapshot, book_briefs(svc)


def book_briefs(svc: ResiRouteService) -> list[dict]:
    """Briefs of the printed decision book: the same scenarios and hazards (flood only, as
    known before the event) as ``resiroute decision-book``, so the online book and the CLI
    book print the same scenarios."""
    return [svc.run(sid, ("flood",)).brief() for sid in decision_book_scenarios(svc.library)]


def write_static_demo(out_dir: str | Path = WEB_DEMO_DIR, n_samples: int = 400) -> Path:
    """Write ``snapshot.js`` and ``karar-kitabi.pdf`` into ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    snapshot, briefs = build_snapshot(n_samples)
    network = ResiRouteService(n_samples=n_samples).network
    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    with (out / "snapshot.js").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("/* Generated by `resiroute static-demo`. Do not edit by hand. */\n"
                 f"window.RESIROUTE_SNAPSHOT={payload};\n")
    build_decision_book(briefs, out / "karar-kitabi.pdf", network=network)
    return out / "snapshot.js"


__all__ = ["build_snapshot", "write_static_demo"]

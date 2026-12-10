"""Application service: holds network, scenario library, runs, decisions and audit log.

The API and the CLI are thin adapters over this class.
"""

from __future__ import annotations

import dataclasses
import threading
from datetime import datetime, timedelta
from pathlib import Path

from resiroute.core.status import (
    CLOSED_THRESHOLD,
    EMERGENCY_LIKELY_CLOSED_THRESHOLD,
    LIKELY_CLOSED_THRESHOLD,
)
from resiroute.core.vehicles import VEHICLE_CLASSES
from resiroute.decision.audit import AuditLog
from resiroute.decision.roles import (
    COORDINATION_ONLY,
    ROLES,
    RoleError,
    approving_roles,
    check_role,
    role_label,
)
from resiroute.decision.workflow import (
    VALID_FOR,
    DecisionRegister,
    Recommendation,
    RecommendationKind,
    run_fingerprint,
)
from resiroute.demo_data import (
    DEMO_SURGE,
    EVENT_TIME,
    OBSERVED_3H_MM_2026_10_14,
    demo_field_reports,
    demo_landslide_cells,
    demo_library,
    demo_wildfire_hotspots,
)
from resiroute.dissemination.cap import build_cap_alert
from resiroute.dissemination.places import link_place, link_text, node_place, node_text
from resiroute.dissemination.sms import closure_sms, public_alert_sms, team_move_sms
from resiroute.dissemination.waze import build_cifs_json, build_cifs_xml
from resiroute.flood.selection import (
    determine_mode,
    select_scenario,
    select_scenario_by_duration,
)
from resiroute.hazards import (
    PLUGIN_REGISTRY,
    FieldReportPlugin,
    FloodPlugin,
    LandslidePlugin,
    WildfirePlugin,
)
from resiroute.hazards.base import HazardPlugin
from resiroute.network.demo import build_demo_network
from resiroute.network.model import RoadNetwork
from resiroute.pipeline import ScenarioRun, register_recommendations, run_scenario
from resiroute.provenance import Provenance

AVAILABLE_HAZARDS = ("flood", "field_reports", "wildfire", "landslide")

DEMO_INPUT_PROVENANCE = Provenance.SYNTHETIC
"""Label of every demonstration input (rainfall replay, field reports, hotspots, nowcast)."""

DEFAULT_MAX_MOVES = 3

MAX_CACHED_RUNS = 64
"""Computed runs kept in memory. The run endpoint takes no token, so without a bound every
combination of scenario, hazards and options would stay cached for good; the oldest run is
dropped first (its recommendations stay in the register and the audit)."""
"""Team moves proposed per service when a caller does not ask for a different number."""


LIVE_DURATION_MIN = 180
"""Duration of the observed totals when none is given: the demo replay holds 3-hour totals."""


class ResiRouteService:
    def __init__(
        self,
        network: RoadNetwork | None = None,
        now: datetime = EVENT_TIME,
        audit_path: str | Path | None = None,
        n_samples: int = 400,
        audit: AuditLog | None = None,
    ) -> None:
        """``audit_path`` persists the audit log as JSON Lines (loaded and verified if it
        exists); alternatively pass a ready ``audit`` log."""
        self.network = network or build_demo_network()
        self.library = demo_library()
        self.now = now
        self.n_samples = n_samples
        self.register = DecisionRegister(audit if audit is not None else AuditLog(audit_path))
        self.runs: dict[str, ScenarioRun] = {}
        self.run_recs: dict[str, list[str]] = {}
        # Guards runs/run_recs/_run_locks; one further lock per run id makes concurrent
        # requests for the same run wait for a single computation (single flight).
        self._lock = threading.Lock()
        self._run_locks: dict[str, threading.Lock] = {}
        self._validation: dict | None = None

    # ------------------------------------------------------------------ metadata
    def meta(self) -> dict:
        return {
            "network": self.network.summary(),
            "bounds": self.network.bounds(),
            "now": self.now.isoformat(),
            # Turkish and European usage is 4x2 (wheels x driven wheels), not "2x4".
            "vehicles": [
                {"key": v.key, "label_tr": v.label_tr,
                 "label_en": v.label_en,
                 "still_depth_m": v.still_depth_m, "flow_depth_m": v.flow_depth_m,
                 "flow_dv_m2s": v.flow_dv_m2s, "emergency": v.emergency, "source": v.source,
                 "assumption": v.assumption, "notes": list(v.notes)}
                for v in VEHICLE_CLASSES.values()
            ],
            # Read by the legend and the expert panel, so the screen never states its own value.
            "status_thresholds": {"closed": CLOSED_THRESHOLD,
                                  "likely_closed_civilian": LIKELY_CLOSED_THRESHOLD,
                                  "likely_closed_emergency": EMERGENCY_LIKELY_CLOSED_THRESHOLD},
            "proposal_valid_hours": VALID_FOR.total_seconds() / 3600,
            "roles": [{"key": k, "label_tr": v["tr"], "label_en": v["en"],
                       "approves": k not in COORDINATION_ONLY} for k, v in ROLES.items()],
            "hazard_plugins": [cls.describe() for cls in PLUGIN_REGISTRY.values()],
            "available_hazards": list(AVAILABLE_HAZARDS),
            "patterns": {k: p.description for k, p in self.library.patterns.items()},
            "return_periods": list(self.library.return_periods),
            "durations": list(self.library.durations),
            "field_reports": [
                {"report_id": r.report_id, "link_id": r.link_id, "kind": r.kind,
                 "reported_at": r.reported_at.isoformat(), "source": r.source,
                 "verified": r.verified_at is not None}
                for r in demo_field_reports(self.network, self.now)
            ],
        }

    def scenarios(self) -> list[dict]:
        return [s.to_dict() for s in self.library]

    def live_selection(self, observed: dict[str, float] | None = None, uncertain: bool = True,
                       duration_min: int | None = None,
                       observed_by_duration: dict[int, dict[str, float]] | None = None) -> dict:
        """Select the scenario for the observed rain.

        ``observed`` holds district depths over ``duration_min`` minutes (default
        :data:`LIVE_DURATION_MIN`, the 3-hour totals of the demo replay). With
        ``observed_by_duration`` ({30: {...}, 60: {...}, 180: {...}}) every duration is
        matched and the most severe selection kept. The result states the duration used.
        """
        mode = determine_mode(observed_rainfall_available=True)
        if observed_by_duration:
            sel = select_scenario_by_duration(self.library, observed_by_duration,
                                              uncertain=uncertain)
            observed = dict(sel.observed_mm)
        else:
            observed = observed or OBSERVED_3H_MM_2026_10_14
            sel = select_scenario(self.library, observed,
                                  duration_min=duration_min or LIVE_DURATION_MIN,
                                  uncertain=uncertain)
        return {"mode": mode.mode.value, "mode_reasons": mode.reasons, "observed_mm": observed,
                "observed_label": "synthetic replay of 14 Oct 2026",
                "observed_provenance": DEMO_INPUT_PROVENANCE.value, **sel.to_dict()}

    # ------------------------------------------------------------------ runs
    def _plugins(self, scenario_id: str, hazards: tuple[str, ...]) -> list[HazardPlugin]:
        # Every input below is a demonstration input and is labelled synthetic (contract C6).
        prov = DEMO_INPUT_PROVENANCE
        plugins: list[HazardPlugin] = []
        observed_at = self.now - timedelta(minutes=15)
        for h in hazards:
            if h == "flood":
                plugins.append(FloodPlugin(self.library.get(scenario_id), observed_at,
                                           n_samples=self.n_samples, provenance=prov))
            elif h == "field_reports":
                plugins.append(FieldReportPlugin(demo_field_reports(self.network, self.now),
                                                 provenance=prov))
            elif h == "wildfire":
                plugins.append(WildfirePlugin(demo_wildfire_hotspots(self.network, self.now),
                                              provenance=prov))
            elif h == "landslide":
                plugins.append(LandslidePlugin(demo_landslide_cells(self.network), observed_at,
                                               provenance=prov))
            else:
                raise ValueError(f"unknown hazard '{h}'; available: {AVAILABLE_HAZARDS}")
        return plugins

    @staticmethod
    def run_id(scenario_id: str, hazards: tuple[str, ...], max_moves: int = DEFAULT_MAX_MOVES,
               with_sensitivity: bool = False) -> str:
        """Identifier and cache key of a run.

        Every option that changes the result is part of the key. The default options add
        nothing, so ``T050-...+field_reports+flood`` keeps its established form.
        """
        rid = scenario_id + "+" + "+".join(sorted(hazards))
        if max_moves != DEFAULT_MAX_MOVES:
            rid += f"~moves={max_moves}"
        if with_sensitivity:
            rid += "~sensitivity"
        return rid

    def run(self, scenario_id: str, hazards: tuple[str, ...] = ("flood", "field_reports"),
            max_moves: int = DEFAULT_MAX_MOVES, with_sensitivity: bool = False) -> ScenarioRun:
        hazards = tuple(sorted(set(hazards)))
        # Validate before a per-run lock is created: otherwise every request with an unknown
        # scenario or hazard would leave a lock in _run_locks for good.
        self.library.get(scenario_id)
        unknown = [h for h in hazards if h not in AVAILABLE_HAZARDS]
        if unknown:
            raise ValueError(f"unknown hazard '{unknown[0]}'; available: {AVAILABLE_HAZARDS}")
        rid = self.run_id(scenario_id, hazards, max_moves, with_sensitivity)
        with self._lock:
            if rid in self.runs:
                return self.runs[rid]
            run_lock = self._run_locks.setdefault(rid, threading.Lock())
        with run_lock:
            if rid in self.runs:                # computed while this thread was waiting
                return self.runs[rid]
            scenario = self.library.get(scenario_id)
            run = run_scenario(
                self.network, self._plugins(scenario_id, hazards), self.now, scenario_id,
                scenario.describe_tr(), max_moves=max_moves, surge=DEMO_SURGE,
                with_sensitivity=with_sensitivity,
                scenario_meta=scenario.to_dict() | {"hazards": list(hazards), "run_id": rid},
            )
            rec_ids = [r.rec_id for r in register_recommendations(run, self.register)]
            with self._lock:
                self.run_recs[rid] = rec_ids
                self.runs[rid] = run
                while len(self.runs) > MAX_CACHED_RUNS:   # dicts keep insertion order
                    old = next(iter(self.runs))
                    del self.runs[old]
                    self._run_locks.pop(old, None)
        return run

    def get_run(self, run_id: str) -> ScenarioRun:
        try:
            return self.runs[run_id]
        except KeyError as exc:
            raise KeyError(f"unknown run '{run_id}'") from exc

    def recommendations(self, run_id: str | None = None) -> list[Recommendation]:
        if run_id is None:
            return self.register.all()
        ids = set(self.run_recs.get(run_id, []))
        return [r for r in self.register.all() if r.rec_id in ids]

    def place_of(self, rec: Recommendation) -> dict | None:
        """Names a crew can act on for a recommendation (street or junction, district,
        landmark; TR and EN texts), or ``None`` when it has no single place."""
        p = rec.payload
        if rec.kind is RecommendationKind.TEAM_MOVE and p.get("to_node") in self.network.nodes:
            place = node_place(self.network, p["to_node"])
            return place | {"text_tr": node_text(place, "tr"),
                            "text_en": node_text(node_place(self.network, p["to_node"], "en"),
                                                 "en")}
        if p.get("link_id") in self.network.links:
            place = link_place(self.network, p["link_id"])
            en = link_place(self.network, p["link_id"], "en")
            return place | {"text_tr": link_text(place, "tr"), "text_en": link_text(en, "en")}
        return None

    def recommendation_dicts(self, run_id: str | None = None) -> list[dict]:
        """Recommendations as the dashboard reads them: with ``place`` (see :meth:`place_of`)."""
        out = []
        for r in self.recommendations(run_id):
            d = r.to_dict()
            place = self.place_of(r)
            if place is not None:
                d["place"] = place
            d["approvers"] = list(self.approvers_of(r))
            out.append(d)
        return out

    def approvers_of(self, rec: Recommendation) -> tuple[str, ...]:
        """Roles competent to approve ``rec`` (see :mod:`resiroute.decision.roles`)."""
        link = self.network.links.get(rec.payload.get("link_id", ""))
        return approving_roles(rec.kind.value, rec.payload, link.road_class if link else None)

    def decide(self, rec_id: str, approve: bool, operator: str, note: str = "",
               role: str | None = None) -> Recommendation:
        """Approve or reject ``rec_id``. An approval needs ``role``, the operator's role,
        which must be competent for the item (:class:`~resiroute.decision.roles.RoleError`
        otherwise); a rejection may give it. The role is audited, and a public CAP names the
        body that approved, so an approval without a declared role is refused."""
        rec = self.register.get(rec_id)
        if approve and not role:
            who = " or ".join(role_label(r, "en") for r in self.approvers_of(rec)) or "nobody"
            raise RoleError(f"approving {rec_id} needs the operator's role; the competent "
                            f"role is {who}")
        if role:
            check_role(role, self.approvers_of(rec), rec_id)
        fn = self.register.approve if approve else self.register.reject
        return fn(rec_id, operator, note, role or "")

    def fingerprint(self, run_id: str) -> str:
        """Fingerprint of the run's recommendations (see :func:`run_fingerprint`)."""
        return run_fingerprint(self.recommendations(run_id))

    # ------------------------------------------------------------------ outputs
    def _approved(self, run_id: str, kind: RecommendationKind) -> list[Recommendation]:
        return [r for r in self.recommendations(run_id)
                if r.kind is kind and r.status.value == "approved"]

    def _approved_alert(self, run_id: str) -> Recommendation:
        """The approved public alert, restricted to the closures that were approved as well.

        The alert's district list and closure count are rebuilt from the approved civil
        closures, so a CAP message or public SMS never announces a closure nobody approved.
        Raises :class:`LookupError` when no public alert is approved, or when none of the
        alert's closures is approved: an alert would then name districts and a closure count
        ("0 road sections") that no operator signed off.
        """
        alerts = self._approved(run_id, RecommendationKind.PUBLIC_ALERT)
        if not alerts:
            raise LookupError("no approved public alert for this run")
        alert = alerts[0]
        proposed = set(alert.payload.get("closed_links", []))
        closures = [c for c in self._approved(run_id, RecommendationKind.CIVIL_CLOSURE)
                    if c.payload.get("link_id") in proposed]
        if not closures:
            raise LookupError("the approved public alert has no approved road closure; approve "
                              "at least one of its civil closures first")
        districts = sorted({c.payload["district"] for c in closures if c.payload.get("district")})
        payload = alert.payload | {
            "districts": districts,
            "closed_links": [c.payload["link_id"] for c in closures],
        }
        return dataclasses.replace(alert, payload=payload)

    def cap_xml(self, run_id: str) -> str:
        """CAP of the approved alert; ``sent`` is the approval time (in +03:00)."""
        return build_cap_alert(self._approved_alert(run_id), self.network)

    def waze(self, run_id: str, fmt: str = "json") -> str:
        closures = self._approved(run_id, RecommendationKind.CIVIL_CLOSURE)
        if not closures:
            raise LookupError("no approved civil closures for this run")
        builder = build_cifs_xml if fmt == "xml" else build_cifs_json
        return builder(closures, self.network, self.now)

    def sms(self, run_id: str) -> dict:
        """SMS texts of the approved recommendations.

        An approved public alert none of whose safety closures is approved yields no public
        text; ``public_blocked`` and ``public_blocked_reason`` say why, as the offline
        dashboard does (static-api.js), so the text does not just go missing.
        """
        out: dict[str, object] = {}
        if self._approved(run_id, RecommendationKind.PUBLIC_ALERT):
            try:
                out["public"] = public_alert_sms(self._approved_alert(run_id), self.network)
            except LookupError as exc:
                out["public_blocked"] = True
                out["public_blocked_reason"] = str(exc)
        closures = self._approved(run_id, RecommendationKind.CIVIL_CLOSURE)
        if closures:
            out["closures"] = closure_sms(closures, self.network)
        out["teams"] = [team_move_sms(m, self.network) for m in
                        self._approved(run_id, RecommendationKind.TEAM_MOVE)]
        return out

    def validation(self) -> dict:
        if self._validation is None:
            from resiroute.validation import run_validation

            report = run_validation(self.network, self.library, self.now)
            self._validation = report.to_dict() | {"markdown": report.to_markdown()}
        return self._validation

    def wallet_demo(self) -> dict:
        from resiroute.wallet import aggregate_report, compute_wallets
        from resiroute.wallet.synthetic import demo_alert, synthetic_taps

        alert = demo_alert(self.now.replace(hour=7, minute=0))
        taps, districts = synthetic_taps(alert, n_cards=240)
        wallets = compute_wallets(taps, [alert], tap_provenance=Provenance.SYNTHETIC)
        sample = sorted(wallets.values(), key=lambda w: -w.resilience_points)[:5]
        return {
            "provenance": "synthetic card taps",
            "alert": {"id": alert.alert_id, "start": alert.start.isoformat(),
                      "end": alert.end.isoformat()},
            "taps": len(taps),
            "aggregate": aggregate_report(wallets, districts,
                                          tap_provenance=Provenance.SYNTHETIC),
            "sample_statements": [w.to_dict() for w in sample],
        }

"""HTTP API (FastAPI) and static dashboard hosting.

Decision endpoints (approve / reject) are protected by a bearer token when the environment
variable ``RESIROUTE_API_TOKEN`` is set (or ``create_app(api_token=...)``): requests must send
``Authorization: Bearer <token>`` or get 401. Without a token the API runs in demo mode and
anyone who can reach it can approve; the operator name is then self-asserted. With a token, reads
of recommendations and of the audit without it withhold operator names (personal data). An
approval always needs a competent role (403 otherwise).
"""

from __future__ import annotations

import hmac
import os
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from resiroute import __version__
from resiroute.access.coverage import team_positions
from resiroute.decision.roles import RoleError
from resiroute.decision.workflow import SYSTEM_ACTOR, DecisionError
from resiroute.dissemination.decision_book import build_decision_book
from resiroute.dissemination.geojson import (
    facilities_layer,
    links_layer,
    route_feature,
    stations_layer,
)
from resiroute.engine.routing import shortest_route
from resiroute.service import ResiRouteService

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
TOKEN_ENV = "RESIROUTE_API_TOKEN"
OPERATOR_MAX = 80
NOTE_MAX = 1000
NAME_WITHHELD = "(withheld: bearer token required)"


def _detail(exc: Exception) -> str:
    """Error text for a response: ``str(KeyError("x"))`` would add a pair of quotes."""
    if isinstance(exc, KeyError) and len(exc.args) == 1:
        return str(exc.args[0])
    return str(exc)


class RunRequest(BaseModel):
    scenario_id: str | None = Field(None, description="Library scenario; default: live selection")
    hazards: list[str] = Field(default_factory=lambda: ["flood", "field_reports"])
    max_moves: int = Field(3, ge=0, le=8)
    with_sensitivity: bool = False


class DecisionRequest(BaseModel):
    operator: str = Field(..., min_length=2, max_length=OPERATOR_MAX,
                          description="Name of the approving human operator")
    note: str = Field("", max_length=NOTE_MAX)
    role: str | None = Field(
        None, max_length=32,
        description="Role key of the operator (see /api/meta 'roles'). Required to approve "
                    "(HTTP 403 without it); it must be competent for the item and is written "
                    "to the audit")

    @field_validator("operator")
    @classmethod
    def _named(cls, value: str) -> str:
        # The register records the stripped name; like the dashboard, require two characters
        # after stripping, so "  " or " a " is a validation error (422), not a conflict.
        if len(value.strip()) < 2:
            raise ValueError("operator name must have at least 2 non-blank characters")
        return value


def create_app(service: ResiRouteService | None = None, api_token: str | None = None
               ) -> FastAPI:
    """Build the app. ``api_token`` (default: ``$RESIROUTE_API_TOKEN``) protects decisions."""
    svc = service or ResiRouteService()
    token = api_token if api_token is not None else os.environ.get(TOKEN_ENV, "")
    app = FastAPI(
        title="ResiRoute API",
        version=__version__,
        description=(
            "Vehicle-class-aware transport access decision support for disasters. "
            "All recommendations require human approval before dissemination."
        ),
    )
    app.state.service = svc
    app.state.auth_required = bool(token)

    def authorized(authorization: str | None) -> bool:
        if not token:
            return True  # demo mode: no token configured
        scheme, _, given = (authorization or "").partition(" ")
        return scheme.lower() == "bearer" and hmac.compare_digest(
            given.strip().encode("utf-8"), token.encode("utf-8"))

    def require_token(authorization: str | None = Header(None)) -> None:
        if not authorized(authorization):
            raise HTTPException(401, "a valid bearer token is required to decide",
                                headers={"WWW-Authenticate": "Bearer"})

    def run_or_404(run_id: str):
        try:
            return svc.get_run(run_id)
        except KeyError as exc:
            raise HTTPException(404, _detail(exc)) from exc

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "audit_chain_intact": svc.register.audit.verify() is None,
                "decisions_require_token": bool(token)}

    @app.get("/api/meta")
    def meta() -> dict:
        return svc.meta()

    @app.get("/api/scenarios")
    def scenarios(pattern: str | None = None, drainage: str | None = None) -> list[dict]:
        return [s for s in svc.scenarios()
                if (pattern is None or s["pattern"] == pattern)
                and (drainage is None or s["drainage"] == drainage)]

    @app.get("/api/live-selection")
    def live_selection(uncertain: bool = True, duration_min: int | None = None) -> dict:
        if duration_min is not None and duration_min not in svc.library.durations:
            raise HTTPException(400, f"duration_min must be one of {list(svc.library.durations)}")
        return svc.live_selection(uncertain=uncertain, duration_min=duration_min)

    @app.post("/api/runs")
    def create_run(req: RunRequest) -> dict:
        scenario_id = req.scenario_id or svc.live_selection()["selected"]
        try:
            run = svc.run(scenario_id, tuple(req.hazards), req.max_moves, req.with_sensitivity)
        except (KeyError, ValueError) as exc:
            raise HTTPException(400, _detail(exc)) from exc
        return {"run_id": run.scenario_meta["run_id"], "brief": run.brief()}

    @app.get("/api/runs")
    def list_runs() -> list[str]:
        return list(svc.runs)

    @app.get("/api/runs/{run_id}/brief")
    def brief(run_id: str) -> dict:
        return run_or_404(run_id).brief()

    @app.get("/api/runs/{run_id}/links")
    def links(run_id: str, vehicle: str = "ambulance_2x4") -> dict:
        run = run_or_404(run_id)
        if vehicle not in run.passability.states:
            raise HTTPException(400, f"unknown vehicle '{vehicle}'")
        return links_layer(svc.network, run.passability, vehicle)

    @app.get("/api/runs/{run_id}/facilities")
    def facilities(run_id: str, service: str = "ambulance") -> dict:
        run = run_or_404(run_id)
        cov = run.impacted.get(service)
        if cov is None:
            raise HTTPException(400, f"unknown service '{service}'")
        return facilities_layer(svc.network, cov.covered, cov.times_s)

    @app.get("/api/runs/{run_id}/teams")
    def teams(run_id: str, after: bool = False) -> dict:
        run = run_or_404(run_id)
        positions: dict[str, str] = {}
        for service in run.relocation:
            positions |= (run.relocation[service].positions_after if after
                          else team_positions(svc.network, service))
        return stations_layer(svc.network, positions)

    @app.get("/api/runs/{run_id}/route")
    def route(run_id: str, origin: str, destination: str,
              vehicle: str = "ambulance_2x4") -> dict:
        from resiroute.engine.routing import vehicle_graph

        run = run_or_404(run_id)
        if vehicle not in run.passability.states:
            raise HTTPException(400, f"unknown vehicle '{vehicle}'")
        g = vehicle_graph(svc.network, vehicle, run.passability)
        r = shortest_route(svc.network, g, origin, destination, run.passability, vehicle)
        if r is None:
            raise HTTPException(404, "no route for this vehicle class")
        return route_feature(svc.network, r, vehicle)

    # Operator names are personal data (KVKK). With a token configured, a read without it gets
    # the decisions and roles but not the names; the audit's "intact" is computed on the full
    # chain before anything is withheld.
    @app.get("/api/recommendations")
    def recommendations(run_id: str | None = None,
                        authorization: str | None = Header(None)) -> list[dict]:
        recs = svc.recommendation_dicts(run_id)
        if not authorized(authorization):
            for r in recs:
                if r.get("decided_by"):
                    r["decided_by"] = NAME_WITHHELD
        return recs

    def decide(rec_id: str, req: DecisionRequest, approve: bool) -> dict:
        try:
            svc.register.get(rec_id)        # recommendations are never removed
        except DecisionError as exc:
            raise HTTPException(404, str(exc)) from exc
        try:
            return svc.decide(rec_id, approve, req.operator, req.note, req.role).to_dict()
        except RoleError as exc:
            raise HTTPException(403, str(exc)) from exc
        except DecisionError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/recommendations/{rec_id}/approve", dependencies=[Depends(require_token)])
    def approve(rec_id: str, req: DecisionRequest) -> dict:
        return decide(rec_id, req, True)

    @app.post("/api/recommendations/{rec_id}/reject", dependencies=[Depends(require_token)])
    def reject(rec_id: str, req: DecisionRequest) -> dict:
        return decide(rec_id, req, False)

    @app.get("/api/audit")
    def audit(authorization: str | None = Header(None)) -> dict:
        intact = svc.register.audit.verify() is None
        entries = svc.register.audit.to_list()
        if not authorized(authorization):
            entries = [e | {"actor": NAME_WITHHELD} if e["actor"] != SYSTEM_ACTOR else e
                       for e in entries]
        return {"intact": intact, "entries": entries, "names_withheld": not authorized(
            authorization)}

    @app.get("/api/runs/{run_id}/outputs/cap.xml")
    def cap(run_id: str) -> Response:
        run_or_404(run_id)
        try:
            return Response(svc.cap_xml(run_id), media_type="application/xml")
        except LookupError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/runs/{run_id}/outputs/waze.{fmt}")
    def waze(run_id: str, fmt: str) -> Response:
        run_or_404(run_id)
        if fmt not in ("json", "xml"):
            raise HTTPException(400, "format must be json or xml")
        try:
            return Response(svc.waze(run_id, fmt),
                            media_type="application/json" if fmt == "json" else "application/xml")
        except LookupError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/runs/{run_id}/outputs/sms")
    def sms(run_id: str) -> dict:
        run_or_404(run_id)
        return svc.sms(run_id)

    @app.get("/api/runs/{run_id}/outputs/decision-book.pdf")
    def decision_book(run_id: str) -> Response:
        run = run_or_404(run_id)
        # A private directory per request: a shared, predictable temp file name would let
        # concurrent requests (or other local users) overwrite or read each other's PDF.
        with tempfile.TemporaryDirectory(prefix="resiroute-") as tmp:
            pdf = build_decision_book([run.brief()], Path(tmp) / "karar-kitabi.pdf",
                                      network=svc.network)
            content = pdf.read_bytes()
        name = f"karar-kitabi-{run.scenario_id}.pdf"
        return Response(content, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/validation")
    def validation() -> dict:
        return svc.validation()

    @app.get("/api/validation.md", response_class=PlainTextResponse)
    def validation_md() -> str:
        return svc.validation()["markdown"]

    @app.get("/api/wallet/demo")
    def wallet(n: int = Query(5, ge=1, le=20)) -> dict:
        data = svc.wallet_demo()
        data["sample_statements"] = data["sample_statements"][:n]
        return data

    if WEB_DIR.exists():
        # Registered last so that every API route above takes precedence. The dashboard uses
        # relative asset paths, so the same files also work from disk and on static hosts.
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

    return app

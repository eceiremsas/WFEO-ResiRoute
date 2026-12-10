import pytest
from fastapi.testclient import TestClient

from resiroute.api import create_app
from resiroute.service import ResiRouteService


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(ResiRouteService(n_samples=120)))


@pytest.fixture(scope="module")
def run_id(client):
    r = client.post("/api/runs", json={"hazards": ["flood", "field_reports"]})
    assert r.status_code == 200, r.text
    return r.json()["run_id"]


def test_health_and_meta(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["network"]["provenance"] == "synthetic"
    assert {v["key"] for v in meta["vehicles"]} >= {"car", "ambulance_2x4", "large_suv"}
    assert len(meta["hazard_plugins"]) == 6


def test_scenarios_and_live_selection(client):
    assert len(client.get("/api/scenarios").json()) == 8 * 3 * 3 * 2 * 2
    assert len(client.get("/api/scenarios", params={"pattern": "uniform"}).json()) == 96
    sel = client.get("/api/live-selection").json()
    assert sel["mode"] == "apply" and sel["selected"]


def test_run_layers(client, run_id):
    brief = client.get(f"/api/runs/{run_id}/brief").json()
    assert "ambulance" in brief["coverage"]
    links = client.get(f"/api/runs/{run_id}/links", params={"vehicle": "car"}).json()
    assert links["type"] == "FeatureCollection"
    assert client.get(f"/api/runs/{run_id}/links", params={"vehicle": "tank"}).status_code == 400
    assert client.get(f"/api/runs/{run_id}/facilities").json()["features"]
    teams = client.get(f"/api/runs/{run_id}/teams", params={"after": True}).json()
    assert any(f["properties"]["kind"] == "team" for f in teams["features"])
    route = client.get(f"/api/runs/{run_id}/route",
                       params={"origin": "n0207", "destination": "n0202", "vehicle": "car"})
    assert route.status_code == 200 and route.json()["geometry"]["type"] == "LineString"
    assert 0.0 <= route.json()["properties"]["reliability"] <= 1.0
    assert client.get("/api/runs/nope/brief").status_code == 404


def test_outputs_blocked_until_approved_then_available(client, run_id):
    assert client.get(f"/api/runs/{run_id}/outputs/cap.xml").status_code == 409
    assert client.get(f"/api/runs/{run_id}/outputs/waze.json").status_code == 409
    recs = client.get("/api/recommendations", params={"run_id": run_id}).json()
    alert = next(r for r in recs if r["kind"] == "public_alert")
    closure = next(r for r in recs if r["kind"] == "civil_closure")
    bad = client.post(f"/api/recommendations/{alert['id']}/approve", json={"operator": ""})
    assert bad.status_code == 422
    for rec in (alert, closure):
        r = client.post(f"/api/recommendations/{rec['id']}/approve",
                        json={"operator": "AFAD operatör", "note": "test",
                              "role": rec["approvers"][0]})
        assert r.status_code == 200 and r.json()["status"] == "approved"
    again = client.post(f"/api/recommendations/{alert['id']}/reject", json={"operator": "x2"})
    assert again.status_code == 409
    cap = client.get(f"/api/runs/{run_id}/outputs/cap.xml")
    assert cap.status_code == 200 and "urn:oasis:names:tc:emergency:cap:1.2" in cap.text
    waze = client.get(f"/api/runs/{run_id}/outputs/waze.json").json()
    assert waze["incidents"][0]["type"] == "ROAD_CLOSED"
    assert client.get(f"/api/runs/{run_id}/outputs/waze.xml").status_code == 200
    assert "public" in client.get(f"/api/runs/{run_id}/outputs/sms").json()
    audit = client.get("/api/audit").json()
    assert audit["intact"] and any(e["action"] == "approve" for e in audit["entries"])


def test_decision_book_download(client, run_id, monkeypatch, tmp_path):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    r = client.get(f"/api/runs/{run_id}/outputs/decision-book.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert "karar-kitabi-" in r.headers["content-disposition"]
    assert not any(tmp_path.iterdir())                  # no shared, predictable file is left


def test_unknown_hazard_rejected(client):
    r = client.post("/api/runs", json={"hazards": ["meteor"]})
    assert r.status_code == 400


def test_wallet_endpoint(client):
    w = client.get("/api/wallet/demo", params={"n": 3}).json()
    assert w["provenance"] == "synthetic card taps"
    assert len(w["sample_statements"]) == 3


def test_dashboard_served_with_relative_assets(client):
    html = client.get("/")
    assert html.status_code == 200
    assert 'src="app.js"' in html.text and 'href="app.css"' in html.text
    for path in ("/app.js", "/static-api.js", "/app.css", "/static/app.js", "/favicon.svg"):
        assert client.get(path).status_code == 200, path
    assert client.get("/api/health").json()["status"] == "ok"


def test_alert_alone_is_not_disseminated_without_an_approved_closure():
    # Approving only the public alert must not publish districts and "0 roads closed".
    c = TestClient(create_app(ResiRouteService(n_samples=120)))
    rid = c.post("/api/runs", json={"hazards": ["flood", "field_reports"]}).json()["run_id"]
    recs = c.get("/api/recommendations", params={"run_id": rid}).json()
    alert = next(r for r in recs if r["kind"] == "public_alert")
    ok = c.post(f"/api/recommendations/{alert['id']}/approve",
                json={"operator": "AFAD op", "role": "valilik"})
    assert ok.status_code == 200
    cap = c.get(f"/api/runs/{rid}/outputs/cap.xml")
    assert cap.status_code == 409 and "closure" in cap.json()["detail"]
    blocked = c.get(f"/api/runs/{rid}/outputs/sms").json()
    assert "public" not in blocked
    assert blocked["public_blocked"] is True and "closure" in blocked["public_blocked_reason"]
    closure = next(r for r in recs if r["kind"] == "civil_closure"
                   and r["payload"]["link_id"] in alert["payload"]["closed_links"])
    c.post(f"/api/recommendations/{closure['id']}/approve",
           json={"operator": "AFAD op", "role": closure["approvers"][0]})
    assert c.get(f"/api/runs/{rid}/outputs/cap.xml").status_code == 200
    published = c.get(f"/api/runs/{rid}/outputs/sms").json()
    assert closure["payload"]["name"] in published["public"]
    assert "public_blocked" not in published


def test_decision_fields_are_bounded(client, run_id):
    rec = client.get("/api/recommendations", params={"run_id": run_id}).json()[-1]
    url = f"/api/recommendations/{rec['id']}/reject"
    assert client.post(url, json={"operator": "x" * 81}).status_code == 422
    assert client.post(url, json={"operator": "op", "note": "n" * 1001}).status_code == 422
    assert client.get("/api/health").json()["decisions_require_token"] is False


def test_decisions_require_bearer_token_when_configured(monkeypatch):
    monkeypatch.setenv("RESIROUTE_API_TOKEN", "s3cret-token")
    c = TestClient(create_app(ResiRouteService(n_samples=40)))
    rid = c.post("/api/runs", json={"hazards": ["flood"]}).json()["run_id"]   # reads stay open
    rec = c.get("/api/recommendations", params={"run_id": rid}).json()[0]
    url = f"/api/recommendations/{rec['id']}/approve"
    body = {"operator": "AFAD op", "role": rec["approvers"][0]}
    missing = c.post(url, json=body)
    assert missing.status_code == 401 and missing.headers["www-authenticate"] == "Bearer"
    wrong = c.post(url, json=body, headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401
    assert c.post(url, json=body, headers={"Authorization": "Basic s3cret-token"}
                  ).status_code == 401
    assert not any(e["action"] == "approve" for e in c.get("/api/audit").json()["entries"])
    ok = c.post(url, json=body, headers={"Authorization": "Bearer s3cret-token"})
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    assert c.get("/api/health").json()["decisions_require_token"] is True
    # Operator names are personal data: reads without the token withhold them.
    auth = {"Authorization": "Bearer s3cret-token"}
    anon = c.get("/api/recommendations", params={"run_id": rid}).json()
    assert "AFAD op" not in str(anon) and "withheld" in str(anon)
    named = c.get("/api/recommendations", params={"run_id": rid}, headers=auth).json()
    assert next(r for r in named if r["id"] == rec["id"])["decided_by"] == "AFAD op"
    audit = c.get("/api/audit").json()
    assert audit["intact"] and audit["names_withheld"] and "AFAD op" not in str(audit)
    assert "AFAD op" in str(c.get("/api/audit", headers=auth).json())


def test_an_approval_needs_a_role(client, run_id):
    rec = next(r for r in client.get("/api/recommendations", params={"run_id": run_id}).json()
               if r["status"] == "proposed" and r["approvers"])
    url = f"/api/recommendations/{rec['id']}/approve"
    r = client.post(url, json={"operator": "AFAD op"})
    assert r.status_code == 403 and "role" in r.json()["detail"]
    assert client.post(url, json={"operator": "AFAD op", "role": rec["approvers"][0]}
                       ).status_code == 200


def test_route_with_unknown_vehicle_is_a_client_error(client, run_id):
    r = client.get(f"/api/runs/{run_id}/route",
                   params={"origin": "n0207", "destination": "n0202", "vehicle": "tank"})
    assert r.status_code == 400 and "tank" in r.json()["detail"]


def test_decision_error_codes(client, run_id):
    unknown = client.post("/api/recommendations/R9999/approve", json={"operator": "AFAD 1"})
    assert unknown.status_code == 404 and "R9999" in unknown.json()["detail"]
    rec = next(r for r in client.get("/api/recommendations", params={"run_id": run_id}).json()
               if r["status"] == "proposed")
    blank = client.post(f"/api/recommendations/{rec['id']}/reject", json={"operator": "   "})
    assert blank.status_code == 422
    short = client.post(f"/api/recommendations/{rec['id']}/reject", json={"operator": " a "})
    assert short.status_code == 422
    assert client.get("/api/recommendations", params={"run_id": run_id}).json()
    assert next(r for r in client.get("/api/recommendations").json()
                if r["id"] == rec["id"])["status"] == "proposed"


def test_not_found_details_are_plain_text(client):
    assert client.get("/api/runs/nope/brief").json()["detail"] == "unknown run 'nope'"
    bad = client.post("/api/runs", json={"scenario_id": "nope"})
    assert bad.status_code == 400 and not bad.json()["detail"].startswith('"')


def test_meta_states_thresholds_and_roles(client):
    meta = client.get("/api/meta").json()
    assert meta["status_thresholds"] == {"closed": 0.8, "likely_closed_civilian": 0.10,
                                         "likely_closed_emergency": 0.05}
    roles = {r["key"]: r for r in meta["roles"]}
    assert set(roles) == {"skkm", "itfaiye", "emniyet", "ibb_ulasim", "kgm", "valilik", "akom"}
    assert not roles["akom"]["approves"] and roles["skkm"]["approves"]


def test_a_role_that_is_not_competent_is_refused_and_a_competent_one_is_audited():
    c = TestClient(create_app(ResiRouteService(n_samples=120)))
    rid = c.post("/api/runs", json={"hazards": ["flood", "field_reports"]}).json()["run_id"]
    recs = c.get("/api/recommendations", params={"run_id": rid}).json()
    alert = next(r for r in recs if r["kind"] == "public_alert")
    move = next(r for r in recs
                if r["kind"] == "team_move" and r["payload"]["service"] == "ambulance")
    assert alert["approvers"] == ["valilik"] and move["approvers"] == ["skkm"]
    url = f"/api/recommendations/{alert['id']}/approve"
    for role in ("emniyet", "akom", "nobody"):
        r = c.post(url, json={"operator": "Op 1", "role": role})
        assert r.status_code == 403, r.text
    again = c.get("/api/recommendations", params={"run_id": rid}).json()
    assert next(r for r in again if r["id"] == alert["id"])["status"] == "proposed"
    ok = c.post(url, json={"operator": "Op 1", "role": "valilik"})
    assert ok.status_code == 200 and ok.json()["decided_role"] == "valilik"
    entry = [e for e in c.get("/api/audit").json()["entries"] if e["action"] == "approve"][-1]
    assert entry["details"]["role"] == "valilik"

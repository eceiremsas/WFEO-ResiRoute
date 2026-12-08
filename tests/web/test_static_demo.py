"""Serverless dashboard: snapshot contents and parity of the browser backend."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from resiroute.dissemination.cap import validate_cap
from resiroute.static_demo import STATUS_CODES, build_snapshot, write_static_demo

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"


@pytest.fixture(scope="module")
def snapshot():
    snap, briefs = build_snapshot(n_samples=60)
    return snap, briefs


def test_snapshot_covers_live_selection_and_all_hazard_sets(snapshot):
    snap, briefs = snapshot
    selected = snap["live"]["selected"]
    hazard_sets = {tuple(r["hazards"]) for r in snap["runs"].values()
                   if r["scenario_id"] == selected}
    assert len(hazard_sets) == 8                      # flood x {field reports, landslide, wildfire}
    assert all("flood" in h for h in hazard_sets)
    assert {s["id"] for s in snap["scenarios"]} == {r["scenario_id"] for r in snap["runs"].values()}
    assert len(briefs) == 5


def test_compact_links_align_with_geometry(snapshot):
    snap, _ = snapshot
    n = len(snap["geometry"])
    vehicles = {v["key"] for v in snap["meta"]["vehicles"]}
    for run in snap["runs"].values():
        assert set(run["links"]) == vehicles
        for rows in run["links"].values():
            assert len(rows) == n
            assert all(0 <= r[0] < len(STATUS_CODES) for r in rows)


def test_outputs_are_split_per_recommendation(snapshot):
    snap, _ = snapshot
    for run in snap["runs"].values():
        kinds = {r["kind"]: r for r in run["recommendations"]}
        closures = [r["id"] for r in run["recommendations"] if r["kind"] == "civil_closure"]
        assert set(run["outputs"]["closures"]) == set(closures)
        if "public_alert" in kinds:
            out = run["outputs"]
            assert out["cap_alert_id"] == kinds["public_alert"]["id"]
            assert set(out["cap_closed_links"]) <= {
                c["link_id"] for c in out["closures"].values()}
        # Nothing in the snapshot is pre-approved.
        assert all(r["status"] == "proposed" for r in run["recommendations"])
    assert {e["action"] for e in snap["audit"]} == {"propose"}


def test_snapshot_carries_cap_template_and_no_prebuilt_cap(snapshot):
    """Contract C10: CAP is built in the browser from approved items only."""
    snap, _ = snapshot
    text = json.dumps(snap, ensure_ascii=False)
    assert "static-demo-build" not in text
    assert "Approved by " not in text.replace("Approved by {{operator}}", "")
    with_alert = [r for r in snap["runs"].values()
                  if any(x["kind"] == "public_alert" for x in r["recommendations"])]
    assert with_alert
    for run in snap["runs"].values():
        assert "cap_xml" not in run["outputs"]
    for run in with_alert:
        template = run["outputs"]["cap_template"]
        for placeholder in ("{{operator}}", "{{n}}", "{{districts}}"):
            assert placeholder in template
        filled = (template.replace("{{operator}}", "Op").replace("{{n}}", "1")
                  .replace("{{districts}}", "Beykoz"))
        assert validate_cap(filled) == []
        assert "{{" not in filled



def test_public_sms_counts_only_approved_closures(snapshot):
    """The public SMS is a template; no pre-rendered count of unapproved closures ships."""
    from resiroute.dissemination.sms import SMS_LIMIT, gsm7_length

    snap, _ = snapshot
    with_alert = [r for r in snap["runs"].values() if "cap_template" in r["outputs"]]
    assert with_alert
    for run in with_alert:
        out = run["outputs"]
        assert "sms_public" not in out
        assert "{{n}} yol kapali" in out["sms_public_template"]
        assert gsm7_length(out["sms_public_template"].replace("{{n}}", "999")) <= SMS_LIMIT
        assert set(out["cap_closed_links"]) <= {c["link_id"] for c in out["closures"].values()}


def test_public_sms_template_names_only_districts_filled_in_the_browser(snapshot):
    """No district of an unapproved closure ships in the public SMS; the browser fills them."""
    from resiroute.decision.workflow import Recommendation, RecommendationKind
    from resiroute.dissemination.sms import (
        PUBLIC_SMS_TEMPLATE,
        fill_public_sms,
        public_alert_text,
        sms_district,
    )

    snap, _ = snapshot
    for run in (r for r in snap["runs"].values() if "cap_template" in r["outputs"]):
        out = run["outputs"]
        assert out["sms_public_template"] == PUBLIC_SMS_TEMPLATE
        assert "{{districts}} bolgesinde" in out["sms_public_template"]
        safety = {c["district"] for c in out["closures"].values()
                  if c["link_id"] in out["cap_closed_links"] and c["district"]}
        assert [d for d, _ in out["sms_districts"]] == sorted(safety)
        assert all(s == sms_district(d) for d, s in out["sms_districts"])
        # Every safety closure approved: the browser text equals the server's.
        alert = next(r for r in run["recommendations"] if r["kind"] == "public_alert")
        server = public_alert_text(Recommendation(
            rec_id=alert["id"], kind=RecommendationKind.PUBLIC_ALERT, title_tr="", title_en="",
            rationale="", scenario_id=run["scenario_id"],
            payload={"districts": sorted(safety), "closed_links": out["cap_closed_links"]}))
        browser = fill_public_sms(out["sms_public_template"],
                                  [s for _, s in out["sms_districts"]],
                                  len(out["cap_closed_links"]))
        assert browser == server

def test_write_static_demo_creates_script_and_book(tmp_path):
    path = write_static_demo(tmp_path, n_samples=40)
    text = path.read_text(encoding="utf-8")
    assert text.splitlines()[1].startswith("window.RESIROUTE_SNAPSHOT={")
    assert (tmp_path / "karar-kitabi.pdf").read_bytes().startswith(b"%PDF")


NODE_CHECK = r"""
const fs = require("fs"), vm = require("vm");
globalThis.window = globalThis;
vm.runInThisContext(fs.readFileSync(process.argv[2], "utf8"));
vm.runInThisContext(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  const S = window.RESIROUTE_SNAPSHOT;
  const before = await ResiStatic.request("/api/audit");
  const res = await ResiStatic.request("/api/runs", { method: "POST",
    body: JSON.stringify({ scenario_id: S.live.selected, hazards: ["flood", "field_reports"] }) });
  const recs = await ResiStatic.request(`/api/recommendations?run_id=${encodeURIComponent(res.run_id)}`);
  const closure = recs.find((r) => r.kind === "civil_closure");
  let refused = false;
  try { await ResiStatic.request(`/api/recommendations/${closure.id}/approve`,
          { method: "POST", body: JSON.stringify({ operator: "" }) }); } catch (_) { refused = true; }
  await ResiStatic.request(`/api/recommendations/${closure.id}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Test Operator" }) });
  const sms = await ResiStatic.request(`/api/runs/${encodeURIComponent(res.run_id)}/outputs/sms`);
  const after = await ResiStatic.request("/api/audit");
  const tampered = after.entries.map((e) => ({ ...e }));
  const links = await ResiStatic.request(`/api/runs/${encodeURIComponent(res.run_id)}/links?vehicle=car`);
  console.log(JSON.stringify({ before: before.intact, after: after.intact, refused,
    sms: sms.closures, features: links.features.length,
    sha: ResiStatic._internals.sha256("abc") }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_browser_backend_matches_python_audit_chain(tmp_path):
    write_static_demo(tmp_path, n_samples=40)
    script = tmp_path / "check.js"
    script.write_text(NODE_CHECK, encoding="utf-8")
    out = subprocess.run(
        ["node", str(script), str(tmp_path / "snapshot.js"), str(WEB / "static-api.js")],
        capture_output=True, text=True, check=True, timeout=120,
    )
    result = json.loads(out.stdout)
    assert result["before"] is True                  # Python-made chain verifies in JavaScript
    assert result["after"] is True                   # browser-appended entry keeps it intact
    assert result["refused"] is True                 # unnamed operator cannot approve
    assert result["sms"].startswith("KAPATMA (1):")  # only the approved closure is published
    assert result["features"] > 0
    assert result["sha"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"


def test_committed_snapshot_has_no_prebuilt_public_outputs():
    """The shipped snapshot must not carry a CAP or public SMS built before any approval."""
    text = (WEB / "demo" / "snapshot.js").read_text(encoding="utf-8")
    assert '"cap_xml"' not in text and '"sms_public"' not in text
    assert '"cap_template"' in text and '"sms_public_template"' in text


def test_browser_never_serves_a_prebuilt_cap_or_sms():
    js = (WEB / "static-api.js").read_text(encoding="utf-8")
    assert "out.cap_xml" not in js and "out.sms_public " not in js
    assert "out.sms_public;" not in js

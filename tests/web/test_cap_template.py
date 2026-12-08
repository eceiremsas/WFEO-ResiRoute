"""Browser CAP from approved items only (snapshot with outputs.cap_template, contract C10)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"

TEMPLATE = ("<alert><note>Approved by {{operator}}</note><description>{{n}} closures</description>"
            "<areaDesc>{{districts}}</areaDesc></alert>")

NODE_CHECK = r"""
const fs = require("fs"), vm = require("vm");
globalThis.window = globalThis;
vm.runInThisContext(fs.readFileSync(process.argv[2], "utf8"));
vm.runInThisContext(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  await ResiStatic.load();
  const rid = "R+flood";
  const out = {};
  const tryCap = (ids, name) => { try { return ResiStatic.renderCap(rid, ids, name); }
                                  catch (e) { return "ERR"; } };
  out.beforeApproval = tryCap(["R2"], "Ada <Lovelace>");
  await ResiStatic.request("/api/recommendations/R1/approve", { method: "POST", body: JSON.stringify({ operator: "Op" }) });
  out.smsNoClosure = await ResiStatic.request(`/api/runs/${encodeURIComponent(rid)}/outputs/sms`);
  for (const id of ["R2", "R3"]) await ResiStatic.request(`/api/recommendations/${id}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Op" }) });
  out.noName = tryCap(["R2"], " ");
  out.notApproved = tryCap(["R4"], "Ada");
  out.ok = tryCap(["R2", "R3"], "Ada <Lovelace>");
  out.smsTwo = (await ResiStatic.request(`/api/runs/${encodeURIComponent(rid)}/outputs/sms`)).public;
  ResiStatic.logCap(rid, ["R2"], "Ada");
  const audit = await ResiStatic.request("/api/audit");
  out.intact = audit.intact;
  out.last = audit.entries[audit.entries.length - 1].action;
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def _snapshot() -> dict:
    rec = {"scenario_id": "S", "status": "proposed", "decided_by": None, "title_tr": "",
           "title_en": "", "rationale": "", "priority": 1.0}
    recs = [
        {**rec, "id": "R1", "kind": "public_alert", "payload": {"districts": ["Beykoz"]}},
        {**rec, "id": "R2", "kind": "civil_closure", "payload": {"district": "Üsküdar"}},
        {**rec, "id": "R3", "kind": "civil_closure", "payload": {"district": "Beykoz"}},
        {**rec, "id": "R4", "kind": "civil_closure", "payload": {"district": "Ümraniye"}},
    ]
    return {"version": "x", "audit": [], "runs": {"R+flood": {
        "recommendations": recs, "outputs": {"cap_template": TEMPLATE, "team_sms": {},
                                             "sms_public_template": "TATBIKAT {{n}} yol",
                                             "closures": {f"R{i}": {"link_id": f"L{i}"}
                                                          for i in (2, 3, 4)}}}}}


def test_static_backend_exposes_cap_from_template():
    js = (WEB / "static-api.js").read_text(encoding="utf-8")
    for name in ("capTemplate", "renderCap", "logCap"):
        assert f"{name}," in js
    assert "{{(operator|n|districts)}}" in js.replace("\\", "")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_cap_is_built_only_from_ticked_approved_items(tmp_path):
    snap = tmp_path / "snapshot.js"
    snap.write_text("window.RESIROUTE_SNAPSHOT=" + json.dumps(_snapshot()) + ";", encoding="utf-8")
    script = tmp_path / "check.js"
    script.write_text(NODE_CHECK, encoding="utf-8")
    out = subprocess.run(["node", str(script), str(snap), str(WEB / "static-api.js")],
                         capture_output=True, text=True, check=True, timeout=60)
    r = json.loads(out.stdout)
    assert r["beforeApproval"] == "ERR"
    assert "public" not in r["smsNoClosure"] and r["smsNoClosure"]["public_blocked"] is True
    assert r["smsTwo"] == "TATBIKAT 2 yol"
    assert r["noName"] == "ERR"
    assert r["notApproved"] == "ERR"
    assert "Approved by Ada &lt;Lovelace&gt;" in r["ok"]
    assert "<description>2 closures</description>" in r["ok"]
    assert "<areaDesc>Beykoz, Üsküdar</areaDesc>" in r["ok"]
    assert r["intact"] is True and r["last"] == "issue_cap"

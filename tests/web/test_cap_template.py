"""Browser CAP from approved items only (snapshot with outputs.cap_template, contract C10)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from resiroute.dissemination.sms import (
    PUBLIC_SMS_TEMPLATE,
    fill_public_sms,
    gsm7_length,
    sms_district,
)

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"

TEMPLATE = ("<alert><note>Approved by {{approver}}</note><description>{{n}} closures</description>"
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
  await ResiStatic.request("/api/recommendations/R1/approve", { method: "POST", body: JSON.stringify({ operator: "Op", role: "valilik" }) });
  out.smsNoClosure = await ResiStatic.request(`/api/runs/${encodeURIComponent(rid)}/outputs/sms`);
  for (const id of ["R2", "R3"]) await ResiStatic.request(`/api/recommendations/${id}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Op", role: "valilik" }) });
  out.noName = tryCap(["R2"], " ");
  out.notApproved = tryCap(["R4"], "Ada");
  out.ok = tryCap(["R2", "R3"], "Ada <Lovelace>");
  out.smsTwo = (await ResiStatic.request(`/api/runs/${encodeURIComponent(rid)}/outputs/sms`)).public;
  ResiStatic.logCap(rid, ["R2"], "Ada");
  const audit = await ResiStatic.request("/api/audit");
  out.intact = audit.intact;
  out.last = audit.entries[audit.entries.length - 1].action;
  const did = "D+flood";
  const smsOf = async () => (await ResiStatic.request(`/api/runs/${encodeURIComponent(did)}/outputs/sms`)).public;
  for (const id of ["D0", "D2", "D31"]) await ResiStatic.request(`/api/recommendations/${id}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Op", role: "valilik" }) });
  out.smsDistrictOne = await smsOf();
  for (let i = 1; i <= 30; i++) if (i !== 2) await ResiStatic.request(`/api/recommendations/D${i}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Op", role: "valilik" }) });
  out.smsDistrictAll = await smsOf();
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
    # A run with the district placeholder: 30 safety closures in Ilce01..Ilce30 and one closure
    # (D31, Zeytinburnu) that the alert does not announce.
    names = [f"İlce{i:02d}" for i in range(1, 31)]
    drecs = [{**rec, "id": "D0", "kind": "public_alert", "payload": {"districts": names}}]
    drecs += [{**rec, "id": f"D{i}", "kind": "civil_closure",
               "payload": {"district": names[i - 1], "link_id": f"K{i}"}} for i in range(1, 31)]
    drecs.append({**rec, "id": "D31", "kind": "civil_closure",
                  "payload": {"district": "Zeytinburnu", "link_id": "K31"}})
    return {"version": "x", "audit": [], "runs": {"R+flood": {
        "recommendations": recs, "outputs": {"cap_template": TEMPLATE, "team_sms": {},
                                             "sms_public_template": "TATBIKAT {{n}} yol",
                                             "closures": {f"R{i}": {"link_id": f"L{i}"}
                                                          for i in (2, 3, 4)}}},
        "D+flood": {"recommendations": drecs, "outputs": {
            "cap_template": TEMPLATE, "team_sms": {},
            "sms_public_template": PUBLIC_SMS_TEMPLATE,
            "cap_closed_links": [f"K{i}" for i in range(1, 31)],
            "sms_districts": [[d, sms_district(d)] for d in names],
            "closures": {f"D{i}": {"link_id": f"K{i}"} for i in range(1, 32)}}}}}


def test_static_backend_exposes_cap_from_template():
    js = (WEB / "static-api.js").read_text(encoding="utf-8")
    for name in ("capTemplate", "renderCap", "logCap"):
        assert f"{name}," in js
    assert "{{(approver|operator|n|districts|roads|identifier|sent|expires|references|areas)}}" in (
        js.replace("\\", ""))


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
    # The public message names the approving body, never the operator (KVKK).
    assert "Approved by the competent authority" in r["ok"] and "Ada" not in r["ok"]
    assert "<description>2 closures</description>" in r["ok"]
    assert "<areaDesc>Beykoz, Üsküdar</areaDesc>" in r["ok"]
    assert r["intact"] is True and r["last"] == "issue_cap"
    # Districts of the approved safety closures only, with the server's shortening rules.
    names = [sms_district(f"İlce{i:02d}") for i in range(1, 31)]
    # The issue time is the approval time in TRT (HH:MM); compare with the same time.
    one_time = r["smsDistrictOne"].split()[1].rstrip(",")
    all_time = r["smsDistrictAll"].split()[1].rstrip(",")
    assert r["smsDistrictOne"] == fill_public_sms(PUBLIC_SMS_TEMPLATE, [names[1]], [], one_time)
    assert r["smsDistrictOne"].startswith("TATBIKAT-ResiRoute ")
    assert "Sel: Ilce02. Kapali: bolgedeki yollar." in r["smsDistrictOne"]
    assert r["smsDistrictAll"] == fill_public_sms(PUBLIC_SMS_TEMPLATE, names, [], all_time)
    assert " ilce." in r["smsDistrictAll"] and ".." not in r["smsDistrictAll"] and gsm7_length(r["smsDistrictAll"]) <= 160


ORDER_CHECK = r"""
const fs = require("fs"), vm = require("vm");
globalThis.window = globalThis;
vm.runInThisContext(fs.readFileSync(process.argv[2], "utf8"));
vm.runInThisContext(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  await ResiStatic.load();
  const ids = ["O1", "O2", "O3", "O4"];
  for (const id of ids) await ResiStatic.request(`/api/recommendations/${id}/approve`,
    { method: "POST", body: JSON.stringify({ operator: "Op", role: "valilik" }) });
  console.log(JSON.stringify({ cap: ResiStatic.renderCap("O+flood", ["O2", "O3", "O4"], "Ada") }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_browser_cap_lists_districts_in_the_server_order(tmp_path):
    # The server sorts the districts of the approved closures with sorted() (code points,
    # service._approved_alert); the browser CAP must name them in the same order.
    rec = {"scenario_id": "S", "status": "proposed", "decided_by": None, "title_tr": "",
           "title_en": "", "rationale": "", "priority": 1.0}
    districts = ["Kadıköy", "Çekmeköy", "Ümraniye"]
    recs = [{**rec, "id": "O1", "kind": "public_alert", "payload": {"districts": districts}}]
    recs += [{**rec, "id": f"O{i}", "kind": "civil_closure",
              "payload": {"district": d, "link_id": f"K{i}"}} for i, d in enumerate(districts, 2)]
    snap = {"version": "x", "audit": [], "runs": {"O+flood": {"recommendations": recs, "outputs": {
        "cap_template": TEMPLATE, "team_sms": {}, "cap_closed_links": ["K2", "K3", "K4"],
        "closures": {f"O{i}": {"link_id": f"K{i}"} for i in (2, 3, 4)}}}}}
    (tmp_path / "snapshot.js").write_text(
        "window.RESIROUTE_SNAPSHOT=" + json.dumps(snap) + ";", encoding="utf-8")
    (tmp_path / "check.js").write_text(ORDER_CHECK, encoding="utf-8")
    out = subprocess.run(["node", str(tmp_path / "check.js"), str(tmp_path / "snapshot.js"),
                          str(WEB / "static-api.js")],
                         capture_output=True, text=True, check=True, timeout=60)
    cap = json.loads(out.stdout)["cap"]
    assert f"<areaDesc>{', '.join(sorted(districts))}</areaDesc>" in cap


ENGINE_CHECK = r"""
const fs = require("fs"), vm = require("vm");
globalThis.window = globalThis;
vm.runInThisContext(fs.readFileSync(process.argv[2], "utf8"));
vm.runInThisContext(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  await ResiStatic.load();
  const out = {};
  try {
    await ResiStatic.request("/api/recommendations/R2/approve",
      { method: "POST", body: JSON.stringify({ operator: " resiroute-engine " }) });
    out.engine = "approved";
  } catch (e) { out.engine = "refused"; }
  const recs = await ResiStatic.request("/api/recommendations?run_id=R%2Bflood");
  out.status = recs.find((r) => r.id === "R2").status;
  out.audit = (await ResiStatic.request("/api/audit")).entries.length;
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_browser_refuses_the_engine_as_operator(tmp_path):
    # Same rule as DecisionRegister: the engine never approves its own recommendations.
    (tmp_path / "snapshot.js").write_text(
        "window.RESIROUTE_SNAPSHOT=" + json.dumps(_snapshot()) + ";", encoding="utf-8")
    (tmp_path / "check.js").write_text(ENGINE_CHECK, encoding="utf-8")
    out = subprocess.run(["node", str(tmp_path / "check.js"), str(tmp_path / "snapshot.js"),
                          str(WEB / "static-api.js")],
                         capture_output=True, text=True, check=True, timeout=60)
    assert json.loads(out.stdout) == {"engine": "refused", "status": "proposed", "audit": 0}

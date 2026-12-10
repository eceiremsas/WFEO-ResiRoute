import json
import re
from pathlib import Path

from resiroute.cli import build_parser, main
from resiroute.decision.audit import AuditLog
from resiroute.decision.roles import ROLES

ALL_ROLES = list(ROLES)


def test_parser_has_all_commands():
    p = build_parser()
    for cmd in ("demo", "serve", "validate", "decision-book", "export"):
        assert p.parse_args([cmd]).command == cmd


def test_demo_command(capsys, tmp_path):
    assert main(["--samples", "60", "demo", "--json", str(tmp_path / "b.json")]) == 0
    out = capsys.readouterr().out
    assert "Distinctive finding" in out
    assert (tmp_path / "b.json").exists()


def test_export_requires_operator(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--out", str(tmp_path)]) == 2
    assert main(["--samples", "40", "export", "--approve", "R0001", "--out", str(tmp_path)]) == 2
    assert "--approve-as" in capsys.readouterr().err
    assert not any(tmp_path.iterdir())


def _fingerprint(out: str) -> str:
    return re.search(r"Run fingerprint: ([0-9a-f]{12})", out).group(1)


def _recs(path):
    return {r["id"]: r for r in json.loads((path / "recommendations.json").read_text("utf-8"))}


def test_export_without_approve_approves_nothing(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Test Operatör",
                 "--out", str(tmp_path)]) == 0
    captured = capsys.readouterr()
    assert "Nothing approved" in captured.err
    assert "R0001" in captured.out                      # proposals are listed for the operator
    assert _fingerprint(captured.out)
    assert all(r["status"] == "proposed" for r in _recs(tmp_path).values())
    for name in ("alert.cap.xml", "waze-cifs.json", "waze-cifs.xml"):
        assert not (tmp_path / name).exists()
    sms = json.loads((tmp_path / "sms.json").read_text(encoding="utf-8"))
    assert sms == {"teams": []}
    audit = json.loads((tmp_path / "audit.json").read_text(encoding="utf-8"))
    assert {e["action"] for e in audit} == {"propose"}


def test_export_rejects_unknown_ids(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Op", "--approve", "R9999",
                 "--run-fingerprint", "0" * 12, "--out", str(tmp_path)]) == 2
    assert "R9999" in capsys.readouterr().err


def test_export_approval_requires_the_listed_fingerprint(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Op", "--approve", "R0001",
                 "--out", str(tmp_path / "x")]) == 2
    assert "--run-fingerprint" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()

    # Ids are positional: listed at 40 samples, the same id can name another item at 60.
    assert main(["--samples", "40", "export", "--approve-as", "Op",
                 "--out", str(tmp_path / "list")]) == 0
    fp = _fingerprint(capsys.readouterr().out)
    listed = _recs(tmp_path / "list")
    alert = next(r for r in listed.values() if r["kind"] == "public_alert")
    assert main(["--samples", "60", "export", "--approve-as", "Op", "--approve", alert["id"],
                 "--run-fingerprint", fp, "--out", str(tmp_path / "other")]) == 2
    err = capsys.readouterr().err
    assert "fingerprint" in err and fp in err
    assert not (tmp_path / "other").exists()

    assert main(["--samples", "40", "export", "--approve-as", "Op", "--role", *ALL_ROLES, "--approve", alert["id"],
                 "--run-fingerprint", fp.upper(), "--out", str(tmp_path / "same")]) == 0
    assert _recs(tmp_path / "same")[alert["id"]]["status"] == "approved"


def test_export_publishes_only_explicitly_approved_items(capsys, tmp_path):
    probe = tmp_path / "probe"
    assert main(["--samples", "40", "export", "--approve-as", "Op", "--out", str(probe)]) == 0
    fp = _fingerprint(capsys.readouterr().out)
    recs = _recs(probe)
    alert = next(r for r in recs.values() if r["kind"] == "public_alert")
    closures = [r for r in recs.values() if r["kind"] == "civil_closure"
                and r["payload"]["link_id"] in alert["payload"]["closed_links"]]
    assert len(closures) >= 2
    chosen = [alert["id"], closures[0]["id"]]

    out = tmp_path / "out"
    assert main(["--samples", "40", "export", "--approve-as", "Test Operatör", "--role", *ALL_ROLES,
                 "--approve", *chosen, "--run-fingerprint", fp, "--out", str(out)]) == 0
    statuses = {k: r["status"] for k, r in _recs(out).items()}
    assert {k for k, v in statuses.items() if v == "approved"} == set(chosen)
    for name in ("alert.cap.xml", "waze-cifs.json", "sms.json", "facilities.geojson",
                 "audit.json"):
        assert (out / name).exists()
    waze = json.loads((out / "waze-cifs.json").read_text(encoding="utf-8"))
    assert [i["reference"] for i in waze["incidents"]] == [closures[0]["id"]]
    cap = (out / "alert.cap.xml").read_text(encoding="utf-8")
    # The public CAP names the approving body, never the operator (KVKK).
    assert "Approved by Governorship / AFAD (exercise role" in cap and "Test Operat" not in cap
    assert "because of flood risk (1):" in cap          # only the approved closure is counted
    sms = json.loads((out / "sms.json").read_text(encoding="utf-8"))
    assert len(sms["closures"]) == 1 and sms["closures"][0].startswith("KAPATMA 1/1 ")
    assert "Kapali: " in sms["public"] and "metro" not in sms["public"].lower()

    # The SHA-256 chain records each approval individually and stays intact.
    audit_entries = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    approvals = [e for e in audit_entries if e["action"] == "approve"]
    assert [e["subject"] for e in approvals] == chosen
    assert all(e["actor"] == "Test Operatör" for e in approvals)
    chain = tmp_path / "audit.jsonl"
    lines = [json.dumps(e, ensure_ascii=False) for e in audit_entries]
    chain.write_text(chr(10).join(lines), encoding="utf-8")
    assert AuditLog(chain).verify() is None


def test_decision_book_command(tmp_path):
    assert main(["--samples", "40", "decision-book", "--out", str(tmp_path), "--scenarios",
                 "T050-D180-north_convective-working-wet"]) == 0
    assert (tmp_path / "karar-kitabi.pdf").read_bytes().startswith(b"%PDF")


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "istanbul"


def test_validate_dataset_delegates_to_measured_validation(tmp_path, monkeypatch):
    from resiroute.network.demo import build_demo_network
    from resiroute.validation import measured

    net_path = tmp_path / "network.json"
    net_path.write_text(json.dumps(build_demo_network().to_dict()), encoding="utf-8")
    seen = []
    real_main = measured.main
    monkeypatch.setattr(measured, "main", lambda argv=None: seen.append(argv) or real_main(argv))
    out = tmp_path / "out"
    assert main(["validate", "--dataset", "istanbul-oct2026-fixture", "--data-dir",
                 str(FIXTURES), "--network", str(net_path), "--out", str(out), "--draft"]) == 0
    assert seen and seen[0][:2] == ["--dataset", "istanbul-oct2026-fixture"]
    report = json.loads((out / "istanbul-oct2026-fixture.json").read_text(encoding="utf-8"))
    assert "preregistration_sha256" in report
    assert report["labels"]["status"].startswith("DRAFT")
    assert not (out / "validation.md").exists()        # the synthetic suite did not run


def test_validate_rejects_dataset_options_without_dataset(capsys, tmp_path):
    assert main(["validate", "--network", "x.json", "--out", str(tmp_path)]) == 2
    assert "--dataset" in capsys.readouterr().err
    assert main(["validate", "--draft", "--out", str(tmp_path)]) == 2


def test_validate_without_dataset_runs_synthetic_suite(monkeypatch, tmp_path):
    import resiroute.validation as validation

    class Report:
        def to_markdown(self):
            return "# synthetic"

        def to_dict(self):
            return {"labels": {}}

    calls = []
    monkeypatch.setattr(validation, "run_validation",
                        lambda net, n_samples: calls.append(n_samples) or Report())
    assert main(["--samples", "30", "validate", "--out", str(tmp_path)]) == 0
    assert calls == [30]
    assert (tmp_path / "validation.md").read_text(encoding="utf-8") == "# synthetic"


def test_export_audit_path_persists_and_listing_keeps_ids(capsys, tmp_path):
    log = tmp_path / "audit.jsonl"
    base = ["--samples", "40", "export", "--approve-as", "Op", "--audit-path", str(log)]
    assert main([*base, "--out", str(tmp_path / "a")]) == 0
    assert not log.exists()                             # a listing does not write the log
    listed = _recs(tmp_path / "a")
    alert = next(r for r in listed.values() if r["kind"] == "public_alert")
    fp = _fingerprint(capsys.readouterr().out)
    assert main([*base, "--role", "valilik", "--approve", alert["id"], "--run-fingerprint", fp,
                 "--out", str(tmp_path / "b")]) == 0
    assert _recs(tmp_path / "b")[alert["id"]]["kind"] == "public_alert"
    entries = AuditLog(log).entries
    assert entries[-1].action == "approve" and entries[-1].subject == alert["id"]

    log.write_text(log.read_text(encoding="utf-8").replace('"Op"', '"Eve"'), encoding="utf-8")
    assert main([*base, "--out", str(tmp_path / "c")]) == 2
    assert "chain broken" in capsys.readouterr().err


def test_serve_accepts_audit_path():
    args = build_parser().parse_args(["serve", "--audit-path", "x.jsonl"])
    assert args.audit_path == "x.jsonl"


def test_serve_reports_whether_decisions_need_a_token(capsys, monkeypatch):
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: None)
    monkeypatch.delenv("RESIROUTE_API_TOKEN", raising=False)
    assert main(["--samples", "20", "serve"]) == 0
    assert "Demo mode" in capsys.readouterr().out
    monkeypatch.setenv("RESIROUTE_API_TOKEN", "t")
    assert main(["--samples", "20", "serve"]) == 0
    assert "Bearer" in capsys.readouterr().out


def test_cli_errors_are_clean_messages(capsys, tmp_path):
    assert main(["--samples", "20", "decision-book", "--out", str(tmp_path),
                 "--scenarios", "bogus"]) == 2
    assert "unknown scenario id(s) bogus" in capsys.readouterr().err
    assert main(["--samples", "20", "export", "--approve-as", "Op", "--scenario", "bogus",
                 "--out", str(tmp_path / "s")]) == 2
    assert "bogus" in capsys.readouterr().err
    assert main(["--samples", "20", "export", "--approve-as", "resiroute-engine", "--approve",
                 "R0001", "--run-fingerprint", "0" * 12, "--out", str(tmp_path / "e")]) == 2
    assert "human operator" in capsys.readouterr().err
    assert not any(tmp_path.iterdir())


def test_cli_output_survives_a_cp1254_console(monkeypatch, tmp_path):
    import io
    import sys

    import resiroute.validation as validation

    class Report:
        def to_markdown(self):
            return "coverage 80% → 90%, ≥ 1 move, Ümraniye"

        def to_dict(self):
            return {}

    monkeypatch.setattr(validation, "run_validation", lambda net, n_samples: Report())
    raw = io.BytesIO()
    console = io.TextIOWrapper(raw, encoding="cp1254", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)
    assert main(["--samples", "20", "validate", "--out", str(tmp_path)]) == 0
    console.flush()
    assert "80% ? 90%, ? 1 move, Ümraniye" in raw.getvalue().decode("cp1254")
    assert "→" in (tmp_path / "validation.md").read_text(encoding="utf-8")


def test_export_approval_needs_a_competent_role(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Op",
                 "--out", str(tmp_path / "list")]) == 0
    fp = _fingerprint(capsys.readouterr().out)
    alert = next(r for r in _recs(tmp_path / "list").values() if r["kind"] == "public_alert")
    for roles in ([], ["emniyet"]):
        assert main(["--samples", "40", "export", "--approve-as", "Op", *(["--role", *roles]
                     if roles else []), "--approve", alert["id"], "--run-fingerprint", fp,
                     "--out", str(tmp_path / "x")]) == 2
        assert "valilik" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()

import json
from pathlib import Path

from resiroute.cli import build_parser, main
from resiroute.decision.audit import AuditLog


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


def _recs(path):
    return {r["id"]: r for r in json.loads((path / "recommendations.json").read_text("utf-8"))}


def test_export_without_approve_approves_nothing(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Test Operatör",
                 "--out", str(tmp_path)]) == 0
    captured = capsys.readouterr()
    assert "Nothing approved" in captured.err
    assert "R0001" in captured.out                      # proposals are listed for the operator
    assert all(r["status"] == "proposed" for r in _recs(tmp_path).values())
    for name in ("alert.cap.xml", "waze-cifs.json", "waze-cifs.xml"):
        assert not (tmp_path / name).exists()
    sms = json.loads((tmp_path / "sms.json").read_text(encoding="utf-8"))
    assert sms == {"teams": []}
    audit = json.loads((tmp_path / "audit.json").read_text(encoding="utf-8"))
    assert {e["action"] for e in audit} == {"propose"}


def test_export_rejects_unknown_ids(capsys, tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Op", "--approve", "R9999",
                 "--out", str(tmp_path)]) == 2
    assert "R9999" in capsys.readouterr().err


def test_export_publishes_only_explicitly_approved_items(tmp_path):
    probe = tmp_path / "probe"
    assert main(["--samples", "40", "export", "--approve-as", "Op", "--out", str(probe)]) == 0
    recs = _recs(probe)
    alert = next(r for r in recs.values() if r["kind"] == "public_alert")
    closures = [r for r in recs.values() if r["kind"] == "civil_closure"
                and r["payload"]["link_id"] in alert["payload"]["closed_links"]]
    assert len(closures) >= 2
    chosen = [alert["id"], closures[0]["id"]]

    out = tmp_path / "out"
    assert main(["--samples", "40", "export", "--approve-as", "Test Operatör", "--approve",
                 *chosen, "--out", str(out)]) == 0
    statuses = {k: r["status"] for k, r in _recs(out).items()}
    assert {k for k, v in statuses.items() if v == "approved"} == set(chosen)
    for name in ("alert.cap.xml", "waze-cifs.json", "sms.json", "facilities.geojson",
                 "audit.json"):
        assert (out / name).exists()
    waze = json.loads((out / "waze-cifs.json").read_text(encoding="utf-8"))
    assert [i["reference"] for i in waze["incidents"]] == [closures[0]["id"]]
    cap = (out / "alert.cap.xml").read_text(encoding="utf-8")
    assert "Approved by Test Operatör" in cap
    assert "1 road sections are closed" in cap         # only the approved closure is counted
    sms = json.loads((out / "sms.json").read_text(encoding="utf-8"))
    assert sms["closures"].startswith("KAPATMA (1):") and " 1 yol kapali" in sms["public"]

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
    capsys.readouterr()
    assert main([*base, "--approve", alert["id"], "--out", str(tmp_path / "b")]) == 0
    assert _recs(tmp_path / "b")[alert["id"]]["kind"] == "public_alert"
    entries = AuditLog(log).entries
    assert entries[-1].action == "approve" and entries[-1].subject == alert["id"]

    log.write_text(log.read_text(encoding="utf-8").replace('"Op"', '"Eve"'), encoding="utf-8")
    assert main([*base, "--out", str(tmp_path / "c")]) == 2
    assert "chain broken" in capsys.readouterr().err


def test_serve_accepts_audit_path():
    args = build_parser().parse_args(["serve", "--audit-path", "x.jsonl"])
    assert args.audit_path == "x.jsonl"

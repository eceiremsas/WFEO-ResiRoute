from resiroute.cli import build_parser, main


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


def test_export_with_operator(tmp_path):
    assert main(["--samples", "40", "export", "--approve-as", "Test Operatör",
                 "--out", str(tmp_path)]) == 0
    for name in ("alert.cap.xml", "waze-cifs.json", "sms.json", "facilities.geojson",
                 "audit.json"):
        assert (tmp_path / name).exists()


def test_decision_book_command(tmp_path):
    assert main(["--samples", "40", "decision-book", "--out", str(tmp_path), "--scenarios",
                 "T050-D180-north_convective-working-wet"]) == 0
    assert (tmp_path / "karar-kitabi.pdf").read_bytes().startswith(b"%PDF")

"""Tests for scripts/fill_results.py with a report produced from the fixture data set."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.measured import (
    canonical_json,
    network_fingerprint,
    run_validation_measured,
)
from resiroute.validation.observed import load_flooded_points, load_hourly, load_rain_stations

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "istanbul"
SCRIPT = REPO / "scripts" / "fill_results.py"
_spec = importlib.util.spec_from_file_location("fill_results", SCRIPT)
fr = importlib.util.module_from_spec(_spec)
sys.modules["fill_results"] = fr
_spec.loader.exec_module(fr)

PREREG_REL = Path("src/resiroute/data/istanbul/preregistration.json")


@pytest.fixture(scope="module")
def prereg():
    p = json.loads((FIX / "preregistration.json").read_text(encoding="utf-8"))
    p["monte_carlo"] = {**p["monte_carlo"], "n_samples": 20}
    p["bootstrap"] = {**p["bootstrap"], "n_boot": 100}
    # The hypothesis blocks of the real preregistration, so every placeholder in the documents
    # (primary and secondary hypothesis) has a value in the fixture report.
    real = json.loads((REPO / PREREG_REL).read_text(encoding="utf-8"))
    p["hypothesis_test"] = real["hypothesis_test"]
    p["secondary_hypotheses"] = real["secondary_hypotheses"]
    return p


@pytest.fixture(scope="module")
def report(prereg):
    r = run_validation_measured(
        build_demo_network(),
        load_flooded_points(FIX / "flooded_points.geojson"),
        load_rain_stations(FIX / "rain_stations.csv"),
        load_hourly(FIX / "rain_profile_hourly.csv"),
        load_hourly(FIX / "forecast_day1_hourly.csv"),
        prereg,
    )
    d = json.loads(json.dumps(r.to_dict()))
    # Labels that resiroute.validation.measured.main adds to a frozen run.
    d["labels"].update(status="frozen", code_commit="abc1234",
                       network_fingerprint=network_fingerprint(build_demo_network()))
    return d


def make_root(tmp_path, prereg, report, docs=None):
    """A repository-shaped directory with the report, the preregistration and documents."""
    root = tmp_path / "repo"
    (root / PREREG_REL).parent.mkdir(parents=True)
    (root / PREREG_REL).write_bytes(canonical_json(prereg))
    (root / "docs" / "validation").mkdir(parents=True)
    (root / "docs" / "submission").mkdir(parents=True)
    path = root / fr.DEFAULT_REPORT
    path.write_text(json.dumps(report), encoding="utf-8")
    for rel, text in (docs or {}).items():
        (root / rel).write_text(text, encoding="utf-8")
    return root, path


def fill(root, report_path, **kw):
    out = io.StringIO()
    code = fr.run(root, report_path, freeze_commit=lambda: "abc1234", out=out, **kw)
    return code, out.getvalue()


def resolver(report, prereg=None):
    return fr.Resolver(report, canonical_json(prereg) if prereg else None, lambda: "abc1234")


def test_every_placeholder_in_the_repository_resolves(tmp_path, prereg, report):
    root, path = make_root(tmp_path, prereg, report)
    for f in fr.doc_files(REPO):
        dest = root / f.relative_to(REPO)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
    code, out = fill(root, path, check=True)
    assert code == 0, out
    assert " 0 unresolved" in out
    code, out = fill(root, path)
    assert code == 0, out
    for f in fr.doc_files(root):
        assert "{{RESULT" not in f.read_text(encoding="utf-8"), f


def test_formatting(prereg, report):
    r = resolver(report, prereg)
    a = report["A_model"]
    assert r.resolve("A.recall_at_k.20") == f"{round(a['recall_at_k']['20'] * 100)} %"
    lo, hi = a["ci95"]
    assert r.resolve("A.ci95") == f"{round(lo * 100)}–{round(hi * 100)} %"
    assert r.resolve("ci95") == r.resolve("A.ci95")
    share = a["recall_at_share"]["0.05"]["recall"]
    assert r.resolve("A.recall_at_share.0.05") == f"{round(share * 100)} %"
    assert r.resolve("A.recall_at_share.0.05.recall") == f"{round(share * 100)} %"
    assert r.resolve("A.recall_at_share.0.05.k") == str(a["recall_at_share"]["0.05"]["k"])
    assert r.resolve("A.observed_points") == "5"
    assert r.resolve("A.modelled_links") == str(a["modelled_links"])
    assert r.resolve("D.mean_jaccard") == f"{report['D_sensitivity']['mean_jaccard']:.2f}"
    assert r.resolve("B.protected_coverage").endswith(" percentage points")
    assert r.resolve("B.protected_coverage")[0] in "+-"
    assert r.resolve("B.moves") == ", ".join(report["B_decision"]["moves"])
    usk = report["B_decision"]["forecast_peak_mm"]["FX-USK"]
    assert r.resolve("B.forecast_peak_mm.FX-USK") == f"{usk:.1f} mm"
    assert r.resolve("preregistration_sha256") == report["preregistration_sha256"]


def test_special_keys(prereg, report):
    r = resolver(report, prereg)
    a = report["A_model"]
    assert r.resolve("A.excluded_count") == "1"  # FX06 lies outside the fixture window
    codes = [m["reason_code"] for m in a["missed"]]
    assert "1 not on network" in r.resolve("A.missed_by_reason")
    n_below = codes.count("below_cutoff")
    if n_below:
        assert f"{n_below} below cut-off" in r.resolve("A.missed_by_reason")
    assert "FX05" in r.resolve("A.missed_points")
    sens = r.resolve("A.sensitivity")
    assert sens.startswith("pump failure: ") and "dry soil: " in sens and "peak share 0.5: " in sens
    h = a["hypothesis"]
    assert r.resolve("hypothesis_supported") == ("supported" if h["supported"] else "not supported")
    assert r.resolve("A.hypothesis.supported") == r.resolve("hypothesis_supported")
    assert r.resolve("A.hypothesis.model") == f"{round(h['model'] * 100)} %"
    assert r.resolve("A.hypothesis.difference").endswith(" percentage points")
    if h["difference_ci95"]:
        assert " to " in r.resolve("A.hypothesis.difference_ci95")
    assert r.resolve("freeze_commit") == "abc1234"


def test_hypothesis_verdict_comes_from_the_report(report):
    for supported, word in ((True, "supported"), (False, "not supported")):
        changed = json.loads(json.dumps(report))
        changed["A_model"]["hypothesis"]["supported"] = supported
        assert resolver(changed).resolve("hypothesis_supported") == word


def test_draft_reports_are_not_filled(tmp_path, prereg, report):
    draft = {**report, "labels": {**report["labels"], "status": "DRAFT (preregistration not frozen)"}}
    root, path = make_root(tmp_path, prereg, draft, {"README.md": "{{RESULT:A.observed_points}}"})
    code, out = fill(root, path)
    assert code == 1 and "draft report" in out
    assert (root / "README.md").read_text(encoding="utf-8") == "{{RESULT:A.observed_points}}"
    code, _ = fill(root, path, allow_draft=True)
    assert code == 0 and (root / "README.md").read_text(encoding="utf-8") == "5"


def test_freeze_commit_requires_the_scored_preregistration(prereg, report):
    other = {**prereg, "snap_radius_m": prereg["snap_radius_m"] + 1}
    with pytest.raises(fr.Unresolved, match="SHA-256"):
        resolver(report, other).resolve("freeze_commit")
    with pytest.raises(fr.Unresolved, match="not found"):
        resolver(report).resolve("freeze_commit")


def test_freeze_commit_from_git(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git not available")
    root = tmp_path / "g"
    (root / PREREG_REL).parent.mkdir(parents=True)
    (root / PREREG_REL).write_text("{}\n", encoding="utf-8")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.org",
           "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "freeze"], check=True)
    head = subprocess.run([*git, "log", "-1", "--format=%h"], check=True, capture_output=True,
                          text=True).stdout.strip()
    assert fr.git_freeze_commit(root) == head


def test_keys_of_tests_not_run_say_so(report):
    not_run = {**report, "C_dem_correction": {"status": "not_run_no_dem"}}
    r = resolver(not_run)
    assert r.resolve("C.recall_with_correction") == "n/a (not_run_no_dem)"
    assert r.resolve("C.status") == "not_run_no_dem"
    assert r.notes


def test_unknown_and_malformed_placeholders_are_reported_not_dropped(tmp_path, prereg, report):
    text = ("ok `{{RESULT:A.recall_at_k.20}}`\nbad {{RESULT:A.no_such_key}}\n"
            "generic {{RESULT:...}}\n")
    root, path = make_root(tmp_path, prereg, report, {"README.md": text})
    code, out = fill(root, path)
    assert code == 1
    assert "README.md:2: A.no_such_key" in out and "README.md:3: ..." in out
    assert "malformed" in out and "nothing written" in out
    assert (root / "README.md").read_text(encoding="utf-8") == text


def test_check_without_report_lists_everything(tmp_path, prereg, report):
    root, _ = make_root(tmp_path, prereg, report,
                        {"docs/VALIDATION.md": "{{RESULT:A.ci95}} and {{RESULT:freeze_commit}}\n"})
    code, out = fill(root, root / "missing.json", check=True)
    assert code == 1
    assert "A.ci95" in out and "freeze_commit" in out and "2 unresolved" in out


def test_dry_run_writes_nothing_and_fill_strips_code_spans(tmp_path, prereg, report):
    text = "| recall@20 | `{{RESULT:A.recall_at_k.20}}` |\nsrt {{RESULT:hypothesis_supported}}.\n"
    root, path = make_root(tmp_path, prereg, report,
                           {"docs/submission/video_subtitles_en.srt": text})
    target = root / "docs" / "submission" / "video_subtitles_en.srt"
    code, out = fill(root, path, dry_run=True)
    assert code == 0 and "A.recall_at_k.20 -> " in out
    assert target.read_text(encoding="utf-8") == text
    code, _ = fill(root, path)
    assert code == 0
    value = resolver(report).resolve("A.recall_at_k.20")
    filled = target.read_text(encoding="utf-8")
    assert filled.startswith(f"| recall@20 | {value} |\n")
    assert "`" not in filled and "{{" not in filled


def test_main_cli(tmp_path, prereg, report, capsys):
    root, path = make_root(tmp_path, prereg, report, {"README.md": "{{RESULT:A.observed_points}}"})
    assert fr.main(["--root", str(root), "--check"]) == 0
    assert fr.main(["--root", str(root), "--report", str(tmp_path / "none.json"), "--check"]) == 1
    assert "1 unresolved" in capsys.readouterr().out


@pytest.mark.parametrize("value, text", [(0.03125, "p = 0.031"), (0.5, "p = 0.500"),
                                         (0.0004, "p < 0.001"), (None, "n/a")])
def test_p_values_are_not_percentages(value, text):
    rep = {"A_model": {"hypothesis": {"p_one_sided": value, "alpha": 0.05},
                       "secondary_hypotheses": [{"mcnemar_p_one_sided": value}]}}
    r = fr.Resolver(rep, None, lambda: "abc1234")
    assert r.resolve("A.hypothesis.p_one_sided") == text
    assert r.resolve("A.secondary_hypotheses.0.mcnemar_p_one_sided") == text
    assert r.resolve("A.hypothesis.alpha") == "0.05"


def test_sensitivity_lists_the_share_recall(prereg, report):
    sens = resolver(report, prereg).resolve("A.sensitivity")
    assert "(top share " in sens

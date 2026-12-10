import dataclasses
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from resiroute.core.vehicles import FLOW_HAZARD_FLOOR_M, get_vehicle
from resiroute.flood.montecarlo import FloodSimulation
from resiroute.network.demo import build_demo_network
from resiroute.validation.measured import (
    INPUT_FILES,
    apply_flow_floor,
    canonical_json,
    check_frozen,
    code_files,
    code_fingerprint,
    file_sha256,
    main,
    model_inputs,
    network_fingerprint,
    preregistration_sha256,
    ranked_probabilities,
    run_validation_measured,
    snap_radii,
    validate_preregistration,
)
from resiroute.validation.metrics import mcnemar_exact_one_sided
from resiroute.validation.observed import (
    MeasuredPeak,
    SchemaError,
    load_flooded_points,
    load_hourly,
    load_rain_stations,
)

FIX = Path(__file__).resolve().parent.parent / "fixtures" / "istanbul"
CONTRACT_KEYS = {"labels", "A_model", "B_decision", "C_dem_correction", "D_sensitivity",
                 "E_transfer", "baseline", "ci95", "recall_at_k", "recall_at_share",
                 "preregistration_sha256"}
# Changing any fixture preregistration parameter must be a deliberate, visible change.
FIXTURE_PREREG_SHA256 = "49a59b8e41fced2122b036568fd76016ece2711cf8ac8869c9c11050f15d30fe"


@pytest.fixture(scope="module")
def prereg():
    return json.loads((FIX / "preregistration.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def inputs():
    return (load_flooded_points(FIX / "flooded_points.geojson"),
            load_rain_stations(FIX / "rain_stations.csv"),
            load_hourly(FIX / "rain_profile_hourly.csv"),
            load_hourly(FIX / "forecast_day1_hourly.csv"))


@pytest.fixture(scope="module")
def report(prereg, inputs):
    flooded, rain, profile, forecast = inputs
    return run_validation_measured(build_demo_network(), flooded, rain, profile, forecast, prereg)


def test_fixture_preregistration_is_canonical_and_hashed(prereg):
    raw = (FIX / "preregistration.json").read_bytes()
    assert canonical_json(prereg) == raw
    assert preregistration_sha256(prereg) == FIXTURE_PREREG_SHA256


def test_preregistration_hash_tracks_every_parameter(prereg):
    changed = {**prereg, "snap_radius_m": prereg["snap_radius_m"] + 1}
    assert preregistration_sha256(changed) != preregistration_sha256(prereg)


def test_preregistration_requires_all_keys(prereg):
    with pytest.raises(SchemaError, match="hypothesis"):
        validate_preregistration({k: v for k, v in prereg.items() if k != "hypothesis"})
    with pytest.raises(SchemaError, match="duration_min"):
        validate_preregistration({**prereg, "peak_hours": 6})


def test_report_follows_contract(report):
    d = report.to_dict()
    assert set(d) == CONTRACT_KEYS
    assert d["preregistration_sha256"] == FIXTURE_PREREG_SHA256
    assert set(d["recall_at_k"]) == {"20", "50", "100"}
    assert set(d["recall_at_share"]) == {"0.01", "0.05"}
    assert set(d["baseline"]) == {"B0_random", "B1_underpass_rain"}
    json.dumps(d)  # serialisable


def test_points_outside_the_window_are_excluded(report):
    a = report.test_a
    assert a["observed_points"] == 5
    assert any("FX06" in n for n in a["notes"])


def test_every_miss_is_explained(report):
    a = report.test_a
    assert len(a["hits"]) + len(a["missed"]) == a["observed_points"]
    reasons = {m["id"]: m["reason_code"] for m in a["missed"]}
    assert reasons["FX05"] == "not_on_network"
    assert all(m["reason"] and m["reason_tr"] for m in a["missed"])
    lo, hi = a["ci95"]
    assert 0.0 <= lo <= a["recall_at_k"]["20"] <= hi <= 1.0


def test_tests_b_c_d_run_and_e_is_labelled(report):
    b, c = report.test_b, report.test_c
    assert b["status"] == "ok" and b["coverage_with_moves"] >= b["coverage_without_moves"]
    assert c["status"] == "ok"
    assert 0.0 <= report.test_d["identical_share"] <= 1.0
    assert report.test_e["status"].startswith("not_run_")


def test_missing_dem_and_forecast_are_reported_not_hidden(prereg, inputs):
    flooded, rain, profile, _ = inputs
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None,
                                {**prereg, "dem_available": False,
                                 "sensitivity": {}, "monte_carlo": {"n_samples": 30, "seed": 1}})
    assert r.test_c["status"] == "not_run_no_dem"
    assert r.test_c["label"] == "sensitivity to the OSM tunnel/bridge correction"
    assert r.test_c["status_text"].startswith("not run")
    assert r.test_b == {"status": "not_run_no_forecast"}


def test_same_inputs_same_numbers(report, prereg, inputs):
    flooded, rain, profile, forecast = inputs
    again = run_validation_measured(build_demo_network(), flooded, rain, profile, forecast, prereg)
    assert again.to_dict() == report.to_dict()


def test_markdown(report):
    md = report.to_markdown()
    assert md.startswith("# ResiRoute measured validation")
    assert "B1 underpass + rain" in md and FIXTURE_PREREG_SHA256 in md


def _net_file(tmp_path):
    net_path = tmp_path / "network.json"
    net_path.write_text(json.dumps(build_demo_network().to_dict()), encoding="utf-8")
    return net_path


def test_cli_draft_run_on_fixtures(tmp_path, capsys):
    argv = ["--dataset", "istanbul-oct2026-fixture", "--data-dir", str(FIX),
            "--network", str(_net_file(tmp_path)), "--out", str(tmp_path)]
    # An unfrozen preregistration (empty hashes) is refused unless --draft is given.
    assert main(argv) == 2
    assert "not frozen" in capsys.readouterr().err
    assert main([*argv, "--draft"]) == 0
    out = json.loads((tmp_path / "istanbul-oct2026-fixture.json").read_text(encoding="utf-8"))
    assert out["preregistration_sha256"] == FIXTURE_PREREG_SHA256
    assert out["labels"]["status"].startswith("DRAFT")
    assert any(n.startswith("DRAFT:") for n in out["A_model"]["notes"])
    assert main([*argv[:1], "wrong-name", *argv[2:], "--draft"]) == 2


def _frozen_copy(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(FIX, data)
    prereg = json.loads((data / "preregistration.json").read_text(encoding="utf-8"))
    prereg["network_sha256"] = network_fingerprint(build_demo_network())
    prereg["code_sha256"] = code_fingerprint()
    prereg["inputs_sha256"] = {n: file_sha256(data / n) for n in INPUT_FILES
                               if (data / n).exists()}
    (data / "preregistration.json").write_bytes(canonical_json(prereg))
    return data


def test_cli_frozen_run_and_tamper_detection(tmp_path, capsys):
    data = _frozen_copy(tmp_path)
    argv = ["--dataset", "istanbul-oct2026-fixture", "--data-dir", str(data),
            "--network", str(_net_file(tmp_path)), "--out", str(tmp_path)]
    assert main(argv) == 0
    out = json.loads((tmp_path / "istanbul-oct2026-fixture.json").read_text(encoding="utf-8"))
    assert out["labels"]["status"] == "frozen"
    # Changing an input file after freezing is detected.
    stations = data / "rain_stations.csv"
    stations.write_text(stations.read_text(encoding="utf-8").replace("120.0", "121.0"),
                        encoding="utf-8")
    assert main(argv) == 2
    assert "differs from the preregistered" in capsys.readouterr().err


@pytest.mark.parametrize("name", INPUT_FILES)
@pytest.mark.parametrize("draft", [False, True])
def test_missing_preregistered_input_is_an_error(tmp_path, capsys, name, draft):
    data = _frozen_copy(tmp_path)
    prereg = json.loads((data / "preregistration.json").read_text(encoding="utf-8"))
    if name not in prereg["inputs_sha256"]:
        pytest.skip(f"{name} is optional and not part of the fixture")
    (data / name).unlink()
    with pytest.raises(SchemaError, match="preregistered input is missing"):
        check_frozen(prereg, build_demo_network(), data, draft=draft)
    argv = ["--dataset", "istanbul-oct2026-fixture", "--data-dir", str(data),
            "--network", str(_net_file(tmp_path)), "--out", str(tmp_path / "out")]
    assert main([*argv, "--draft"] if draft else argv) == 2
    assert "preregistered input is missing" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_optional_input_absent_and_not_preregistered_is_noted(tmp_path):
    data = _frozen_copy(tmp_path)
    prereg = json.loads((data / "preregistration.json").read_text(encoding="utf-8"))
    del prereg["inputs_sha256"]["forecast_day1_hourly.csv"]
    (data / "forecast_day1_hourly.csv").unlink()
    notes = check_frozen(prereg, build_demo_network(), data, draft=False)
    assert "forecast_day1_hourly.csv: not present and not preregistered" in notes
    assert not any(n.startswith("DRAFT") for n in notes)


def test_network_fingerprint_detects_changes():
    net = build_demo_network()
    other = build_demo_network()
    assert network_fingerprint(net) == network_fingerprint(other)
    lid = next(iter(other.links))
    other.links[lid].length_m += 1
    assert network_fingerprint(net) != network_fingerprint(other)


def test_hypothesis_and_extra_keys(report):
    a = report.test_a
    h = a["hypothesis"]
    assert set(h) >= {"model", "baseline_value", "difference", "difference_ci95", "supported"}
    assert h["supported"] == (h["model"] > h["baseline_value"])
    lo, hi = h["difference_ci95"]
    assert -1.0 <= lo <= hi <= 1.0
    assert a["excluded_count"] == 1
    assert sum(a["missed_by_reason"].values()) == len(a["missed"])


def test_forecast_issued_after_cutoff_is_dropped(report):
    b = report.test_b
    assert b["forecast_issue_verified"] is True
    assert b["forecast_issued_at"] == ["2026-10-13T00:00:00+00:00"]
    assert any("issued after the cut-off" in n for n in report.test_a["notes"])


def _fast(prereg, **changes):
    """A quick variant of the fixture preregistration (few samples, no sensitivity runs)."""
    return {**prereg, "monte_carlo": {"n_samples": 30, "seed": 1}, "sensitivity": {},
            "bootstrap": {**prereg["bootstrap"], "n_boot": 50}, **changes}


@pytest.mark.parametrize("rainfall, message", [
    ({"peak_rule": "gauge"}, "peak_rule"),
    ({"peak_rule": "fixed_share"}, "peak_share is required"),
    ({"peak_rule": "fixed_share", "peak_share": 1.5}, r"\(0, 1\]"),
    ({"peak_rule": "measured", "measured_fallback": "fixed_share"}, "peak_share is required"),
    ({"peak_rule": "measured", "measured_fallback": "nearest"}, "measured_fallback"),
    ({"peak_rule": "profile", "share": 0.5}, "unknown rainfall field"),
    ("profile", "must be an object"),
])
def test_rainfall_block_is_validated(prereg, rainfall, message):
    with pytest.raises(SchemaError, match=message):
        validate_preregistration({**prereg, "rainfall": rainfall})


def test_rainfall_block_defaults_to_the_profile_rule(prereg, inputs):
    flooded, rain, profile, _ = inputs
    base = _fast(prereg)
    a = run_validation_measured(build_demo_network(), flooded, rain, profile, None, base)
    b = run_validation_measured(build_demo_network(), flooded, rain, profile, None,
                                {**base, "rainfall": {"peak_rule": "profile"}})
    assert a.test_a["rainfall_by_zone"] == b.test_a["rainfall_by_zone"]
    assert a.test_a["peak_rule"] == "profile"
    assert a.test_a["rainfall_by_zone"]["FX-USK"]["peak_rule"] == "profile"


def test_fixed_share_rule_keeps_the_profile_rule_as_sensitivity(prereg, inputs):
    flooded, rain, profile, _ = inputs
    p = _fast(prereg, rainfall={"peak_rule": "fixed_share", "peak_share": 0.5})
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    zones = r.test_a["rainfall_by_zone"]
    assert zones["FX-BYK"] == {"total_mm": 250.0, "peak_share": 0.5, "peak_mm": 125.0,
                               "peak_rule": "fixed_share", "zone": "FX-BYK"}
    assert set(r.test_a["sensitivity"]) == {"peak_rule=profile"}
    assert "peak share fixed at 0.5" in r.labels["data"]
    assert r.labels["peak_rule"] == "fixed_share"


def test_measured_rule_overrides_where_reported(prereg, inputs):
    flooded, rain, profile, _ = inputs
    measured = {"FX-USK": MeasuredPeak("FX-USK", 3, 80.0, "https://e.org/x", "measured")}
    p = _fast(prereg, rainfall={"peak_rule": "measured", "measured_fallback": "fixed_share",
                                "peak_share": 0.4})
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p, measured)
    zones = r.test_a["rainfall_by_zone"]
    assert zones["FX-USK"]["peak_mm"] == 80.0 and zones["FX-USK"]["peak_rule"] == "measured"
    assert zones["FX-BYK"]["peak_mm"] == 100.0 and zones["FX-BYK"]["peak_rule"] == "fixed_share"
    assert set(r.test_a["sensitivity"]) == {"peak_rule=profile"}
    # Without the file every gauge falls back, and a note says so.
    r2 = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    assert {z["peak_rule"] for z in r2.test_a["rainfall_by_zone"].values()} == {"fixed_share"}
    assert any("no rain_peak_measured.csv" in n for n in r2.test_a["notes"])
    # A profile-rule run lists the measured peaks as a sensitivity run when they exist.
    r3 = run_validation_measured(build_demo_network(), flooded, rain, profile, None,
                                 _fast(prereg), measured)
    assert set(r3.test_a["sensitivity"]) == {"peak_rule=measured"}


@pytest.mark.parametrize("snap, message", [
    ({"radius_rule": "adaptive"}, "radius_rule"),
    ({"radius_rule": "point_precision"}, "min_radius_m"),
    ({"radius_rule": "point_precision", "min_radius_m": 300, "max_radius_m": 250}, "min <= max"),
    ({"radius_rule": "fixed", "radius": 10}, "unknown snap field"),
    ([], "must be an object"),
])
def test_snap_block_is_validated(prereg, snap, message):
    with pytest.raises(SchemaError, match=message):
        validate_preregistration({**prereg, "snap": snap})
    with pytest.raises(SchemaError, match="snap_radius_m"):
        validate_preregistration({**prereg, "snap_radius_m": 0})


def test_snap_radius_follows_point_precision(prereg, inputs):
    flooded = inputs[0]
    fixed = snap_radii(flooded, prereg)
    assert set(fixed.values()) == {150.0}
    rule = {"radius_rule": "point_precision", "min_radius_m": 80, "max_radius_m": 250}
    assert set(snap_radii(flooded, {**prereg, "snap": rule}).values()) == {80.0}
    wide = [dataclasses.replace(p, location_precision_m=400.0) for p in flooded]
    assert set(snap_radii(wide, {**prereg, "snap": rule}).values()) == {250.0}


def test_points_report_radius_candidates_and_nearest_link(report, prereg, inputs):
    a = report.test_a
    assert a["snap_rule"] == "fixed"
    for row in a["points"]:
        assert row["snap_radius_m"] == 150.0
        assert row["n_candidates"] == len(row["candidates"])
        assert sum(row["candidate_kinds"].values()) == row["n_candidates"]
        if row["nearest_link"]:
            assert row["nearest_link"] == row["candidates"][0]
            assert row["nearest_rank"] >= row["first_rank"]
    fx05 = next(r for r in a["points"] if r["id"] == "FX05")
    assert fx05["nearest_link"] is None and fx05["nearest_rank"] is None
    nl = a["nearest_link"]
    assert set(nl["recall_at_k"]) == {"20", "50", "100"}
    # One link per point can only lower recall against the full candidate set.
    for key, val in nl["recall_at_k"].items():
        assert val <= a["recall_at_k"][key]
    assert "Nearest-link recall" in report.to_markdown()
    # A smaller radius from the point-precision rule changes the candidate sets.
    flooded, rain, profile, _ = inputs
    p = _fast(prereg, snap={"radius_rule": "point_precision", "min_radius_m": 20,
                            "max_radius_m": 250})
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    assert r.test_a["snap_rule"] == "point_precision"
    assert {row["snap_radius_m"] for row in r.test_a["points"]} == {50.0}
    assert sum(row["n_candidates"] for row in r.test_a["points"]) <= sum(
        row["n_candidates"] for row in a["points"])


@pytest.mark.parametrize("ht, message", [
    ({"rule": "bayes"}, "hypothesis_test.rule"),
    ({"rule": "mcnemar_one_sided"}, "alpha"),
    ({"rule": "mcnemar_one_sided", "alpha": 1.5}, "alpha"),
    ({"rule": "mcnemar_one_sided", "alpha": 0.05, "baseline": "B0_random"}, "paired baseline"),
])
def test_hypothesis_rule_is_validated(prereg, ht, message):
    with pytest.raises(SchemaError, match=message):
        validate_preregistration({**prereg, "hypothesis_test": {**prereg["hypothesis_test"], **ht}})


def test_hypothesis_reports_discordant_pairs_and_mcnemar(report, prereg, inputs):
    h = report.test_a["hypothesis"]
    assert h["rule"] == "strictly_greater" and h["alpha"] is None
    dc = h["discordant_counts"]
    assert dc == {k: len(v) for k, v in h["discordant"].items()}
    # recall difference = (model only - baseline only) / n
    n = report.test_a["observed_points"]
    assert h["difference"] == pytest.approx((dc["model_only"] - dc["baseline_only"]) / n, abs=1e-4)
    assert h["mcnemar_p_one_sided"] == pytest.approx(
        mcnemar_exact_one_sided(dc["model_only"], dc["baseline_only"]), abs=1e-4)
    # Under the McNemar rule "supported" follows the p-value, not the sign of the difference.
    flooded, rain, profile, _ = inputs
    p = _fast(prereg, hypothesis_test={**prereg["hypothesis_test"], "rule": "mcnemar_one_sided",
                                       "alpha": 0.05})
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    hm = r.test_a["hypothesis"]
    assert hm["rule"] == "mcnemar_one_sided"
    assert hm["supported"] == (hm["mcnemar_p_one_sided"] <= 0.05)
    assert "McNemar" in r.to_markdown()


def test_first_hit_rank_and_recall_by_kind(report):
    a = report.test_a
    fr = a["first_hit_rank"]
    assert set(fr["model"]) == {p["id"] for p in a["points"]}
    assert fr["model"]["FX05"] == fr["B1"]["FX05"] == a["modelled_links"] + 1
    assert fr["method"].startswith("exact") and 0.0 < fr["p_one_sided"] <= 1.0
    rk = a["recall_by_kind"]
    assert rk["cutoffs"]["k0"] == a["primary_k"]
    assert sum(v["n"] for v in rk["kinds"].values()) == a["observed_points"]
    assert set(rk["kinds"]) == {"underpass", "sag", "unknown"}
    assert rk["kinds"]["unknown"]["model"] == {"k0": 0.0, "share": 0.0}  # FX05 is off-network
    assert "Recall by point kind" in report.to_markdown()


def _package(tmp_path, eol=b"\n"):
    pkg = tmp_path / "resiroute"
    for rel in ("validation/a.py", "flood/b.py", "network/model.py", "web/ignored.py"):
        (pkg / rel).parent.mkdir(parents=True, exist_ok=True)
        (pkg / rel).write_bytes(b"x = 1" + eol + b"y = 2" + eol)
    return pkg


def test_code_fingerprint_is_canonical(tmp_path):
    lf = _package(tmp_path / "lf")
    crlf = _package(tmp_path / "crlf", eol=b"\r\n")
    assert code_fingerprint(lf) == code_fingerprint(crlf)
    assert [p.relative_to(lf).as_posix() for p in code_files(lf)] == [
        "flood/b.py", "network/model.py", "validation/a.py"]
    before = code_fingerprint(lf)
    (lf / "web" / "ignored.py").write_text("z = 3\n", encoding="utf-8")
    assert code_fingerprint(lf) == before  # not a pinned file
    (lf / "flood" / "b.py").write_text("x = 2\n", encoding="utf-8")
    assert code_fingerprint(lf) != before
    real = code_files()
    assert any(p.name == "measured.py" for p in real) and any(p.name == "vehicles.py" for p in real)
    assert len(code_fingerprint()) == 64


def test_code_sha256_is_validated_and_checked(tmp_path, prereg):
    with pytest.raises(SchemaError, match="code_sha256"):
        validate_preregistration({**prereg, "code_sha256": "abc"})
    data = _frozen_copy(tmp_path)
    frozen = json.loads((data / "preregistration.json").read_text(encoding="utf-8"))
    net = build_demo_network()
    assert not any(n.startswith("DRAFT") for n in check_frozen(frozen, net, data, draft=False))
    stale = {**frozen, "code_sha256": "0" * 64}
    with pytest.raises(SchemaError, match="code fingerprint"):
        check_frozen(stale, net, data, draft=False)
    assert any("code fingerprint" in n for n in check_frozen(stale, net, data, draft=True))
    with pytest.raises(SchemaError, match="code_sha256 is empty"):
        check_frozen({**frozen, "code_sha256": ""}, net, data, draft=False)


def test_preregistered_input_files_must_exist(tmp_path):
    data = _frozen_copy(tmp_path)
    frozen = json.loads((data / "preregistration.json").read_text(encoding="utf-8"))
    (data / "forecast_day1_hourly.csv").unlink()
    with pytest.raises(SchemaError, match="preregistered input is missing"):
        check_frozen(frozen, build_demo_network(), data, draft=True)


def test_report_records_the_code_fingerprint(report):
    assert report.labels["code_sha256"] == code_fingerprint()


def test_test_b_is_framed_as_model_consistency(report):
    b = report.test_b
    assert b["framing"].startswith("forecast plan vs hindcast-model plan (model consistency)")
    assert "not observed road closures" in b["framing"] and b["framing_tr"]
    assert report.labels["test_b"] == b["framing"]
    md = report.to_markdown()
    assert "hindcast-model plan" in md and "observed passability" not in md


@pytest.mark.parametrize("passability, message", [
    ({"flow_hazard_floor_m": -0.1}, "non-negative"),
    ({"flow_hazard_floor_m": "0.1"}, "non-negative"),
    ({"floor": 0.1}, "unknown passability field"),
])
def test_passability_block_is_validated(prereg, passability, message):
    with pytest.raises(SchemaError, match=message):
        validate_preregistration({**prereg, "passability": passability})
    validate_preregistration({**prereg, "passability": {"flow_hazard_floor_m": None}})


def test_flow_floor_treats_thin_flowing_water_as_still():
    depth = np.array([[0.05, 0.05, 0.2]])
    velocity = np.array([[7.0, 0.0, 2.0]])
    sim = FloodSimulation("s", ["t"], depth, velocity)
    car = get_vehicle("car")
    # 0.05 m x 7 m/s exceeds the car's 0.30 m2/s and 3 m/s; 0.2 m x 2 m/s exceeds 0.30 m2/s.
    assert sim.exceedance(car)[0] == pytest.approx(2 / 3)
    assert apply_flow_floor(sim, None) is sim
    # The preregistered 0.10 m floor is the engine's own rule: nothing left to apply.
    assert apply_flow_floor(sim, FLOW_HAZARD_FLOOR_M) is sim
    floored = apply_flow_floor(sim, 0.25)
    assert floored.exceedance(car)[0] == pytest.approx(0.0)
    assert floored.depth_m is sim.depth_m and sim.velocity_ms[0, 0] == 7.0


def test_flow_floor_only_lowers_the_ranking_probabilities(prereg, inputs):
    flooded, rain, profile, forecast = inputs
    # The whole event total in three hours: enough runoff for flowing water on the torrents.
    base = _fast(prereg, rainfall={"peak_rule": "fixed_share", "peak_share": 1.0})
    floored = {**base, "passability": {"flow_hazard_floor_m": 0.25}}
    net = build_demo_network()
    p0 = dict(ranked_probabilities(*model_inputs(net, rain, profile, base), True, base))
    p1 = dict(ranked_probabilities(*model_inputs(net, rain, profile, floored), True, floored))
    assert all(p1[lid] <= p0[lid] + 1e-12 for lid in p0)
    lowered = [lid for lid in p0 if p1[lid] < p0[lid]]
    # Only links that convey flowing water (torrents and street gutters) can be lowered.
    assert lowered and all(net.links[lid].hydro.kind in ("torrent", "street") for lid in lowered)
    r = run_validation_measured(net, flooded, rain, profile, forecast, floored)
    assert r.labels["flow_hazard_floor_m"] == 0.25 and r.test_b["status"] == "ok"


def test_test_c_is_labelled_as_a_sensitivity(report):
    c = report.test_c
    assert c["status"] == "ok" and c["label"] == report.labels["test_c"]
    assert c["label"] == "sensitivity to the OSM tunnel/bridge correction" and c["label_tr"]
    assert "## C. Sensitivity to the OSM tunnel/bridge correction" in report.to_markdown()


def test_zoning_sensitivity_and_colocated_gauges(prereg, inputs):
    flooded, rain, profile, _ = inputs
    with pytest.raises(SchemaError, match="sensitivity.zoning"):
        validate_preregistration({**prereg, "sensitivity": {"zoning": ["voronoi"]}})
    p = _fast(prereg, sensitivity={"zoning": ["district_mean"]})
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    assert set(r.test_a["sensitivity"]) == {"zoning=district_mean"}
    assert {z["zone"] for z in r.test_a["rainfall_by_zone"].values()} == {
        "FX-USK", "FX-BYK", "FX-CKM"}
    usk = next(s for s in rain if s.station_id == "FX-USK")
    moved = [dataclasses.replace(s, lat=usk.lat, lon=usk.lon) if s.station_id == "FX-CKM" else s
             for s in rain]
    r2 = run_validation_measured(build_demo_network(), flooded, moved, profile, None, _fast(prereg))
    zones = r2.test_a["rainfall_by_zone"]
    assert zones["FX-USK"]["zone"] == zones["FX-CKM"]["zone"] == "FX-CKM+FX-USK"
    assert any("identical coordinates" in n for n in r2.test_a["notes"])


def test_plausibility_diagnostics_do_not_use_points(report, prereg, inputs):
    d = report.test_a["diagnostics"]
    assert d["computed_without_points"] is True
    assert sum(d["links_by_kind"].values()) == d["modelled_links"] == report.test_a["modelled_links"]
    assert sum(d["model_top_by_kind"].values()) == sum(d["B1_top_by_kind"].values()) == d["k"]
    assert d["k"] == report.test_a["recall_at_share"]["0.01"]["k"]
    for kind, n in d["p_exceed_ge_0.5"].items():
        assert n <= d["p_exceed_gt_0"][kind] <= d["links_by_kind"][kind]
    assert 0 <= d["top_overlap"] <= d["k"] and d["model_top_p_zero"] <= d["k"]
    assert "Plausibility diagnostics" in report.to_markdown()
    # Same numbers with an entirely different (or empty) set of flooded points.
    flooded, rain, profile, _ = inputs
    r = run_validation_measured(build_demo_network(), flooded[:1], rain, profile, None, prereg)
    assert r.test_a["diagnostics"] == d


def test_exact_test_against_b0_and_secondary_hypothesis(prereg, inputs):
    from resiroute.validation.metrics import poisson_binomial_sf

    flooded, rain, profile, _ = inputs
    p = _fast(prereg,
              hypothesis_test={**prereg["hypothesis_test"], "baseline": "B0_random",
                               "rule": "exact_one_sided", "alpha": 0.05},
              secondary_hypotheses=[{"statement": "Model beats B1.", **prereg["hypothesis_test"],
                                     "rule": "mcnemar_one_sided", "alpha": 0.05}])
    r = run_validation_measured(build_demo_network(), flooded, rain, profile, None, p)
    h = r.test_a["hypothesis"]
    assert h["baseline"] == "B0_random" and h["rule"] == "exact_one_sided"
    assert 0.0 <= h["p_one_sided"] <= 1.0 and "Poisson-binomial" in h["p_method"]
    assert h["supported"] == (h["p_one_sided"] <= 0.05)
    # A ranking can never do worse than "at least zero hits".
    assert poisson_binomial_sf([0.5] * 3, 0) == 1.0
    (s,) = r.test_a["secondary_hypotheses"]
    assert s["baseline"] == "B1_underpass_rain" and s["statement"] == "Model beats B1."
    assert s["supported"] == (s["p_one_sided"] <= 0.05)
    md = r.to_markdown()
    assert "Secondary hypothesis 1" in md and "Poisson-binomial" in md


@pytest.mark.parametrize("extra, message", [
    ({"secondary_hypotheses": {}}, "must be a list"),
    ({"secondary_hypotheses": [{"metric": "recall_at_share"}]}, "statement"),
    ({"hypothesis_test": {"metric": "recall_at_share", "share": 0.01, "baseline": "B0_random",
                          "rule": "exact_one_sided"}}, "alpha"),
])
def test_secondary_and_exact_rules_are_validated(prereg, extra, message):
    with pytest.raises(SchemaError, match=message):
        validate_preregistration({**prereg, **extra})


def test_sensitivity_reports_the_hypothesis_share(report):
    a = report.test_a
    assert a["sensitivity"]
    for run in a["sensitivity"].values():
        assert set(run) == {"recall_at_k0", "recall_at_share"}
        assert 0.0 <= run["recall_at_share"] <= 1.0
    assert "recall in top 1%" in report.to_markdown()


def test_test_b_reports_counterfactual_plans(report):
    b = report.test_b
    plans = b["counterfactuals"]["plans"]
    assert set(plans) >= {"no_moves", "dry", "forecast", "hindcast"}
    assert plans["no_moves"]["coverage"] == b["coverage_without_moves"]
    assert plans["forecast"]["coverage"] == b["coverage_with_moves"]
    assert "value_of_forecast" in b["counterfactuals"]


def test_markdown_prints_test_c_result_after_the_recall_by_kind_table(report):
    # the recall-by-kind table once shadowed the test C dict, so test C printed "None"
    assert report.test_a.get("recall_by_kind") and report.test_c.get("status") == "ok"
    md = report.to_markdown()
    section = md.split("## C.")[1].split("## D.")[0]
    assert "with vs without" in section and "None" not in section


def test_turkish_data_label_has_no_english_provenance_words(report):
    tr = report.labels["data_tr"]
    assert not any(w in tr.split() for w in ("measured", "simulated", "synthetic", "estimated"))

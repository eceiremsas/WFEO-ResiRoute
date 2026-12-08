import json
from pathlib import Path

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.measured import (
    canonical_json,
    main,
    preregistration_sha256,
    run_validation_measured,
    validate_preregistration,
)
from resiroute.validation.observed import (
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
FIXTURE_PREREG_SHA256 = "2d6e4a6dcd7f1fadc85a3a9e470148ee772b6ed62e1a8049a1877589432e4cdc"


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
    assert r.test_c == {"status": "not_run_no_dem"}
    assert r.test_b == {"status": "not_run_no_forecast"}


def test_same_inputs_same_numbers(report, prereg, inputs):
    flooded, rain, profile, forecast = inputs
    again = run_validation_measured(build_demo_network(), flooded, rain, profile, forecast, prereg)
    assert again.to_dict() == report.to_dict()


def test_markdown(report):
    md = report.to_markdown()
    assert md.startswith("# ResiRoute measured validation")
    assert "B1 underpass + rain" in md and FIXTURE_PREREG_SHA256 in md


def test_cli_runs_on_fixtures(tmp_path, capsys):
    net_path = tmp_path / "network.json"
    net_path.write_text(json.dumps(build_demo_network().to_dict()), encoding="utf-8")
    argv = ["--dataset", "istanbul-oct2026-fixture", "--data-dir", str(FIX),
            "--network", str(net_path), "--out", str(tmp_path)]
    assert main(argv) == 0
    out = json.loads((tmp_path / "istanbul-oct2026-fixture.json").read_text(encoding="utf-8"))
    assert out["preregistration_sha256"] == FIXTURE_PREREG_SHA256
    assert main([*argv[:1], "wrong-name", *argv[2:]]) == 2
    assert "error:" in capsys.readouterr().err


def _prereg_dir(tmp_path, network_sha256):
    prereg = json.loads((FIX / "preregistration.json").read_text(encoding="utf-8"))
    prereg.update(dataset="demo", network_sha256=network_sha256)
    (tmp_path / "preregistration.json").write_bytes(canonical_json(prereg))
    return ["--dataset", "demo", "--data-dir", str(tmp_path)]


def test_cli_checks_packaged_dataset_hash(tmp_path, capsys, monkeypatch):
    import resiroute.network.datasets as datasets

    argv = _prereg_dir(tmp_path, "f" * 64)
    assert main(argv) == 2
    assert "differs from the preregistered" in capsys.readouterr().err

    monkeypatch.setattr(datasets, "dataset_sha256", lambda name: "f" * 64)
    assert main(argv) == 2  # hash accepted; fails later because the event files are absent
    assert "differs from the preregistered" not in capsys.readouterr().err

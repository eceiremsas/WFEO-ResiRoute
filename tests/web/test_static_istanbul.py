"""Measured Istanbul case for the static dashboard (contract C10), built from fixtures only."""

import copy
import json
from pathlib import Path

import pytest

from resiroute.flood.hydrology import HydroLink
from resiroute.network.demo import build_demo_network
from resiroute.network.model import Node, RoadLink, RoadNetwork
from resiroute.static_istanbul import (
    MAX_BYTES,
    build_istanbul_js,
    build_istanbul_payload,
    link_probabilities,
    main,
)
from resiroute.validation.measured import canonical_json, run_validation_measured
from resiroute.validation.observed import load_flooded_points, load_hourly, load_rain_stations

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "istanbul"


def _payload_of(text: str) -> dict:
    line = text.splitlines()[1]
    assert line.startswith("window.RESIROUTE_ISTANBUL={") and line.endswith(";")
    return json.loads(line[len("window.RESIROUTE_ISTANBUL="):-1])


@pytest.fixture(scope="module")
def prereg():
    p = json.loads((FIX / "preregistration.json").read_text(encoding="utf-8"))
    p = copy.deepcopy(p)
    p["monte_carlo"]["n_samples"] = 30
    p["bootstrap"]["n_boot"] = 100
    return p


@pytest.fixture(scope="module")
def case(prereg):
    network = build_demo_network()
    flooded = load_flooded_points(FIX / "flooded_points.geojson")
    stations = load_rain_stations(FIX / "rain_stations.csv")
    profile = load_hourly(FIX / "rain_profile_hourly.csv")
    forecast = load_hourly(FIX / "forecast_day1_hourly.csv")
    report = run_validation_measured(network, flooded, stations, profile, forecast,
                                     prereg).to_dict()
    probs = link_probabilities(network, stations, profile, prereg)
    return network, flooded, stations, report, probs


def test_probabilities_follow_the_report_ranking(case):
    network, _, _, report, probs = case
    k0 = report["A_model"]["primary_k"]
    assert [lid for lid, _ in probs[:k0]] == report["A_model"]["top"]
    assert len(probs) == report["A_model"]["modelled_links"]
    ps = [p for _, p in probs]
    assert ps == sorted(ps, reverse=True)
    assert all(0.0 <= p <= 1.0 for p in ps)


def test_payload_schema(case):
    network, flooded, stations, report, probs = case
    js = build_istanbul_js(report, network, flooded, stations, probs, top_n=40)
    d = _payload_of(js)
    assert d["schema"] == 1
    assert d["preregistration_sha256"] == report["preregistration_sha256"]
    assert set(d["layers"]) >= {"network", "links", "flooded_points", "gauges", "teams"}
    assert d["layers"]["links"] == "synthetic"          # demo network: weakest label wins
    assert d["links"]["fields"] == ["id", "rank", "p", "kind", "name", "coords"]
    assert d["links"]["probabilities"] == "computed"
    rows = d["links"]["rows"]
    ids = {r[0] for r in rows}
    # Top N, every underpass and every candidate near a flooded point.
    assert {lid for lid, _ in probs[:40]} <= ids
    assert {lid for lid, lk in network.links.items()
            if lk.hydro and lk.hydro.kind == "underpass"} <= ids
    assert {c for p in report["A_model"]["points"] for c in p["candidates"]} <= ids
    assert all(len(r[5]) >= 4 and len(r[5]) % 2 == 0 for r in rows)
    statuses = {p["id"]: p["status"] for p in d["points"]}
    assert statuses["FX06"] == "excluded"
    assert set(report["A_model"]["hits"]) == {k for k, v in statuses.items() if v == "hit"}
    for p in d["points"]:
        if p["status"] == "miss":
            assert p["reason"] and p["reason_tr"] and p["reason_code"]
    assert {g["id"] for g in d["gauges"]} == {"FX-USK", "FX-BYK", "FX-CKM"}
    assert all(g["peak_mm"] is not None and g["total_mm"] > 0 for g in d["gauges"])
    # Every gauge says which peak rule produced its peak; the layer label follows the rules.
    assert {g["peak_rule"] for g in d["gauges"]} == {"profile", "profile_median"}
    assert d["layers"]["peak_share"] == "simulated"
    assert {g["zone"] for g in d["gauges"]} == {"FX-USK", "FX-BYK", "FX-CKM"}
    cuts = {(r["cut"], r["value"]) for r in d["recall"]["rows"]}
    assert cuts == {("k", "20"), ("k", "50"), ("k", "100"), ("share", "0.01"), ("share", "0.05")}
    assert all(r["b0"] is not None and r["b1"] is not None for r in d["recall"]["rows"])
    assert len(d["recall"]["ci95"]) == 2
    assert d["tests"]["B"]["status"] == report["B_decision"]["status"]
    if d["tests"]["B"]["status"] == "ok":
        assert "moves" in d["tests"]["B"] and "protected_coverage" in d["tests"]["B"]
        named = d["tests"]["B"]["moves_named"]
        assert len(named) == len(d["tests"]["B"]["moves"])
        assert all(set(m) == {"tr", "en"} and "→" in m["tr"] for m in named)
    assert d["tests"]["C"]["status"] == "ok"
    assert d["tests"]["E"]["status"] == "not_run_synthetic_only"
    lo_lon, lo_lat, hi_lon, hi_lat = d["bounds"]
    assert lo_lon < hi_lon and lo_lat < hi_lat


def test_without_probabilities_only_report_top_is_ranked(case):
    network, flooded, stations, report, _ = case
    d = build_istanbul_payload(report, network, flooded, stations)
    assert d["links"]["probabilities"] == "report_top_k_only"
    ranked = [r for r in d["links"]["rows"] if r[1] is not None]
    assert [r[0] for r in ranked] == report["A_model"]["top"]
    assert all(r[2] is None for r in d["links"]["rows"])


def _grid_network(n_side: int) -> RoadNetwork:
    """Synthetic citywide-size grid (about 2 * n_side^2 links) with multi-vertex geometry."""
    nodes = [Node(f"n{i}_{j}", 41.0 + i * 0.001, 28.7 + j * 0.001, "D")
             for i in range(n_side) for j in range(n_side)]
    links = []
    for i in range(n_side):
        for j in range(n_side):
            for di, dj, tag in ((1, 0, "v"), (0, 1, "h")):
                if i + di >= n_side or j + dj >= n_side:
                    continue
                lid = f"L{i}_{j}{tag}"
                a, b = (41.0 + i * 0.001, 28.7 + j * 0.001), (41.0 + (i + di) * 0.001,
                                                             28.7 + (j + dj) * 0.001)
                geom = [(a[0] + (b[0] - a[0]) * t / 5, a[1] + (b[1] - a[1]) * t / 5)
                        for t in range(6)]
                kind = "underpass" if (i * n_side + j) % 50 == 0 else "street"
                hydro = HydroLink(lid, "D", kind, 5000.0, 85.0, 0.5, 300.0)
                links.append(RoadLink(lid, f"n{i}_{j}", f"n{i + di}_{j + dj}", 110.0,
                                      "residential", 30.0, f"Street {lid}", "D", hydro=hydro,
                                      geometry=geom))
    return RoadNetwork("grid", nodes, links)


def test_citywide_network_stays_below_size_limit(case):
    _, flooded, stations, report, _ = case
    big = _grid_network(150)                      # ~44 700 links
    assert len(big.links) > 40_000
    probs = [(lid, 1.0 - i / len(big.links)) for i, lid in enumerate(big.links)]
    rep = copy.deepcopy(report)
    rep["A_model"]["points"] = []
    rep["A_model"]["top"] = [lid for lid, _ in probs[:20]]
    js = build_istanbul_js(rep, big, flooded, stations, probs, top_n=20_000)
    assert len(js.encode("utf-8")) <= MAX_BYTES
    d = _payload_of(js)
    assert d["links"]["top_n"] < 20_000            # shrunk to fit
    assert d["links"]["total_modelled"] == report["A_model"]["modelled_links"]
    js = build_istanbul_js(rep, big, flooded, stations, probs)
    assert len(js.encode("utf-8")) <= MAX_BYTES


def test_size_limit_is_enforced(case):
    network, flooded, stations, report, probs = case
    with pytest.raises(ValueError, match="bytes"):
        build_istanbul_js(report, network, flooded, stations, probs, max_bytes=1000)


def test_cli_writes_istanbul_js_from_fixture_data(tmp_path, prereg):
    data = tmp_path / "data"
    data.mkdir()
    for f in FIX.iterdir():
        (data / f.name).write_bytes(f.read_bytes())
    (data / "preregistration.json").write_bytes(canonical_json(prereg))
    net = tmp_path / "network.json"
    net.write_text(json.dumps(build_demo_network().to_dict()), encoding="utf-8")
    out = tmp_path / "web"
    argv = ["--dataset", prereg["dataset"], "--data-dir", str(data), "--network", str(net),
            "--out", str(out), "--top-n", "30"]
    assert main(argv) == 2  # unfrozen preregistration is refused without --draft
    assert main([*argv, "--draft"]) == 0
    d = _payload_of((out / "istanbul.js").read_text(encoding="utf-8"))
    assert d["dataset"] == prereg["dataset"]
    assert main(["--dataset", "other", "--data-dir", str(data), "--network", str(net),
                 "--out", str(out), "--draft"]) == 2
    flooded_layer = d["layers"]["flooded_points"]
    assert flooded_layer == "reported"



def test_move_names_use_stations_and_junctions_not_ids():
    from resiroute.static_istanbul import move_names

    net = build_demo_network()
    team = next(iter(net.teams.values()))
    target = next(n for n in net.nodes if n != team.node)
    names = move_names(net, f"{team.team_id}→{target}")
    assert target not in names["tr"] and team.team_id not in names["tr"]
    assert names["tr"].startswith(net.stations[team.station_id].name)
    assert "kavşağı" in names["tr"] or "," in names["tr"]
    assert move_names(net, "T-X→nope")["en"] == "team → unknown junction"


def test_station_label_drops_the_prefix_and_osm_ids():
    from resiroute.static_istanbul import _station_label

    name = "112 ekip noktası (sentetik) — Hastane (osm:node/1226555941)"
    assert _station_label(name, "tr") == "sentetik 112 ekibi (adı OSM'de olmayan hastane)"
    assert _station_label(name, "en") == "synthetic ambulance team (a hospital unnamed in OSM)"
    named = "112 ekip noktası (sentetik) — Özel Lilyum Tıp Merkezi"
    assert _station_label(named, "en") == "synthetic ambulance team (Özel Lilyum Tıp Merkezi)"
    assert _station_label("112 İstasyonu Beykoz (sentetik)", "tr") == "112 İstasyonu Beykoz (sentetik)"


def test_names_only_adds_move_names_and_changes_nothing_else(tmp_path, prereg):
    data = tmp_path / "data"
    data.mkdir()
    for f in FIX.iterdir():
        (data / f.name).write_bytes(f.read_bytes())
    (data / "preregistration.json").write_bytes(canonical_json(prereg))
    network = build_demo_network()
    net = tmp_path / "network.json"
    net.write_text(json.dumps(network.to_dict()), encoding="utf-8")
    out = tmp_path / "web"
    argv = ["--dataset", prereg["dataset"], "--data-dir", str(data), "--network", str(net),
            "--out", str(out), "--top-n", "30", "--draft"]
    assert main(argv) == 0
    path = out / "istanbul.js"
    before = _payload_of(path.read_text(encoding="utf-8"))
    team = next(iter(network.teams.values()))
    target = next(n for n in network.nodes if n != team.node)
    before["tests"]["B"]["moves"] = [f"{team.team_id}→{target}"]
    before["tests"]["B"].pop("moves_named", None)
    from resiroute.static_istanbul import _to_js

    path.write_text(_to_js(before), encoding="utf-8")
    assert main([*argv, "--names-only"]) == 0
    after = _payload_of(path.read_text(encoding="utf-8"))
    named = after["tests"]["B"].pop("moves_named")
    assert len(named) == 1 and target not in named[0]["en"]
    assert after == before

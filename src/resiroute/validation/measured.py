"""Measured validation on a real event (contract C8).

Runs validation tests A-E of the proposal with observed data instead of the synthetic replay:

* **A. Model** — rank modelled links by the probability that a car cannot pass, under the measured
  peak rainfall of each gauge zone; score the ranking against the reported flooded points with
  recall@k, recall in the top share of links, a bootstrap interval and two baselines.
* **B. Decision** — plan team relocation using only the day-ahead forecast; evaluate the plan on the
  passability observed during the event.
* **C. DEM correction** — test A without the OSM tunnel/bridge correction (needs a DEM-derived
  network; otherwise ``not_run_no_dem``).
* **D. Sensitivity** — stability of the relocation recommendation on observed passability.
* **E. Transfer** — not part of the measured event (``not_run_synthetic_only``).

Every parameter comes from the preregistration file, frozen before the flooded points meet the
model. The report embeds the SHA-256 of that file.

Usage::

    python -m resiroute.validation.measured --network network.json.gz --out docs/validation
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    GraphCache,
    demand_points,
    demand_times,
    evaluate_coverage,
)
from resiroute.access.relocation import plan_relocation, sensitivity_analysis
from resiroute.core.vehicles import get_vehicle
from resiroute.engine.passability import assess_passability
from resiroute.flood.montecarlo import simulate_depths
from resiroute.flood.rainfall import RETURN_PERIODS_YEARS, design_depth_mm
from resiroute.flood.scenarios import UNIFORM, FloodScenario
from resiroute.hazards.flood import FloodPlugin
from resiroute.network.model import RoadNetwork
from resiroute.validation.metrics import (
    baseline_underpass_rain_ranking,
    bootstrap_ci,
    first_hit_rank,
    hits_at_k,
    k_for_share,
    random_expected_recall,
    recall_at_k,
)
from resiroute.validation.observed import (
    FloodedPoint,
    HourlyRain,
    RainStation,
    SchemaError,
    forecast_peak_by_zone,
    load_flooded_points,
    load_hourly,
    load_rain_stations,
    peak_rainfall_by_zone,
    snap_points,
    thiessen_zones,
)
from resiroute.validation.suite import MISS_REASONS, _miss_reason

DATASET = "istanbul-oct2026"
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "istanbul"

PREREG_REQUIRED = (
    "version", "dataset", "event_window", "forecast_cutoff", "network_sha256", "snap_radius_m",
    "peak_hours", "scenario", "monte_carlo", "ranking_vehicle", "metrics", "bootstrap",
    "sensitivity", "relocation", "dem_available", "hypothesis",
)

REASONS = {
    **MISS_REASONS,
    "not_on_network": ("no road link within the snapping radius",
                       "eşleme yarıçapında yol yok"),
}


# --------------------------------------------------------------------------------- preregistration
def canonical_json(data: Mapping) -> bytes:
    """Canonical serialisation; the preregistration file is stored in exactly this form."""
    return (json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def preregistration_sha256(prereg: Mapping) -> str:
    return hashlib.sha256(canonical_json(prereg)).hexdigest()


def validate_preregistration(prereg: Mapping) -> None:
    missing = [k for k in PREREG_REQUIRED if k not in prereg]
    if missing:
        raise SchemaError(f"preregistration: missing {', '.join(missing)}")
    if prereg["scenario"].get("duration_min") != prereg["peak_hours"] * 60:
        raise SchemaError("preregistration: scenario.duration_min must equal peak_hours * 60")
    _window(prereg)


def _window(prereg: Mapping) -> tuple[datetime, datetime]:
    w = prereg["event_window"]
    start = datetime.fromisoformat(w["start"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(w["end"].replace("Z", "+00:00"))
    if end <= start:
        raise SchemaError("preregistration: event_window end must be after start")
    return start, end


# --------------------------------------------------------------------------------- report
@dataclass
class MeasuredValidationReport:
    labels: dict = field(default_factory=dict)
    test_a: dict = field(default_factory=dict)
    test_b: dict = field(default_factory=dict)
    test_c: dict = field(default_factory=dict)
    test_d: dict = field(default_factory=dict)
    test_e: dict = field(default_factory=dict)
    preregistration_sha256: str = ""

    def to_dict(self) -> dict:
        a = self.test_a
        return {
            "labels": self.labels, "A_model": a, "B_decision": self.test_b,
            "C_dem_correction": self.test_c, "D_sensitivity": self.test_d,
            "E_transfer": self.test_e,
            "baseline": a.get("baseline", {}), "ci95": a.get("ci95", []),
            "recall_at_k": a.get("recall_at_k", {}), "recall_at_share": a.get("recall_at_share", {}),
            "preregistration_sha256": self.preregistration_sha256,
        }

    def to_markdown(self) -> str:
        a, b, c, d = self.test_a, self.test_b, self.test_c, self.test_d
        k0 = a["primary_k"]
        b0, b1 = a["baseline"]["B0_random"], a["baseline"]["B1_underpass_rain"]
        lines = [
            f"# ResiRoute measured validation: {self.labels['dataset']}",
            "",
            f"> Data labels: {self.labels['data']}",
            f"> Preregistration SHA-256: `{self.preregistration_sha256}`",
            "",
            "## A. Model",
            "",
            f"{a['observed_points']} reported flooded points, {a['modelled_links']} modelled links, "
            f"scenario `{a['scenario']}`.",
            "",
            "| Cut-off | k | Model | B0 random | B1 underpass + rain |",
            "|---|---|---|---|---|",
        ]
        for key, val in a["recall_at_k"].items():
            lines.append(f"| top {key} | {key} | {val:.0%} | {b0['recall_at_k'][key]:.0%} | "
                         f"{b1['recall_at_k'][key]:.0%} |")
        for key, val in a["recall_at_share"].items():
            lines.append(f"| top {float(key):.0%} | {val['k']} | {val['recall']:.0%} | "
                         f"{b0['recall_at_share'][key]:.0%} | "
                         f"{b1['recall_at_share'][key]['recall']:.0%} |")
        lo, hi = a["ci95"]
        lines += ["", f"recall@{k0} = {a['recall_at_k'][str(k0)]:.0%} "
                      f"(95 % bootstrap interval {lo:.0%}–{hi:.0%}).", "",
                  "### Missed points", ""]
        lines += [f"- {m['id']} {m['name']} ({m['kind']}): {m['reason']}" for m in a["missed"]] or [
            "- none"]
        lines += ["", "### Sensitivity (secondary)", "", "| Run | recall@k0 |", "|---|---|"]
        lines += [f"| {name} | {r['recall_at_k0']:.0%} |" for name, r in a["sensitivity"].items()]
        lines += ["", "## B. Decision (forecast only)", ""]
        if b.get("status") == "ok":
            lines += [f"- Forecast scenario: `{b['forecast_scenario']}`",
                      f"- Moves: {', '.join(b['moves']) or 'none'}",
                      f"- Coverage on observed passability: {b['coverage_without_moves']:.1%} → "
                      f"{b['coverage_with_moves']:.1%} ({b['protected_coverage']:+.1%})"]
        else:
            lines.append(f"- {b.get('status')}")
        lines += ["", "## C. DEM correction", ""]
        if c.get("status") == "ok":
            lines.append(f"- recall@{k0} with vs without: {c['recall_with_correction']:.0%} vs "
                         f"{c['recall_without_correction']:.0%}")
        else:
            lines.append(f"- {c.get('status')}")
        lines += ["", "## D. Sensitivity of the recommendation", ""]
        if "identical_share" in d:
            lines.append(f"- identical recommendation share {d['identical_share']:.0%}, mean "
                         f"Jaccard {d['mean_jaccard']:.2f}")
        else:
            lines.append(f"- {d.get('status')}")
        lines += ["", "## E. Transfer", "", f"- {self.test_e.get('status')}"]
        if a["notes"]:
            lines += ["", "## Notes", ""] + [f"- {n}" for n in a["notes"]]
        return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------- ranking
def _rank(network: RoadNetwork, scenario: FloodScenario, rain: Mapping[str, float],
          dem_corrected: bool, prereg: Mapping) -> list[str]:
    """Same rule as ``suite.rank_and_score``: P(exceed) desc, depth p90 desc, link id."""
    mc = prereg["monte_carlo"]
    sim = simulate_depths(network.hydro_links(), scenario, n_samples=mc["n_samples"],
                          seed=mc["seed"], dem_corrected=dem_corrected,
                          rainfall_override_mm=dict(rain))
    p = sim.exceedance(get_vehicle(prereg["ranking_vehicle"]))
    d90 = np.quantile(sim.depth_m, 0.9, axis=1) if sim.link_ids else np.zeros(0)
    order = sorted(range(len(sim.link_ids)), key=lambda i: (-p[i], -d90[i], sim.link_ids[i]))
    return [sim.link_ids[i] for i in order]


def _scores(ranked: Sequence[str], candidates: Mapping[str, Sequence[str]], prereg: Mapping
            ) -> tuple[dict, dict]:
    m = prereg["metrics"]
    at_k = {str(k): round(recall_at_k(ranked, candidates, k), 4) for k in m["k"]}
    at_share = {}
    for share in m["shares"]:
        k = k_for_share(len(ranked), share)
        at_share[str(share)] = {"k": k, "recall": round(recall_at_k(ranked, candidates, k), 4)}
    return at_k, at_share


def _scenario(prereg: Mapping, **overrides) -> FloodScenario:
    s = {**prereg["scenario"], **overrides}
    return FloodScenario(int(s["return_period_years"]), int(s["duration_min"]), UNIFORM,
                         s["drainage"], s["soil"])


def _forecast_return_period(depth_mm: float, duration_min: int) -> int:
    """Return period whose design depth is nearest (in log ratio) to ``depth_mm``."""
    if depth_mm <= 0:
        return RETURN_PERIODS_YEARS[0]
    return min(RETURN_PERIODS_YEARS,
               key=lambda t: (abs(math.log(design_depth_mm(t, duration_min) / depth_mm)), t))


def _step_up(t: int) -> int:
    i = RETURN_PERIODS_YEARS.index(t)
    return RETURN_PERIODS_YEARS[min(i + 1, len(RETURN_PERIODS_YEARS) - 1)]


# --------------------------------------------------------------------------------- runner
def run_validation_measured(
    network: RoadNetwork,
    flooded: list[FloodedPoint],
    rain: list[RainStation],
    profile: list[HourlyRain],
    forecast: list[HourlyRain] | None,
    prereg: dict,
) -> MeasuredValidationReport:
    validate_preregistration(prereg)
    start, end = _window(prereg)
    k0 = int(prereg["metrics"]["primary_k"])
    hours = int(prereg["peak_hours"])
    duration = int(prereg["scenario"]["duration_min"])
    notes: list[str] = []

    points = [p for p in flooded if start <= p.reported_at <= end]
    for p in flooded:
        if p not in points:
            notes.append(f"{p.point_id}: reported at {p.reported_at.isoformat()}, outside the "
                         "event window; excluded")
    by_id = {p.point_id: p for p in points}

    report = MeasuredValidationReport(
        labels={
            "dataset": prereg["dataset"],
            "data": "gauge totals measured (AKOM); hourly profile and peak share simulated "
                    "(reanalysis); flooded points from official statements and news reports; "
                    f"road network {network.provenance.value}; teams synthetic",
            "data_tr": "istasyon toplamları ölçülmüş (AKOM); saatlik profil ve zirve payı "
                       "simüle (yeniden analiz); su basan noktalar resmî açıklama ve haberlerden; "
                       f"yol ağı {network.provenance.value}; ekipler sentetik",
            "network": network.provenance.value,
            "event_window": prereg["event_window"],
            "forecast_cutoff": prereg["forecast_cutoff"],
        },
        preregistration_sha256=preregistration_sha256(prereg),
    )

    zoned = thiessen_zones(network, rain)
    candidates = snap_points(zoned, points, float(prereg["snap_radius_m"]))
    peak = peak_rainfall_by_zone(rain, profile, hours)
    notes += peak.notes

    # --- A: model ---------------------------------------------------------------------------
    scenario = _scenario(prereg)
    ranked = _rank(zoned, scenario, peak.peak_mm, True, prereg)
    modelled = set(ranked)
    at_k, at_share = _scores(ranked, candidates, prereg)
    hit_ids = set(hits_at_k(ranked, candidates, k0))
    order = [p.point_id for p in points]
    bs = prereg["bootstrap"]
    ci = bootstrap_ci([pid in hit_ids for pid in order], bs["n_boot"], bs["seed"], bs["level"])

    missed = []
    point_rows = []
    for pid in order:
        cands = candidates[pid]
        rank = first_hit_rank(ranked, cands)
        point_rows.append({"id": pid, "name": by_id[pid].name, "kind": by_id[pid].kind,
                           "candidates": cands, "first_rank": rank, "hit": pid in hit_ids})
        if pid in hit_ids:
            continue
        if not cands:
            code = "not_on_network"
        else:
            modelled_cands = [c for c in cands if c in modelled]
            ref = (min(modelled_cands, key=lambda c: first_hit_rank(ranked, [c]))
                   if modelled_cands else cands[0])
            code = _miss_reason(zoned, ref)
        missed.append({"id": pid, "name": by_id[pid].name, "kind": by_id[pid].kind,
                       "reason_code": code, "reason": REASONS[code][0],
                       "reason_tr": REASONS[code][1]})

    b1_rank = baseline_underpass_rain_ranking(zoned, peak.peak_mm, ranked)
    b1_k, b1_share = _scores(b1_rank, candidates, prereg)
    in_model = {pid: [c for c in cands if c in modelled] for pid, cands in candidates.items()}
    baseline = {
        "B0_random": {
            "recall_at_k": {str(k): round(random_expected_recall(len(ranked), in_model, k), 4)
                            for k in prereg["metrics"]["k"]},
            "recall_at_share": {
                str(s): round(random_expected_recall(len(ranked), in_model,
                                                     k_for_share(len(ranked), s)), 4)
                for s in prereg["metrics"]["shares"]},
        },
        "B1_underpass_rain": {"recall_at_k": b1_k, "recall_at_share": b1_share},
    }

    sensitivity = {}
    sens = prereg["sensitivity"]
    for drainage in sens.get("drainage", []):
        r = _rank(zoned, _scenario(prereg, drainage=drainage), peak.peak_mm, True, prereg)
        sensitivity[f"drainage={drainage}"] = {"recall_at_k0": recall_at_k(r, candidates, k0)}
    for soil in sens.get("soil", []):
        r = _rank(zoned, _scenario(prereg, soil=soil), peak.peak_mm, True, prereg)
        sensitivity[f"soil={soil}"] = {"recall_at_k0": recall_at_k(r, candidates, k0)}
    for share in sens.get("fixed_peak_share", []):
        fixed = peak_rainfall_by_zone(rain, profile, hours, fixed_share=share)
        r = _rank(zoned, scenario, fixed.peak_mm, True, prereg)
        sensitivity[f"peak_share={share}"] = {"recall_at_k0": recall_at_k(r, candidates, k0)}
    for run in sensitivity.values():
        run["recall_at_k0"] = round(run["recall_at_k0"], 4)

    report.test_a = {
        "status": "ok",
        "scenario": scenario.scenario_id,
        "observed_points": len(points),
        "modelled_links": len(ranked),
        "primary_k": k0,
        "rainfall_by_zone": {
            s.station_id: {"total_mm": s.total_mm, "peak_share": round(peak.share[s.station_id], 4),
                           "peak_mm": round(peak.peak_mm[s.station_id], 2)} for s in rain},
        "recall_at_k": at_k,
        "recall_at_share": at_share,
        "ci95": list(ci),
        "baseline": baseline,
        "hits": [pid for pid in order if pid in hit_ids],
        "missed": missed,
        "points": point_rows,
        "top": ranked[:k0],
        "sensitivity": sensitivity,
        "notes": notes,
    }

    # --- C: DEM correction ------------------------------------------------------------------
    if prereg["dem_available"]:
        ranked_raw = _rank(zoned, scenario, peak.peak_mm, False, prereg)
        with_c = recall_at_k(ranked, candidates, k0)
        without_c = recall_at_k(ranked_raw, candidates, k0)
        report.test_c = {
            "status": "ok",
            "recall_with_correction": round(with_c, 4),
            "recall_without_correction": round(without_c, 4),
            "contribution": round(with_c - without_c, 4),
            "lost_without_correction": sorted(hit_ids - set(hits_at_k(ranked_raw, candidates,
                                                                        k0))),
        }
    else:
        report.test_c = {"status": "not_run_no_dem"}

    # --- B: decision with the day-ahead forecast only ---------------------------------------
    reloc = prereg["relocation"]
    service = reloc["service"]
    now = end
    obs_flood = FloodPlugin(scenario, now - timedelta(minutes=10),
                            n_samples=prereg["monte_carlo"]["n_samples"],
                            seed=prereg["monte_carlo"]["seed"],
                            rainfall_override_mm=peak.peak_mm).assess(zoned, now)
    obs_pass = assess_passability(zoned, [obs_flood], now)
    has_teams = any(t.service == service for t in zoned.teams.values())

    if not has_teams:
        report.test_b = {"status": "not_run_no_teams"}
    elif not forecast:
        report.test_b = {"status": "not_run_no_forecast"}
    else:
        fc_peak = forecast_peak_by_zone(rain, forecast, start, end, hours)
        t_zone = {sid: _forecast_return_period(mm, duration) for sid, mm in fc_peak.items()}
        stepped = {}
        for sid, mm in fc_peak.items():
            t = t_zone[sid]
            stepped[sid] = mm * design_depth_mm(_step_up(t), duration) / design_depth_mm(t, duration)
        t_sel = _step_up(max(t_zone.values()))
        fc_scenario = _scenario(prereg, return_period_years=t_sel)
        fc_flood = FloodPlugin(fc_scenario, now - timedelta(minutes=10),
                               n_samples=prereg["monte_carlo"]["n_samples"],
                               seed=prereg["monte_carlo"]["seed"],
                               rainfall_override_mm=stepped).assess(zoned, now)
        fc_pass = assess_passability(zoned, [fc_flood], now)
        plan = plan_relocation(zoned, fc_pass, service, max_moves=reloc["max_moves"])

        cache = GraphCache(zoned, obs_pass)
        demand = demand_points(zoned)
        threshold = SERVICE_THRESHOLDS_S[service]
        home = {t.team_id: t.node for t in zoned.teams.values() if t.service == service}
        without = evaluate_coverage(service, demand,
                                    demand_times(zoned, cache, service, home, demand), threshold)
        with_moves = evaluate_coverage(
            service, demand, demand_times(zoned, cache, service, plan.positions_after, demand),
            threshold)
        report.test_b = {
            "status": "ok",
            "label": f"forecast issued no later than {prereg['forecast_cutoff']}; teams synthetic",
            "forecast_peak_mm": {k: round(v, 2) for k, v in fc_peak.items()},
            "forecast_return_period_by_zone": t_zone,
            "forecast_scenario": fc_scenario.scenario_id,
            "rule": "nearest IDF return period, stepped up one level under uncertainty",
            "moves": [f"{m.team_id}→{m.to_node}" for m in plan.moves],
            "coverage_without_moves": round(without.coverage, 4),
            "coverage_with_moves": round(with_moves.coverage, 4),
            "protected_coverage": round(with_moves.coverage - without.coverage, 4),
        }

    # --- D: sensitivity of the recommendation -----------------------------------------------
    if has_teams:
        obs_plan = plan_relocation(zoned, obs_pass, service, max_moves=reloc["max_moves"])
        report.test_d = sensitivity_analysis(zoned, obs_pass, obs_plan,
                                             max_moves=reloc["max_moves"])
    else:
        report.test_d = {"status": "not_run_no_teams"}

    # --- E: transfer ------------------------------------------------------------------------
    report.test_e = {"status": "not_run_synthetic_only",
                     "note": "wildfire transfer is reported by the synthetic validation suite"}
    return report


# --------------------------------------------------------------------------------- CLI
def _load_network(path: Path) -> RoadNetwork:
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return RoadNetwork.from_dict(json.loads(raw))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m resiroute.validation.measured",
                                description="Measured validation on a real event (tests A-E).")
    p.add_argument("--dataset", default=DATASET)
    p.add_argument("--data-dir", type=Path, default=DATA_DIR)
    p.add_argument("--network", type=Path, default=None,
                   help="network JSON (optionally .gz); default: load_dataset(--dataset)")
    p.add_argument("--out", type=Path, default=None, help="directory for <dataset>.json and .md")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    d: Path = args.data_dir
    prereg_path = d / "preregistration.json"
    try:
        prereg_bytes = prereg_path.read_bytes()
        prereg = json.loads(prereg_bytes)
        if canonical_json(prereg) != prereg_bytes:
            raise SchemaError(f"{prereg_path}: not in canonical form (sorted keys, indent 2, "
                              "trailing newline)")
        if prereg.get("dataset") != args.dataset:
            raise SchemaError(f"{prereg_path}: dataset {prereg.get('dataset')!r} != "
                              f"{args.dataset!r}")
        if args.network is not None:
            net_path = args.network
            network = _load_network(net_path)
        else:
            from resiroute.network.datasets import dataset_sha256, load_dataset  # contract C2
            net_path = None
            if prereg["network_sha256"]:
                digest = dataset_sha256(args.dataset)
                if digest != prereg["network_sha256"]:
                    raise SchemaError(f"data set {args.dataset}: SHA-256 {digest or '(none)'} "
                                      f"differs from the preregistered {prereg['network_sha256']}")
            network = load_dataset(args.dataset)
        if net_path is not None and prereg["network_sha256"]:
            digest = hashlib.sha256(net_path.read_bytes()).hexdigest()
            if digest != prereg["network_sha256"]:
                raise SchemaError(f"{net_path}: SHA-256 {digest} differs from the preregistered "
                                  f"{prereg['network_sha256']}")
        forecast_path = d / "forecast_day1_hourly.csv"
        report = run_validation_measured(
            network,
            load_flooded_points(d / "flooded_points.geojson"),
            load_rain_stations(d / "rain_stations.csv"),
            load_hourly(d / "rain_profile_hourly.csv"),
            load_hourly(forecast_path) if forecast_path.exists() else None,
            prereg,
        )
    except (OSError, SchemaError, ImportError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out = json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.dataset}.json").write_text(out, encoding="utf-8")
        (args.out / f"{args.dataset}.md").write_text(report.to_markdown(), encoding="utf-8")
    text = report.to_markdown()
    try:
        print(text)
    except UnicodeEncodeError:  # legacy Windows consoles (e.g. cp1254) lack some symbols
        enc = sys.stdout.encoding or "ascii"
        print(text.encode(enc, errors="replace").decode(enc))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

"""POST-HOC rerun of the Istanbul measured validation with the corrected flood model.

**Post-hoc, after the frozen run, not preregistered.** The frozen run (docs/validation/
istanbul-oct2026.*, reproducible at tag v1.2.0) stays the result of record. This script reruns
the same analysis, with the same frozen inputs and preregistered settings, on the code of the
improvement round (hydrology, vehicle thresholds and transport; listed in STATEMENT
below), and writes the result next to the frozen one:

    docs/validation/istanbul-oct2026-posthoc.json
    docs/validation/istanbul-oct2026-posthoc.md

Checks: the network fingerprint and the SHA-256 of every preregistered input file must match the
preregistration. The code fingerprint is expected to differ; this check is bypassed explicitly
and both fingerprints are recorded. No model parameter was tuned against the flooded points.

Usage::

    python scripts/posthoc_istanbul.py [--out docs/validation]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from resiroute.network.datasets import load_dataset
from resiroute.validation.measured import (
    DATA_DIR,
    DATASET,
    INPUT_FILES,
    PEAK_FILE,
    SchemaError,
    _git_commit,
    canonical_json,
    code_fingerprint,
    file_sha256,
    load_flooded_points,
    load_hourly,
    load_peak_measured,
    load_rain_stations,
    network_fingerprint,
    run_validation_measured,
    validate_preregistration,
)

ROOT = Path(__file__).resolve().parent.parent
FROZEN_REPORT = ROOT / "docs" / "validation" / f"{DATASET}.json"
STATUS = "POST-HOC (after the frozen run, not preregistered)"
STATEMENT = (
    "Post-hoc analysis, run after the frozen preregistered run and not preregistered. Same "
    "frozen inputs (network fingerprint and input SHA-256 verified) and the same preregistered "
    "settings; new model code from the v1.3 improvement round. Hydrology: 5-minute storage "
    "routing of the hyetograph, corrected sag/street class defaults, kerb gutter flow on streets "
    "read at the wheel track, wider Monte Carlo, scenario library to T500. Vehicles: ARR "
    "envelope with the flow-hazard floor in the engine; likely-closed thresholds 0.10 (civilian) "
    "and 0.05 (emergency). Transport: emergency vehicles never use a link with P >= 0.3 and pay "
    "P x 900 s below it, storm rain speeds, person-weighted demand, a move must add at least one "
    "point of coverage, counterfactual plans for test B and seeded weight perturbations for test "
    "D. The changes follow the engineering jury report and physical reasoning; no parameter was "
    "tuned against the flooded points, and the result is published whatever it shows. An earlier "
    "post-hoc run on the hydraulics changes alone (commit 907ac90) is kept in the git history. "
    "The frozen run remains the result of record (reproducible at tag v1.2.0)."
)
STATEMENT_TR = (
    "Ön kayıtlı dondurulmuş çalıştırmadan sonra yapılan, ön kayda bağlı olmayan (post-hoc) "
    "analiz. Aynı dondurulmuş girdiler ve ayarlar, v1.3 iyileştirme turunun yeni model kodu "
    "(hidroloji, araç eşikleri ve ulaşım; ayrıntı İngilizce metinde). Hiçbir parametre su basan "
    "noktalara göre ayarlanmadı; sonuç ne olursa olsun yayımlanır. Kayıt sonucu dondurulmuş "
    "çalıştırmadır (v1.2.0 etiketinde yeniden üretilebilir)."
)


def verify_frozen_inputs(prereg: dict, network, data_dir: Path) -> list[str]:
    """Network and input hashes must match; the code fingerprint is recorded, not enforced."""
    notes = []
    actual = network_fingerprint(network)
    if actual != prereg["network_sha256"]:
        raise SchemaError(f"network fingerprint {actual} differs from the preregistered "
                          f"{prereg['network_sha256']}")
    for name, digest in prereg["inputs_sha256"].items():
        got = file_sha256(data_dir / name)
        if got != digest:
            raise SchemaError(f"{name}: SHA-256 {got} differs from the preregistered {digest}")
    for name in INPUT_FILES:
        if name not in prereg["inputs_sha256"]:
            notes.append(f"{name}: not preregistered"
                         + ("" if (data_dir / name).exists() else " and not present"))
    notes.append(f"POST-HOC: code fingerprint {code_fingerprint()} differs from the preregistered "
                 f"{prereg.get('code_sha256')} (check bypassed explicitly by "
                 "scripts/posthoc_istanbul.py)")
    return notes


def _pct(x) -> str:
    return "-" if x is None else f"{x:.0%}"


def comparison(frozen: dict, post: dict) -> dict:
    """The frozen run's headline metrics next to the post-hoc ones."""
    def pick(r: dict) -> dict:
        a = r["A_model"]
        h = a["hypothesis"]
        h1 = (a.get("secondary_hypotheses") or [{}])[0]
        b, c, d = r["B_decision"], r["C_dem_correction"], r["D_sensitivity"]
        return {
            "recall_at_k": a["recall_at_k"],
            "recall_at_share": {k: v["recall"] for k, v in a["recall_at_share"].items()},
            "B0_recall_at_share": a["baseline"]["B0_random"]["recall_at_share"],
            "B1_recall_at_share": {k: v["recall"] for k, v in
                                   a["baseline"]["B1_underpass_rain"]["recall_at_share"].items()},
            "B1_recall_at_k": a["baseline"]["B1_underpass_rain"]["recall_at_k"],
            "ci95_recall_at_k0": a["ci95"],
            "primary_hypothesis": {"model": h["model"], "baseline": h["baseline_value"],
                                   "p_one_sided": h["p_one_sided"], "supported": h["supported"]},
            "secondary_hypothesis_B1": {"model": h1.get("model"),
                                        "baseline": h1.get("baseline_value"),
                                        "p_one_sided": h1.get("p_one_sided"),
                                        "supported": h1.get("supported")},
            "first_hit_rank_median": {"model": a["first_hit_rank"]["model_median"],
                                      "B1": a["first_hit_rank"]["B1_median"],
                                      "p_one_sided": a["first_hit_rank"]["p_one_sided"]},
            "first_rank_by_point": {p["id"]: p["first_rank"] for p in a["points"]},
            "hits_at_k0": a["hits"],
            "diagnostics": {k: a["diagnostics"][k] for k in
                            ("p_exceed_gt_0", "p_exceed_ge_0.5", "model_top_by_kind",
                             "model_top_p_zero", "top_overlap")},
            "sensitivity": a["sensitivity"],
            "test_b": {k: b.get(k) for k in ("forecast_scenario", "coverage_without_moves",
                                             "coverage_with_moves", "protected_coverage")},
            "test_c": {k: c.get(k) for k in ("recall_with_correction",
                                             "recall_without_correction")},
            "test_d": {k: d.get(k) for k in ("identical_share", "mean_jaccard")},
        }
    return {"frozen": pick(frozen), "posthoc": pick(post)}


def markdown(cmp: dict, post_md: str, runtime_s: float) -> str:
    f, p = cmp["frozen"], cmp["posthoc"]
    lines = [
        f"# ResiRoute measured validation: {DATASET} — {STATUS}",
        "",
        f"> **{STATEMENT}**",
        "",
        f"> {STATEMENT_TR}",
        "",
        "## Frozen run vs post-hoc rerun",
        "",
        "| Metric | Frozen (v1.2.0) | Post-hoc | B0 random (post-hoc) | B1 underpass + rain "
        "(post-hoc) |",
        "|---|---|---|---|---|",
    ]
    for k in f["recall_at_k"]:
        lines.append(f"| recall top {k} | {_pct(f['recall_at_k'][k])} | "
                     f"{_pct(p['recall_at_k'][k])} | - | {_pct(p['B1_recall_at_k'][k])} |")
    for k in f["recall_at_share"]:
        lines.append(f"| recall top {float(k):.0%} | {_pct(f['recall_at_share'][k])} | "
                     f"{_pct(p['recall_at_share'][k])} | {_pct(p['B0_recall_at_share'][k])} | "
                     f"{_pct(p['B1_recall_at_share'][k])} |")
    fh, ph = f["primary_hypothesis"], p["primary_hypothesis"]
    lines.append(f"| primary (vs B0, top 1 %): p one-sided | {fh['p_one_sided']:.4f} "
                 f"({'supported' if fh['supported'] else 'not supported'}) | "
                 f"{ph['p_one_sided']:.4f} ({'supported' if ph['supported'] else 'not supported'})"
                 " | | |")
    fs, ps = f["secondary_hypothesis_B1"], p["secondary_hypothesis_B1"]
    lines.append(f"| secondary (vs B1, top 1 %): p one-sided | {fs['p_one_sided']:.4f} "
                 f"({'supported' if fs['supported'] else 'not supported'}) | "
                 f"{ps['p_one_sided']:.4f} ({'supported' if ps['supported'] else 'not supported'})"
                 " | | |")
    ff, pf = f["first_hit_rank_median"], p["first_hit_rank_median"]
    lines.append(f"| median first-hit rank (model / B1) | {ff['model']:.0f} / {ff['B1']:.0f} | "
                 f"{pf['model']:.0f} / {pf['B1']:.0f} | | |")
    lines.append(f"| links with P > 0 | {sum(f['diagnostics']['p_exceed_gt_0'].values())} | "
                 f"{sum(p['diagnostics']['p_exceed_gt_0'].values())} | | |")
    lines.append(f"| links with P >= 0.5 | {sum(f['diagnostics']['p_exceed_ge_0.5'].values())} | "
                 f"{sum(p['diagnostics']['p_exceed_ge_0.5'].values())} | | |")
    lines.append(f"| top 1 % links with P = 0 | {f['diagnostics']['model_top_p_zero']} | "
                 f"{p['diagnostics']['model_top_p_zero']} | | |")
    lines.append(f"| test B coverage (no move -> moves) | "
                 f"{_pct(f['test_b']['coverage_without_moves'])} -> "
                 f"{_pct(f['test_b']['coverage_with_moves'])} | "
                 f"{_pct(p['test_b']['coverage_without_moves'])} -> "
                 f"{_pct(p['test_b']['coverage_with_moves'])} | | |")
    lines.append(f"| test C recall@20 with / without correction | "
                 f"{_pct(f['test_c']['recall_with_correction'])} / "
                 f"{_pct(f['test_c']['recall_without_correction'])} | "
                 f"{_pct(p['test_c']['recall_with_correction'])} / "
                 f"{_pct(p['test_c']['recall_without_correction'])} | | |")
    lines.append(f"| test D identical share | {_pct(f['test_d']['identical_share'])} | "
                 f"{_pct(p['test_d']['identical_share'])} | | |")
    lines += ["", "First candidate rank per point (lower is better):", "",
              "| Point | Frozen | Post-hoc |", "|---|---|---|"]
    for pid, r in f["first_rank_by_point"].items():
        lines.append(f"| {pid} | {r or '-'} | {p['first_rank_by_point'].get(pid) or '-'} |")
    lines += ["", f"Post-hoc run time: {runtime_s:.0f} s (whole analysis, tests A-D).", "",
              "---", "", "## Full post-hoc report", ""]
    body = post_md.split("\n", 1)[1] if post_md.startswith("# ") else post_md
    return "\n".join(lines) + "\n" + body


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "validation")
    args = ap.parse_args(argv)
    d: Path = args.data_dir
    prereg_bytes = (d / "preregistration.json").read_bytes()
    prereg = json.loads(prereg_bytes)
    if canonical_json(prereg) != prereg_bytes:
        raise SchemaError("preregistration.json is not in canonical form")
    validate_preregistration(prereg)
    network = load_dataset(DATASET)
    notes = verify_frozen_inputs(prereg, network, d)
    forecast_path, peak_path = d / "forecast_day1_hourly.csv", d / PEAK_FILE
    t0 = time.perf_counter()
    report = run_validation_measured(
        network,
        load_flooded_points(d / "flooded_points.geojson"),
        load_rain_stations(d / "rain_stations.csv"),
        load_hourly(d / "rain_profile_hourly.csv"),
        load_hourly(forecast_path) if forecast_path.exists() else None,
        prereg,
        load_peak_measured(peak_path) if peak_path.exists() else None,
    )
    runtime = time.perf_counter() - t0
    report.labels.update({
        "status": STATUS, "posthoc": True, "statement": STATEMENT, "statement_tr": STATEMENT_TR,
        "code_commit": _git_commit(ROOT), "network_fingerprint": network_fingerprint(network),
        "frozen_report": f"docs/validation/{DATASET}.json (tag v1.2.0)",
        "frozen_code_sha256": prereg.get("code_sha256"), "runtime_s": round(runtime, 1),
    })
    report.test_a["notes"] = notes + report.test_a["notes"]
    frozen = json.loads(FROZEN_REPORT.read_text(encoding="utf-8"))
    out = report.to_dict()
    out["comparison_with_frozen_run"] = comparison(frozen, out)
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"{DATASET}-posthoc"
    text = json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    stem.with_suffix(".json").write_bytes(text.encode("utf-8"))  # LF on every platform
    md = markdown(out["comparison_with_frozen_run"], report.to_markdown(), runtime)
    stem.with_suffix(".md").write_bytes(md.encode("utf-8"))
    print(f"wrote {stem}.json and .md in {runtime:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

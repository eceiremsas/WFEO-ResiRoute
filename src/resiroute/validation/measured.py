"""Measured validation on a real event (contract C8).

Runs validation tests A-E of the proposal with observed data instead of the synthetic replay:

* **A. Model** — rank modelled links by the probability that a car cannot pass, under the measured
  peak rainfall of each gauge zone; score the ranking against the reported flooded points with
  recall@k, recall in the top share of links, a bootstrap interval and two baselines.
* **B. Decision** (forecast plan vs hindcast-model plan, a model-consistency check) — plan team
  relocation using only the day-ahead forecast; evaluate the plan on the passability the model
  computes from the gauge peaks (not on observed road closures).
* **C. Sensitivity to the OSM tunnel/bridge correction** (key ``C_dem_correction``) — test A without the OSM tunnel/bridge correction (needs a DEM-derived
  network; otherwise ``not_run_no_dem``).
* **D. Sensitivity** — stability of the relocation recommendation on the hindcast-model passability.
* **E. Transfer** — not part of the measured event (``not_run_synthetic_only``).

Every parameter comes from the preregistration file, frozen before the flooded points meet the
model. The report embeds the SHA-256 of that file.

Usage::

    python -m resiroute.validation.measured --network network.json.gz --out docs/validation
"""

from __future__ import annotations

import argparse
import dataclasses
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from resiroute.access.counterfactual import plan_counterfactuals
from resiroute.access.coverage import (
    SERVICE_THRESHOLDS_S,
    GraphCache,
    demand_points,
    demand_times,
    evaluate_coverage,
)
from resiroute.access.relocation import plan_relocation, sensitivity_analysis
from resiroute.core.vehicles import FLOW_HAZARD_FLOOR_M, get_vehicle
from resiroute.engine.passability import assess_passability
from resiroute.flood.montecarlo import FloodSimulation, simulate_depths
from resiroute.flood.rainfall import RETURN_PERIODS_YEARS, design_depth_mm
from resiroute.flood.scenarios import UNIFORM, FloodScenario
from resiroute.hazards.base import HazardAssessment
from resiroute.hazards.flood import FloodPlugin
from resiroute.network.model import RoadNetwork
from resiroute.validation.metrics import (
    baseline_underpass_rain_ranking,
    bootstrap_ci,
    first_hit_rank,
    hit_probabilities,
    hits_at_k,
    k_for_share,
    mcnemar_exact_one_sided,
    paired_bootstrap_diff,
    paired_permutation_median,
    poisson_binomial_sf,
    random_expected_recall,
    recall_at_k,
)
from resiroute.validation.observed import (
    FloodedPoint,
    HourlyRain,
    MeasuredPeak,
    PeakRainfall,
    RainStation,
    SchemaError,
    colocated_notes,
    district_mean_zones,
    district_rainfall,
    forecast_peak_by_zone,
    gauge_zones,
    load_flooded_points,
    load_hourly,
    load_peak_measured,
    load_rain_stations,
    peak_rainfall_by_zone,
    snap_points,
    thiessen_zones,
    zone_rainfall,
)
from resiroute.validation.suite import MISS_REASONS, _miss_reason

DATASET = "istanbul-oct2026"
PACKAGE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PACKAGE_DIR / "data" / "istanbul"
# Source files whose behaviour determines the measured result; pinned by ``code_sha256``.
CODE_FILES = ("validation/*.py", "flood/*.py", "engine/*.py", "access/*.py", "core/vehicles.py",
              "core/status.py", "hazards/base.py", "hazards/flood.py", "network/model.py")

PREREG_REQUIRED = (
    "version", "dataset", "event_window", "forecast_cutoff", "network_sha256", "snap_radius_m",
    "peak_hours", "scenario", "monte_carlo", "ranking_vehicle", "metrics", "bootstrap",
    "sensitivity", "relocation", "dem_available", "hypothesis", "hypothesis_test", "inputs_sha256",
)
PEAK_FILE = "rain_peak_measured.csv"
INPUT_FILES = ("flooded_points.geojson", "rain_stations.csv", "rain_profile_hourly.csv",
               "forecast_day1_hourly.csv", PEAK_FILE)
PEAK_RULES = ("profile", "fixed_share", "measured")
MEASURED_FALLBACKS = ("profile", "fixed_share")
RAINFALL_KEYS = ("peak_rule", "peak_share", "measured_fallback")
SENSITIVITY_ZONINGS = ("district_mean",)
HYPOTHESIS_RULES = ("strictly_greater", "mcnemar_one_sided", "exact_one_sided")
HYPOTHESIS_BASELINES = ("B0_random", "B1_underpass_rain")
SNAP_RULES = ("fixed", "point_precision")
SNAP_KEYS = ("radius_rule", "min_radius_m", "max_radius_m")
PASSABILITY_KEYS = ("flow_hazard_floor_m",)
TEST_C_LABEL = ("sensitivity to the OSM tunnel/bridge correction",
                "OSM tünel/köprü düzeltmesine duyarlılık")
TEST_B_FRAMING = (
    "forecast plan vs hindcast-model plan (model consistency): the reference passability is the "
    "model driven by the gauge peaks, not observed road closures",
    "tahmin planı ile geriye dönük model planı (model tutarlılığı): referans geçilebilirlik "
    "istasyon zirve yağışlarıyla çalışan modeldir, gözlenmiş yol kapanmaları değildir",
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


def network_fingerprint(network: RoadNetwork) -> str:
    """SHA-256 of the network content (canonical JSON), independent of file packaging."""
    raw = json.dumps(network.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def code_files(package_dir: Path = PACKAGE_DIR) -> list[Path]:
    """The pinned source files (``CODE_FILES``) that exist, sorted by relative path."""
    found: set[Path] = set()
    for pattern in CODE_FILES:
        found.update(p for p in package_dir.glob(pattern) if p.is_file())
    return sorted(found, key=lambda p: p.relative_to(package_dir).as_posix())


def code_fingerprint(package_dir: Path = PACKAGE_DIR) -> str:
    """SHA-256 of the model and validation code that produces the measured result.

    Canonical form: for every file of :func:`code_files`, in sorted order, the UTF-8 relative path
    (``resiroute/...``, forward slashes), a newline, the byte length of the content, a newline and
    the content with CRLF normalised to LF. Independent of checkout line endings and location.
    """
    h = hashlib.sha256()
    for path in code_files(package_dir):
        rel = f"{package_dir.name}/{path.relative_to(package_dir).as_posix()}"
        data = path.read_bytes().replace(b"\r\n", b"\n")
        h.update(rel.encode("utf-8") + b"\n" + str(len(data)).encode("ascii") + b"\n" + data)
    return h.hexdigest()


def validate_preregistration(prereg: Mapping) -> None:
    missing = [k for k in PREREG_REQUIRED if k not in prereg]
    if missing:
        raise SchemaError(f"preregistration: missing {', '.join(missing)}")
    if prereg["scenario"].get("duration_min") != prereg["peak_hours"] * 60:
        raise SchemaError("preregistration: scenario.duration_min must equal peak_hours * 60")
    _window(prereg)
    _validate_rainfall(prereg)
    _validate_snap(prereg)
    _validate_passability(prereg)
    code = prereg.get("code_sha256", "")
    if not isinstance(code, str) or (code and len(code) != 64):
        raise SchemaError("preregistration: code_sha256 must be empty or a 64-character SHA-256 "
                          "hex digest")
    ht = prereg["hypothesis_test"]
    zoning = prereg["sensitivity"].get("zoning", [])
    if not isinstance(zoning, list) or any(z not in SENSITIVITY_ZONINGS for z in zoning):
        raise SchemaError(f"preregistration: sensitivity.zoning must be a list of "
                          f"{SENSITIVITY_ZONINGS}, got {zoning!r}")
    _validate_hypothesis_test(ht, prereg, "hypothesis_test")
    secondary = prereg.get("secondary_hypotheses", [])
    if not isinstance(secondary, list):
        raise SchemaError("preregistration: secondary_hypotheses must be a list")
    for i, sh in enumerate(secondary):
        if not isinstance(sh, dict) or not isinstance(sh.get("statement"), str):
            raise SchemaError(f"preregistration: secondary_hypotheses[{i}] needs a statement")
        _validate_hypothesis_test(sh, prereg, f"secondary_hypotheses[{i}]")


def _validate_hypothesis_test(ht: Mapping, prereg: Mapping, where: str) -> None:
    if ht.get("metric") != "recall_at_share" or ht.get("baseline") not in HYPOTHESIS_BASELINES \
            or ht.get("share") not in prereg["metrics"]["shares"]:
        raise SchemaError(f"preregistration: {where} needs metric 'recall_at_share', a share "
                          "listed in metrics.shares and baseline B0_random or B1_underpass_rain")
    rule = ht.get("rule", "strictly_greater")
    if rule not in HYPOTHESIS_RULES:
        raise SchemaError(f"preregistration: {where}.rule {rule!r} not in {HYPOTHESIS_RULES}")
    if rule == "mcnemar_one_sided" and ht["baseline"] != "B1_underpass_rain":
        raise SchemaError(f"preregistration: {where}.rule 'mcnemar_one_sided' needs the paired "
                          "baseline B1_underpass_rain")
    if rule in ("mcnemar_one_sided", "exact_one_sided"):
        alpha = ht.get("alpha")
        if not (_is_number(alpha) and 0 < alpha < 1):
            raise SchemaError(f"preregistration: {where}.rule {rule!r} needs {where}.alpha in "
                              f"(0, 1), got {alpha!r}")


def _is_number(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x)


def rainfall_settings(prereg: Mapping) -> dict:
    """The ``rainfall`` block with defaults (absent block = profile rule, as before)."""
    r = prereg.get("rainfall") or {}
    return {"peak_rule": r.get("peak_rule", "profile"), "peak_share": r.get("peak_share"),
            "measured_fallback": r.get("measured_fallback", "profile")}


def _validate_rainfall(prereg: Mapping) -> None:
    block = prereg.get("rainfall", {})
    if not isinstance(block, Mapping):
        raise SchemaError("preregistration: rainfall must be an object")
    extra = sorted(set(block) - set(RAINFALL_KEYS))
    if extra:
        raise SchemaError(f"preregistration: unknown rainfall field(s) {', '.join(extra)}; "
                          f"allowed: {', '.join(RAINFALL_KEYS)}")
    cfg = rainfall_settings(prereg)
    if cfg["peak_rule"] not in PEAK_RULES:
        raise SchemaError(f"preregistration: rainfall.peak_rule {cfg['peak_rule']!r} not in "
                          f"{PEAK_RULES}")
    if cfg["measured_fallback"] not in MEASURED_FALLBACKS:
        raise SchemaError(f"preregistration: rainfall.measured_fallback "
                          f"{cfg['measured_fallback']!r} not in {MEASURED_FALLBACKS}")
    needs_share = cfg["peak_rule"] == "fixed_share" or (
        cfg["peak_rule"] == "measured" and cfg["measured_fallback"] == "fixed_share")
    share = cfg["peak_share"]
    if needs_share and share is None:
        raise SchemaError("preregistration: rainfall.peak_share is required by the fixed_share "
                          "peak rule")
    if share is not None and not (_is_number(share) and 0 < share <= 1):
        raise SchemaError(f"preregistration: rainfall.peak_share must be a number in (0, 1], "
                          f"got {share!r}")


def zone_peaks(prereg: Mapping, rain: Sequence[RainStation], profile: Sequence[HourlyRain],
               measured: Mapping[str, MeasuredPeak] | None = None, rule: str | None = None
               ) -> PeakRainfall:
    """Peak rainfall per gauge under the preregistered (or the given) peak rule.

    * ``profile`` — event total times the reanalysis profile's peak share;
    * ``fixed_share`` — event total times ``rainfall.peak_share``;
    * ``measured`` — measured peaks from ``rain_peak_measured.csv`` where given, the
      ``rainfall.measured_fallback`` rule for every other gauge.
    """
    cfg = rainfall_settings(prereg)
    rule = rule or cfg["peak_rule"]
    hours = int(prereg["peak_hours"])
    if rule == "profile":
        return peak_rainfall_by_zone(rain, profile, hours)
    if rule == "fixed_share":
        return peak_rainfall_by_zone(rain, profile, hours, fixed_share=cfg["peak_share"])
    if rule != "measured":
        raise SchemaError(f"unknown peak rule {rule!r}")
    fixed = cfg["peak_share"] if cfg["measured_fallback"] == "fixed_share" else None
    peak = peak_rainfall_by_zone(rain, profile, hours, fixed_share=fixed, measured=measured)
    if not measured:
        peak.notes.append(f"peak rule 'measured': no {PEAK_FILE}; rule "
                          f"'{cfg['measured_fallback']}' used for every gauge")
    return peak


_PEAK_TEXT = {
    "profile": ("hourly profile and peak share simulated (reanalysis)",
                "saatlik profil ve zirve payı simüle (yeniden analiz)"),
    "fixed_share": ("peak share fixed at {share} for every gauge (assumption)",
                    "zirve payı tüm istasyonlarda {share} (varsayım)"),
    "measured": ("peak rainfall measured where reported, otherwise {fallback}",
                 "zirve yağışı raporlanan istasyonlarda ölçülmüş, diğerlerinde {fallback}"),
}


_PROVENANCE_TR = {"measured": "ölçülmüş", "simulated": "simüle", "synthetic": "sentetik",
                  "estimated": "tahmini"}


def _peak_label(prereg: Mapping, lang: int) -> str:
    cfg = rainfall_settings(prereg)
    share = cfg["peak_share"]
    share = str(share).replace(".", ",") if lang == 1 else share  # Turkish decimal comma
    fallback = _PEAK_TEXT[cfg["measured_fallback"]][lang].format(share=share)
    return _PEAK_TEXT[cfg["peak_rule"]][lang].format(share=share, fallback=fallback)


def flow_hazard_floor(prereg: Mapping) -> float | None:
    """``passability.flow_hazard_floor_m`` (``None``: absent, every flowing depth counts)."""
    return (prereg.get("passability") or {}).get("flow_hazard_floor_m")


def _validate_passability(prereg: Mapping) -> None:
    block = prereg.get("passability", {})
    if not isinstance(block, Mapping):
        raise SchemaError("preregistration: passability must be an object")
    extra = sorted(set(block) - set(PASSABILITY_KEYS))
    if extra:
        raise SchemaError(f"preregistration: unknown passability field(s) {', '.join(extra)}; "
                          f"allowed: {', '.join(PASSABILITY_KEYS)}")
    floor = flow_hazard_floor(prereg)
    if floor is not None and not (_is_number(floor) and floor >= 0):
        raise SchemaError("preregistration: passability.flow_hazard_floor_m must be null or a "
                          f"non-negative number, got {floor!r}")


def apply_flow_floor(sim: FloodSimulation, floor_m: float | None) -> FloodSimulation:
    """Treat flowing water shallower than ``floor_m`` as not flowing.

    Since the improvement round the flow-hazard floor is part of the core vehicle rule
    (:data:`resiroute.core.vehicles.FLOW_HAZARD_FLOOR_M`, 0.10 m, the preregistered value): a
    preregistered floor equal to it returns ``sim`` unchanged, so the validated rule is the
    deployed rule. ``None`` also returns ``sim`` unchanged. Any other value keeps the frozen-run
    behaviour (velocities below the floor set to zero).
    """
    if floor_m is None or math.isclose(floor_m, FLOW_HAZARD_FLOOR_M):
        return sim
    velocity = np.where(sim.depth_m < floor_m, 0.0, sim.velocity_ms)
    return FloodSimulation(sim.scenario_id, sim.link_ids, sim.depth_m, velocity,
                           sim.dem_corrected)


class _FlooredFloodPlugin(FloodPlugin):
    """:class:`FloodPlugin` whose sample goes through :func:`apply_flow_floor`."""

    def __init__(self, *args, flow_floor_m: float | None = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.flow_floor_m = flow_floor_m

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        out = super().assess(network, now)
        if self.flow_floor_m is None or out.flood is None:
            return out
        notes = [*out.notes, f"Flow-hazard floor {self.flow_floor_m} m: shallower flowing water "
                             "does not trigger a flowing-water depth rule."]
        return dataclasses.replace(out, flood=apply_flow_floor(out.flood, self.flow_floor_m),
                                   notes=notes)


def snap_settings(prereg: Mapping) -> dict:
    """The ``snap`` block with defaults (absent block = one fixed ``snap_radius_m``)."""
    b = prereg.get("snap") or {}
    return {"radius_rule": b.get("radius_rule", "fixed"), "min_radius_m": b.get("min_radius_m"),
            "max_radius_m": b.get("max_radius_m")}


def _validate_snap(prereg: Mapping) -> None:
    if not (_is_number(prereg["snap_radius_m"]) and prereg["snap_radius_m"] > 0):
        raise SchemaError("preregistration: snap_radius_m must be a positive number")
    block = prereg.get("snap", {})
    if not isinstance(block, Mapping):
        raise SchemaError("preregistration: snap must be an object")
    extra = sorted(set(block) - set(SNAP_KEYS))
    if extra:
        raise SchemaError(f"preregistration: unknown snap field(s) {', '.join(extra)}; "
                          f"allowed: {', '.join(SNAP_KEYS)}")
    cfg = snap_settings(prereg)
    if cfg["radius_rule"] not in SNAP_RULES:
        raise SchemaError(f"preregistration: snap.radius_rule {cfg['radius_rule']!r} not in "
                          f"{SNAP_RULES}")
    if cfg["radius_rule"] == "point_precision":
        lo, hi = cfg["min_radius_m"], cfg["max_radius_m"]
        if not (_is_number(lo) and _is_number(hi) and 0 < lo <= hi):
            raise SchemaError("preregistration: snap.radius_rule 'point_precision' needs "
                              "snap.min_radius_m and snap.max_radius_m with 0 < min <= max")


def snap_radii(points: Sequence[FloodedPoint], prereg: Mapping) -> dict[str, float]:
    """Snapping radius per point: ``snap_radius_m`` (rule ``fixed``) or the point's location
    precision clamped to ``[snap.min_radius_m, snap.max_radius_m]`` (rule ``point_precision``)."""
    cfg = snap_settings(prereg)
    if cfg["radius_rule"] == "point_precision":
        lo, hi = float(cfg["min_radius_m"]), float(cfg["max_radius_m"])
        return {p.point_id: min(hi, max(lo, p.location_precision_m)) for p in points}
    return {p.point_id: float(prereg["snap_radius_m"]) for p in points}


def _utc(value: str, what: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise SchemaError(f"preregistration: {what} {value!r} has no UTC offset")
    return dt


def _window(prereg: Mapping) -> tuple[datetime, datetime]:
    """Event window. Points count when reported in [start, end]; hourly rain uses [start, end)."""
    w = prereg["event_window"]
    start, end = _utc(w["start"], "event_window.start"), _utc(w["end"], "event_window.end")
    _utc(prereg["forecast_cutoff"], "forecast_cutoff")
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
            f"> Preregistration SHA-256: `{self.preregistration_sha256}`"
            + (f" — **{self.labels['status']}**" if self.labels.get("status") else ""),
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
                      f"(95 % bootstrap interval {lo:.0%}–{hi:.0%}).", ""]
        for title, h in [("Hypothesis", a["hypothesis"])] + [
                (f"Secondary hypothesis {i}", sh)
                for i, sh in enumerate(a.get("secondary_hypotheses", []), start=1)]:
            diff = h["difference_ci95"]
            lines += ["", f"**{title}** ({h['metric']}): model {h['model']:.0%} vs "
                          f"{h['baseline']} {h['baseline_value']:.1%}, difference "
                          f"{h['difference']:+.0%}"
                      + (f" (paired 95 % interval {diff[0]:+.0%} to {diff[1]:+.0%})"
                         if diff else "")
                      + f" — **{'supported' if h['supported'] else 'not supported'}** "
                      f"(rule `{h.get('rule', 'strictly_greater')}`"
                      + (f", alpha {h['alpha']}" if h.get("alpha") is not None else "") + ")."]
            if h.get("p_one_sided") is not None:
                lines += ["", f"One-sided p = {h['p_one_sided']:.4f} ({h['p_method']})."]
            if h.get("discordant_counts"):
                dc = h["discordant_counts"]
                lines += ["", f"Discordant points: model hit and B1 miss {dc['model_only']}, "
                              f"B1 hit and model miss {dc['baseline_only']}."]
        fr = a.get("first_hit_rank")
        if fr and fr.get("model_median") is not None:
            lines += ["", f"Median first-hit rank (secondary): model {fr['model_median']:.0f}, B1 "
                          f"{fr['B1_median']:.0f}; one-sided p = {fr['p_one_sided']:.3f} "
                          f"({fr['method']}; points without a modelled candidate rank "
                          f"{fr['unranked_as']})."]
        rk = a.get("recall_by_kind")
        if rk:
            cut = rk["cutoffs"]
            lines += ["", f"Recall by point kind (top {cut['k0']} / top {cut['share']:.0%}):", "",
                      "| Kind | n | Model | B0 random | B1 underpass + rain |", "|---|---|---|---|---|"]
            for kind, v in rk["kinds"].items():
                cells = " | ".join(f"{v[m]['k0']:.0%} / {v[m]['share']:.0%}"
                                   for m in ("model", "B0", "B1"))
                lines.append(f"| {kind} | {v['n']} | {cells} |")
        if a.get("diagnostics"):
            lines += ["", "### Plausibility diagnostics (computed without the flooded points)", ""]
            lines += diagnostics_markdown(a["diagnostics"])
        lines += ["", "### Missed points", ""]
        lines += [f"- {m['id']} {m['name']} ({m['kind']}): {m['reason']}" for m in a["missed"]] or [
            "- none"]
        if a.get("points"):
            lines += ["", f"### Points (snapping rule `{a.get('snap_rule', 'fixed')}`)", "",
                      "| Point | Kind | Radius (m) | Candidates | Candidate kinds | First rank | "
                      "Nearest link rank: model / B1 |", "|---|---|---|---|---|---|---|"]
            for r in a["points"]:
                kinds = ", ".join(f"{k} {n}" for k, n in r.get("candidate_kinds", {}).items())
                lines.append(f"| {r['id']} | {r['kind']} | {r.get('snap_radius_m', '')} | "
                             f"{len(r['candidates'])} | {kinds or '-'} | {r['first_rank'] or '-'} | "
                             f"{r.get('nearest_rank') or '-'} / {r.get('nearest_rank_B1') or '-'} |")
        nl = a.get("nearest_link")
        if nl:
            lines += ["", "Nearest-link recall (secondary): "
                      + ", ".join(f"top {float(key):.0%} {v['recall']:.0%} (B1 "
                                  f"{nl['B1_underpass_rain']['recall_at_share'][key]['recall']:.0%})"
                                  for key, v in nl["recall_at_share"].items()) + "."]
        share_h = a.get("recall_by_kind", {}).get("cutoffs", {}).get("share")
        head = f"recall in top {share_h:.0%}" if share_h is not None else "recall at share"
        lines += ["", "### Sensitivity (secondary)", "", f"| Run | recall@k0 | {head} |",
                  "|---|---|---|"]
        lines += [f"| {name} | {r['recall_at_k0']:.0%} | "
                  f"{r['recall_at_share']:.0%} |" if "recall_at_share" in r else
                  f"| {name} | {r['recall_at_k0']:.0%} | - |" for name, r in a["sensitivity"].items()]
        lines += ["", "## B. Decision: forecast plan vs hindcast-model plan (model consistency)", "",
                  f"> {TEST_B_FRAMING[0]}.", ""]
        if b.get("status") == "ok":
            lines += [f"- Forecast scenario: `{b['forecast_scenario']}`",
                      f"- Moves: {', '.join(b['moves']) or 'none'}",
                      f"- Coverage on hindcast-model passability: {b['coverage_without_moves']:.1%} → "
                      f"{b['coverage_with_moves']:.1%} ({b['protected_coverage']:+.1%})"]
        else:
            lines.append(f"- {b.get('status')}")
        lines += ["", f"## C. {TEST_C_LABEL[0][0].upper()}{TEST_C_LABEL[0][1:]}", ""]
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
def ranked_probabilities(network: RoadNetwork, scenario: FloodScenario,
                         rain: Mapping[str, float], dem_corrected: bool, prereg: Mapping
                         ) -> list[tuple[str, float]]:
    """Modelled links in rank order with P(ranking vehicle cannot pass).

    Rule as ``suite.rank_and_score``: P(exceed) desc, depth p90 desc, link id. The dashboard uses
    this same function, so the map and the report cannot disagree.
    """
    mc = prereg["monte_carlo"]
    sim = simulate_depths(network.hydro_links(), scenario, n_samples=mc["n_samples"],
                          seed=mc["seed"], dem_corrected=dem_corrected,
                          rainfall_override_mm=dict(rain))
    sim = apply_flow_floor(sim, flow_hazard_floor(prereg))
    p = sim.exceedance(get_vehicle(prereg["ranking_vehicle"]))
    d90 = np.quantile(sim.depth_m, 0.9, axis=1) if sim.link_ids else np.zeros(0)
    order = sorted(range(len(sim.link_ids)), key=lambda i: (-p[i], -d90[i], sim.link_ids[i]))
    return [(sim.link_ids[i], float(p[i])) for i in order]


def _rank(network: RoadNetwork, scenario: FloodScenario, rain: Mapping[str, float],
          dem_corrected: bool, prereg: Mapping) -> list[str]:
    return [lid for lid, _ in ranked_probabilities(network, scenario, rain, dem_corrected, prereg)]


def plausibility_diagnostics(network: RoadNetwork, ranked_p: Sequence[tuple[str, float]],
                             b1_rank: Sequence[str], share: float) -> dict:
    """Absolute-plausibility check of a ranking, computed WITHOUT the flooded points.

    Counts by link kind of the modelled links with ``P_exceed > 0`` and ``>= 0.5``, the kind
    composition of the model's and B1's top ``share`` of links, and the overlap of those two sets.
    A top share made of zero-probability links ordered only by the depth tie-breaker, or one that
    simply repeats B1, is visible here before any point is scored.
    """
    def kind(lid: str) -> str:
        h = network.links[lid].hydro
        return h.kind if h else "none"

    n = len(ranked_p)
    k = k_for_share(n, share) if n else 0
    model_top = [lid for lid, _ in ranked_p[:k]]
    b1_top = list(b1_rank[:k])
    overlap = set(model_top) & set(b1_top)
    union = set(model_top) | set(b1_top)

    def by_kind(ids) -> dict[str, int]:
        return dict(sorted(Counter(kind(lid) for lid in ids).items()))

    return {
        "computed_without_points": True,
        "modelled_links": n,
        "links_by_kind": by_kind(lid for lid, _ in ranked_p),
        "p_exceed_gt_0": by_kind(lid for lid, p in ranked_p if p > 0),
        "p_exceed_ge_0.5": by_kind(lid for lid, p in ranked_p if p >= 0.5),
        "share": share,
        "k": k,
        "model_top_by_kind": by_kind(model_top),
        "model_top_p_zero": sum(1 for _, p in ranked_p[:k] if p <= 0),
        "B1_top_by_kind": by_kind(b1_top),
        "top_overlap": len(overlap),
        "top_overlap_jaccard": round(len(overlap) / len(union), 4) if union else 0.0,
    }


def diagnostics_markdown(diag: Mapping) -> list[str]:
    """Markdown lines of :func:`plausibility_diagnostics` (shared with the diagnostics script)."""
    kinds = sorted(set(diag["links_by_kind"]) | set(diag["B1_top_by_kind"]))
    lines = [f"Top {diag['share']:.0%} = {diag['k']} of {diag['modelled_links']} links; "
             f"{diag['model_top_p_zero']} of the model's top links have P_exceed = 0 (ordered by "
             f"the depth tie-breaker); overlap with B1 {diag['top_overlap']} links (Jaccard "
             f"{diag['top_overlap_jaccard']:.2f}).", "",
             "| Kind | Links | P > 0 | P >= 0.5 | Model top | B1 top |", "|---|---|---|---|---|---|"]
    for kd in kinds:
        cells = [diag[key].get(kd, 0) for key in ("links_by_kind", "p_exceed_gt_0",
                                                   "p_exceed_ge_0.5", "model_top_by_kind",
                                                   "B1_top_by_kind")]
        lines.append(f"| {kd} | " + " | ".join(str(c) for c in cells) + " |")
    total = [sum(diag[key].values()) for key in ("links_by_kind", "p_exceed_gt_0",
                                                 "p_exceed_ge_0.5", "model_top_by_kind",
                                                 "B1_top_by_kind")]
    lines.append("| all | " + " | ".join(str(c) for c in total) + " |")
    return lines


def model_inputs(network: RoadNetwork, rain: Sequence[RainStation],
                 profile: Sequence[HourlyRain], prereg: Mapping,
                 peak_measured: Mapping[str, MeasuredPeak] | None = None,
                 ) -> tuple[RoadNetwork, FloodScenario, dict[str, float]]:
    """Zoned network, scenario and zone peak rainfall exactly as test A uses them."""
    zoned = thiessen_zones(network, rain)
    peak = zone_peaks(prereg, rain, profile, peak_measured)
    return zoned, _scenario(prereg), zone_rainfall(peak.peak_mm, gauge_zones(rain))


def _scores(ranked: Sequence[str], candidates: Mapping[str, Sequence[str]], prereg: Mapping
            ) -> tuple[dict, dict]:
    m = prereg["metrics"]
    at_k = {str(k): round(recall_at_k(ranked, candidates, k), 4) for k in m["k"]}
    at_share = {}
    for share in m["shares"]:
        k = k_for_share(len(ranked), share)
        at_share[str(share)] = {"k": k, "recall": round(recall_at_k(ranked, candidates, k), 4)}
    return at_k, at_share


def scenario_for(prereg: Mapping, **overrides) -> FloodScenario:
    """The preregistered flood scenario (``overrides`` replace ``scenario`` fields)."""
    s = {**prereg["scenario"], **overrides}
    return FloodScenario(int(s["return_period_years"]), int(s["duration_min"]), UNIFORM,
                         s["drainage"], s["soil"])


_scenario = scenario_for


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
    peak_measured: Mapping[str, MeasuredPeak] | None = None,
) -> MeasuredValidationReport:
    """Tests A-E. ``peak_measured`` (optional ``rain_peak_measured.csv``) feeds the ``measured``
    peak rule and its sensitivity run."""
    validate_preregistration(prereg)
    rain_cfg = rainfall_settings(prereg)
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
            "data": f"gauge totals measured (AKOM); {_peak_label(prereg, 0)}; flooded points "
                    "from official statements and news reports; "
                    f"road network {network.provenance.value} (topology and geometry from OSM; "
                    "drainage and road attributes assumed); teams synthetic",
            "data_tr": f"istasyon toplamları ölçülmüş (AKOM); {_peak_label(prereg, 1)}; su basan "
                       "noktalar resmî açıklama ve haberlerden; "
                       f"yol ağı {_PROVENANCE_TR.get(network.provenance.value, network.provenance.value)} "
                       "(topoloji ve geometri OSM'den; drenaj ve yol öznitelikleri varsayım); "
                       "ekipler sentetik",
            "peak_rule": rain_cfg["peak_rule"],
            "flow_hazard_floor_m": flow_hazard_floor(prereg),
            "test_b": TEST_B_FRAMING[0],
            "test_b_tr": TEST_B_FRAMING[1],
            "test_c": TEST_C_LABEL[0],
            "test_c_tr": TEST_C_LABEL[1],
            "code_sha256": code_fingerprint(),
            "network": network.provenance.value,
            "event_window": prereg["event_window"],
            "forecast_cutoff": prereg["forecast_cutoff"],
        },
        preregistration_sha256=preregistration_sha256(prereg),
    )

    zoned = thiessen_zones(network, rain)
    zones = gauge_zones(rain)
    notes += colocated_notes(zones)
    radii = snap_radii(points, prereg)
    candidates = snap_points(zoned, points, radii)
    peak = zone_peaks(prereg, rain, profile, peak_measured)
    notes += peak.notes
    zone_rain = zone_rainfall(peak.peak_mm, zones)

    # --- A: model ---------------------------------------------------------------------------
    scenario = _scenario(prereg)
    ranked_p = ranked_probabilities(zoned, scenario, zone_rain, True, prereg)
    ranked = [lid for lid, _ in ranked_p]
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
        kinds = Counter(zoned.links[c].hydro.kind if zoned.links[c].hydro else "none"
                        for c in cands)
        nearest = next((c for c in cands if c in modelled), None)
        point_rows.append({"id": pid, "name": by_id[pid].name, "kind": by_id[pid].kind,
                           "candidates": cands, "first_rank": rank, "hit": pid in hit_ids,
                           "snap_radius_m": radii[pid], "n_candidates": len(cands),
                           "candidate_kinds": dict(sorted(kinds.items())),
                           "nearest_link": nearest,
                           "nearest_rank": first_hit_rank(ranked, [nearest]) if nearest else None})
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

    b1_rank = baseline_underpass_rain_ranking(zoned, zone_rain, ranked)
    diagnostics = plausibility_diagnostics(zoned, ranked_p, b1_rank,
                                           prereg["hypothesis_test"]["share"])
    b1_k, b1_share = _scores(b1_rank, candidates, prereg)

    # Secondary: only the single nearest modelled link of each point counts.
    nearest_cands = {r["id"]: [r["nearest_link"]] if r["nearest_link"] else []
                     for r in point_rows}
    n_k, n_share = _scores(ranked, nearest_cands, prereg)
    nb1_k, nb1_share = _scores(b1_rank, nearest_cands, prereg)
    for r in point_rows:
        r["nearest_rank_B1"] = (first_hit_rank(b1_rank, [r["nearest_link"]])
                                if r["nearest_link"] else None)
    nearest_link = {
        "definition": "only the single nearest modelled link of each point counts",
        "recall_at_k": n_k, "recall_at_share": n_share,
        "B1_underpass_rain": {"recall_at_k": nb1_k, "recall_at_share": nb1_share},
    }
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

    # Preregistered hypotheses: model recall in the top share beats the baseline. Each decision
    # follows its rule; every statistic is reported whatever the rule.
    def evaluate(ht: Mapping, statement: str) -> dict:
        rule = ht.get("rule", "strictly_greater")
        k_h = k_for_share(len(ranked), ht["share"])
        model_hit = set(hits_at_k(ranked, candidates, k_h))
        model_value = len(model_hit) / len(order) if order else 0.0
        discordant = None
        p_value = None
        p_method = None
        if ht["baseline"] == "B1_underpass_rain":
            b1_hit = set(hits_at_k(b1_rank, candidates, k_h))
            base_value = len(b1_hit) / len(order) if order else 0.0
            diff_ci: list[float] | None = list(paired_bootstrap_diff(
                [p in model_hit for p in order], [p in b1_hit for p in order], bs["n_boot"],
                bs["seed"], bs["level"]))
            discordant = {"model_only": sorted(model_hit - b1_hit),
                          "baseline_only": sorted(b1_hit - model_hit)}
            p_value = round(mcnemar_exact_one_sided(len(discordant["model_only"]),
                                                    len(discordant["baseline_only"])), 4)
            p_method = "exact one-sided McNemar (sign) test on discordant points"
        else:
            probs = hit_probabilities(len(ranked), {p: in_model.get(p, []) for p in order}, k_h)
            base_value = math.fsum(probs.values()) / len(order) if order else 0.0
            diff_ci = None
            p_value = round(poisson_binomial_sf(list(probs.values()), len(model_hit)), 6)
            p_method = ("exact one-sided Poisson-binomial test: P(at least this many hits) "
                        "when each point is hit with its own B0 probability")
        if rule in ("mcnemar_one_sided", "exact_one_sided"):
            supported = p_value is not None and p_value <= ht["alpha"]
        else:
            supported = model_value > base_value
        return {
            "statement": statement,
            "metric": f"recall in the top {ht['share']:.0%} of modelled links (k = {k_h})",
            "model": round(model_value, 4),
            "baseline": ht["baseline"],
            "baseline_value": round(base_value, 4),
            "difference": round(model_value - base_value, 4),
            "difference_ci95": diff_ci,
            "rule": rule,
            "alpha": ht.get("alpha"),
            "discordant": discordant,
            "discordant_counts": (None if discordant is None else
                                  {k: len(v) for k, v in discordant.items()}),
            "mcnemar_p_one_sided": p_value if ht["baseline"] == "B1_underpass_rain" else None,
            "p_one_sided": p_value,
            "p_method": p_method,
            "supported": supported,
        }

    hypothesis = evaluate(prereg["hypothesis_test"], prereg["hypothesis"])
    secondary_hypotheses = [evaluate(sh, sh["statement"])
                            for sh in prereg.get("secondary_hypotheses", [])]

    # Secondary: first-hit rank (points without a modelled candidate rank last, n + 1).
    unranked = len(ranked) + 1
    m_ranks = [first_hit_rank(ranked, candidates[p]) or unranked for p in order]
    b_ranks = [first_hit_rank(b1_rank, candidates[p]) or unranked for p in order]
    perm = paired_permutation_median(m_ranks, b_ranks, bs["n_boot"], bs["seed"])
    first_rank = {
        "model_median": perm["median_a"], "B1_median": perm["median_b"],
        "difference": perm["difference"], "p_one_sided": perm["p_one_sided"],
        "method": perm["method"], "unranked_as": unranked,
        "model": dict(zip(order, m_ranks, strict=True)),
        "B1": dict(zip(order, b_ranks, strict=True)),
    }

    # Recall by point kind at k0 and at the hypothesis share, for the model, B0 and B1.
    ht = prereg["hypothesis_test"]
    k_h = k_for_share(len(ranked), ht["share"])
    by_kind = {}
    for kind in sorted({by_id[p].kind for p in order}):
        sub = {p: candidates[p] for p in order if by_id[p].kind == kind}
        sub_model = {p: in_model[p] for p in sub}
        row: dict = {"n": len(sub)}
        for name, r in (("model", ranked), ("B1", b1_rank)):
            row[name] = {"k0": round(recall_at_k(r, sub, k0), 4),
                         "share": round(recall_at_k(r, sub, k_h), 4)}
        row["B0"] = {cut: round(random_expected_recall(len(ranked), sub_model, k), 4)
                     for cut, k in (("k0", k0), ("share", k_h))}
        by_kind[kind] = row
    recall_by_kind = {"cutoffs": {"k0": k0, "share": ht["share"], "k_share": k_h},
                      "kinds": by_kind}

    def sens_row(ranked: Sequence[str]) -> dict:
        # With few points recall@k0 is mostly 0; the hypothesis share is the informative cut.
        return {"recall_at_k0": recall_at_k(ranked, candidates, k0),
                "recall_at_share": recall_at_k(ranked, candidates, k_h)}

    sensitivity = {}
    sens = prereg["sensitivity"]
    for drainage in sens.get("drainage", []):
        r = _rank(zoned, _scenario(prereg, drainage=drainage), zone_rain, True, prereg)
        sensitivity[f"drainage={drainage}"] = sens_row(r)
    for soil in sens.get("soil", []):
        r = _rank(zoned, _scenario(prereg, soil=soil), zone_rain, True, prereg)
        sensitivity[f"soil={soil}"] = sens_row(r)
    for share in sens.get("fixed_peak_share", []):
        fixed = peak_rainfall_by_zone(rain, profile, hours, fixed_share=share)
        r = _rank(zoned, scenario, zone_rainfall(fixed.peak_mm, zones), True, prereg)
        sensitivity[f"peak_share={share}"] = sens_row(r)
    # The peak rules not chosen as primary stay in the sensitivity list.
    other_rules = [r for r in ("profile", "measured") if r != rain_cfg["peak_rule"]
                   and (r != "measured" or peak_measured)]
    for rule in other_rules:
        alt = zone_peaks(prereg, rain, profile, peak_measured, rule=rule)
        r = _rank(zoned, scenario, zone_rainfall(alt.peak_mm, zones), True, prereg)
        sensitivity[f"peak_rule={rule}"] = sens_row(r)
    for zoning in sens.get("zoning", []):  # validated: "district_mean"
        r = _rank(district_mean_zones(network, rain), scenario,
                  district_rainfall(peak.peak_mm, rain), True, prereg)
        sensitivity[f"zoning={zoning}"] = sens_row(r)
    for run in sensitivity.values():
        for key in run:
            run[key] = round(run[key], 4)

    zone_of = {m: zid for zid, members in zones.items() for m in members}
    report.test_a = {
        "status": "ok",
        "scenario": scenario.scenario_id,
        "observed_points": len(points),
        "modelled_links": len(ranked),
        "primary_k": k0,
        "peak_rule": rain_cfg["peak_rule"],
        "rainfall_by_zone": {
            s.station_id: {"total_mm": s.total_mm, "peak_share": round(peak.share[s.station_id], 4),
                           "peak_mm": round(peak.peak_mm[s.station_id], 2),
                           "peak_rule": peak.rule[s.station_id],
                           "zone": zone_of[s.station_id]} for s in rain},
        "recall_at_k": at_k,
        "recall_at_share": at_share,
        "ci95": list(ci),
        "baseline": baseline,
        "hits": [pid for pid in order if pid in hit_ids],
        "missed": missed,
        "snap_rule": snap_settings(prereg)["radius_rule"],
        "nearest_link": nearest_link,
        "missed_by_reason": {code: sum(m["reason_code"] == code for m in missed)
                             for code in sorted({m["reason_code"] for m in missed})},
        "excluded_count": len(flooded) - len(points),
        "hypothesis": hypothesis,
        "secondary_hypotheses": secondary_hypotheses,
        "first_hit_rank": first_rank,
        "recall_by_kind": recall_by_kind,
        "diagnostics": diagnostics,
        "points": point_rows,
        "top": ranked[:k0],
        "sensitivity": sensitivity,
        "notes": notes,
    }

    # --- C: sensitivity to the OSM tunnel/bridge correction ---------------------------------
    c_label = {"label": TEST_C_LABEL[0], "label_tr": TEST_C_LABEL[1]}
    if prereg["dem_available"]:
        ranked_raw = _rank(zoned, scenario, zone_rain, False, prereg)
        with_c = recall_at_k(ranked, candidates, k0)
        without_c = recall_at_k(ranked_raw, candidates, k0)
        report.test_c = {
            "status": "ok",
            **c_label,
            "status_text": f"ran: {TEST_C_LABEL[0]} (recall@{k0} with and without the correction)",
            "recall_with_correction": round(with_c, 4),
            "recall_without_correction": round(without_c, 4),
            "contribution": round(with_c - without_c, 4),
            "lost_without_correction": sorted(hit_ids - set(hits_at_k(ranked_raw, candidates,
                                                                        k0))),
        }
    else:
        report.test_c = {"status": "not_run_no_dem", **c_label,
                         "status_text": f"not run: {TEST_C_LABEL[0]} needs a DEM-derived network"}

    # --- B: decision with the day-ahead forecast only ---------------------------------------
    reloc = prereg["relocation"]
    service = reloc["service"]
    now = end
    floor = flow_hazard_floor(prereg)
    obs_flood = _FlooredFloodPlugin(scenario, now - timedelta(minutes=10),
                                    n_samples=prereg["monte_carlo"]["n_samples"],
                                    seed=prereg["monte_carlo"]["seed"],
                                    rainfall_override_mm=zone_rain,
                                    flow_floor_m=floor).assess(zoned, now)
    obs_pass = assess_passability(zoned, [obs_flood], now)
    has_teams = any(t.service == service for t in zoned.teams.values())

    if not has_teams:
        report.test_b = {"status": "not_run_no_teams"}
    else:
        cutoff = _utc(prereg["forecast_cutoff"], "forecast_cutoff")
        forecast = list(forecast or [])
        issue_verified = bool(forecast) and all(r.issued_at is not None for r in forecast)
        late = [r for r in forecast if r.issued_at is not None and r.issued_at > cutoff]
        forecast = [r for r in forecast if r not in late]
        if late:
            notes.append(f"Test B: {len(late)} forecast rows issued after the cut-off were dropped")
    if has_teams and not forecast:
        report.test_b = {"status": "not_run_no_forecast"}
    elif has_teams:
        fc_peak = forecast_peak_by_zone(rain, forecast, start, end, hours)
        t_zone = {sid: _forecast_return_period(mm, duration) for sid, mm in fc_peak.items()}
        stepped = {}
        for sid, mm in fc_peak.items():
            t = t_zone[sid]
            stepped[sid] = mm * design_depth_mm(_step_up(t), duration) / design_depth_mm(t, duration)
        t_sel = _step_up(max(t_zone.values()))
        fc_scenario = _scenario(prereg, return_period_years=t_sel)
        fc_flood = _FlooredFloodPlugin(fc_scenario, now - timedelta(minutes=10),
                                       n_samples=prereg["monte_carlo"]["n_samples"],
                                       seed=prereg["monte_carlo"]["seed"],
                                       rainfall_override_mm=zone_rainfall(stepped, zones),
                                       flow_floor_m=floor).assess(zoned, now)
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
            "framing": TEST_B_FRAMING[0],
            "framing_tr": TEST_B_FRAMING[1],
            "reference_passability": "hindcast model (gauge peak rainfall), not observed closures",
            "label": (f"forecast issued no later than {prereg['forecast_cutoff']}; teams synthetic"
                      if issue_verified else
                      "day-ahead model forecast, issue time NOT verified against the cut-off; "
                      "teams synthetic"),
            "forecast_issue_verified": issue_verified,
            "forecast_issued_at": sorted({r.issued_at.isoformat() for r in forecast
                                          if r.issued_at is not None}),
            "forecast_peak_mm": {k: round(v, 2) for k, v in fc_peak.items()},
            "forecast_return_period_by_zone": t_zone,
            "forecast_scenario": fc_scenario.scenario_id,
            "rule": "nearest IDF return period, stepped up one level under uncertainty",
            "moves": [f"{m.team_id}→{m.to_node}" for m in plan.moves],
            "coverage_without_moves": round(without.coverage, 4),
            "coverage_with_moves": round(with_moves.coverage, 4),
            "protected_coverage": round(with_moves.coverage - without.coverage, 4),
        }
        # Added after the frozen run (v1.3): the plans test B is compared against.
        obs_plan = plan_relocation(zoned, obs_pass, service, max_moves=reloc["max_moves"])
        report.test_b["counterfactuals"] = plan_counterfactuals(
            zoned, obs_pass, fc_pass, service, max_moves=reloc["max_moves"],
            hindcast_plan=obs_plan)

    # --- D: sensitivity of the recommendation -----------------------------------------------
    if has_teams:
        if report.test_b.get("status") != "ok":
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
    p.add_argument("--draft", action="store_true",
                   help="allow an unfrozen preregistration (empty hashes); the report says DRAFT")
    return p


def _git_commit(path: Path) -> str:
    import subprocess

    try:
        out = subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10, check=True)
        dirty = subprocess.run(["git", "-C", str(path), "status", "--porcelain"],
                               capture_output=True, text=True, timeout=10, check=True).stdout
        return out.stdout.strip() + ("-dirty" if dirty.strip() else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def check_frozen(prereg: Mapping, network: RoadNetwork, data_dir: Path, draft: bool) -> list[str]:
    """Verify the network, the code and the input files against the preregistration.

    Returns notes for the report. Raises ``SchemaError`` on a network or input mismatch, on a
    preregistered input file that is missing, and on missing hashes or a code fingerprint
    mismatch unless ``draft`` is set.
    """
    notes = []
    expected = prereg["network_sha256"]
    actual = network_fingerprint(network)
    if not expected:
        if not draft:
            raise SchemaError("preregistration not frozen: network_sha256 is empty (use --draft "
                              "for a labelled draft run)")
        notes.append(f"DRAFT: network not preregistered (fingerprint {actual})")
    elif expected != actual:
        raise SchemaError(f"network fingerprint {actual} differs from the preregistered {expected}")
    expected_code = prereg.get("code_sha256", "")
    actual_code = code_fingerprint()
    if not expected_code:
        if not draft:
            raise SchemaError("preregistration not frozen: code_sha256 is empty (use --draft for a "
                              "labelled draft run)")
        notes.append(f"DRAFT: code not preregistered (fingerprint {actual_code})")
    elif expected_code != actual_code:
        if not draft:
            raise SchemaError(f"code fingerprint {actual_code} differs from the preregistered "
                              f"{expected_code}")
        notes.append(f"DRAFT: code fingerprint {actual_code} differs from the preregistered "
                     f"{expected_code}")
    hashes = prereg["inputs_sha256"]
    for name in INPUT_FILES:
        path = data_dir / name
        if not path.exists():
            if name in hashes:
                # A preregistered input that disappeared must never pass silently: the run
                # would quietly change (e.g. test B skipped without its forecast).
                raise SchemaError(f"{path}: preregistered input is missing (SHA-256 "
                                  f"{hashes[name]} was frozen)")
            notes.append(f"{name}: not present and not preregistered")
            continue
        digest = file_sha256(path)
        if name not in hashes:
            if not draft:
                raise SchemaError(f"preregistration not frozen: no hash for {name} (use --draft)")
            notes.append(f"DRAFT: {name} not preregistered (sha256 {digest})")
        elif hashes[name] != digest:
            raise SchemaError(f"{path}: SHA-256 {digest} differs from the preregistered "
                              f"{hashes[name]}")
    return notes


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
        validate_preregistration(prereg)
        if args.network is not None:
            network = _load_network(args.network)
        else:
            from resiroute.network.datasets import load_dataset  # contract C2
            network = load_dataset(args.dataset)
        frozen_notes = check_frozen(prereg, network, d, args.draft)
        forecast_path = d / "forecast_day1_hourly.csv"
        peak_path = d / PEAK_FILE
        report = run_validation_measured(
            network,
            load_flooded_points(d / "flooded_points.geojson"),
            load_rain_stations(d / "rain_stations.csv"),
            load_hourly(d / "rain_profile_hourly.csv"),
            load_hourly(forecast_path) if forecast_path.exists() else None,
            prereg,
            load_peak_measured(peak_path) if peak_path.exists() else None,
        )
        report.labels["status"] = "DRAFT (preregistration not frozen)" if args.draft else "frozen"
        report.labels["code_commit"] = _git_commit(Path(__file__).resolve().parent)
        report.labels["network_fingerprint"] = network_fingerprint(network)
        report.test_a["notes"] = frozen_notes + report.test_a["notes"]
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

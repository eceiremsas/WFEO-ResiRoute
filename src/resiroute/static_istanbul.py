"""Measured Istanbul case for the serverless dashboard (contract C10).

Writes ``web/demo/istanbul.js`` (``window.RESIROUTE_ISTANBUL = {...}``), which feeds the
dashboard tab "Measured: Istanbul, 13-15 Oct 2026". The file holds:

* modelled road links coloured by rank (for size, only the top ``top_n`` links, every underpass and
  every link within the snapping radius of a flooded point; the file stays below 2.4 MB even for a
  citywide network of tens of thousands of links);
* reported flooded points with hit or miss and the reason for every miss;
* rain gauges with the measured total and the peak rainfall used by the model;
* recall against baselines B0 and B1 with the bootstrap interval, test B (moves and coverage),
  the status of tests C, D and E;
* the provenance label of every layer and the SHA-256 of the preregistration.

``MeasuredValidationReport.to_dict()`` keeps only the top ``k`` links of the ranking, so the
link-level probabilities are recomputed here with :func:`link_probabilities`, which follows the
ranking rule of :mod:`resiroute.validation.measured` (probability that a car cannot pass,
descending; then depth P90, descending; then link id) using public functions only.

The file is generated on the release branch, not committed on feature branches::

    python -m resiroute.static_istanbul --out src/resiroute/web/demo
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from resiroute import __version__
from resiroute.dissemination.places import node_place, node_text
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance, combine
from resiroute.validation.measured import (
    DATA_DIR,
    DATASET,
    PEAK_FILE,
    canonical_json,
    check_frozen,
    model_inputs,
    network_fingerprint,
    preregistration_sha256,
    ranked_probabilities,
    run_validation_measured,
)
from resiroute.validation.observed import (
    FloodedPoint,
    HourlyRain,
    MeasuredPeak,
    RainStation,
    SchemaError,
    load_flooded_points,
    load_hourly,
    load_peak_measured,
    load_rain_stations,
)

WEB_DEMO_DIR = Path(__file__).resolve().parent / "web" / "demo"
FILE_NAME = "istanbul.js"
MAX_BYTES = 2_400_000
DEFAULT_TOP_N = 1500
LINK_FIELDS = ("id", "rank", "p", "kind", "name", "coords")
SCHEMA_VERSION = 1
# Provenance of a gauge's peak rainfall by the rule that produced it (absent: older reports).
PEAK_RULE_LABELS = {"profile": "simulated", "profile_median": "simulated",
                    "fixed_share": "estimate", "measured": "measured"}


# --------------------------------------------------------------------------------- probabilities
def link_probabilities(network: RoadNetwork, stations: Sequence[RainStation],
                       profile: Sequence[HourlyRain], prereg: Mapping,
                       peak_measured: Mapping[str, MeasuredPeak] | None = None,
                       ) -> list[tuple[str, float]]:
    """Modelled links in rank order with the probability that the ranking vehicle cannot pass.

    Delegates to the measured validation's own ranking (test A inputs, DEM-corrected run), so the
    map and the report always agree.
    """
    zoned, scenario, rain = model_inputs(network, stations, profile, prereg, peak_measured)
    return ranked_probabilities(zoned, scenario, rain, True, prereg)


# --------------------------------------------------------------------------------- payload
def _flat_coords(network: RoadNetwork, link_id: str) -> list[float]:
    out: list[float] = []
    for lat, lon in network.links[link_id].geometry:
        out += [round(lon, 5), round(lat, 5)]
    return out


def _scalars(d: Mapping) -> dict:
    """Keep the JSON scalars and lists of scalars of a test result (drop nested detail)."""
    keep = {}
    for k, v in d.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            keep[k] = v
        elif isinstance(v, list) and all(isinstance(x, (str, int, float)) for x in v):
            keep[k] = v
    return keep


def _ranked(report: Mapping, ranked_probabilities) -> tuple[list[tuple[str, float | None]], str]:
    if ranked_probabilities is None:
        top = report["A_model"].get("top", [])
        return [(lid, None) for lid in top], "report_top_k_only"
    items = (ranked_probabilities.items() if isinstance(ranked_probabilities, Mapping)
             else ranked_probabilities)
    return [(lid, float(p)) for lid, p in items], "computed"


def _link_rows(network: RoadNetwork, ranked: list[tuple[str, float | None]],
               must: Iterable[str], top_n: int) -> list[list]:
    rank_of = {lid: i + 1 for i, (lid, _) in enumerate(ranked)}
    p_of = dict(ranked)
    chosen = [lid for lid, _ in ranked[:top_n]]
    seen = set(chosen)
    for lid in must:
        if lid in network.links and lid not in seen:
            chosen.append(lid)
            seen.add(lid)
    rows = []
    for lid in chosen:
        link = network.links[lid]
        p = p_of.get(lid)
        rows.append([lid, rank_of.get(lid), None if p is None else round(p, 3),
                     link.hydro.kind if link.hydro else None, link.name,
                     _flat_coords(network, lid)])
    return rows


def build_istanbul_payload(
    report: Mapping,
    network: RoadNetwork,
    flooded: Sequence[FloodedPoint],
    stations: Sequence[RainStation],
    ranked_probabilities: Mapping[str, float] | Sequence[tuple[str, float]] | None = None,
    *,
    top_n: int = DEFAULT_TOP_N,
    peak_hours: int = 3,
) -> dict:
    """The ``window.RESIROUTE_ISTANBUL`` object.

    ``report`` is ``MeasuredValidationReport.to_dict()``. ``ranked_probabilities`` lists the
    modelled links in rank order with their probability (see :func:`link_probabilities`); without
    it only the top ``k`` links named in the report carry a rank and no probability is shown.
    """
    report = json.loads(json.dumps(report))       # plain JSON types (tuples become lists)
    a = report["A_model"]
    labels = report.get("labels", {})
    ranked, prob_source = _ranked(report, ranked_probabilities)

    report_points = {p["id"]: p for p in a.get("points", [])}
    missed = {m["id"]: m for m in a.get("missed", [])}
    near = [c for p in report_points.values() for c in p.get("candidates", [])]
    underpasses = [lid for lid, lk in network.links.items()
                   if lk.hydro is not None and lk.hydro.kind == "underpass"]
    rows = _link_rows(network, ranked, [*near, *underpasses], top_n)

    points = []
    for fp in flooded:
        rp = report_points.get(fp.point_id)
        row = {
            "id": fp.point_id, "name": fp.name, "kind": fp.kind,
            "lon": round(fp.lon, 6), "lat": round(fp.lat, 6),
            "reported_at": fp.reported_at.isoformat(), "publisher": fp.publisher,
            "source_url": fp.source_url, "archive_url": fp.archive_url,
            "location_precision_m": fp.location_precision_m,
        }
        if rp is None:
            row["status"] = "excluded"
        else:
            row |= {"status": "hit" if rp["hit"] else "miss", "first_rank": rp["first_rank"],
                    "candidates": rp["candidates"]}
            row |= {k: rp[k] for k in ("snap_radius_m", "nearest_rank") if k in rp}
            if fp.point_id in missed:
                m = missed[fp.point_id]
                row |= {"reason_code": m["reason_code"], "reason": m["reason"],
                        "reason_tr": m["reason_tr"]}
        points.append(row)

    zones = a.get("rainfall_by_zone", {})
    gauges = []
    for s in stations:
        z = zones.get(s.station_id, {})
        gauges.append({
            "id": s.station_id, "name": s.name, "district": s.district,
            "lon": round(s.lon, 6), "lat": round(s.lat, 6), "total_mm": s.total_mm,
            "peak_mm": z.get("peak_mm"), "peak_share": z.get("peak_share"),
            "peak_rule": z.get("peak_rule"), "zone": z.get("zone"),
            "provenance": s.provenance, "source_url": s.source_url,
        })

    b0 = report["baseline"].get("B0_random", {})
    b1 = report["baseline"].get("B1_underpass_rain", {})
    recall_rows = []
    for key, val in report["recall_at_k"].items():
        recall_rows.append({"cut": "k", "value": key, "k": int(key), "model": val,
                            "b0": b0.get("recall_at_k", {}).get(key),
                            "b1": b1.get("recall_at_k", {}).get(key)})
    for key, val in report["recall_at_share"].items():
        recall_rows.append({"cut": "share", "value": key, "k": val["k"], "model": val["recall"],
                            "b0": b0.get("recall_at_share", {}).get(key),
                            "b1": b1.get("recall_at_share", {}).get(key, {}).get("recall")})

    b = report.get("B_decision", {})
    test_b = _scalars(b)
    if b.get("status") == "ok":
        test_b["moves"] = list(b.get("moves", []))
        # Crews read places, not OSM node ids (the raw ids stay in "moves").
        test_b["moves_named"] = [move_names(network, m) for m in test_b["moves"]]

    network_label = labels.get("network", network.provenance.value)
    link_label = combine(Provenance.SIMULATED, Provenance(network_label)).value
    gauge_labels = sorted({s.provenance for s in stations}) or ["measured"]
    peak_labels = sorted({PEAK_RULE_LABELS.get(g["peak_rule"], "simulated") for g in gauges})

    coords = [(r[5][i], r[5][i + 1]) for r in rows for i in range(0, len(r[5]), 2)]
    coords += [(p["lon"], p["lat"]) for p in points] + [(g["lon"], g["lat"]) for g in gauges]
    bounds = ([min(c[0] for c in coords), min(c[1] for c in coords),
               max(c[0] for c in coords), max(c[1] for c in coords)] if coords
              else list(network.bounds()))

    return {
        "schema": SCHEMA_VERSION,
        "generator": "resiroute.static_istanbul",
        "version": __version__,
        "dataset": labels.get("dataset", DATASET),
        "event_window": labels.get("event_window"),
        "forecast_cutoff": labels.get("forecast_cutoff"),
        "preregistration_sha256": report.get("preregistration_sha256", ""),
        "data_label": {"en": labels.get("data", ""), "tr": labels.get("data_tr", "")},
        "layers": {
            "network": network_label,
            "links": link_label,
            "flooded_points": "reported",
            "gauges": "/".join(gauge_labels),
            "peak_share": "/".join(peak_labels) or "simulated",
            "teams": "synthetic",
            "forecast": "simulated",
        },
        "bounds": bounds,
        "summary": {
            "scenario": a.get("scenario"),
            "observed_points": a.get("observed_points"),
            "modelled_links": a.get("modelled_links", len(ranked)),
            "primary_k": a.get("primary_k"),
            "k": [int(k) for k in report["recall_at_k"]],
            "peak_hours": peak_hours,
        },
        "links": {
            "fields": list(LINK_FIELDS),
            "probabilities": prob_source,
            "total_modelled": a.get("modelled_links", len(ranked)),
            "top_n": top_n,
            "shown": len(rows),
            "rows": rows,
        },
        "points": points,
        "gauges": gauges,
        "recall": {"rows": recall_rows, "ci95": report.get("ci95", []),
                   "primary_k": a.get("primary_k")},
        "sensitivity": {k: v.get("recall_at_k0") for k, v in a.get("sensitivity", {}).items()},
        "tests": {
            "B": test_b,
            "C": _scalars(report.get("C_dem_correction", {})),
            "D": _scalars(report.get("D_sensitivity", {})),
            "E": _scalars(report.get("E_transfer", {})),
        },
        "notes": list(a.get("notes", [])),
    }


_SYNTHETIC_STATION = re.compile(r"^112 ekip noktası \(sentetik\)\s*[—–-]\s*")
_OSM_REF = re.compile(r"\s*\(osm:[a-z]+/\d+\)")


def _station_label(name: str, lang: str) -> str:
    """``112 ekip noktası (sentetik) — X`` as plain TR or EN text, without OSM ids."""
    m = _SYNTHETIC_STATION.match(name)
    if not m:
        return _OSM_REF.sub("", name)
    host = _OSM_REF.sub("", name[m.end():]).strip()
    if host in ("", "Hastane"):
        host = "adı OSM'de olmayan hastane" if lang == "tr" else "a hospital unnamed in OSM"
    return (f"sentetik 112 ekibi ({host})" if lang == "tr"
            else f"synthetic ambulance team ({host})")


def move_names(network: RoadNetwork, move: str) -> dict[str, str]:
    """``TEAM→NODE`` of a measured test-B move as TR and EN text: the team's station and the
    target junction (street names, landmark, district) instead of engine ids."""
    team_id, _, node = move.partition("→")
    team = network.teams.get(team_id)
    station = network.stations.get(team.station_id) if team else None
    out = {}
    for lang in ("tr", "en"):
        if station is not None:
            origin = _station_label(station.name, lang)
        elif team is not None and team.node in network.nodes:
            origin = node_text(node_place(network, team.node, lang), lang)
        else:
            origin = "ekip" if lang == "tr" else "team"
        target = (node_text(node_place(network, node, lang), lang) if node in network.nodes
                  else ("bilinmeyen kavşak" if lang == "tr" else "unknown junction"))
        out[lang] = f"{origin} → {target}"
    return out


def _to_js(payload: Mapping) -> str:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return ("/* Generated by `python -m resiroute.static_istanbul`. Do not edit by hand. */\n"
            f"window.RESIROUTE_ISTANBUL={body};\n")


def build_istanbul_js(
    report: Mapping,
    network: RoadNetwork,
    flooded: Sequence[FloodedPoint],
    stations: Sequence[RainStation],
    ranked_probabilities: Mapping[str, float] | Sequence[tuple[str, float]] | None = None,
    *,
    top_n: int = DEFAULT_TOP_N,
    peak_hours: int = 3,
    max_bytes: int = MAX_BYTES,
) -> str:
    """JavaScript source of ``istanbul.js``, at most ``max_bytes`` UTF-8 bytes.

    If the file would be larger, fewer top-ranked links are kept (underpasses and links near
    flooded points always stay); ``ValueError`` if even that does not fit.
    """
    n = top_n
    while True:
        payload = build_istanbul_payload(report, network, flooded, stations, ranked_probabilities,
                                         top_n=n, peak_hours=peak_hours)
        text = _to_js(payload)
        size = len(text.encode("utf-8"))
        if size <= max_bytes:
            return text
        k0 = int(payload["summary"]["primary_k"] or 0)
        if n <= k0:
            raise ValueError(f"istanbul.js would be {size} bytes (limit {max_bytes}) even with "
                             f"only the top {n} links")
        n = max(k0, n // 2)


# --------------------------------------------------------------------------------- CLI
def _read_network(path: Path) -> RoadNetwork:
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return RoadNetwork.from_dict(json.loads(raw))


def add_place_names(path: Path, network: RoadNetwork) -> Path:
    """Add place names for test B's moves to an existing ``istanbul.js``, nothing else.

    The frozen file's ranking and numbers stay as produced by the frozen code; recomputing them
    with later code would be post-hoc. Only ``tests.B.moves_named`` is (re)written from the
    network, which the freeze fingerprints.
    """
    text = path.read_text(encoding="utf-8")
    head, sep, body = text.partition("window.RESIROUTE_ISTANBUL=")
    if not sep:
        raise SchemaError(f"{path}: not an istanbul.js file")
    payload = json.loads(body.strip().rstrip(";"))
    test_b = payload.get("tests", {}).get("B", {})
    if test_b.get("moves"):
        test_b["moves_named"] = [move_names(network, m) for m in test_b["moves"]]
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(_to_js(payload))
    return path


def write_istanbul_js(argv: Sequence[str] | None = None) -> Path:
    args = build_parser().parse_args(argv)
    d: Path = args.data_dir
    prereg_bytes = (d / "preregistration.json").read_bytes()
    prereg = json.loads(prereg_bytes)
    if canonical_json(prereg) != prereg_bytes:
        raise SchemaError("preregistration.json is not in canonical form")
    if prereg.get("dataset") != args.dataset:
        raise SchemaError(f"preregistration dataset {prereg.get('dataset')!r} != "
                          f"{args.dataset!r}")
    if args.network is not None:
        network = _read_network(args.network)
    else:
        from resiroute.network.datasets import load_dataset  # contract C2

        network = load_dataset(args.dataset)
    if args.names_only:
        return add_place_names(args.out / FILE_NAME, network)
    # Same freeze checks as the validation itself (network fingerprint, input files).
    check_frozen(prereg, network, d, args.draft)
    flooded = load_flooded_points(d / "flooded_points.geojson")
    stations = load_rain_stations(d / "rain_stations.csv")
    profile = load_hourly(d / "rain_profile_hourly.csv")
    peak_path = d / PEAK_FILE
    peak_measured = load_peak_measured(peak_path) if peak_path.exists() else None
    if args.report is not None:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if report.get("preregistration_sha256") != preregistration_sha256(prereg):
            raise SchemaError(f"{args.report}: preregistration SHA-256 does not match")
        fp = report.get("labels", {}).get("network_fingerprint")
        if fp and fp != network_fingerprint(network):
            raise SchemaError(f"{args.report}: computed on a different network")
    else:
        fc_path = d / "forecast_day1_hourly.csv"
        forecast = load_hourly(fc_path) if fc_path.exists() else None
        report = run_validation_measured(network, flooded, stations, profile, forecast,
                                         prereg, peak_measured).to_dict()
    probs = link_probabilities(network, stations, profile, prereg, peak_measured)
    text = build_istanbul_js(report, network, flooded, stations, probs, top_n=args.top_n,
                             peak_hours=int(prereg["peak_hours"]))
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / FILE_NAME
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m resiroute.static_istanbul",
                                description="Write web/demo/istanbul.js for the dashboard.")
    p.add_argument("--dataset", default=DATASET)
    p.add_argument("--data-dir", type=Path, default=DATA_DIR)
    p.add_argument("--network", type=Path, default=None,
                   help="network JSON (optionally .gz); default: load_dataset(--dataset)")
    p.add_argument("--report", type=Path, default=None,
                   help="existing <dataset>.json from the measured validation (skips the rerun)")
    p.add_argument("--top-n", type=int, default=DEFAULT_TOP_N,
                   help=f"top-ranked links to draw (default {DEFAULT_TOP_N})")
    p.add_argument("--out", type=Path, default=WEB_DEMO_DIR, help="output directory")
    p.add_argument("--draft", action="store_true", help="allow an unfrozen preregistration")
    p.add_argument("--names-only", action="store_true",
                   help="only add test B place names to the existing istanbul.js in --out")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    try:
        path = write_istanbul_js(argv)
    except (OSError, SchemaError, ImportError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Measured Istanbul case written to {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


__all__ = ["MAX_BYTES", "add_place_names", "build_istanbul_js", "build_istanbul_payload", "link_probabilities",
           "main", "write_istanbul_js"]

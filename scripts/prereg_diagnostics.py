"""Plausibility diagnostics for candidate preregistration configurations (no flooded points).

Prints, for one or more configurations, the block that the measured validation reports as
``A_model.diagnostics``: links with ``P_exceed > 0`` and ``>= 0.5`` by link kind, the kind
composition of the model's and B1's top share of links and the overlap of the two sets. The lead
uses it to choose and justify the primary configuration BEFORE the freeze, so it must never see
the outcome data: ``flooded_points.geojson`` is not read, and any attempt to open it in this
process raises (the guard is checked again at exit).

A configuration is ``name:key=value,key=value`` with dotted preregistration keys; values are JSON
(strings may be bare). The network, gauges and profile are loaded once and the zoned network is
shared by all configurations.

Usage::

    python scripts/prereg_diagnostics.py --standard
    python scripts/prereg_diagnostics.py \\
        --config "half:rainfall.peak_rule=fixed_share,rainfall.peak_share=0.5"
"""

from __future__ import annotations

import argparse
import builtins
import copy
import io
import json
import os
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

FORBIDDEN = "flooded_points.geojson"

STANDARD = (
    "a-current:",
    "b-fixed0.5:rainfall.peak_rule=fixed_share,rainfall.peak_share=0.5",
    "c-fixed0.3:rainfall.peak_rule=fixed_share,rainfall.peak_share=0.3",
    "c-fixed0.7:rainfall.peak_rule=fixed_share,rainfall.peak_share=0.7",
    "d-pump_failure:scenario.drainage=pump_failure",
    "e-fixed0.5+pump_failure:rainfall.peak_rule=fixed_share,rainfall.peak_share=0.5,"
    "scenario.drainage=pump_failure",
)


# --------------------------------------------------------------------------------- outcome guard
class OutcomeDataAccess(RuntimeError):
    """Something tried to open the flooded points."""


_attempts: list[str] = []


def _is_forbidden(path: object) -> bool:
    try:
        return Path(os.fsdecode(path)).name == FORBIDDEN  # type: ignore[arg-type]
    except TypeError:
        return False  # file descriptors


def _guarded(fn: Callable) -> Callable:
    def wrapper(file, *args, **kwargs):
        if _is_forbidden(file):
            _attempts.append(str(file))
            raise OutcomeDataAccess(f"refused to open {file}: diagnostics must not read the "
                                    "flooded points")
        return fn(file, *args, **kwargs)

    wrapper.__wrapped__ = fn  # type: ignore[attr-defined]
    return wrapper


def install_guard() -> None:
    """Make every open of ``flooded_points.geojson`` in this process raise."""
    if getattr(io.open, "__wrapped__", None) is None:
        guarded = _guarded(io.open)
        io.open = guarded  # type: ignore[assignment]
        builtins.open = guarded  # type: ignore[assignment]
    if getattr(os.open, "__wrapped__", None) is None:
        os.open = _guarded(os.open)  # type: ignore[assignment]


def assert_not_opened() -> None:
    if _attempts:
        raise OutcomeDataAccess(f"flooded points were requested: {_attempts}")


# --------------------------------------------------------------------------------- configurations
def parse_config(text: str) -> tuple[str, dict[str, object]]:
    name, _, body = text.partition(":")
    if not name:
        raise ValueError(f"configuration {text!r} has no name")
    changes: dict[str, object] = {}
    for item in filter(None, (p.strip() for p in body.split(","))):
        key, sep, raw = item.partition("=")
        if not sep:
            raise ValueError(f"{name}: {item!r} is not key=value")
        try:
            changes[key.strip()] = json.loads(raw)
        except json.JSONDecodeError:
            changes[key.strip()] = raw.strip()
    return name, changes


def apply_changes(prereg: dict, changes: dict[str, object]) -> dict:
    out = copy.deepcopy(prereg)
    for key, value in changes.items():
        node = out
        *parents, leaf = key.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return out


def run(configs: Sequence[str], data_dir: Path, network_path: Path | None, dataset: str,
        out=sys.stdout) -> list[dict]:
    install_guard()
    # Imported after the guard so nothing in the package can read the points unnoticed.
    from resiroute.validation.measured import (
        PEAK_FILE,
        diagnostics_markdown,
        plausibility_diagnostics,
        ranked_probabilities,
        scenario_for,
        validate_preregistration,
        zone_peaks,
    )
    from resiroute.validation.metrics import baseline_underpass_rain_ranking
    from resiroute.validation.observed import (
        gauge_zones,
        load_hourly,
        load_peak_measured,
        load_rain_stations,
        thiessen_zones,
        zone_rainfall,
    )

    t0 = time.perf_counter()
    prereg = json.loads((data_dir / "preregistration.json").read_text(encoding="utf-8"))
    if network_path is not None:
        from resiroute.validation.measured import _load_network

        network = _load_network(network_path)
    else:
        from resiroute.network.datasets import load_dataset

        network = load_dataset(dataset)
    stations = load_rain_stations(data_dir / "rain_stations.csv")
    profile = load_hourly(data_dir / "rain_profile_hourly.csv")
    peak_path = data_dir / PEAK_FILE
    measured = load_peak_measured(peak_path) if peak_path.exists() else None
    zoned = thiessen_zones(network, stations)
    zones = gauge_zones(stations)
    print(f"Loaded {len(network.links)} links, {len(stations)} gauges "
          f"({time.perf_counter() - t0:.1f} s). Flooded points: not read.", file=out)

    results = []
    for text in configs:
        name, changes = parse_config(text)
        t = time.perf_counter()
        p = apply_changes(prereg, changes)
        validate_preregistration(p)
        peak = zone_peaks(p, stations, profile, measured)
        rain = zone_rainfall(peak.peak_mm, zones)
        ranked_p = ranked_probabilities(zoned, scenario_for(p), rain, True, p)
        b1 = baseline_underpass_rain_ranking(zoned, rain, [lid for lid, _ in ranked_p])
        diag = plausibility_diagnostics(zoned, ranked_p, b1, p["hypothesis_test"]["share"])
        peaks = list(peak.peak_mm.values())
        rules = sorted(set(peak.rule.values()))
        print("", f"## {name}", "", f"Changes: {json.dumps(changes, sort_keys=True) or '{}'}; "
              f"scenario `{scenario_for(p).scenario_id}`; peak rule(s) {', '.join(rules)}; "
              f"gauge peak {min(peaks):.1f} / {statistics.median(peaks):.1f} / {max(peaks):.1f} mm "
              f"(min / median / max); {time.perf_counter() - t:.1f} s.", "",
              *diagnostics_markdown(diag), sep="\n", file=out)
        results.append({"name": name, "changes": changes, "diagnostics": diag})
    assert_not_opened()
    return results


def build_parser() -> argparse.ArgumentParser:
    from resiroute.validation.measured import DATA_DIR, DATASET

    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--data-dir", type=Path, default=DATA_DIR)
    p.add_argument("--dataset", default=DATASET)
    p.add_argument("--network", type=Path, default=None,
                   help="network JSON (optionally .gz); default: load_dataset(--dataset)")
    p.add_argument("--config", action="append", default=[],
                   help="name:key=value,... (dotted preregistration keys); repeatable")
    p.add_argument("--standard", action="store_true",
                   help="the lead's configurations a-e (current, fixed shares 0.3/0.5/0.7, pump "
                        "failure, fixed 0.5 with pump failure)")
    p.add_argument("--json", type=Path, default=None, help="also write the results as JSON")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    install_guard()
    args = build_parser().parse_args(argv)
    configs = [*(STANDARD if args.standard else ()), *args.config] or ["current:"]
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        results = run(configs, args.data_dir, args.network, args.dataset)
    except (OSError, ValueError, KeyError) as exc:  # SchemaError is a ValueError
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        args.json.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

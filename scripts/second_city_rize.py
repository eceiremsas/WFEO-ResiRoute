"""Second-city transfer test: Rize, Türkiye (smoke test, not a validation).

Question: can the unchanged ResiRoute engine be pointed at a second city with nothing but a place
name, and how long does that take? The script

1. downloads the drivable OpenStreetMap network of Rize's central district with the package's
   own importer (``resiroute.network.osm.load_osm_network``, needs ``pip install 'resiroute[osm]'``
   and internet access; the request sends only the place name to Nominatim and Overpass);
2. runs one design storm (50-year, 180-minute, wet soil, pumps working) through the unchanged
   flood plug-in (400 Monte Carlo draws, seed 2027);
3. computes the status of every link for all eight vehicle classes; and
4. writes ``docs/validation/second-city-rize.json`` and ``.md`` with the counts and wall-clock time
   of each step.

What it is not: there is no Rize rainfall calibration (the IDF curve is the package's illustrative
default), no DEM (so no sags or torrent roads; streets and OSM underpasses with class defaults
only), and no facility, population or ambulance data, so coverage and team moves are not computed.
The counts show that the chain runs on a new city; they are not a flood map of Rize.

Usage::

    python scripts/second_city_rize.py [--place "Merkez, Rize, Türkiye"]
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from resiroute.core.vehicles import VEHICLE_CLASSES  # noqa: E402
from resiroute.engine.passability import assess_passability  # noqa: E402
from resiroute.flood.scenarios import UNIFORM, FloodScenario  # noqa: E402
from resiroute.hazards.flood import FloodPlugin  # noqa: E402
from resiroute.network.osm import load_osm_network  # noqa: E402

OUT = ROOT / "docs" / "validation"
DEFAULT_PLACE = "Merkez, Rize, Türkiye"


def run(place: str) -> dict:
    import osmnx

    timings: dict[str, float] = {}
    t0 = time.perf_counter()
    network = load_osm_network(place, district_of=lambda lat, lon: "Rize Merkez")
    timings["osm_import_s"] = time.perf_counter() - t0

    links = list(network.links.values())
    kinds: dict[str, int] = {}
    for link in links:
        kinds[link.hydro.kind] = kinds.get(link.hydro.kind, 0) + 1

    scenario = FloodScenario(50, 180, UNIFORM, drainage="working", soil="wet")
    now = datetime.now(UTC)
    t1 = time.perf_counter()
    # A fresh input timestamp, as in the measured test: without one the engine treats the flood
    # data as stale and, by design, marks every link "likely closed".
    assessment = FloodPlugin(scenario, observed_at=now - timedelta(minutes=10)).assess(network, now)
    timings["flood_monte_carlo_s"] = time.perf_counter() - t1

    t2 = time.perf_counter()
    result = assess_passability(network, [assessment], now)
    timings["passability_8_classes_s"] = time.perf_counter() - t2
    timings["total_s"] = time.perf_counter() - t0

    per_class = {v: result.counts(v) for v in VEHICLE_CLASSES}
    return {
        "test": "second-city transfer smoke test (not a validation)",
        "place": place,
        "run_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "network": {"nodes": len(network.nodes), "links": len(links),
                    "links_by_hydro_class": dict(sorted(kinds.items())),
                    "source": "OpenStreetMap via OSMnx (drivable network, simplified)",
                    "attribution": network.attribution},
        "scenario": scenario.to_dict(),
        "idf": "package default: illustrative coefficients, not fitted to Rize (or Istanbul) data",
        "monte_carlo_draws": assessment.flood.depth_m.shape[1],
        "status_counts_per_vehicle_class": per_class,
        "timings_s": {k: round(v, 2) for k, v in timings.items()},
        "environment": {"python": platform.python_version(), "osmnx": osmnx.__version__,
                        "machine": platform.machine(), "system": platform.system()},
        "not_done": ["rainfall calibration for Rize (illustrative IDF)",
                     "DEM sags and torrent roads (no DEM step in the OSMnx importer)",
                     "underpass, drainage and pump inventory (class defaults)",
                     "facilities, population and ambulance stations, so no coverage or moves"],
        "code_changes_needed": "none: the unchanged package ran on the new city",
    }


def to_markdown(r: dict) -> str:
    t = r["timings_s"]
    rows = "\n".join(
        f"| {v} | {c.get('closed', 0)} | {c.get('likely_closed', 0)} | "
        f"{c.get('no_known_obstruction', 0)} |"
        for v, c in r["status_counts_per_vehicle_class"].items())
    kinds = ", ".join(f"{k} {n}" for k, n in r["network"]["links_by_hydro_class"].items())
    not_done = "\n".join(f"- {x}" for x in r["not_done"])
    return f"""# Second-city transfer test: Rize (smoke test, not a validation)

Produced by `python scripts/second_city_rize.py` on {r['run_at_utc']}. Raw output:
[second-city-rize.json](second-city-rize.json).

**Question.** Can the unchanged engine be pointed at a second city with only a place name, and how
long does it take? **Answer.** Yes; no code was changed. On one laptop the whole chain took
**{t['total_s']} s**: OSM import {t['osm_import_s']} s, flood Monte Carlo
({r['monte_carlo_draws']} draws) {t['flood_monte_carlo_s']} s, status for eight vehicle classes
{t['passability_8_classes_s']} s (hardware- and network-dependent).

**Network.** {r['place']}: {r['network']['nodes']:,} nodes, {r['network']['links']:,} links
({kinds}). {r['network']['attribution']}.

**Storm.** {r['scenario']['return_period_years']}-year, {r['scenario']['duration_min']}-minute
design storm ({r['scenario']['design_depth_mm']} mm), spatially uniform, pumps working, wet soil
({r['scenario']['id']}), with the package's illustrative rainfall curve. The depths are simulated
with class-default drainage and no DEM, so the counts below show that the chain runs; **they are
not a flood map of Rize.** Without a DEM no street is a sag, so only the OSM underpasses collect
water; on them the classes already part ways (the 4x2 ambulance is "closed" where a large SUV is
"likely closed").

| Vehicle class | Closed | Likely closed | No known obstruction |
|---|---:|---:|---:|
{rows}

**Not done in this test** (each is set-up work of the transfer, FEASIBILITY §7):

{not_done}
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--place", default=DEFAULT_PLACE)
    ap.add_argument("--markdown-only", action="store_true",
                    help="rewrite the .md from the existing .json without downloading")
    args = ap.parse_args(argv)
    if args.markdown_only:
        r = json.loads((OUT / "second-city-rize.json").read_text(encoding="utf-8"))
        (OUT / "second-city-rize.md").write_text(to_markdown(r), encoding="utf-8")
        return 0
    r = run(args.place)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "second-city-rize.json").write_text(
        json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "second-city-rize.md").write_text(to_markdown(r), encoding="utf-8")
    print(json.dumps({"timings_s": r["timings_s"], "network": r["network"]["links"],
                      "counts": r["status_counts_per_vehicle_class"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

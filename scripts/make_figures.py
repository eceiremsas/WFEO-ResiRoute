"""Figures of the written submission (docs/submission/TECHNICAL_DESIGN.md, figures 1, 2, 3, 6).

Usage (from the repository root, with the package and matplotlib installed, e.g.
``pip install -e .[figures]``)::

    PYTHONPATH=src python scripts/make_figures.py            # all four figures
    PYTHONPATH=src python scripts/make_figures.py depth      # only the ones named

Writes PNG files to ``docs/submission/figures/`` at 300 dpi (about 2,000-2,400 px wide):

* ``istanbul-flooded-points.png`` (figure 1): the 30 AKOM gauges sized by their 13-15 October
  2026 totals, the six reported flood points, the box of the modelled network, drawn over the
  network's own OpenStreetMap links. Data: ``src/resiroute/data/istanbul`` (read as plain files;
  no model is run on the flooded points).
* ``depth-ladder.png`` (figure 2): one illustrative water line at 0.34 m (not a model output)
  against the governing still-water depth of five vehicle classes, read from
  ``resiroute.core.vehicles``.
* ``decision-chain.png`` (figure 3): the decision chain, a diagram with no data.
* ``coverage-before-after.png`` (figure 6): the live demonstration run (synthetic): facilities
  reached by an ambulance within 8 minutes before, during and after the proposed moves, the
  coverage values the engine computes, and the four district labels.

Deterministic: the demonstration run is seeded by the engine, no dates are written into the
images, and the fonts are matplotlib's bundled DejaVu Sans. The dashboard screenshots
(figures 4 and 5) come from ``scripts/screenshot_figures.py``.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "submission" / "figures"
IST = ROOT / "src" / "resiroute" / "data" / "istanbul"
DPI = 300

# Okabe-Ito palette (colour-blind safe), used the same way in every figure.
BLUE = "#0072B2"        # reached / passable / measured
ORANGE = "#E69F00"      # likely closed
VERMILION = "#D55E00"   # not reached / closed
SKY = "#56B4E9"         # water
GREEN = "#009E73"       # approval
GREY = "#8C8C8C"
DARK = "#1F2A36"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.edgecolor": "#555555",
    "savefig.dpi": DPI,
    "savefig.facecolor": "white",
    "svg.hashsalt": "resiroute",
})
PNG_META = {"Software": None}


def _save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    fig.savefig(path, bbox_inches="tight", pad_inches=0.08, metadata=PNG_META)
    plt.close(fig)
    print(f"wrote {path.relative_to(ROOT)}")


def _note(fig: plt.Figure, text: str) -> None:
    fig.text(0.995, 0.005, text, ha="right", va="bottom", fontsize=7, color="#444444",
             style="italic")


# --------------------------------------------------------------------------------- figure 1
WATER_LABELS = {  # orientation only: approximate label positions over water (lon, lat)
    "Black Sea": (29.10, 41.33),
    "Sea of Marmara": (28.75, 40.925),
    "Bosphorus": (29.10, 41.13),
}


def istanbul_map() -> None:
    """Figure 1: gauges, reported flood points and the network box over the OSM links."""
    segments = []
    for part in sorted(IST.glob("network-*.json.gz")):
        with gzip.open(part, "rt", encoding="utf-8") as fh:
            for link in json.load(fh)["links"]:
                segments.append([(lon, lat) for lat, lon in link["geometry"]])
    with (IST / "rain_stations.csv").open(encoding="utf-8") as fh:
        gauges = list(csv.DictReader(fh))
    with (IST / "flooded_points.geojson").open(encoding="utf-8") as fh:
        points = json.load(fh)["features"]
    with (IST / "metadata.json").open(encoding="utf-8") as fh:
        west, south, east, north = json.load(fh)["bbox"]

    fig, ax = plt.subplots(figsize=(8.0, 4.6))
    ax.add_collection(LineCollection(segments, colors="#BDBDBD", linewidths=0.2, zorder=1))
    ax.add_patch(Rectangle((west, south), east - west, north - south, fill=False,
                           edgecolor=DARK, linewidth=1.0, linestyle=(0, (4, 3)), zorder=2))
    ax.text(west + 0.01, south + 0.01,
            f"Modelled network: {len(segments):,} OSM road links\n"
            f"lon {west:.2f}–{east:.2f} E, lat {south:.2f}–{north:.2f} N",
            ha="left", va="bottom", fontsize=7.5, color=DARK, zorder=6,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 2})

    totals = [float(g["total_mm"]) for g in gauges]
    size = lambda mm: (mm / 10.0) ** 2 * 0.9  # noqa: E731 (marker area proportional to mm²)
    ax.scatter([float(g["lon"]) for g in gauges], [float(g["lat"]) for g in gauges],
               s=[size(t) for t in totals], facecolor=SKY, edgecolor=BLUE, linewidth=0.6,
               alpha=0.55, zorder=3)
    lo = min(gauges, key=lambda g: float(g["total_mm"]))
    hi = max(gauges, key=lambda g: float(g["total_mm"]))
    for g, xy in ((lo, (29.10, 40.90)), (hi, (29.22, 41.15))):
        ax.annotate(f"{g['name']} {float(g['total_mm']):.1f} mm",
                    (float(g["lon"]), float(g["lat"])), xytext=xy, ha="left", fontsize=7.5, color=BLUE, zorder=6,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1},
                    arrowprops={"arrowstyle": "-", "color": BLUE, "lw": 0.6})

    marker = {"underpass": ("v", VERMILION), "street": ("s", ORANGE)}
    label_at = {"IST01": (29.07, 40.99), "IST02": (28.90, 40.95), "IST03": (28.70, 41.17),
                "IST04": (28.76, 41.22), "IST05": (29.05, 41.305), "IST07": (29.20, 41.00)}
    for f in points:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        m, c = marker[p["kind"]]
        ax.scatter([lon], [lat], marker=m, s=60, facecolor=c, edgecolor="black", linewidth=0.7,
                   zorder=5)
        tx, ty = label_at[p["id"]]
        label = p["id"]
        va = "baseline"
        if p["id"] == "IST05":
            label += "\nDereboyu Cd.: a pedestrian\ndied here (reported)"
            va = "top"  # keep the three lines inside the network box
        ax.annotate(label, (lon, lat), xytext=(tx, ty), ha="left" if tx >= lon else "right",
                    va=va, fontsize=7.5, fontweight="bold",
                    color=DARK, zorder=6,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1},
                    arrowprops={"arrowstyle": "-", "color": DARK, "lw": 0.6})

    handles = [
        Line2D([], [], marker="o", ls="", markersize=math.sqrt(size(mm)), markerfacecolor=SKY,
               markeredgecolor=BLUE, alpha=0.7, label=f"{mm} mm")
        for mm in (100, 200)
    ] + [
        Line2D([], [], marker="v", ls="", markersize=8, markerfacecolor=VERMILION,
               markeredgecolor="black", label="Reported flooded underpass"),
        Line2D([], [], marker="s", ls="", markersize=7, markerfacecolor=ORANGE,
               markeredgecolor="black", label="Reported flooded street"),
    ]
    leg = ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0),
                    fontsize=7.5, frameon=True,
                    title=f"AKOM gauge totals ({len(gauges)} gauges,\n"
                          f"{min(totals):.1f}–{max(totals):.1f} mm)",
                    title_fontsize=7.5, labelspacing=1.3, borderpad=0.9)
    leg.get_frame().set_edgecolor("#BBBBBB")

    for name, (x, y) in WATER_LABELS.items():
        ax.text(x, y, name, ha="center", va="center", fontsize=8, color=BLUE, style="italic",
                alpha=0.8, zorder=2)

    mid = math.radians((south + north) / 2)
    ax.set_aspect(1 / math.cos(mid))
    lons = [float(g["lon"]) for g in gauges] + [west, east]
    lats = [float(g["lat"]) for g in gauges] + [south, north]
    ax.set_xlim(min(lons) - 0.04, max(lons) + 0.04)
    ax.set_ylim(min(lats) - 0.04, max(lats) + 0.04)
    ax.set_xlabel("Longitude (° E)")
    ax.set_ylabel("Latitude (° N)")
    ax.set_title("Istanbul, 13–15 October 2026: rainfall and reported flood points")
    ax.tick_params(labelsize=7.5)
    fig.text(0.01, -0.01,
             "Measured: rain totals (AKOM via AA), 13 Oct 00:00–15 Oct 07:30 TRT; some gauge "
             "positions approximate (district label points).\nReported: flood points (news, "
             "archived). Roads © OpenStreetMap contributors (ODbL), state of 12 Oct 2026.",
             ha="left", va="top", fontsize=7, color="#444444", style="italic")
    _save(fig, "istanbul-flooded-points.png")


# --------------------------------------------------------------------------------- figure 2
LADDER = (  # (vehicle key, label, basis of the limit)
    ("ambulance_2x4", "4x2 ambulance", "Ford Transit manual;\nSprinter 4x2: 0.50 m\n(a fleet parameter)"),
    ("car", "Car", "ARR stability\n(Shand et al. 2011)"),
    ("large_suv", "Large SUV", "ARR stability\n(Shand et al. 2011)"),
    ("ambulance_4x4", "4x4 ambulance", "manufacturer figure\n(Sprinter 4x4, 2013;\nsecondary copy)"),
    ("fire_high_water", "Fire / high-water", "assumption\n(fleet not confirmed)"),
)
WATER_M = 0.34


def depth_ladder() -> None:
    """Figure 2: one water line against the governing still-water depth of five classes."""
    from resiroute.core.vehicles import VEHICLE_CLASSES

    fig, ax = plt.subplots(figsize=(8.0, 4.4))
    top = 0.9
    ax.axhspan(0, WATER_M, color=SKY, alpha=0.25, zorder=0, lw=0)
    ax.axhline(WATER_M, color=BLUE, lw=1.6, zorder=3)
    ax.text(-0.55, WATER_M + 0.012, f"illustrative water line {WATER_M:.2f} m", color=BLUE,
            ha="left", va="bottom", fontsize=9, fontweight="bold")
    for i, (key, label, basis) in enumerate(LADDER):
        depth = VEHICLE_CLASSES[key].still_depth_m
        closed = depth < WATER_M
        colour = VERMILION if closed else BLUE
        ax.bar(i, depth, width=0.56, color="white", edgecolor=colour, linewidth=1.6,
               hatch="////" if closed else None, zorder=2)
        ax.text(i, depth - 0.02 if closed else depth + 0.015, f"{depth:.2f} m", ha="center",
                va="top" if closed else "bottom", fontsize=9, fontweight="bold", color=DARK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
        verdict = "closed" if closed else "no known\nobstruction"
        ax.text(i, top - 0.03, verdict, ha="center", va="top", fontsize=9, fontweight="bold",
                color=colour,
                bbox={"facecolor": "white", "edgecolor": colour, "boxstyle": "round,pad=0.3"})
        ax.text(i, -0.03, label, ha="center", va="top", fontsize=9, fontweight="bold",
                color=DARK)
        ax.text(i, -0.135, basis, ha="center", va="top", fontsize=7, color="#555555")
    ax.set_xlim(-0.6, len(LADDER) - 0.4)
    ax.set_ylim(0, top)
    ax.set_xticks([])
    ax.set_ylabel("Still-water depth limit (m)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("One water line, five answers: the depth each vehicle class can pass")
    _note(fig, "Governing still-water limits from resiroute.core.vehicles (lower of wading and "
               "stability depth). Illustrative depth, not a model output.\nFlowing water closes "
               "roads at lower depths. ResiRoute never calls a road 'safe'.")
    fig.subplots_adjust(bottom=0.25)
    _save(fig, "depth-ladder.png")


# --------------------------------------------------------------------------------- figure 3
CHAIN = (
    ("Rain and\nroad data", "gauges, satellite\nrain, forecast; road\nnetwork, low points"),
    ("Flood\nscenario", "nearest pre-computed\nscenario, one step\nup if uncertain"),
    ("Chance of\nblockage", "per road and\nper vehicle class"),
    ("Who loses\n8-minute access", "dialysis, care homes,\nmaternity, schools,\nresidents"),
    ("Proposed moves\nand closures", "team moves, road\nclosures, corridors,\ndraft public alert"),
    ("Named officer\napproves or rejects", "nothing is sent\nwithout a name"),
    ("Approved outputs", "crews (SMS), drivers\n(Waze feed), alert\nauthority (CAP draft)"),
)


def decision_chain() -> None:
    """Figure 3: the decision chain in two rows, the approval step highlighted."""
    fig, ax = plt.subplots(figsize=(8.0, 4.3))
    ax.set_xlim(0, 8)
    ax.set_ylim(0, 4.3)
    ax.axis("off")
    w, h = 1.62, 1.35
    row1 = [(0.15 + i * 1.97, 2.65) for i in range(4)]
    row2 = [(0.15 + 1.97 * 3 - i * 1.97, 0.85) for i in range(3)]
    pos = row1 + row2
    for i, ((title, body), (x, y)) in enumerate(zip(CHAIN, pos, strict=True)):
        approve = i == 5
        face = GREEN if approve else "#F2F5F8"
        edge = GREEN if approve else "#7A8A99"
        tc = "white" if approve else DARK
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    facecolor=face, edgecolor=edge, linewidth=1.2))
        ax.text(x + 0.07, y + h - 0.06, str(i + 1), ha="left", va="top", fontsize=7,
                fontweight="bold", color=tc, alpha=0.8)
        ax.text(x + w / 2, y + h - 0.27, title, ha="center", va="top", fontsize=8.5,
                fontweight="bold", color=tc, linespacing=1.1)
        ax.text(x + w / 2, y + 0.1, body, ha="center", va="bottom", fontsize=7.3,
                color=tc, linespacing=1.15)
    arrow = {"arrowstyle": "-|>", "mutation_scale": 12, "color": DARK, "lw": 1.3}
    for a, b in zip(pos[:3], pos[1:4], strict=True):
        ax.add_patch(FancyArrowPatch((a[0] + w + 0.02, a[1] + h / 2),
                                     (b[0] - 0.02, b[1] + h / 2), **arrow))
    x4, y4 = pos[3]
    ax.add_patch(FancyArrowPatch((x4 + w / 2, y4 - 0.02), (pos[4][0] + w / 2, pos[4][1] + h + 0.02),
                                 **arrow))
    for a, b in zip(pos[4:6], pos[5:7], strict=True):
        ax.add_patch(FancyArrowPatch((a[0] - 0.02, a[1] + h / 2),
                                     (b[0] + w + 0.02, b[1] + h / 2), **arrow))
    ax.text(pos[5][0] + w / 2, pos[5][1] - 0.08, "rejected: nothing leaves the system",
            ha="center", va="top", fontsize=7, color=VERMILION, style="italic")
    ax.add_patch(FancyBboxPatch((0.15, 0.08), 7.7, 0.4, boxstyle="round,pad=0.02",
                                facecolor="white", edgecolor=DARK, linewidth=0.9,
                                linestyle=(0, (3, 2))))
    ax.text(4.0, 0.28, "Tamper-evident decision log: every proposal, approval and rejection, "
                       "each entry fingerprinting the one before",
            ha="center", va="center", fontsize=7.8, color=DARK)
    ax.text(0.15, 4.25, "The decision chain: the machine proposes, a named person decides",
            ha="left", va="top", fontsize=10, fontweight="bold", color=DARK)
    _save(fig, "decision-chain.png")


# --------------------------------------------------------------------------------- figure 6
def coverage_before_after() -> None:
    """Figure 6: the live demonstration run, before / during / after the proposed moves."""
    from resiroute.access.coverage import GraphCache, service_coverage
    from resiroute.demo_data import DEMO_SURGE
    from resiroute.dissemination.geojson import links_layer
    from resiroute.service import ResiRouteService

    svc = ResiRouteService()
    run = svc.run(svc.live_selection()["selected"])
    net = run.network
    plan = run.relocation["ambulance"]
    after = service_coverage(net, run.passability, "ambulance", positions=plan.positions_after,
                             surge=DEMO_SURGE,
                             cache=GraphCache(net, run.passability, options=run.options))
    if abs(after.coverage - plan.coverage_after) > 1e-9:
        raise RuntimeError("recomputed after-move coverage differs from the relocation plan")
    states = (
        ("Before the event (dry)", run.baseline["ambulance"].covered,
         run.baseline["ambulance"].coverage),
        ("During the storm", run.impacted["ambulance"].covered,
         run.impacted["ambulance"].coverage),
        (f"After {len(plan.moves)} proposed moves", after.covered, plan.coverage_after),
    )
    status = {f["properties"]["link_id"]: f["properties"]["status"]
              for f in links_layer(net, run.passability, "ambulance_2x4")["features"]}

    def segs(which):
        return [[(lon, lat) for lat, lon in net.links[lid].geometry]
                for lid in net.links if which(lid)]

    sums: dict[str, list[float]] = {}
    for link in net.links.values():
        c = sums.setdefault(link.district, [0.0, 0.0, 0.0])
        for lat, lon in link.geometry:
            c[0] += lon
            c[1] += lat
            c[2] += 1
    centres = {d: (c[0] / c[2], c[1] / c[2]) for d, c in sums.items()}

    fig = plt.figure(figsize=(8.0, 4.6))
    grid = fig.add_gridspec(2, 3, height_ratios=[3.0, 1.0], hspace=0.22, wspace=0.04,
                            top=0.86, bottom=0.19, left=0.1, right=0.98)
    for k, (title, covered, cov) in enumerate(states):
        ax = fig.add_subplot(grid[0, k])
        ax.add_collection(LineCollection(segs(lambda _lid: True), colors="#CFCFCF", lw=0.6))
        if k > 0:
            ax.add_collection(LineCollection(
                segs(lambda lid: status[lid] == "likely_closed"), colors=ORANGE, lw=1.1,
                linestyles=(0, (2, 1.2))))
            ax.add_collection(LineCollection(
                segs(lambda lid: status[lid] == "closed"), colors=VERMILION, lw=1.4))
        for fid, ok in covered.items():
            fac = net.facilities[fid]
            node = net.nodes[fac.node]
            small = fac.kind == "population"
            ax.scatter(node.lon, node.lat, s=9 if small else 26,
                       marker="o" if ok else "X", zorder=4, linewidth=0.4,
                       facecolor=BLUE if ok else VERMILION, edgecolor="white")
        positions = plan.positions_after if k == 2 else {
            t.team_id: t.node for t in net.teams.values() if t.service == "ambulance"}
        for node_id in positions.values():
            n = net.nodes[node_id]
            ax.scatter(n.lon, n.lat, marker="^", s=46, facecolor="black", edgecolor="white",
                       linewidth=0.6, zorder=5)
        if k == 2:
            for m in plan.moves:
                a, b = net.nodes[m.from_node], net.nodes[m.to_node]
                ax.add_patch(FancyArrowPatch((a.lon, a.lat), (b.lon, b.lat), zorder=6,
                                             arrowstyle="-|>", mutation_scale=9, color=GREEN,
                                             lw=1.4, connectionstyle="arc3,rad=0.15"))
        for dname, (dlon, dlat) in centres.items():
            ax.text(dlon, dlat, dname, ha="center", va="center", fontsize=7, color="#555555",
                    alpha=0.85, zorder=3, fontweight="bold")
        ax.set_aspect(1 / math.cos(math.radians(41.05)))
        ax.autoscale_view()
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=9)
        for s in ax.spines.values():
            s.set_edgecolor("#BBBBBB")
        ax.text(0.5, -0.04, f"{cov * 100:.1f} %", transform=ax.transAxes, ha="center",
                va="top", fontsize=10, fontweight="bold", color=DARK)

    bar = fig.add_subplot(grid[1, :])
    labels = ["Before", "During", "After moves"]
    values = [s[2] * 100 for s in states]
    bar.barh(labels[::-1], values[::-1], color=[GREEN, VERMILION, BLUE], height=0.6)
    for y, v in enumerate(values[::-1]):
        bar.text(v + 1, y, f"{v:.1f} %", va="center", fontsize=8.5, fontweight="bold")
    bar.set_xlim(0, 100)
    bar.set_xlabel("People reached by an ambulance within 8 minutes, weighted by need (%)")
    bar.spines[["top", "right"]].set_visible(False)
    bar.tick_params(labelsize=8)

    handles = [
        Line2D([], [], marker="o", ls="", color=BLUE, label="reached in 8 min"),
        Line2D([], [], marker="X", ls="", color=VERMILION, label="not reached"),
        Line2D([], [], marker="^", ls="", color="black", label="ambulance team"),
        Line2D([], [], color=GREEN, lw=1.4, label="proposed move"),
        Line2D([], [], color=VERMILION, lw=1.4, label="road closed (4x2 ambulance)"),
        Line2D([], [], color=ORANGE, lw=1.1, ls=(0, (2, 1.2)), label="likely closed"),
    ]
    fig.legend(handles=handles, loc="upper center", ncol=6, fontsize=7, frameon=False,
               bbox_to_anchor=(0.5, 0.955), handletextpad=0.3, columnspacing=0.9)
    fig.suptitle("Ambulance 8-minute coverage before, during and after the proposed moves",
                 fontsize=10, fontweight="bold", y=1.0)
    _note(fig, f"Synthetic demonstration data (invented roads under real district names): "
               f"scenario {run.scenario_id};\nlarge markers are critical facilities, small ones "
               "residential cells.")
    _save(fig, "coverage-before-after.png")


FIGURES = {
    "istanbul": istanbul_map,
    "depth": depth_ladder,
    "chain": decision_chain,
    "coverage": coverage_before_after,
}


def main(argv: list[str]) -> int:
    names = argv or list(FIGURES)
    unknown = [n for n in names if n not in FIGURES]
    if unknown:
        print(f"unknown figure(s): {', '.join(unknown)}; known: {', '.join(FIGURES)}")
        return 2
    for name in names:
        FIGURES[name]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

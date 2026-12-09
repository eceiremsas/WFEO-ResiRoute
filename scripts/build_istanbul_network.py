"""Build the ``istanbul-oct2026`` road network data set (contract C1).

Reproducible build of the Istanbul urban-area road network from OpenStreetMap (Overpass API) and,
where available, the Copernicus GLO-30 digital surface model. Outputs, written to
``src/resiroute/data/istanbul/``:

* ``network.json.gz`` (or ``network-00.json.gz``, ``network-01.json.gz``, ... when one file would
  exceed 2.4 MB): deterministic gzip (``mtime=0``) of compact JSON fragments of
  ``RoadNetwork.to_dict()``; :func:`resiroute.network.datasets.load_dataset` merges them;
* ``metadata.json``: counts, sources, licence, shard hashes, the SHA-256 of the concatenated shard
  bytes (pinned by the preregistration), the DEM used and every default or simulated attribute.

Study area: lon 28.50-29.45, lat 40.80-41.32, restricted to the districts of Istanbul province.
Roads: OSM ``highway`` motorway, trunk, primary, secondary, tertiary and their ``_link`` roads, plus
every drivable way of any class tagged ``tunnel=yes|building_passage``, ``covered=yes`` or with a
negative ``layer`` (underpasses), so that every inventoried underpass is present. Building passages
and links of road tunnels longer than 300 m keep their geometry but are ordinary (street) links, not
the pumped-underpass hydrology class.

Independence rule: the network is derived from OSM and the DEM only. This script never reads the
flooded-point list or any flood report.

Requirements: the standard library (``urllib``) for OSM downloads; NumPy and ResiRoute itself.
Build-only extras for the DEM (never runtime dependencies of ResiRoute)::

    pip install tifffile imagecodecs

Without them (or without access to the DEM tiles) the build still succeeds with ``"dem": null``:
no sags, no torrents, default slopes; measured validation test C then reports ``not_run_no_dem``.

Usage::

    python scripts/build_istanbul_network.py --cache PATH_TO_CACHE_DIR [--no-dem]
        [--osm-date 2026-10-12T00:00:00Z]

``--osm-date`` adds ``[date:"..."]`` to every Overpass query, so the network is the OSM state at
that instant (attic data) rather than the database at download time; ``metadata.json`` then records
that date as ``osm_timestamp``.

Raw Overpass responses and DEM tiles are cached in ``--cache`` (outside the repository). Downloads
send only the Overpass query, with the User-Agent ``ResiRoute-build/1.0``.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from resiroute.flood.defaults import FROZEN_CLASS_DEFAULTS, corrected_defaults  # noqa: E402
from resiroute.flood.hydrology import HydroLink  # noqa: E402
from resiroute.network.model import (  # noqa: E402
    Facility,
    Node,
    RoadLink,
    RoadNetwork,
    Station,
    Team,
    haversine_m,
)
from resiroute.network.osm import (  # noqa: E402
    DEFAULT_STREET,
    DEFAULT_UNDERPASS,
    OSM_ATTRIBUTION,
    SPEED_BY_HIGHWAY,
    oneway_direction,
)
from resiroute.provenance import Provenance  # noqa: E402

NAME = "istanbul-oct2026"
OUT = ROOT / "src" / "resiroute" / "data" / "istanbul"
BBOX = (28.50, 40.80, 29.45, 41.32)  # min_lon, min_lat, max_lon, max_lat
TILES = (4, 2)  # Overpass road queries: lon x lat tiles
MAX_SHARD_BYTES = int(2.4 * 1024 * 1024)
USER_AGENT = "ResiRoute-build/1.0"
ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
# Attic ([date:...]) queries go to the main instance only: mirrors may lack attic data.
ATTIC_ENDPOINTS = ENDPOINTS[:1]
OSM_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
DEM_URL = ("https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{tile}_DEM/"
           "Copernicus_DSM_COG_10_{tile}_DEM.tif")

MAJOR = ("motorway", "trunk", "primary", "secondary", "tertiary")
MAJOR_CLASSES = MAJOR + tuple(f"{c}_link" for c in MAJOR)
DRIVABLE = MAJOR_CLASSES + ("unclassified", "residential", "service", "living_street", "road")
EXCLUDED_SERVICE = ("parking_aisle", "driveway", "drive-through")
EXCLUDED_ACCESS = ("private", "no")
LINK_SPEEDS = {"motorway_link": 50.0, "trunk_link": 50.0, "primary_link": 40.0,
               "secondary_link": 35.0, "tertiary_link": 30.0, "road": 30.0}
SIMPLIFY_TOLERANCE_M = 10.0
COORD_DECIMALS = 5

# Hydrological defaults (demo / osm.py / METHODOLOGY); every value is listed in metadata.json.
# Sag and street use the corrected class defaults of resiroute.flood.defaults (inlet capacity per
# catchment area, sag kerb storage). The committed v1.2.0 shards still carry the earlier values
# (FROZEN_CLASS_DEFAULTS); the flood model corrects those at model input, so a rebuild with these
# constants gives the same model result.
UNDERPASS = dict(DEFAULT_UNDERPASS, side_slope=0.0)
SAG = dict(FROZEN_CLASS_DEFAULTS["sag"], **corrected_defaults("sag"))
TORRENT = {"catchment_m2": 45000.0, "cn": 80.0, "drain_capacity_m3s": 0.05,
           "pond_area_m2": 3250.0, "pumped": False}
STREET = dict(DEFAULT_STREET, pumped=False, **corrected_defaults("street"))
BRIDGE_DAM_DRAIN_M3S = 0.08
DEFAULT_SLOPE = 0.01
# Long road tunnels (ventilated, with their own drainage) are not pumped urban underpasses.
LONG_TUNNEL_M = 300.0
SAG_DIP_M = 1.5
SAG_MIN_LENGTH_M = 60.0
TORRENT_MIN_SLOPE = 0.04
TORRENT_MAX_DIST_M = 50.0
WATERWAY_BRIDGE_DIST_M = 30.0
DEM_SAMPLE_STEP_M = 30.0
DEM_MIN_FILTER = 3  # 3x3 minimum filter: suppresses buildings and trees in the DSM


def log(msg: str) -> None:
    print(msg, flush=True)


# ------------------------------------------------------------------------------------ downloads
def overpass(query: str, cache: Path, endpoints: tuple[str, ...] = ENDPOINTS) -> dict:
    """Run ``query`` (cached by its hash); retries with back-off over ``endpoints``."""
    path = cache / f"overpass-{hashlib.sha256(query.encode()).hexdigest()[:20]}.json"
    if path.exists():
        return json.loads(path.read_bytes())
    body = urllib.parse.urlencode({"data": query}).encode()
    wait = 15.0
    for attempt in range(12):
        url = endpoints[attempt % len(endpoints)]
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=600) as resp:
                raw = resp.read()
            data = json.loads(raw)
            remark = data.get("remark", "")
            if "error" in remark.lower():
                raise RuntimeError(remark)
            path.write_bytes(raw)
            return data
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError, OSError) as exc:
            log(f"  overpass attempt {attempt + 1} on {url} failed: {str(exc)[:120]}")
            time.sleep(wait)
            wait = min(wait * 1.6, 240.0)
    raise RuntimeError("Overpass query failed on every endpoint")


def bbox_str(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> str:
    return f"{min_lat:.4f},{min_lon:.4f},{max_lat:.4f},{max_lon:.4f}"


def settings(timeout: int, osm_date: str | None = None) -> str:
    """Overpass settings line; ``osm_date`` adds ``[date:"..."]`` (attic data at that instant)."""
    date = f'[date:"{osm_date}"]' if osm_date else ""
    return f"[out:json][timeout:{timeout}]{date};\n"


def road_query(b: str, osm_date: str | None = None) -> str:
    major = "|".join(MAJOR)
    drivable = "|".join(c for c in DRIVABLE if not c.endswith("_link"))
    return (
        settings(600, osm_date) + "(\n"
        f'  way["highway"~"^({major})(_link)?$"]({b});\n'
        f'  way["highway"~"^({drivable}|({major})_link)$"]'
        f'["tunnel"~"^(yes|building_passage)$"]({b});\n'
        f'  way["highway"~"^({drivable}|({major})_link)$"]["covered"="yes"]({b});\n'
        f'  way["highway"~"^({drivable}|({major})_link)$"]["layer"~"^-"]({b});\n'
        ");\nout body;\n>;\nout skel qt;\n"
    )


def road_tiles() -> list[tuple[int, int, str]]:
    min_lon, min_lat, max_lon, max_lat = BBOX
    nx_, ny_ = TILES
    dlon, dlat = (max_lon - min_lon) / nx_, (max_lat - min_lat) / ny_
    return [(i, j, bbox_str(min_lon + i * dlon, min_lat + j * dlat,
                            min_lon + (i + 1) * dlon, min_lat + (j + 1) * dlat))
            for i in range(nx_) for j in range(ny_)]


def osm_queries(osm_date: str | None = None) -> dict:
    """Every Overpass query of the build; with ``osm_date`` each one reads the OSM state then."""
    b = bbox_str(*BBOX)
    return {
        "roads": [(i, j, tb, road_query(tb, osm_date)) for i, j, tb in road_tiles()],
        "admin": settings(600, osm_date)
        + f'rel["boundary"="administrative"]["admin_level"="6"]({b});\nout geom;\n',
        # Districts of the province = subarea members of the İstanbul admin_level=4 relation.
        "province": settings(300, osm_date)
        + 'rel["boundary"="administrative"]["admin_level"="4"]["name"="İstanbul"];\nout body;\n',
        "water": settings(600, osm_date)
        + f'way["waterway"~"^(river|stream|canal|drain|ditch)$"]({b});\nout geom qt;\n',
        "amenities": settings(300, osm_date)
        + f'nwr["amenity"~"^(hospital|fire_station)$"]({b});\nout center tags qt;\n',
    }


def parse_osm_date(value: str) -> str:
    """``--osm-date``: an ISO 8601 UTC instant ``YYYY-MM-DDTHH:MM:SSZ`` (Overpass syntax)."""
    if not OSM_DATE_RE.fullmatch(value):
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DDTHH:MM:SSZ, got {value!r}")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return value


def fetch_osm(cache: Path, osm_date: str | None = None) -> dict:
    queries = osm_queries(osm_date)
    endpoints = ATTIC_ENDPOINTS if osm_date else ENDPOINTS
    ways: dict[int, dict] = {}
    nodes: dict[int, tuple[float, float]] = {}
    stamp = ""
    for i, j, b, query in queries["roads"]:
        log(f"roads tile {i},{j} ({b})")
        data = overpass(query, cache, endpoints)
        stamp = max(stamp, data.get("osm3s", {}).get("timestamp_osm_base", ""))
        for el in data["elements"]:
            if el["type"] == "way":
                ways[el["id"]] = {"nodes": el["nodes"], "tags": el.get("tags", {})}
            elif el["type"] == "node":
                nodes[el["id"]] = (el["lat"], el["lon"])
    log("admin boundaries")
    admin = overpass(queries["admin"], cache, endpoints)
    province = overpass(queries["province"], cache, endpoints)
    istanbul_ids = {m["ref"] for el in province["elements"] for m in el.get("members", [])
                    if m["type"] == "relation" and m.get("role") == "subarea"}
    log("waterways")
    water = overpass(queries["water"], cache, endpoints)
    log("hospitals and fire stations")
    amenities = overpass(queries["amenities"], cache, endpoints)
    return {"ways": ways, "nodes": nodes, "stamp": stamp, "osm_date": osm_date, "admin": admin,
            "istanbul_ids": istanbul_ids,
            "water": water, "amenities": amenities}


# ------------------------------------------------------------------------------------ geometry
def project(lat: np.ndarray, lon: np.ndarray, lat0: float) -> tuple[np.ndarray, np.ndarray]:
    return (np.asarray(lon) * 111_320.0 * math.cos(math.radians(lat0)),
            np.asarray(lat) * 110_540.0)


def douglas_peucker(points: list[tuple[float, float]], tol_m: float) -> list[tuple[float, float]]:
    """Douglas-Peucker on ``(lat, lon)`` pairs with a tolerance in metres (endpoints kept)."""
    if len(points) <= 2:
        return list(points)
    arr = np.array(points)
    x, y = project(arr[:, 0], arr[:, 1], float(arr[0, 0]))
    keep = np.zeros(len(points), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        dx, dy = x[b] - x[a], y[b] - y[a]
        seg = math.hypot(dx, dy)
        px, py = x[a + 1:b] - x[a], y[a + 1:b] - y[a]
        if seg < 1e-9:
            d = np.hypot(px, py)
        else:
            d = np.abs(dx * py - dy * px) / seg
        k = int(np.argmax(d))
        if d[k] > tol_m:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    return [points[i] for i in range(len(points)) if keep[i]]


def polyline_length(points: list[tuple[float, float]]) -> float:
    return sum(haversine_m(*points[i], *points[i + 1]) for i in range(len(points) - 1))


def densify(points: list[tuple[float, float]], step_m: float) -> list[tuple[float, float]]:
    """Points every ``step_m`` along a polyline (vertices included)."""
    out = [points[0]]
    for (la, lo), (lb, lob) in zip(points, points[1:], strict=False):
        d = haversine_m(la, lo, lb, lob)
        n = int(d // step_m)
        for k in range(1, n + 1):
            t = k * step_m / d
            if t < 1.0:
                out.append((la + (lb - la) * t, lo + (lob - lo) * t))
        out.append((lb, lob))
    return out


class PointGrid:
    """Grid index of points for nearest-neighbour queries (degrees, ~110 m cells)."""

    def __init__(self, items: list[tuple[str, float, float]], cell: float = 0.001) -> None:
        self.cell = cell
        self.cells: dict[tuple[int, int], list[tuple[str, float, float]]] = defaultdict(list)
        for key, lat, lon in items:
            self.cells[(int(lat // cell), int(lon // cell))].append((key, lat, lon))

    def nearest(self, lat: float, lon: float, max_rings: int = 60) -> tuple[str | None, float]:
        ci, cj = int(lat // self.cell), int(lon // self.cell)
        best: tuple[str | None, float] = (None, math.inf)
        for r in range(max_rings + 1):
            for i in range(ci - r, ci + r + 1):
                for j in range(cj - r, cj + r + 1):
                    if max(abs(i - ci), abs(j - cj)) != r:
                        continue
                    for key, la, lo in self.cells.get((i, j), ()):
                        d = haversine_m(lat, lon, la, lo)
                        if d < best[1]:
                            best = (key, d)
            if best[0] is not None and best[1] < r * self.cell * 80_000:
                break
        return best

    def within(self, lat: float, lon: float, radius_m: float) -> bool:
        ci, cj = int(lat // self.cell), int(lon // self.cell)
        rings = int(radius_m / (self.cell * 80_000)) + 1
        for i in range(ci - rings, ci + rings + 1):
            for j in range(cj - rings, cj + rings + 1):
                for _, la, lo in self.cells.get((i, j), ()):
                    if haversine_m(lat, lon, la, lo) <= radius_m:
                        return True
        return False


# ------------------------------------------------------------------------------------ districts
class Districts:
    """Point-in-polygon over OSM admin_level=6 relations (even-odd rule over member segments)."""

    def __init__(self, admin: dict, istanbul_ids: set[int]) -> None:
        self.polys: list[dict] = []
        for el in admin["elements"]:
            if el["type"] != "relation":
                continue
            segs = []
            for m in el.get("members", []):
                if m.get("type") != "way" or m.get("role") not in ("outer", "inner", ""):
                    continue
                g = m.get("geometry") or []
                for a, b in zip(g, g[1:], strict=False):
                    segs.append((a["lon"], a["lat"], b["lon"], b["lat"]))
            if not segs:
                continue
            s = np.array(segs)
            self.polys.append({
                "id": el["id"], "name": el.get("tags", {}).get("name", str(el["id"])),
                "istanbul": el["id"] in istanbul_ids, "segs": s,
                "bbox": (s[:, [0, 2]].min(), s[:, [1, 3]].min(),
                         s[:, [0, 2]].max(), s[:, [1, 3]].max()),
            })
        self.istanbul = [p for p in self.polys if p["istanbul"]]
        if not self.istanbul:
            raise RuntimeError("no Istanbul districts found in the admin boundaries")

    def locate(self, lats: np.ndarray, lons: np.ndarray) -> list[dict | None]:
        """Polygon containing each point (``None`` outside every polygon)."""
        out: list[dict | None] = [None] * len(lats)
        lats, lons = np.asarray(lats), np.asarray(lons)
        for poly in self.polys:
            x0, y0, x1, y1 = poly["bbox"]
            idx = np.nonzero((lons >= x0) & (lons <= x1) & (lats >= y0) & (lats <= y1))[0]
            s = poly["segs"]
            ax, ay, bx, by = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
            for chunk in range(0, len(idx), 400):
                ii = idx[chunk:chunk + 400]
                px, py = lons[ii][:, None], lats[ii][:, None]
                cond = (ay > py) != (by > py)
                with np.errstate(divide="ignore", invalid="ignore"):
                    xint = ax + (py - ay) * (bx - ax) / (by - ay)
                inside = (np.count_nonzero(cond & (px < xint), axis=1) % 2) == 1
                for k in ii[inside]:
                    if out[k] is None:
                        out[k] = poly
        return out

    def centroids(self) -> list[tuple[str, float, float]]:
        out = []
        for p in self.istanbul:
            s = p["segs"]
            out.append((p["name"], float(s[:, 1].mean()), float(s[:, 0].mean())))
        return out


# ------------------------------------------------------------------------------------ DEM
class Dem:
    """Copernicus GLO-30 tiles, nearest-cell lookup on a 3x3 minimum-filtered surface."""

    def __init__(self, cache: Path) -> None:
        import tifffile  # build-only extra

        self.tiles: dict[tuple[int, int], tuple[np.ndarray, float, float, float, float]] = {}
        min_lon, min_lat, max_lon, max_lat = BBOX
        for lat in range(math.floor(min_lat), math.floor(max_lat) + 1):
            for lon in range(math.floor(min_lon), math.floor(max_lon) + 1):
                tile = f"N{lat:02d}_00_E{lon:03d}_00"
                path = cache / f"glo30_{tile}.tif"
                if not path.exists():
                    url = DEM_URL.format(tile=f"N{lat:02d}_00_E{lon:03d}_00")
                    log(f"download {url}")
                    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                    with urllib.request.urlopen(req, timeout=600) as resp:
                        path.write_bytes(resp.read())
                with tifffile.TiffFile(path) as tif:
                    page = tif.pages[0]
                    arr = page.asarray().astype(np.float32)
                    sx, sy = page.tags["ModelPixelScaleTag"].value[:2]
                    tie = page.tags["ModelTiepointTag"].value
                    keys = page.tags["GeoKeyDirectoryTag"].value
                    is_point = any(keys[i] == 1025 and keys[i + 3] == 2
                                   for i in range(4, len(keys), 4))
                x0, y0 = tie[3], tie[4]
                if is_point:  # tie point is the centre of pixel (0, 0)
                    x0, y0 = x0 - sx / 2, y0 + sy / 2
                arr = np.where(arr < -100, np.nan, arr)
                self.tiles[(lat, lon)] = (_min_filter(arr, DEM_MIN_FILTER), x0, y0, sx, sy)
        log(f"DEM tiles loaded: {sorted(self.tiles)}")

    def sample(self, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        lats, lons = np.asarray(lats, dtype=float), np.asarray(lons, dtype=float)
        out = np.full(lats.shape, np.nan)
        keys_lat, keys_lon = np.floor(lats).astype(int), np.floor(lons).astype(int)
        for (tlat, tlon), (arr, x0, y0, sx, sy) in self.tiles.items():
            m = (keys_lat == tlat) & (keys_lon == tlon)
            if not m.any():
                continue
            col = np.clip(((lons[m] - x0) / sx).astype(int), 0, arr.shape[1] - 1)
            row = np.clip(((y0 - lats[m]) / sy).astype(int), 0, arr.shape[0] - 1)
            out[m] = arr[row, col]
        return out


def _min_filter(arr: np.ndarray, size: int) -> np.ndarray:
    r = size // 2
    padded = np.pad(arr, r, mode="edge")
    out = np.full(arr.shape, np.inf, dtype=arr.dtype)
    for di in range(size):
        for dj in range(size):
            out = np.fmin(out, padded[di:di + arr.shape[0], dj:dj + arr.shape[1]])
    return out


# ------------------------------------------------------------------------------------ tags
def is_truthy(value: str | None) -> bool:
    return value not in (None, "", "no", "0", "false")


def layer_of(tags: dict) -> int:
    try:
        return int(float(str(tags.get("layer", "0")).split(";")[0]))
    except ValueError:
        return 0


def is_underpass(tags: dict) -> bool:
    return (tags.get("tunnel") in ("yes", "building_passage") or tags.get("covered") == "yes"
            or layer_of(tags) < 0)


def long_tunnel_ways(ways: dict, nodes: dict, min_length_m: float = LONG_TUNNEL_M) -> set[int]:
    """Ids of kept ``tunnel=yes`` ways in a tunnel longer than ``min_length_m``.

    A tunnel is a chain of ``tunnel=yes`` ways joined at shared nodes (OSM splits tunnels at
    lane or tag changes); its length is the sum of the way lengths (nodes outside the data
    ignored). Separate carriageways share no node and are measured separately.
    """
    tunnel = sorted(w for w, way in ways.items()
                    if way["tags"].get("tunnel") == "yes" and keep_way(way["tags"]))
    parent = {w: w for w in tunnel}

    def find(w: int) -> int:
        while parent[w] != w:
            parent[w] = parent[parent[w]]
            w = parent[w]
        return w

    first_way: dict[int, int] = {}
    for w in tunnel:
        for nid in ways[w]["nodes"]:
            if nid in first_way:
                a, b = find(first_way[nid]), find(w)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                first_way[nid] = w
    length: dict[int, float] = defaultdict(float)
    for w in tunnel:
        pts = [nodes[n] for n in ways[w]["nodes"] if n in nodes]
        length[find(w)] += polyline_length(pts)
    return {w for w in tunnel if length[find(w)] > min_length_m}


def is_hydro_underpass(tags: dict, way_id: int, long_tunnels: set[int]) -> bool:
    """Underpass hydrology class: an underpass tag, but no building passage or long tunnel."""
    return (is_underpass(tags) and tags.get("tunnel") != "building_passage"
            and way_id not in long_tunnels)


def keep_way(tags: dict) -> bool:
    hw = tags.get("highway", "")
    if tags.get("area") == "yes":
        return False
    if hw in MAJOR_CLASSES:
        return True
    if hw not in DRIVABLE or not is_underpass(tags):
        return False
    return (tags.get("access") not in EXCLUDED_ACCESS
            and tags.get("service") not in EXCLUDED_SERVICE)


def speed_of(tags: dict) -> float:
    hw = tags.get("highway", "")
    default = LINK_SPEEDS.get(hw, SPEED_BY_HIGHWAY.get(hw, 30.0))
    try:
        value = float(str(tags.get("maxspeed", "")).split()[0])
        return value if 5.0 <= value <= 140.0 else default
    except (ValueError, IndexError):
        return default


def structure_of(tags: dict) -> str:
    if is_underpass(tags):
        return "tunnel"
    if tags.get("bridge") == "viaduct":
        return "viaduct"
    if is_truthy(tags.get("bridge")):
        return "bridge"
    return "road"


# ------------------------------------------------------------------------------------ build
def in_bbox(lat: float, lon: float) -> bool:
    min_lon, min_lat, max_lon, max_lat = BBOX
    return min_lat <= lat <= max_lat and min_lon <= lon <= max_lon


def split_ways(ways: dict, nodes: dict) -> list[dict]:
    """Split ways into links at shared nodes; parts outside the bbox are clipped."""
    runs: list[tuple[int, list[int]]] = []
    for wid in sorted(ways):
        way = ways[wid]
        if not keep_way(way["tags"]):
            continue
        run: list[int] = []
        for nid in way["nodes"]:
            if nid in nodes and in_bbox(*nodes[nid]):
                run.append(nid)
            else:
                if len(run) >= 2:
                    runs.append((wid, run))
                run = []
        if len(run) >= 2:
            runs.append((wid, run))
    use: dict[int, int] = defaultdict(int)
    for _, run in runs:
        for nid in run:
            use[nid] += 1
        use[run[0]] += 1
        use[run[-1]] += 1
    segments = []
    counter: dict[int, int] = defaultdict(int)
    for wid, run in runs:
        start = 0
        for k in range(1, len(run)):
            if use[run[k]] >= 2 or k == len(run) - 1:
                part = run[start:k + 1]
                start = k
                if part[0] == part[-1]:  # closed loop: split at the middle vertex
                    if len(part) < 4:
                        continue
                    mid = len(part) // 2
                    pieces = [part[:mid + 1], part[mid:]]
                else:
                    pieces = [part]
                for piece in pieces:
                    seq = counter[wid]
                    counter[wid] += 1
                    segments.append({"way": wid, "seq": seq, "nodes": piece,
                                     "tags": ways[wid]["tags"]})
    return segments


def round_pt(p: tuple[float, float]) -> tuple[float, float]:
    return (round(p[0], COORD_DECIMALS), round(p[1], COORD_DECIMALS))


def orient(u: str, v: str, geom: list, tags: dict, directed: bool
           ) -> tuple[str, str, list, bool]:
    """Apply the OSM ``oneway`` tag: ``(u, v, geometry, oneway)`` with ``-1`` ways reversed.

    Without ``directed`` every link stays two-way, which reproduces the shipped (frozen) shards.
    """
    d = oneway_direction(tags) if directed else 0
    if d < 0:
        return v, u, list(reversed(geom)), True
    return u, v, geom, d > 0


def build(osm: dict, cache: Path, use_dem: bool, drop_tertiary: bool,
          directed: bool = False) -> tuple[RoadNetwork, dict]:
    nodes_xy = osm["nodes"]
    ways = osm["ways"]
    if drop_tertiary:
        ways = {k: v for k, v in ways.items()
                if v["tags"].get("highway") not in ("tertiary", "tertiary_link")
                or is_underpass(v["tags"])}
    segments = split_ways(ways, nodes_xy)
    log(f"{len(segments)} raw segments from {len(ways)} ways")
    long_tunnels = long_tunnel_ways(ways, nodes_xy)
    log(f"{len(long_tunnels)} ways in tunnels longer than {LONG_TUNNEL_M:.0f} m")

    districts = Districts(osm["admin"], osm["istanbul_ids"])
    centroid_grid = PointGrid(districts.centroids(), cell=0.05)
    stats: dict = defaultdict(int)

    # --- link midpoints -> district, drop links outside Istanbul province -------------------
    mids = []
    for seg in segments:
        pts = [nodes_xy[n] for n in seg["nodes"]]
        mids.append(pts[len(pts) // 2] if len(pts) > 2 else
                    ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2))
    mid_arr = np.array(mids)
    located = districts.locate(mid_arr[:, 0], mid_arr[:, 1])
    kept = []
    for seg, poly, (mlat, mlon) in zip(segments, located, mids, strict=True):
        if poly is not None and not poly["istanbul"]:
            stats["links_dropped_outside_province"] += 1
            continue
        if poly is None:
            seg["district"] = centroid_grid.nearest(mlat, mlon, max_rings=40)[0]
            stats["link_district_fallback_nearest_centroid"] += 1
        else:
            seg["district"] = poly["name"]
        kept.append(seg)
    segments = kept

    # --- nodes --------------------------------------------------------------------------------
    used = sorted({n for seg in segments for n in (seg["nodes"][0], seg["nodes"][-1])})
    arr = np.array([nodes_xy[n] for n in used])
    located = districts.locate(arr[:, 0], arr[:, 1])
    nodes: dict[str, Node] = {}
    for nid, poly in zip(used, located, strict=True):
        lat, lon = round_pt(nodes_xy[nid])
        if poly is None or not poly["istanbul"]:
            name = centroid_grid.nearest(lat, lon, max_rings=40)[0]
            stats["node_district_fallback_nearest_centroid"] += 1
        else:
            name = poly["name"]
        nodes[f"n{nid}"] = Node(f"n{nid}", lat, lon, name)

    # --- waterways ------------------------------------------------------------------------------
    water_pts = []
    for el in osm["water"]["elements"]:
        g = [(p["lat"], p["lon"]) for p in el.get("geometry") or []]
        if len(g) >= 2:
            water_pts += [(str(el["id"]), la, lo) for la, lo in densify(g, 20.0)]
    water = PointGrid(water_pts)
    log(f"waterway sample points: {len(water_pts)}")

    dem = None
    dem_error = None
    if use_dem:
        try:
            dem = Dem(cache)
        except Exception as exc:  # noqa: BLE001 - any failure means "no DEM"
            dem_error = f"{type(exc).__name__}: {exc}"
            log(f"DEM unavailable: {dem_error}")

    # --- links ------------------------------------------------------------------------------
    raw_links = []
    for seg in segments:
        full = [nodes_xy[n] for n in seg["nodes"]]
        length = polyline_length(full)
        if length < 0.5:
            stats["links_dropped_zero_length"] += 1
            continue
        u, v = f"n{seg['nodes'][0]}", f"n{seg['nodes'][-1]}"
        geom = [round_pt(p) for p in douglas_peucker(full, SIMPLIFY_TOLERANCE_M)]
        geom[0], geom[-1] = (nodes[u].lat, nodes[u].lon), (nodes[v].lat, nodes[v].lon)
        raw_links.append({"seg": seg, "full": full, "length": length, "u": u, "v": v,
                          "geom": geom})

    # DEM profile per link
    if dem is not None:
        samples = [densify(lk["full"], DEM_SAMPLE_STEP_M) for lk in raw_links]
        flat = np.array([p for s in samples for p in s])
        elev = dem.sample(flat[:, 0], flat[:, 1])
        pos = 0
        for lk, s in zip(raw_links, samples, strict=True):
            lk["elev"] = elev[pos:pos + len(s)]
            pos += len(s)

    node_elev: dict[str, float] = {}
    for lk in raw_links:
        if "elev" in lk:
            node_elev.setdefault(lk["u"], float(lk["elev"][0]))
            node_elev.setdefault(lk["v"], float(lk["elev"][-1]))

    for lk in raw_links:
        tags = lk["seg"]["tags"]
        lk["structure"] = structure_of(tags)
        lk["slope"] = DEFAULT_SLOPE
        lk["near_water"] = any(water.within(la, lo, TORRENT_MAX_DIST_M)
                               for la, lo in densify(lk["full"], 25.0))
        e = lk.get("elev")
        if e is not None and np.isfinite(e).all():
            lk["slope"] = float(np.clip(abs(e[-1] - e[0]) / lk["length"], 0.001, 0.3))
            lk["dip"] = (float(min(e[0], e[-1]) - e[1:-1].min()) if len(e) > 2 else 0.0)

    # node-level depressions: a node lower than every neighbour by SAG_DIP_M
    adj: dict[str, list[int]] = defaultdict(list)
    for i, lk in enumerate(raw_links):
        adj[lk["u"]].append(i)
        adj[lk["v"]].append(i)
    node_sag_links: set[int] = set()
    if dem is not None:
        for nid, idxs in adj.items():
            if len(idxs) < 2 or nid not in node_elev:
                continue
            if any(raw_links[i]["structure"] != "road" for i in idxs):
                continue
            others = [node_elev.get(raw_links[i]["v"] if raw_links[i]["u"] == nid
                                    else raw_links[i]["u"], math.nan) for i in idxs]
            if all(np.isfinite(others)) and node_elev[nid] <= min(others) - SAG_DIP_M:
                node_sag_links.add(min(idxs, key=lambda i: (raw_links[i]["length"], i)))

    # waterway bridges -> adjacent street links see a spurious DEM dam
    dam_nodes: set[str] = set()
    for lk in raw_links:
        if lk["structure"] in ("bridge", "viaduct") and any(
                water.within(la, lo, WATERWAY_BRIDGE_DIST_M)
                for la, lo in densify(lk["full"], 15.0)):
            dam_nodes.update((lk["u"], lk["v"]))
            stats["waterway_bridges"] += 1

    links: list[RoadLink] = []
    for i, lk in enumerate(raw_links):
        seg, tags = lk["seg"], lk["seg"]["tags"]
        lid = f"w{seg['way']}-{seg['seq']}"
        district = seg["district"]
        slope = round(lk["slope"], 4)
        structure = lk["structure"]
        if is_underpass(tags) and not is_hydro_underpass(tags, seg["way"], long_tunnels):
            reason = ("building_passage" if tags.get("tunnel") == "building_passage"
                      else "long_tunnel")
            stats[f"underpass_tag_excluded_{reason}_links"] += 1
        if is_hydro_underpass(tags, seg["way"], long_tunnels):
            hydro = HydroLink(lid, district, "underpass", slope=slope, inventory_geometry=True,
                              **UNDERPASS)
        elif structure == "road" and dem is not None and (
                i in node_sag_links
                or (lk["length"] >= SAG_MIN_LENGTH_M and lk.get("dip", 0.0) >= SAG_DIP_M)):
            hydro = HydroLink(lid, district, "sag", slope=slope, **SAG)
        elif (structure == "road" and dem is not None and lk["near_water"]
              and lk["slope"] >= TORRENT_MIN_SLOPE):
            hydro = HydroLink(lid, district, "torrent", slope=slope, **TORRENT)
        else:
            dam = structure == "road" and (lk["u"] in dam_nodes or lk["v"] in dam_nodes)
            params = dict(STREET, drain_capacity_m3s=BRIDGE_DAM_DRAIN_M3S) if dam else STREET
            hydro = HydroLink(lid, district, "street", slope=slope,
                              dem_artifact="bridge_dam" if dam else None, **params)
        hw = tags.get("highway", "road")
        name = tags.get("name") or tags.get("ref") or hw
        u, v, geom, oneway = orient(lk["u"], lk["v"], lk["geom"], tags, directed)
        if oneway:
            stats["oneway_links"] += 1
        links.append(RoadLink(lid, u, v, round(lk["length"], 1), hw, speed_of(tags),
                              name, district, structure=structure, slope=slope, hydro=hydro,
                              geometry=geom, oneway=oneway))

    used_nodes = {lk.u for lk in links} | {lk.v for lk in links}
    nodes = {k: v for k, v in nodes.items() if k in used_nodes}
    net = RoadNetwork(NAME, nodes.values(), links)
    g = net.base_graph()
    import networkx as nx

    components = sorted(nx.connected_components(g), key=len, reverse=True)
    largest = components[0]
    lcc_share = len(largest) / g.number_of_nodes()
    lcc_grid = PointGrid([(n, nodes[n].lat, nodes[n].lon) for n in sorted(largest)])

    # --- facilities, stations, teams ----------------------------------------------------------
    hospitals, fire = [], []
    snap = []
    for el in sorted(osm["amenities"]["elements"], key=lambda e: (e["type"], e["id"])):
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lon = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None or not in_bbox(lat, lon):
            continue
        poly = districts.locate(np.array([lat]), np.array([lon]))[0]
        if poly is not None and not poly["istanbul"]:
            continue
        node, dist = lcc_grid.nearest(lat, lon)
        snap.append(dist)
        rec = {"type": el["type"], "id": el["id"], "tags": el.get("tags", {}), "node": node,
               "dist": dist}
        (hospitals if rec["tags"].get("amenity") == "hospital" else fire).append(rec)

    facilities = []
    for h in hospitals:
        src = f"osm:{h['type']}/{h['id']}"
        name = h["tags"].get("name") or f"Hastane ({src})"
        facilities.append(Facility(f"H-{h['type'][0]}{h['id']}", name, "hospital", h["node"],
                                   nodes[h["node"]].district, source=src))
    stations: list[Station] = []
    teams: list[Team] = []
    by_district: dict[str, list[Facility]] = defaultdict(list)
    for f in facilities:
        by_district[f.district].append(f)
    for district in sorted(by_district):
        group = by_district[district]
        base = group[0]
        sid = f"AMB-{base.facility_id}"
        stations.append(Station(sid, f"112 ekip noktası (sentetik) — {base.name}", "ambulance",
                                base.node, district))
        teams.append(Team(f"T-{base.facility_id}-1", sid, "ambulance_2x4", base.node, district,
                          "ambulance"))
        if len(group) >= 3:
            teams.append(Team(f"T-{base.facility_id}-2", sid, "ambulance_4x4", base.node,
                              district, "ambulance"))
    for fs in fire:
        src = f"osm:{fs['type']}/{fs['id']}"
        sid = f"FIRE-{fs['type'][0]}{fs['id']}"
        name = fs["tags"].get("name") or "İtfaiye"
        district = nodes[fs["node"]].district
        stations.append(Station(sid, f"{name} ({src})", "fire", fs["node"], district))
        teams.append(Team(f"F-{fs['type'][0]}{fs['id']}-1", sid, "fire_high_water", fs["node"],
                          district, "fire"))

    staging = {s.node for s in stations if s.kind == "ambulance"}
    for name, clat, clon in districts.centroids():
        cands = [n for n in largest if nodes[n].district == name]
        if cands:
            staging.add(min(cands, key=lambda n: (haversine_m(clat, clon, nodes[n].lat,
                                                              nodes[n].lon), n)))

    attribution = OSM_ATTRIBUTION + ("; elevation: Copernicus GLO-30 (© DLR e.V. 2010-2014 and "
                                     "© Airbus Defence and Space GmbH 2014-2018, provided under "
                                     "COPERNICUS by the European Union and ESA)" if dem else "")
    network = RoadNetwork(
        name=NAME, nodes=nodes.values(), links=links, facilities=facilities, stations=stations,
        teams=teams, staging_nodes=sorted(staging), provenance=Provenance.MEASURED,
        attribution=attribution,
    )
    kinds: dict[str, int] = defaultdict(int)
    for lk in links:
        kinds[lk.hydro.kind] += 1
    classes: dict[str, int] = defaultdict(int)
    for lk in links:
        classes[lk.road_class] += 1
    info = {
        "stats": dict(stats),
        "kinds": dict(kinds),
        "classes": dict(sorted(classes.items())),
        "lcc_share": round(lcc_share, 4),
        "components": len(components),
        "dem": dem is not None,
        "dem_error": dem_error,
        "bridge_dam": sum(1 for lk in links if lk.hydro.dem_artifact == "bridge_dam"),
        "snap_m": {"median": round(float(np.median(snap)), 1) if snap else None,
                   "p95": round(float(np.quantile(snap, 0.95)), 1) if snap else None,
                   "max": round(float(max(snap)), 1) if snap else None},
        "hospitals": len(hospitals),
        "fire_stations": len(fire),
        "districts": len(districts.istanbul),
    }
    return network, info


# ------------------------------------------------------------------------------------ output
def compact(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def gz(data: bytes) -> bytes:
    return gzip.compress(data, compresslevel=9, mtime=0)


def shards(d: dict, limit: int = MAX_SHARD_BYTES) -> list[bytes]:
    whole = gz(compact(d))
    if len(whole) <= limit:
        return [whole]
    scalars = {k: v for k, v in d.items() if not isinstance(v, list)}
    first = dict(scalars, **{k: [] for k, v in d.items() if isinstance(v, list)})
    items = [(k, x) for k, v in d.items() if isinstance(v, list) for x in v]
    sizes = [len(compact(x)) + 1 for _, x in items]
    budget = int(limit * 6)
    while True:
        cur = {k: list(v) if isinstance(v, list) else v for k, v in first.items()}
        frags, size = [], 0
        for (k, x), s in zip(items, sizes, strict=True):
            if size + s > budget and size > 0:
                frags.append(cur)
                cur, size = {}, 0
            cur.setdefault(k, []).append(x)
            size += s
        frags.append(cur)
        blobs = [gz(compact(f)) for f in frags]
        if max(len(b) for b in blobs) <= limit:
            balanced = -(-sum(sizes) // len(blobs)) + max(sizes)
            if balanced < budget:  # same shard count, evenly filled
                budget = balanced
                continue
            return blobs
        budget = int(budget * 0.9)


def assumptions(dem: bool) -> list[dict]:
    rows = [
        {"attribute": "network topology and geometry", "provenance": "measured",
         "value": "OpenStreetMap ways split at shared nodes; Douglas-Peucker "
                  f"{SIMPLIFY_TOLERANCE_M:.0f} m; coordinates rounded to {COORD_DECIMALS} "
                  "decimals; "
                  "link length from the unsimplified polyline"},
        {"attribute": "road classes", "provenance": "measured",
         "value": "motorway, trunk, primary, secondary, tertiary and _link roads; plus every "
                  "drivable way (incl. residential, unclassified, service, living_street, road) "
                  "tagged tunnel=yes|building_passage, covered=yes or layer<0, excluding "
                  f"access={'/'.join(EXCLUDED_ACCESS)} and service={'/'.join(EXCLUDED_SERVICE)}"},
        {"attribute": "free_speed_kmh", "provenance": "assumption",
         "value": "OSM maxspeed where numeric (5-140), otherwise class default "
                  f"{json.dumps({**SPEED_BY_HIGHWAY, **LINK_SPEEDS}, sort_keys=True)}"},
        {"attribute": "structure", "provenance": "measured",
         "value": "tunnel for underpasses, viaduct for bridge=viaduct, bridge for other bridge "
                  "tags, otherwise road"},
        {"attribute": "district", "provenance": "measured",
         "value": "OSM admin_level=6 district of Istanbul containing the link midpoint (nodes: "
                  "the node); outside every district polygon: nearest district centroid "
                  "(counted in fallback_counts); links inside non-Istanbul districts dropped"},
        {"attribute": "hydro kind underpass", "provenance": "measured",
         "value": "OSM tags tunnel=yes, covered=yes or layer<0; inventory_geometry=True; "
                  "excluding tunnel=building_passage and links of road tunnels longer than "
                  f"{LONG_TUNNEL_M:.0f} m (chains of tunnel=yes ways joined at shared nodes)"},
        {"attribute": "long tunnels and building passages", "provenance": "assumption",
         "value": f"road tunnels longer than {LONG_TUNNEL_M:.0f} m and tunnel=building_passage "
                  "are not pumped underpasses (long tunnels have their own ventilation and "
                  "drainage; building passages are covered street sections): kept as ordinary "
                  "links (structure tunnel, hydro kind street, no sag/torrent); rule fixed "
                  "before any validation run; counts in fallback_counts"},
        {"attribute": "underpass attributes", "provenance": "assumption",
         "value": json.dumps(UNDERPASS, sort_keys=True) + " (osm.py DEFAULT_UNDERPASS; "
                  "all underpasses pumped)"},
        {"attribute": "street attributes", "provenance": "assumption",
         "value": json.dumps(STREET, sort_keys=True) + " (osm.py DEFAULT_STREET; drain from "
             "resiroute.flood.defaults)"},
        {"attribute": "dem_artifact bridge_dam", "provenance": "simulated",
         "value": "street links sharing a node with a bridge/viaduct within "
                  f"{WATERWAY_BRIDGE_DIST_M:.0f} m of an OSM waterway; drain capacity "
                  f"{BRIDGE_DAM_DRAIN_M3S} m3/s (demo rule)"},
        {"attribute": "curve number, catchment, drainage capacity, pond area", "provenance":
         "assumption", "value": "class defaults per kind; no land-cover, municipal drainage "
                                "or pump inventory used; to be replaced by municipal records"},
        {"attribute": "stations and teams", "provenance": "synthetic",
         "value": "one ambulance station per district at its first hospital by (OSM type, id) "
                  "(team ambulance_2x4, plus ambulance_4x4 where the district has >= 3 "
                  "hospitals); one fire_high_water team at each OSM fire station (fire station "
                  "locations measured, rosters synthetic)"},
        {"attribute": "staging_nodes", "provenance": "synthetic",
         "value": "ambulance station nodes plus, per district, the largest-component node "
                  "nearest the district centroid"},
        {"attribute": "facilities", "provenance": "measured",
         "value": "OSM amenity=hospital (node or way/relation centre) snapped to the nearest "
                  "node of the largest connected component; weight per FACILITY_WEIGHTS"},
    ]
    if dem:
        rows += [
            {"attribute": "elevation", "provenance": "measured",
             "value": f"Copernicus GLO-30 DSM, {DEM_MIN_FILTER}x{DEM_MIN_FILTER} minimum filter "
                      f"(suppresses buildings/trees), nearest cell, samples every "
                      f"{DEM_SAMPLE_STEP_M:.0f} m"},
            {"attribute": "slope", "provenance": "simulated",
             "value": "|elevation(v) - elevation(u)| / length, clipped to [0.001, 0.3]"},
            {"attribute": "hydro kind sag", "provenance": "simulated",
             "value": f"road link >= {SAG_MIN_LENGTH_M:.0f} m whose interior DEM minimum lies "
                      f">= {SAG_DIP_M} m below both ends, or the shortest link at a node lying "
                      f">= {SAG_DIP_M} m below all its neighbours"},
            {"attribute": "sag attributes", "provenance": "assumption",
             "value": json.dumps(SAG, sort_keys=True) + " (resiroute.flood.defaults: inlet "
             "capacity per area, kerb storage)"},
            {"attribute": "hydro kind torrent", "provenance": "simulated",
             "value": f"road link with slope >= {TORRENT_MIN_SLOPE} within "
                      f"{TORRENT_MAX_DIST_M:.0f} m of an OSM waterway "
                      "(river/stream/canal/drain/ditch)"},
            {"attribute": "torrent attributes", "provenance": "assumption",
             "value": json.dumps(TORRENT, sort_keys=True) + " (midpoints of the demo ranges)"},
        ]
    else:
        rows.append({"attribute": "slope", "provenance": "assumption",
                     "value": f"{DEFAULT_SLOPE} everywhere (no DEM); no sag or torrent links"})
    return rows


def osm_stamp_fields(base_stamp: str, osm_date: str | None) -> dict:
    """``osm_extract_date``/``osm_timestamp``: the attic date when given, else the Overpass base."""
    if osm_date is None:
        return {"osm_extract_date": base_stamp[:10], "osm_timestamp": base_stamp,
                "osm_query_date_note": None}
    return {"osm_extract_date": osm_date[:10], "osm_timestamp": osm_date,
            "osm_query_date_note": (
                f'every Overpass query carried [date:"{osm_date}"]: the OSM state (attic data) '
                f"at that instant, not the database at download time (Overpass base "
                f"{base_stamp}); edits made after {osm_date} are not in the network"),
            "osm_download_base_timestamp": base_stamp}


def write_outputs(network: RoadNetwork, info: dict, stamp: str, drop_tertiary: bool,
                  osm_date: str | None = None) -> dict:
    blobs = shards(network.to_dict())
    names = (["network.json.gz"] if len(blobs) == 1
             else [f"network-{i:02d}.json.gz" for i in range(len(blobs))])
    for old in OUT.glob("network*.json.gz"):
        old.unlink()
    for name, blob in zip(names, blobs, strict=True):
        (OUT / name).write_bytes(blob)
    kinds = info["kinds"]
    meta = {
        "name": NAME,
        "bbox": list(BBOX),
        **osm_stamp_fields(stamp, osm_date),
        "counts": {
            "nodes": len(network.nodes), "links": len(network.links),
            "facilities": len(network.facilities), "stations": len(network.stations),
            "teams": len(network.teams), "staging_nodes": len(network.staging_nodes),
            "underpasses": kinds.get("underpass", 0), "sags": kinds.get("sag", 0),
            "torrents": kinds.get("torrent", 0), "streets": kinds.get("street", 0),
            "bridge_dam_links": info["bridge_dam"], "hospitals": info["hospitals"],
            "fire_stations": info["fire_stations"], "districts": info["districts"],
        },
        "road_classes": info["classes"],
        "tertiary_dropped": drop_tertiary,
        "largest_component_node_share": info["lcc_share"],
        "connected_components": info["components"],
        "facility_snap_distance_m": info["snap_m"],
        "fallback_counts": info["stats"],
        "provenance": {"network": "measured", "hydrology_from_dem": "simulated",
                       "default_attributes": "assumption", "stations_teams": "synthetic"},
        "licence": "ODbL (OpenStreetMap)" + ("; Copernicus GLO-30 (Copernicus DEM licence)"
                                             if info["dem"] else ""),
        "sources": [
            "OpenStreetMap via Overpass API (" + ", ".join(ENDPOINTS) + ")",
            "OSM admin_level=6 boundaries of İstanbul province (districts)",
            "OSM waterway=river|stream|canal|drain|ditch",
            "OSM amenity=hospital, amenity=fire_station",
        ] + (["Copernicus GLO-30 DEM COG tiles, copernicus-dem-30m.s3.amazonaws.com"]
             if info["dem"] else []),
        "dem": "Copernicus GLO-30" if info["dem"] else None,
        "dem_note": None if info["dem"] else f"no DEM used ({info['dem_error'] or 'disabled'})",
        "independence": "derived from OSM and the DEM only; the flooded-point list was not read",
        "build": "scripts/build_istanbul_network.py",
        "assumptions": assumptions(info["dem"]),
        "files": [{"name": n, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)}
                  for n, b in zip(names, blobs, strict=True)],
        "sha256": hashlib.sha256(b"".join(blobs)).hexdigest(),
    }
    (OUT / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return meta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cache", type=Path, required=True, help="cache directory (not the repo)")
    p.add_argument("--no-dem", action="store_true", help="build without the DEM")
    p.add_argument("--drop-tertiary", action="store_true",
                   help="drop tertiary roads (underpasses kept) if the data set is too large")
    p.add_argument("--directed", action="store_true",
                   help="keep OSM oneway direction (the shipped v1.2 shards were built without "
                        "it, i.e. undirected)")
    p.add_argument("--fetch-only", action="store_true")
    p.add_argument("--osm-date", type=parse_osm_date, default=None,
                   help='OSM state at this UTC instant (YYYY-MM-DDTHH:MM:SSZ): adds [date:"..."] '
                        "to every Overpass query (attic data, main overpass-api.de instance)")
    args = p.parse_args(argv)
    args.cache.mkdir(parents=True, exist_ok=True)
    osm = fetch_osm(args.cache, args.osm_date)
    log(f"{len(osm['ways'])} ways, {len(osm['nodes'])} nodes, OSM base {osm['stamp']}")
    if args.fetch_only:
        return 0
    network, info = build(osm, args.cache, not args.no_dem, args.drop_tertiary, args.directed)
    meta = write_outputs(network, info, osm["stamp"], args.drop_tertiary, args.osm_date)
    log(json.dumps({k: meta[k] for k in ("counts", "largest_component_node_share", "files",
                                          "sha256", "dem", "fallback_counts")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

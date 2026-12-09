"""Tests for scripts/build_istanbul_network.py (pure helpers only; no network access)."""

import argparse
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "build_istanbul_network.py"
_spec = importlib.util.spec_from_file_location("build_istanbul_network", SCRIPT)
bn = importlib.util.module_from_spec(_spec)
sys.modules["build_istanbul_network"] = bn
_spec.loader.exec_module(bn)

DATE = "2026-10-12T00:00:00Z"


def all_queries(queries: dict) -> list[str]:
    return [q for *_, q in queries["roads"]] + [queries[k] for k in
                                                ("admin", "province", "water", "amenities")]


def test_osm_date_is_added_to_every_query():
    queries = all_queries(bn.osm_queries(DATE))
    assert len(queries) == bn.TILES[0] * bn.TILES[1] + 4
    for q in queries:
        first = q.splitlines()[0]
        assert first.startswith("[out:json][timeout:")
        assert first.endswith(f'[date:"{DATE}"];')
        assert q.count("[date:") == 1


def test_without_osm_date_queries_are_unchanged():
    queries = all_queries(bn.osm_queries())
    assert not any("[date:" in q for q in queries)
    # byte-identical to the queries of the 8 Dec 2026 build, so its cache keys stay valid
    assert bn.road_query("40.8000,28.5000,41.0600,28.7375") == (
        "[out:json][timeout:600];\n(\n"
        '  way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]'
        "(40.8000,28.5000,41.0600,28.7375);\n"
        '  way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|'
        'service|living_street|road|(motorway|trunk|primary|secondary|tertiary)_link)$"]'
        '["tunnel"~"^(yes|building_passage)$"](40.8000,28.5000,41.0600,28.7375);\n'
        '  way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|'
        'service|living_street|road|(motorway|trunk|primary|secondary|tertiary)_link)$"]'
        '["covered"="yes"](40.8000,28.5000,41.0600,28.7375);\n'
        '  way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|'
        'service|living_street|road|(motorway|trunk|primary|secondary|tertiary)_link)$"]'
        '["layer"~"^-"](40.8000,28.5000,41.0600,28.7375);\n'
        ");\nout body;\n>;\nout skel qt;\n")


def test_dated_and_undated_queries_differ_only_in_settings():
    for dated, plain in zip(all_queries(bn.osm_queries(DATE)), all_queries(bn.osm_queries()),
                            strict=True):
        assert dated.replace(f'[date:"{DATE}"]', "") == plain


def test_parse_osm_date():
    assert bn.parse_osm_date(DATE) == DATE
    for bad in ("2026-10-12", "2026-10-12T00:00:00", "2026-13-12T00:00:00Z",
                "2026-10-12T00:00:00+03:00", '2026-10-12T00:00:00Z"];out;'):
        with pytest.raises(argparse.ArgumentTypeError):
            bn.parse_osm_date(bad)


def test_metadata_stamp_fields():
    base = "2026-12-08T07:30:27Z"
    plain = bn.osm_stamp_fields(base, None)
    assert plain == {"osm_extract_date": "2026-12-08", "osm_timestamp": base,
                     "osm_query_date_note": None}
    dated = bn.osm_stamp_fields(base, DATE)
    assert dated["osm_timestamp"] == DATE
    assert dated["osm_extract_date"] == "2026-10-12"
    assert DATE in dated["osm_query_date_note"] and base in dated["osm_query_date_note"]
    assert dated["osm_download_base_timestamp"] == base


def _line(n0: int, count: int, lat0: float, step_m: float) -> dict:
    """``count`` nodes eastwards from (lat0, 29.0), ``step_m`` apart."""
    dlon = step_m / (111_320.0 * 0.7570)  # cos(41 deg)
    return {n0 + k: (lat0, 29.0 + k * dlon) for k in range(count)}


def test_long_tunnel_chains_and_building_passages_are_not_underpasses():
    nodes = {}
    nodes.update(_line(100, 3, 41.00, 100.0))  # way 1: 200 m tunnel
    nodes.update(_line(200, 5, 41.01, 100.0))  # ways 2 + 3: 2 x 200 m joined at node 202
    nodes.update(_line(300, 5, 41.02, 100.0))  # way 4: 400 m tunnel in one way
    nodes.update(_line(400, 5, 41.03, 100.0))  # way 5: 400 m covered=yes (not a tunnel)
    tun = {"highway": "primary", "tunnel": "yes"}
    ways = {
        1: {"nodes": [100, 101, 102], "tags": tun},
        2: {"nodes": [200, 201, 202], "tags": tun},
        3: {"nodes": [202, 203, 204], "tags": tun},
        4: {"nodes": [300, 301, 302, 303, 304], "tags": {"highway": "residential",
                                                         "tunnel": "yes", "layer": "-1"}},
        5: {"nodes": [400, 401, 402, 403, 404], "tags": {"highway": "primary",
                                                         "covered": "yes"}},
        6: {"nodes": [100, 101], "tags": {"highway": "residential",
                                          "tunnel": "building_passage"}},
        7: {"nodes": [300, 301, 302, 303, 304], "tags": {"highway": "residential",
                                                         "tunnel": "yes", "access": "private"}},
    }
    long_ = bn.long_tunnel_ways(ways, nodes)
    assert long_ == {2, 3, 4}  # 7 is not a kept way
    assert bn.is_hydro_underpass(ways[1]["tags"], 1, long_)
    assert not bn.is_hydro_underpass(ways[2]["tags"], 2, long_)
    assert not bn.is_hydro_underpass(ways[4]["tags"], 4, long_)
    assert bn.is_hydro_underpass(ways[5]["tags"], 5, long_)
    assert not bn.is_hydro_underpass(ways[6]["tags"], 6, long_)
    assert not bn.is_hydro_underpass({"highway": "primary"}, 8, long_)
    # still kept as ordinary links with the tunnel structure
    for w in (2, 4, 6):
        assert bn.keep_way(ways[w]["tags"]) and bn.structure_of(ways[w]["tags"]) == "tunnel"
    assert bn.long_tunnel_ways(ways, nodes, min_length_m=500.0) == set()


def test_orient_applies_oneway_only_when_directed():
    geom = [(41.0, 29.0), (41.0, 29.01)]
    assert bn.orient("a", "b", geom, {"oneway": "yes"}, False) == ("a", "b", geom, False)
    assert bn.orient("a", "b", geom, {"oneway": "yes"}, True) == ("a", "b", geom, True)
    assert bn.orient("a", "b", geom, {"oneway": "-1"}, True) == ("b", "a", geom[::-1], True)
    assert bn.orient("a", "b", geom, {"highway": "residential"}, True)[3] is False

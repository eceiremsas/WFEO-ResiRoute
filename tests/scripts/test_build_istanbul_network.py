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

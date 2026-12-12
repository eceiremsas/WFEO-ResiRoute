"""The second-city report is rebuilt from its JSON without a download, and stays honest."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "second_city_rize.py"
RESULT = ROOT / "docs" / "validation" / "second-city-rize.json"


def _module():
    spec = importlib.util.spec_from_file_location("second_city_rize", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_result_matches_its_report() -> None:
    r = json.loads(RESULT.read_text(encoding="utf-8"))
    md = _module().to_markdown(r)
    assert md == (RESULT.with_suffix(".md")).read_text(encoding="utf-8")
    assert "not a flood map of Rize" in md
    assert r["code_changes_needed"].startswith("none")
    counts = r["status_counts_per_vehicle_class"]
    assert set(counts) >= {"ambulance_2x4", "large_suv", "bus", "pedestrian"}
    links = r["network"]["links"]
    for c in counts.values():
        assert sum(c.values()) == links

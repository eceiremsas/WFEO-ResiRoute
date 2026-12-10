"""scripts/posthoc_istanbul.py: input verification and the frozen-vs-post-hoc table.

The model is not run on the real flooded points here: the checks use the fixture data set, the
demo network and the published frozen report.
"""

import importlib.util
import json
from pathlib import Path

import pytest

from resiroute.network.demo import build_demo_network
from resiroute.validation.measured import SchemaError, file_sha256, network_fingerprint

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "istanbul"
FROZEN = REPO / "docs" / "validation" / "istanbul-oct2026.json"


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("posthoc_istanbul",
                                                  REPO / "scripts" / "posthoc_istanbul.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_inputs_must_match_the_preregistration(script):
    net = build_demo_network()
    names = ("rain_stations.csv", "rain_profile_hourly.csv")
    prereg = {"network_sha256": network_fingerprint(net), "code_sha256": "frozen",
              "inputs_sha256": {n: file_sha256(FIX / n) for n in names}}
    notes = script.verify_frozen_inputs(prereg, net, FIX)
    assert any("POST-HOC" in n and "bypassed explicitly" in n for n in notes)
    with pytest.raises(SchemaError, match="network fingerprint"):
        script.verify_frozen_inputs({**prereg, "network_sha256": "0" * 64}, net, FIX)
    bad = {**prereg, "inputs_sha256": {names[0]: "0" * 64}}
    with pytest.raises(SchemaError, match="SHA-256"):
        script.verify_frozen_inputs(bad, net, FIX)


def test_comparison_table_is_labelled_post_hoc(script):
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    cmp = script.comparison(frozen, frozen)
    assert cmp["frozen"]["recall_at_share"] == cmp["posthoc"]["recall_at_share"]
    assert cmp["frozen"]["primary_hypothesis"]["supported"] is False
    md = script.markdown(cmp, "# title\nbody\n", 1.0)
    assert md.startswith("# ResiRoute measured validation: istanbul-oct2026 — POST-HOC")
    assert "not preregistered" in md and "no parameter was tuned" in md
    assert "| IST02 |" in md and md.rstrip().endswith("body")

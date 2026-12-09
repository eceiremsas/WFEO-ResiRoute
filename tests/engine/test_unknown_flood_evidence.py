"""A link without flood data keeps the closure that other hazard evidence establishes."""

import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from resiroute.core.status import LinkStatus
from resiroute.decision import safety_closures
from resiroute.engine import assess_passability
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FloodPlugin
from resiroute.hazards.field_reports import FieldReport, FieldReportPlugin
from resiroute.network.demo import build_demo_network

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def result():
    net = build_demo_network()
    scenario = ScenarioLibrary().find(50, 60, "uniform", "working", "wet")
    flood = FloodPlugin(scenario, NOW - timedelta(minutes=10), n_samples=100).assess(net, NOW)
    # Two links added after the flood run: the flood assessment has no data for them.
    template = net.links[sorted(net.links)[0]]
    for lid in ("X-verified", "X-driver"):
        net.links[lid] = dataclasses.replace(template, link_id=lid, hydro=None)
    reports = FieldReportPlugin([
        FieldReport("FR-V", "X-verified", "tree", NOW - timedelta(minutes=5), "crew",
                    verified_at=NOW),
        FieldReport("FR-D", "X-driver", "accident", NOW, "driver"),
    ]).assess(net, NOW)
    return net, assess_passability(net, [flood, reports], NOW, vehicles=["car"])


def test_verified_report_closes_a_link_without_flood_data(result):
    _, p = result
    st = p.state("X-verified", "car")
    assert st.status is LinkStatus.CLOSED
    assert st.p_block is None and not st.data_current


def test_weak_evidence_without_flood_data_stays_likely_closed(result):
    _, p = result
    st = p.state("X-driver", "car")
    assert st.status is LinkStatus.LIKELY_CLOSED and st.p_block is None


def test_safety_closures_order_status_then_probability_unknown_last(result):
    net, p = result
    closures = safety_closures(net, p)
    ids = [c["link_id"] for c in closures]
    closed = [c for c in closures if c["status"] == "closed"]
    likely = [c for c in closures if c["status"] == "likely_closed"]
    assert closures == closed + likely
    assert closed[-1]["link_id"] == "X-verified"
    assert likely[-1]["link_id"] == "X-driver"
    for group in (closed, likely):
        probs = [c["p_block"] for c in group if c["p_block"] is not None]
        assert probs == sorted(probs, reverse=True)
    assert ids.index("X-verified") < ids.index("X-driver")

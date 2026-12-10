import json
from datetime import timedelta

import pytest

from resiroute.decision import DecisionRegister, DecisionStatus, RecommendationKind
from resiroute.demo_data import (
    EVENT_TIME,
    OBSERVED_3H_MM_2026_10_14,
    demo_field_reports,
    demo_library,
)
from resiroute.flood.selection import select_scenario
from resiroute.hazards import FieldReportPlugin, FloodPlugin
from resiroute.network.demo import build_demo_network
from resiroute.pipeline import register_recommendations, run_scenario


@pytest.fixture(scope="module")
def run():
    net = build_demo_network()
    lib = demo_library()
    sel = select_scenario(lib, OBSERVED_3H_MM_2026_10_14, duration_min=180, uncertain=True)
    plugins = [
        FloodPlugin(sel.selected, EVENT_TIME - timedelta(minutes=15), n_samples=200),
        FieldReportPlugin(demo_field_reports(net)),
    ]
    return run_scenario(net, plugins, EVENT_TIME, sel.selected.scenario_id,
                        sel.selected.describe_tr(), with_sensitivity=True,
                        scenario_meta=sel.selected.to_dict())


def test_selection_picks_north_pattern():
    sel = select_scenario(demo_library(), OBSERVED_3H_MM_2026_10_14, duration_min=180)
    assert sel.matched.pattern.key == "north_convective"


def test_run_brief_is_json_serialisable(run):
    brief = run.brief()
    text = json.dumps(brief, ensure_ascii=False)
    assert "ambulance" in brief["coverage"]
    assert brief["provenance"] == "synthetic"
    routing = brief["routing"]
    assert routing["emergency_p_max"] == 0.3 and routing["rain_intensity_mm_h"] > 0
    assert 0.94 <= routing["rain_speed_factor"] < 1.0
    assert len(text) > 1000


def test_run_shows_distinctive_finding_and_access_loss(run):
    brief = run.brief()
    assert brief["differential"]["open_for_large_suv_closed_for_ambulance_2x4"]
    amb = brief["coverage"]["ambulance"]
    assert amb["impacted"]["coverage"] < amb["baseline"]["coverage"]
    assert amb["after_relocation"] >= amb["impacted"]["coverage"]
    assert "identical_share" in brief["relocation"]["ambulance"]["sensitivity"]


def test_recommendations_wait_for_approval(run):
    reg = DecisionRegister()
    recs = register_recommendations(run, reg)
    kinds = {r.kind for r in recs}
    assert RecommendationKind.TEAM_MOVE in kinds
    assert RecommendationKind.CIVIL_CLOSURE in kinds
    assert RecommendationKind.PUBLIC_ALERT in kinds
    assert all(r.status is DecisionStatus.PROPOSED for r in recs)
    assert reg.audit.verify() is None


def test_demo_service_never_labels_synthetic_inputs_as_measured():
    """Contract C6: demonstration inputs are synthetic in every run of the demo service."""
    from resiroute.service import AVAILABLE_HAZARDS, ResiRouteService

    svc = ResiRouteService(n_samples=20)
    sid = svc.live_selection()["selected"]
    run = svc.run(sid, AVAILABLE_HAZARDS)
    brief = run.brief()
    assert {h["plugin"] for h in brief["hazards"]} == set(AVAILABLE_HAZARDS)
    for hazard in brief["hazards"]:
        assert hazard["provenance"] == "synthetic", hazard["plugin"]
    assert brief["provenance"] == "synthetic"
    assert svc.live_selection()["observed_provenance"] == "synthetic"
    wallet = svc.wallet_demo()
    assert "measured" not in wallet["aggregate"]["provenance"]
    assert "measured" not in json.dumps(brief)


def test_brief_reports_expected_next_to_deterministic(run):
    amb = run.brief()["coverage"]["ambulance"]
    exp = amb["expected"]
    assert exp["deterministic"] == amb["impacted"]["coverage"]
    assert exp["expected_planned_route"] <= exp["expected_rerouting"] + 1e-9

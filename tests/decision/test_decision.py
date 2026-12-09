import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from resiroute.core.status import LinkStatus
from resiroute.decision import (
    AuditLog,
    DecisionError,
    DecisionRegister,
    DecisionStatus,
    RecommendationKind,
    corridor_priority_closures,
    emergency_corridors,
    reopening_candidates,
    require_approved,
    safety_closures,
)
from resiroute.engine import assess_passability
from resiroute.flood.scenarios import ScenarioLibrary
from resiroute.hazards import FloodPlugin, ObservedFloodPlugin
from resiroute.network.demo import build_demo_network

NOW = datetime(2026, 10, 14, 6, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def net():
    return build_demo_network()


@pytest.fixture(scope="module")
def flood(net):
    s = ScenarioLibrary().find(50, 60, "uniform", "working", "wet")
    return FloodPlugin(s, NOW - timedelta(minutes=10), n_samples=200).assess(net, NOW)


@pytest.fixture(scope="module")
def heavy(net, flood):
    return assess_passability(net, [flood], NOW)


def test_audit_chain_detects_tampering(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append("a", "propose", "R1", {"x": 1})
    log.append("op", "approve", "R1")
    assert log.verify() is None
    reloaded = AuditLog(tmp_path / "audit.jsonl")
    assert len(reloaded) == 2 and reloaded.verify() is None
    reloaded._entries[0] = dataclasses.replace(reloaded._entries[0], details={"x": 2})
    assert reloaded.verify() == 0
    with pytest.raises(ValueError):
        log.append("", "x", "y")


def test_workflow_requires_human_approval():
    reg = DecisionRegister()
    rec = reg.propose(RecommendationKind.CIVIL_CLOSURE, "Kapat", "Close", "why", {}, "S1", 0.9)
    with pytest.raises(DecisionError):
        require_approved([rec])
    with pytest.raises(DecisionError):
        reg.approve(rec.rec_id, "")
    with pytest.raises(DecisionError):
        reg.approve(rec.rec_id, "resiroute-engine")
    reg.approve(rec.rec_id, "AFAD operatör 7", "onaylandı")
    assert rec.status is DecisionStatus.APPROVED and rec.decided_by == "AFAD operatör 7"
    assert require_approved([rec]) == [rec]
    with pytest.raises(DecisionError):
        reg.reject(rec.rec_id, "someone")
    assert [e.action for e in reg.audit.entries] == ["propose", "approve"]
    assert reg.audit.verify() is None
    with pytest.raises(DecisionError):
        reg.get("R9999")


@pytest.mark.parametrize("name", [" resiroute-engine", "resiroute-engine ",
                                  "\tresiroute-engine\n"])
def test_engine_cannot_approve_behind_whitespace(name):
    reg = DecisionRegister()
    rec = reg.propose(RecommendationKind.CIVIL_CLOSURE, "Kapat", "Close", "why", {}, "S1", 0.9)
    with pytest.raises(DecisionError):
        reg.approve(rec.rec_id, name)
    assert rec.status is DecisionStatus.PROPOSED
    assert [e.action for e in reg.audit.entries] == ["propose"]


def test_rejection_and_filtering():
    reg = DecisionRegister()
    a = reg.propose(RecommendationKind.TEAM_MOVE, "a", "a", "", {}, "S")
    b = reg.propose(RecommendationKind.CIVIL_CLOSURE, "b", "b", "", {}, "S")
    reg.reject(a.rec_id, "op")
    reg.approve(b.rec_id, "op")
    assert reg.approved() == [b]
    assert reg.approved(RecommendationKind.TEAM_MOVE) == []


def test_emergency_corridors_are_civil_blocked_but_emergency_open(heavy, net):
    corridors = emergency_corridors(net, heavy)
    assert corridors
    for c in corridors:
        assert heavy.status(c["link_id"], "car") is not LinkStatus.NO_KNOWN_OBSTRUCTION
        for v in c["open_for"]:
            assert heavy.status(c["link_id"], v) is LinkStatus.NO_KNOWN_OBSTRUCTION


def test_safety_closures_sorted_by_probability(heavy, net):
    closures = safety_closures(net, heavy)
    assert closures
    probs = [c["p_block"] for c in closures]
    assert probs == sorted(probs, reverse=True)


def test_corridor_priority_closures_have_positive_gain(heavy, net):
    ranked = corridor_priority_closures(net, heavy, top_n=3)
    assert len(ranked) <= 3
    for r in ranked:
        assert r["coverage_gain"] > 0


def test_reopening_candidates(net, flood, heavy):
    closed = heavy.links_with_status("car", LinkStatus.CLOSED)[:2]
    obs = ObservedFloodPlugin(set(), set(closed), NOW).assess(net, NOW)
    result = assess_passability(net, [flood, obs], NOW, vehicles=["car"])
    cands = reopening_candidates(net, result)
    assert {c["link_id"] for c in cands} == set(closed)


def test_run_fingerprint_tracks_ids_kinds_and_payloads():
    from resiroute.decision import run_fingerprint

    def recs(payload_b):
        reg = DecisionRegister()
        a = reg.propose(RecommendationKind.PUBLIC_ALERT, "a", "a", "", {"x": 1}, "S")
        b = reg.propose(RecommendationKind.CIVIL_CLOSURE, "b", "b", "", payload_b, "S")
        return [a, b]

    fp = run_fingerprint(recs({"link_id": "L1"}))
    assert len(fp) == 12 and int(fp, 16) >= 0
    assert run_fingerprint(recs({"link_id": "L1"})) == fp          # deterministic
    assert run_fingerprint(list(reversed(recs({"link_id": "L1"})))) == fp  # order-free input
    assert run_fingerprint(recs({"link_id": "L2"})) != fp
    swapped = recs({"link_id": "L1"})
    swapped[0].kind = RecommendationKind.EMERGENCY_CORRIDOR
    assert run_fingerprint(swapped) != fp


@pytest.mark.parametrize("value", [1.0, 1e-7, True, None, {"a": "b"}, [1], 2**53])
def test_audit_details_reject_values_the_browser_cannot_reserialise(value):
    log = AuditLog()
    with pytest.raises(TypeError):
        log.append("op", "approve", "R1", {"v": value})
    assert len(log) == 0


def test_audit_details_accept_str_list_and_int():
    log = AuditLog()
    log.append("op", "approve", "R1", {"note": "ş", "ids": ["a", "b"], "n": -3, "e": ""})
    assert log.verify() is None

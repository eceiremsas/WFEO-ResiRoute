"""Application service: run cache, approved outputs, concurrency."""

import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from resiroute.decision.audit import AuditChainError, AuditLog
from resiroute.service import ResiRouteService


@pytest.fixture(scope="module")
def svc():
    return ResiRouteService(n_samples=40)


@pytest.fixture(scope="module")
def sid(svc):
    return svc.live_selection()["selected"]


def test_run_cache_key_includes_every_option(svc, sid):
    default = svc.run(sid)
    assert svc.run(sid) is default                        # identical request: cached
    assert sum(len(p["moves"]) for p in default.brief()["relocation"].values()) > 0
    none = svc.run(sid, max_moves=0)
    assert none is not default
    assert all(not p["moves"] for p in none.brief()["relocation"].values())
    sens = svc.run(sid, with_sensitivity=True)
    assert sens is not default and sens is not none
    ids = {r.scenario_meta["run_id"] for r in (default, none, sens)}
    assert len(ids) == 3
    assert default.scenario_meta["run_id"] == ResiRouteService.run_id(
        sid, ("flood", "field_reports"))                  # default id keeps its old form
    assert svc.get_run(none.scenario_meta["run_id"]) is none


def test_concurrent_runs_register_recommendations_once(sid):
    svc = ResiRouteService(n_samples=20)
    barrier = threading.Barrier(4)

    def go():
        barrier.wait()
        return svc.run(sid)

    with ThreadPoolExecutor(4) as pool:
        runs = list(pool.map(lambda _: go(), range(4)))
    assert all(r is runs[0] for r in runs)
    rid = runs[0].scenario_meta["run_id"]
    assert len(svc.register) == len(svc.run_recs[rid])   # no orphaned proposals
    assert len(svc.recommendations(rid)) == len(svc.register)


def test_concurrent_approvals_keep_the_audit_chain_intact(tmp_path, sid):
    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)                           # provoke interleaving
    try:
        svc = ResiRouteService(n_samples=20, audit_path=tmp_path / "audit.jsonl")
        recs = svc.recommendations(svc.run(sid).scenario_meta["run_id"])
        barrier = threading.Barrier(8)

        def approve(i):
            barrier.wait()
            for r in recs[i::8]:
                svc.register.approve(r.rec_id, f"op{i}")

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(approve, range(8)))
    finally:
        sys.setswitchinterval(old)
    audit = svc.register.audit
    assert audit.verify() is None
    assert [e.sequence for e in audit.entries] == list(range(len(audit)))
    assert sum(e.action == "approve" for e in audit.entries) == len(recs)
    assert AuditLog(tmp_path / "audit.jsonl").verify() is None


def test_audit_path_round_trip(tmp_path, sid):
    path = tmp_path / "audit.jsonl"
    first = ResiRouteService(n_samples=20, audit_path=path)
    recs = first.recommendations(first.run(sid).scenario_meta["run_id"])
    first.register.approve(recs[0].rec_id, "AFAD op")
    assert path.exists()
    n = len(first.register.audit)

    second = ResiRouteService(n_samples=20, audit_path=path)
    assert len(second.register.audit) == n and second.register.audit.verify() is None
    again = second.recommendations(second.run(sid).scenario_meta["run_id"])
    old_ids = {r.rec_id for r in recs}
    assert not old_ids & {r.rec_id for r in again}      # numbering continues, no reuse
    assert min(r.rec_id for r in again) == f"R{len(recs) + 1:04d}"
    assert AuditLog(path).verify() is None and len(AuditLog(path)) > n

    lines = path.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].replace('"propose"', '"approve"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(AuditChainError, match="entry 1"):
        ResiRouteService(n_samples=20, audit_path=path)


def test_empty_audit_log_with_a_path_is_not_replaced(tmp_path):
    from resiroute.decision import DecisionRegister, RecommendationKind

    log = AuditLog(tmp_path / "a.jsonl")
    assert len(log) == 0
    reg = DecisionRegister(log)
    assert reg.audit is log
    reg.propose(RecommendationKind.TEAM_MOVE, "a", "a", "", {}, "S")
    assert len(AuditLog(tmp_path / "a.jsonl")) == 1


def test_public_sms_is_blocked_with_a_reason_until_a_safety_closure_is_approved(sid):
    """Same as the offline dashboard: no "0 yol kapali" text, but a flag that says why."""
    from resiroute.decision import RecommendationKind

    svc = ResiRouteService(n_samples=20)
    rid = svc.run(sid).scenario_meta["run_id"]
    recs = svc.recommendations(rid)
    assert "public_blocked" not in svc.sms(rid)          # nothing approved: nothing to block
    alert = next(r for r in recs if r.kind is RecommendationKind.PUBLIC_ALERT)
    svc.register.approve(alert.rec_id, "op")
    safety = set(alert.payload["closed_links"])
    other = [r for r in recs if r.kind is RecommendationKind.CIVIL_CLOSURE
             and r.payload["link_id"] not in safety]
    for r in other:                                      # closures the alert does not announce
        svc.register.approve(r.rec_id, "op")
    out = svc.sms(rid)
    assert "public" not in out and out["public_blocked"] is True
    assert "closure" in out["public_blocked_reason"]
    with pytest.raises(LookupError):
        svc.cap_xml(rid)
    first = next(r for r in recs if r.kind is RecommendationKind.CIVIL_CLOSURE
                 and r.payload["link_id"] in safety)
    svc.register.approve(first.rec_id, "op")
    out = svc.sms(rid)
    assert " 1 yol kapali" in out["public"] and "public_blocked" not in out


def test_invalid_runs_leave_no_state_behind(sid):
    svc = ResiRouteService(n_samples=20)
    for i in range(5):
        with pytest.raises(ValueError):
            svc.run(sid, ("flood", f"bogus{i}"))
        with pytest.raises(KeyError):
            svc.run(f"nope{i}", ("flood",))
    assert svc._run_locks == {} and svc.runs == {}

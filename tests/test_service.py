"""Application service: run cache, approved outputs, concurrency."""

import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from resiroute.decision.audit import AuditLog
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

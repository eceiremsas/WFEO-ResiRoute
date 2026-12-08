"""Application service: run cache, approved outputs, concurrency."""

import pytest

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

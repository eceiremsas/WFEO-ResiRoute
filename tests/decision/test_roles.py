import pytest

from resiroute.decision.roles import (
    ROLES,
    RoleError,
    approving_roles,
    check_role,
    role_label,
)


def test_each_kind_has_its_competent_role():
    assert approving_roles("team_move", {"service": "ambulance"}) == ("skkm",)
    assert approving_roles("team_move", {"service": "fire"}) == ("itfaiye",)
    assert approving_roles("public_alert", {}) == ("valilik",)
    assert approving_roles("civil_closure", {}, "arterial") == ("emniyet", "ibb_ulasim")
    assert approving_roles("civil_closure", {}, "motorway") == ("kgm",)
    assert approving_roles("emergency_corridor", {}, "trunk") == ("kgm",)


def test_akom_coordinates_but_approves_nothing():
    kinds = [("team_move", {"service": "ambulance"}), ("team_move", {"service": "fire"}),
             ("public_alert", {}), ("civil_closure", {}), ("reopen_candidate", {})]
    assert all("akom" not in approving_roles(k, p) for k, p in kinds)
    with pytest.raises(RoleError):
        check_role("akom", approving_roles("public_alert", {}), "R0001")


def test_check_role_refuses_unknown_and_mismatched_roles():
    check_role("skkm", ("skkm",))
    with pytest.raises(RoleError, match="unknown role"):
        check_role("kkm", ("skkm",))
    with pytest.raises(RoleError, match="Police"):
        check_role("emniyet", ("skkm",), "R0002")
    assert role_label("skkm") == ROLES["skkm"]["tr"] and role_label("x") == "x"

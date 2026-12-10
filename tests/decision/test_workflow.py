

def test_stale_proposal_cannot_be_approved_but_can_be_rejected():
    from datetime import timedelta

    import pytest

    from resiroute.decision.workflow import (
        VALID_FOR,
        DecisionError,
        DecisionRegister,
        RecommendationKind,
    )

    reg = DecisionRegister()
    old = reg.propose(RecommendationKind.CIVIL_CLOSURE, "a", "a", "why", {}, "S")
    fresh = reg.propose(RecommendationKind.CIVIL_CLOSURE, "b", "b", "why", {}, "S")
    old.created_at -= VALID_FOR + timedelta(minutes=1)
    assert old.to_dict()["valid_until"] == old.valid_until.isoformat()
    with pytest.raises(DecisionError, match="expired"):
        reg.approve(old.rec_id, "Operator")
    reg.reject(old.rec_id, "Operator")
    reg.approve(fresh.rec_id, "Operator")

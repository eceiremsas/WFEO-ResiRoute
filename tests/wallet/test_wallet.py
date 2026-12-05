import ast
import pathlib
from datetime import UTC, datetime, timedelta

import pytest

import resiroute
from resiroute.wallet import (
    AlertWindow,
    Tap,
    aggregate_report,
    compute_wallets,
    green_points,
    habit_baseline,
    pseudonymise,
)
from resiroute.wallet.credits import (
    GREEN_DAILY_CAP,
    MONTHLY_CAP,
    RESILIENCE_ALERT_CAP,
    RESILIENCE_DEFERRAL_POINTS,
)
from resiroute.wallet.synthetic import demo_alert, synthetic_taps

ALERT_START = datetime(2026, 10, 14, 7, 0, tzinfo=UTC)  # Wednesday


def tap(card, t, mode="bus", exposed=True, km=8.0, fare=27.0):
    return Tap(card, t, mode, "L", "Beykoz", km, fare, exposed)


def weekly_bus_habit(card, weeks=4):
    return [tap(card, ALERT_START - timedelta(weeks=w) + timedelta(minutes=10))
            for w in range(1, weeks + 1)]


def test_pseudonymise_is_salted_and_stable():
    a = pseudonymise("1234", "s1")
    assert a == pseudonymise("1234", "s1") != pseudonymise("1234", "s2")
    assert "1234" not in a
    with pytest.raises(ValueError):
        pseudonymise("1234", "")


def test_green_points_reward_low_emission_paid_trips():
    pts_metro, saved = green_points(tap("c", ALERT_START, "metro", False))
    pts_bus, _ = green_points(tap("c", ALERT_START, "bus"))
    assert pts_metro > pts_bus > 0 and saved > 0
    assert green_points(tap("c", ALERT_START, "bus", fare=0.0)) == (0.0, 0.0)


def test_green_daily_cap():
    taps = [tap("c", ALERT_START - timedelta(days=2) + timedelta(minutes=i), "metro", False, 30)
            for i in range(10)]
    w = compute_wallets(taps)["c"]
    assert w.green_points == pytest.approx(GREEN_DAILY_CAP)


def test_monthly_cap():
    start = datetime(2026, 3, 1, 8, tzinfo=UTC)
    taps = [tap("c", start + timedelta(days=d, minutes=i), "metro", False, 30)
            for d in range(28) for i in range(5)]
    assert compute_wallets(taps)["c"].total_points == pytest.approx(MONTHLY_CAP)


def test_resilience_rewards_deferral_against_own_habit():
    alert = AlertWindow("A", ALERT_START, ALERT_START + timedelta(hours=2), frozenset({"Beykoz"}),
                        True)
    taps = weekly_bus_habit("c")  # habit: 1 bus trip in the slot, then defers on alert day
    assert habit_baseline(taps, alert)["c"]["road"] == pytest.approx(1.0)
    w = compute_wallets(taps, [alert])["c"]
    assert w.resilience_points == pytest.approx(RESILIENCE_DEFERRAL_POINTS)


def test_resilience_requires_approved_alert():
    alert = AlertWindow("A", ALERT_START, ALERT_START + timedelta(hours=2), frozenset(), False)
    w = compute_wallets(weekly_bus_habit("c"), [alert])["c"]
    assert w.resilience_points == 0


def test_no_reward_for_travel_on_exposed_lines_during_alert():
    alert = AlertWindow("A", ALERT_START, ALERT_START + timedelta(hours=2), frozenset(), True)
    taps = weekly_bus_habit("c") + [tap("c", ALERT_START + timedelta(minutes=10))]
    w = compute_wallets(taps, [alert])["c"]
    assert w.resilience_points == 0
    assert all(e.day != ALERT_START.date() for e in w.entries)


def test_resilience_alert_cap():
    alert = AlertWindow("A", ALERT_START, ALERT_START + timedelta(hours=2), frozenset(), True)
    taps = [tap("c", ALERT_START - timedelta(weeks=w) + timedelta(minutes=i))
            for w in range(1, 5) for i in range(20)]  # habit: 20 trips per slot
    w = compute_wallets(taps, [alert])["c"]
    assert w.resilience_points <= RESILIENCE_ALERT_CAP


def test_enrolment_is_voluntary():
    assert compute_wallets(weekly_bus_habit("c"), enrolled=set()) == {}


def test_synthetic_population_and_k_anonymity():
    alert = demo_alert(ALERT_START)
    taps, districts = synthetic_taps(alert, n_cards=80)
    wallets = compute_wallets(taps, [alert])
    assert sum(w.resilience_points for w in wallets.values()) > 0
    report = aggregate_report(wallets, districts, k=10)
    assert all(v["cards"] >= 10 for v in report["districts"].values())
    strict = aggregate_report(wallets, districts, k=1000)
    assert strict["districts"] == {} and strict["suppressed_cards"] == len(wallets)


def _imports(package_dir: pathlib.Path) -> set[str]:
    names: set[str] = set()
    for py in package_dir.rglob("*.py"):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
            elif isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
    return names


def test_wallet_and_routing_are_independent():
    """Ethics rule: credits never influence safe-route computation."""
    root = pathlib.Path(resiroute.__file__).parent
    assert not any(m.startswith("resiroute.engine") for m in _imports(root / "wallet"))
    assert not any(m.startswith("resiroute.wallet") for m in _imports(root / "engine"))

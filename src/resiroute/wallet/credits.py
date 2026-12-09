"""Single wallet, two modes: Green and Resilience credits (proposal, section 8).

=============  ===========================  ========================================  ==========================
Mode           Trigger                      Rewarded behaviour                        Verification
=============  ===========================  ========================================  ==========================
Green          every day                    public transport, bike, shared mobility   fare-card tap record
                                            instead of the car
Resilience     approved disaster alert only postponing the trip, shifting to a safe   deviation from the card's
                                            rail line, not using emergency corridors  own previous 4-week habit
=============  ===========================  ========================================  ==========================

Rules enforced here:

* **No GPS.** Every trip is a paid card tap; a fake trip has a cost.
* **Caps.** Daily and monthly caps and the habit baseline limit abuse.
* **Payment.** Points convert to transit balance — the municipality spends spare capacity,
  not cash.
* **Ethics.** Points never reward approaching a hazard (trips on flood-exposed lines during an
  alert earn nothing) and never influence safe-route computation (this package does not import
  the routing engine and vice versa).
* **Privacy (KVKK).** Voluntary enrolment, pseudonymised card identifiers, aggregate reporting
  with k-anonymity, no personal location.

Emission savings are **estimates** based on published average factors and are labelled as such.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from resiroute.provenance import Provenance

EMISSION_KG_PER_PKM: dict[str, float] = {
    "car": 0.170,
    "bus": 0.100,
    "metro": 0.030,
    "rail": 0.035,
    "tram": 0.030,
    "ferry": 0.110,
    "bike": 0.0,
}
"""Average kg CO2e per passenger-km (DEFRA-type factors; replace with official national factors)."""

GREEN_BASE_POINTS = 2.0
GREEN_POINTS_PER_KG = 10.0
GREEN_DAILY_CAP = 20.0
RESILIENCE_DEFERRAL_POINTS = 5.0
RESILIENCE_SAFE_SHIFT_POINTS = 3.0
RESILIENCE_ALERT_CAP = 30.0
MONTHLY_CAP = 300.0
POINTS_PER_CURRENCY_UNIT = 10.0
"""100 points = 10 TRY transit balance."""
BASELINE_WEEKS = 4
K_ANONYMITY = 10


def pseudonymise(card_number: str, salt: str) -> str:
    """Salted SHA-256 pseudonym of a card number (the raw number is never stored)."""
    if not salt:
        raise ValueError("a secret salt is required")
    return hashlib.sha256(f"{salt}:{card_number}".encode()).hexdigest()[:24]


@dataclass(frozen=True)
class Tap:
    card: str
    """Pseudonymised card identifier."""
    tapped_at: datetime
    mode: str
    line_id: str
    district: str
    distance_km: float
    """Fare-zone distance estimate (no GPS)."""
    fare_paid: float
    flood_exposed_line: bool = True


@dataclass(frozen=True)
class AlertWindow:
    """An approved disaster alert (the resilience mode is active only inside it)."""

    alert_id: str
    start: datetime
    end: datetime
    districts: frozenset[str]
    approved: bool

    def contains(self, t: datetime) -> bool:
        return self.start <= t < self.end


@dataclass
class LedgerEntry:
    card: str
    day: date
    mode: str
    points: float
    reason: str
    provenance: Provenance = Provenance.ESTIMATE


@dataclass
class WalletStatement:
    card: str
    green_points: float = 0.0
    resilience_points: float = 0.0
    entries: list[LedgerEntry] = field(default_factory=list)

    @property
    def total_points(self) -> float:
        return self.green_points + self.resilience_points

    @property
    def transit_balance(self) -> float:
        return round(self.total_points / POINTS_PER_CURRENCY_UNIT, 2)

    def to_dict(self) -> dict:
        return {
            "card": self.card,
            "green_points": round(self.green_points, 2),
            "resilience_points": round(self.resilience_points, 2),
            "total_points": round(self.total_points, 2),
            "transit_balance_try": self.transit_balance,
            "entries": len(self.entries),
        }


def green_points(tap: Tap) -> tuple[float, float]:
    """Points and estimated kg CO2e saved for one verified trip."""
    if tap.fare_paid <= 0 and tap.mode != "bike":
        return 0.0, 0.0
    saved = max(0.0, tap.distance_km * (EMISSION_KG_PER_PKM["car"]
                                        - EMISSION_KG_PER_PKM.get(tap.mode, 0.17)))
    return GREEN_BASE_POINTS + saved * GREEN_POINTS_PER_KG, saved


def _same_slot(t: datetime, ref: datetime, window: AlertWindow) -> bool:
    """True if ``t`` falls in the alert's time-of-day slot on the same weekday as ``ref``."""
    if t.weekday() != ref.weekday():
        return False
    start = window.start.time()
    end = (window.end - timedelta(microseconds=1)).time()
    return start <= t.time() <= end if start <= end else (t.time() >= start or t.time() <= end)


def habit_baseline(taps: Iterable[Tap], window: AlertWindow) -> dict[str, dict[str, float]]:
    """Average road-mode and safe-mode taps per card in the alert slot over the previous 4 weeks."""
    counts: dict[str, dict[str, float]] = defaultdict(lambda: {"road": 0.0, "safe": 0.0})
    lookback = window.start - timedelta(weeks=BASELINE_WEEKS)
    for tap in taps:
        if lookback <= tap.tapped_at < window.start and _same_slot(tap.tapped_at, window.start,
                                                                   window):
            counts[tap.card]["road" if tap.flood_exposed_line else "safe"] += 1
    return {card: {k: v / BASELINE_WEEKS for k, v in c.items()} for card, c in counts.items()}


def compute_wallets(
    taps: Iterable[Tap],
    alerts: Iterable[AlertWindow] = (),
    enrolled: set[str] | None = None,
    tap_provenance: Provenance = Provenance.MEASURED,
) -> dict[str, WalletStatement]:
    """Compute green and resilience points for enrolled cards with all caps applied.

    ``tap_provenance`` labels the card taps (``SYNTHETIC`` for demonstration taps); resilience
    credits, which are counted from taps, carry that label.
    """
    taps = sorted(taps, key=lambda t: t.tapped_at)
    alerts = [a for a in alerts if a.approved]
    wallets: dict[str, WalletStatement] = {}
    daily_green: dict[tuple[str, date], float] = defaultdict(float)
    monthly: dict[tuple[str, int, int], float] = defaultdict(float)

    def credit(card: str, day: date, mode: str, pts: float, reason: str,
               prov: Provenance = Provenance.ESTIMATE) -> float:
        key = (card, day.year, day.month)
        pts = max(0.0, min(pts, MONTHLY_CAP - monthly[key]))
        if pts <= 0:
            return 0.0
        monthly[key] += pts
        w = wallets.setdefault(card, WalletStatement(card))
        if mode == "green":
            w.green_points += pts
        else:
            w.resilience_points += pts
        w.entries.append(LedgerEntry(card, day, mode, pts, reason, prov))
        return pts

    in_alert = lambda t: any(a.contains(t.tapped_at) for a in alerts)  # noqa: E731
    for tap in taps:
        if enrolled is not None and tap.card not in enrolled:
            continue
        if in_alert(tap) and tap.flood_exposed_line:
            continue  # ethics: never reward travel on exposed lines during an alert
        pts, saved = green_points(tap)
        day = tap.tapped_at.date()
        allowed = max(0.0, GREEN_DAILY_CAP - daily_green[(tap.card, day)])
        granted = credit(tap.card, day, "green", min(pts, allowed),
                         f"{tap.mode} {tap.line_id}: ~{saved:.2f} kg CO2e saved (estimate)")
        daily_green[(tap.card, day)] += granted

    for alert in alerts:
        baseline = habit_baseline(taps, alert)
        actual: dict[str, dict[str, float]] = defaultdict(lambda: {"road": 0.0, "safe": 0.0})
        for tap in taps:
            if alert.contains(tap.tapped_at):
                actual[tap.card]["road" if tap.flood_exposed_line else "safe"] += 1
        for card, base in baseline.items():
            if enrolled is not None and card not in enrolled:
                continue
            got = actual.get(card, {"road": 0.0, "safe": 0.0})
            deferred = max(0.0, base["road"] - got["road"])
            shifted = max(0.0, got["safe"] - base["safe"])
            shifted = min(shifted, deferred) if deferred else 0.0  # a shift must replace a trip
            pts = deferred * RESILIENCE_DEFERRAL_POINTS + shifted * RESILIENCE_SAFE_SHIFT_POINTS
            pts = min(pts, RESILIENCE_ALERT_CAP)
            if pts > 0:
                credit(card, alert.start.date(), "resilience", pts,
                       f"alert {alert.alert_id}: {deferred:.2f} road trips avoided, "
                       f"{shifted:.2f} shifted to safe rail vs 4-week habit",
                       tap_provenance)
    return wallets


def aggregate_report(
    wallets: Mapping[str, WalletStatement],
    card_district: Mapping[str, str],
    k: int = K_ANONYMITY,
    tap_provenance: Provenance = Provenance.MEASURED,
) -> dict:
    """District totals with k-anonymity: groups smaller than ``k`` cards are suppressed."""
    groups: dict[str, list[WalletStatement]] = defaultdict(list)
    for card, w in wallets.items():
        groups[card_district.get(card, "unknown")].append(w)
    districts = {}
    suppressed = 0
    for d, ws in sorted(groups.items()):
        if len(ws) < k:
            suppressed += len(ws)
            continue
        districts[d] = {
            "cards": len(ws),
            "green_points": round(sum(w.green_points for w in ws), 1),
            "resilience_points": round(sum(w.resilience_points for w in ws), 1),
            "transit_balance_try": round(sum(w.transit_balance for w in ws), 2),
        }
    return {
        "k_anonymity": k,
        "districts": districts,
        "suppressed_cards": suppressed,
        "total_cards": len(wallets),
        "total_points": round(sum(w.total_points for w in wallets.values()), 1),
        "provenance": f"estimate (emissions), {tap_provenance.value} (taps)",
    }

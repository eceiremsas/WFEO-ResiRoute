"""Synthetic fare-card taps (SYNTHETIC — for demonstration and tests only).

Generates five weeks of commuting taps for a population of pseudonymous cards. During the alert
window a share of cards postpones trips or shifts from buses to the underground metro, which is
the behaviour the resilience credit is designed to reward.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from resiroute.wallet.credits import AlertWindow, Tap, pseudonymise

DISTRICTS = ("Beykoz", "Çekmeköy", "Ümraniye", "Üsküdar")
BUS_LINES = {"Beykoz": "BUS-15B", "Çekmeköy": "BUS-9C", "Ümraniye": "BUS-14A",
             "Üsküdar": "BUS-22K"}
FARE = 27.0


def synthetic_taps(
    alert: AlertWindow,
    n_cards: int = 200,
    seed: int = 8,
    deferral_share: float = 0.35,
    shift_share: float = 0.25,
) -> tuple[list[Tap], dict[str, str]]:
    """Return ``(taps, card_district)`` covering 4 weeks before the alert and the alert day."""
    rng = np.random.default_rng(seed)
    taps: list[Tap] = []
    card_district: dict[str, str] = {}
    first_day = alert.start - timedelta(weeks=4)
    for i in range(n_cards):
        card = pseudonymise(f"SYNTH-{i:05d}", "demo-salt")
        district = DISTRICTS[i % len(DISTRICTS)]
        card_district[card] = district
        uses_metro = district != "Beykoz" and rng.random() < 0.3
        depart_min = int(rng.integers(-30, 30))
        behaviour = rng.random()
        for d in range(29):
            day = first_day + timedelta(days=d)
            if day.weekday() >= 5:
                continue
            t = day.replace(hour=alert.start.hour, minute=alert.start.minute) + timedelta(
                minutes=max(0, depart_min))
            in_alert_day = day.date() == alert.start.date()
            mode, line, exposed = ("metro", "M5", False) if uses_metro else (
                "bus", BUS_LINES[district], True)
            if in_alert_day and not uses_metro:
                if behaviour < deferral_share:
                    continue  # postponed
                if behaviour < deferral_share + shift_share and district != "Beykoz":
                    mode, line, exposed = "metro", "M5", False
            taps.append(Tap(card, t, mode, line, district, float(rng.uniform(4, 14)), FARE,
                            exposed))
    return taps, card_district


def demo_alert(start: datetime) -> AlertWindow:
    return AlertWindow("ALERT-DEMO", start, start + timedelta(hours=3), frozenset(DISTRICTS), True)

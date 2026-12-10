"""Human-in-the-loop decision workflow (proposal, sections 6.3 and 12).

The system recommends; it does not command. No recommendation takes effect automatically: each
one enters force only through an explicit human approval, and every step is written to the
audit log. Dissemination channels accept only approved decisions.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from resiroute.decision.audit import AuditLog

SYSTEM_ACTOR = "resiroute-engine"
VALID_FOR = timedelta(hours=3)
"""How long a proposal may be approved (assumption: the 180-minute design storm of the scenario
it was computed for). Afterwards the hazard picture has moved on; the operator reruns the chain
instead of approving a stale move. Rejection stays possible."""
_REC_ID = re.compile(r"R(\d+)")


class DecisionStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"


class RecommendationKind(StrEnum):
    TEAM_MOVE = "team_move"
    CIVIL_CLOSURE = "civil_closure"
    EMERGENCY_CORRIDOR = "emergency_corridor"
    REOPEN_CANDIDATE = "reopen_candidate"
    PUBLIC_ALERT = "public_alert"


@dataclass
class Recommendation:
    rec_id: str
    kind: RecommendationKind
    title_tr: str
    title_en: str
    rationale: str
    payload: dict
    scenario_id: str
    priority: float = 0.0
    status: DecisionStatus = DecisionStatus.PROPOSED
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    decided_by: str | None = None
    decided_at: datetime | None = None
    note: str = ""
    decided_role: str = ""

    @property
    def valid_until(self) -> datetime:
        return self.created_at + VALID_FOR

    def to_dict(self) -> dict:
        return {
            "id": self.rec_id,
            "kind": self.kind.value,
            "title_tr": self.title_tr,
            "title_en": self.title_en,
            "rationale": self.rationale,
            "payload": self.payload,
            "scenario_id": self.scenario_id,
            "priority": round(self.priority, 4),
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "valid_until": self.valid_until.isoformat(),
            "decided_by": self.decided_by,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "note": self.note,
            "decided_role": self.decided_role,
        }


class DecisionError(RuntimeError):
    pass


class DecisionRegister:
    """Registry of recommendations with an approval workflow backed by an audit log.

    Safe to share between threads (the API serves requests concurrently): proposing and
    deciding are serialised, so a recommendation is decided at most once and its audit entry
    is written in the same critical section.
    """

    def __init__(self, audit: AuditLog | None = None) -> None:
        # ``is None``, not ``or``: an empty AuditLog is falsy (len 0), and replacing it would
        # silently drop its file path and with it every persisted entry.
        self.audit = audit if audit is not None else AuditLog()
        self._recs: dict[str, Recommendation] = {}
        # A reloaded log continues numbering after its highest id, so an id in the log
        # never names two different recommendations.
        used = [int(m.group(1)) for e in self.audit.entries
                if (m := _REC_ID.fullmatch(e.subject))]
        self._counter = itertools.count(max(used, default=0) + 1)
        self._lock = threading.RLock()

    def __len__(self) -> int:
        return len(self._recs)

    def get(self, rec_id: str) -> Recommendation:
        try:
            return self._recs[rec_id]
        except KeyError as exc:
            raise DecisionError(f"unknown recommendation '{rec_id}'") from exc

    def all(self) -> list[Recommendation]:
        with self._lock:
            recs = list(self._recs.values())
        return sorted(recs, key=lambda r: (r.kind.value, -r.priority, r.rec_id))

    def propose(self, kind: RecommendationKind, title_tr: str, title_en: str, rationale: str,
                payload: dict, scenario_id: str, priority: float = 0.0) -> Recommendation:
        with self._lock:
            rec_id = f"R{next(self._counter):04d}"
            rec = Recommendation(rec_id, kind, title_tr, title_en, rationale, payload,
                                 scenario_id, priority)
            self._recs[rec_id] = rec
            self.audit.append(SYSTEM_ACTOR, "propose", rec_id,
                              {"kind": kind.value, "title": title_en, "scenario": scenario_id})
        return rec

    def _decide(self, rec_id: str, operator: str, status: DecisionStatus, note: str,
                role: str = "") -> Recommendation:
        if not operator or not operator.strip():
            raise DecisionError("a named human operator is required")
        # Compared after stripping and case folding: decided_by and the audit actor are the
        # stripped name, so " Resiroute-Engine" would otherwise read as the engine approving.
        if operator.strip().casefold() == SYSTEM_ACTOR:
            raise DecisionError("the engine cannot approve its own recommendations")
        with self._lock:
            rec = self.get(rec_id)
            if rec.status is not DecisionStatus.PROPOSED:
                raise DecisionError(f"{rec_id} is already {rec.status.value}")
            now = datetime.now(UTC)
            if status is DecisionStatus.APPROVED and now > rec.valid_until:
                raise DecisionError(f"{rec_id} expired at {rec.valid_until.isoformat()}; "
                                    "rerun the scenario before approving")
            rec.status = status
            rec.decided_by = operator.strip()
            rec.decided_at = now
            rec.note = note
            rec.decided_role = role
            action = "approve" if status is DecisionStatus.APPROVED else "reject"
            details = {"note": note, "role": role} if role else {"note": note}
            self.audit.append(rec.decided_by, action, rec_id, details)
        return rec

    def approve(self, rec_id: str, operator: str, note: str = "", role: str = ""
                ) -> Recommendation:
        """Approve ``rec_id``; ``role`` (a key of :data:`resiroute.decision.roles.ROLES`) is
        recorded in the audit. Checking that the role is competent is the caller's job (the
        service knows the road class)."""
        return self._decide(rec_id, operator, DecisionStatus.APPROVED, note, role)

    def reject(self, rec_id: str, operator: str, note: str = "", role: str = ""
               ) -> Recommendation:
        return self._decide(rec_id, operator, DecisionStatus.REJECTED, note, role)

    def approved(self, kind: RecommendationKind | None = None) -> list[Recommendation]:
        return [r for r in self.all() if r.status is DecisionStatus.APPROVED
                and (kind is None or r.kind is kind)]


def run_fingerprint(recs: list[Recommendation]) -> str:
    """Short SHA-256 fingerprint of a set of recommendations (12 hex characters).

    Hashes the canonical JSON of ``[id, kind, payload]`` in id order. Recommendation ids are
    positional, so the same id can name a different recommendation when the inputs or the
    options change (e.g. ``--samples``); a decision taken on a listing is applied only when
    the fingerprint of the recomputed set still matches the one the operator saw.
    """
    ordered = sorted(recs, key=lambda r: (len(r.rec_id), r.rec_id))
    canonical = json.dumps([[r.rec_id, r.kind.value, r.payload] for r in ordered],
                           sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                           default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def require_approved(recs: list[Recommendation]) -> list[Recommendation]:
    """Guard used by every dissemination channel."""
    for r in recs:
        if r.status is not DecisionStatus.APPROVED:
            raise DecisionError(f"{r.rec_id} is not approved and cannot be disseminated")
    return recs

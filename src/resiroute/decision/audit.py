"""Tamper-evident audit log.

Every recommendation, approval and rejection is appended to a log whose entries are chained with
SHA-256: each entry stores the hash of the previous entry, so any later modification breaks the
chain and is detected by :meth:`AuditLog.verify`. The log can be persisted as JSON Lines.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class AuditEntry:
    sequence: int
    timestamp: str
    actor: str
    action: str
    subject: str
    details: dict
    previous_hash: str
    entry_hash: str

    @staticmethod
    def compute_hash(sequence: int, timestamp: str, actor: str, action: str, subject: str,
                     details: dict, previous_hash: str) -> str:
        payload = json.dumps(
            [sequence, timestamp, actor, action, subject, details, previous_hash],
            sort_keys=True, ensure_ascii=False, default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AuditLog:
    """Append-only, hash-chained log. Safe to share between threads."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self._entries: list[AuditEntry] = []
        self._lock = threading.Lock()
        if self.path and self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._entries.append(AuditEntry(**json.loads(line)))

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def entries(self) -> tuple[AuditEntry, ...]:
        with self._lock:
            return tuple(self._entries)

    def append(self, actor: str, action: str, subject: str, details: dict | None = None,
               timestamp: datetime | None = None) -> AuditEntry:
        if not actor:
            raise ValueError("audit entries require an actor")
        details = dict(details or {})
        # Sequence, previous hash, in-memory append and file write form one critical section:
        # two writers reading the same tail would otherwise fork the chain.
        with self._lock:
            seq = len(self._entries)
            ts = (timestamp or datetime.now(UTC)).isoformat()
            prev = self._entries[-1].entry_hash if self._entries else GENESIS_HASH
            h = AuditEntry.compute_hash(seq, ts, actor, action, subject, details, prev)
            entry = AuditEntry(seq, ts, actor, action, subject, details, prev, h)
            self._entries.append(entry)
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(asdict(entry), ensure_ascii=False, default=str) + "\n")
        return entry

    def verify(self) -> int | None:
        """Return ``None`` if the chain is intact, else the sequence of the first broken entry."""
        prev = GENESIS_HASH
        for i, e in enumerate(self.entries):
            expected = AuditEntry.compute_hash(e.sequence, e.timestamp, e.actor, e.action,
                                               e.subject, e.details, prev)
            if e.sequence != i or e.previous_hash != prev or e.entry_hash != expected:
                return i
            prev = e.entry_hash
        return None

    def to_list(self) -> list[dict]:
        return [asdict(e) for e in self.entries]

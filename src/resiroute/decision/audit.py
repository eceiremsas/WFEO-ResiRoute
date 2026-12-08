"""Tamper-evident audit log.

Every recommendation, approval and rejection is appended to a log whose entries are chained with
SHA-256: each entry stores the hash of the previous entry, so any later modification breaks the
chain and is detected by :meth:`AuditLog.verify`. The log can be persisted as JSON Lines; a
persisted log is verified when it is loaded and a broken one is refused.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

GENESIS_HASH = "0" * 64


_MAX_SAFE_INT = 2**53 - 1


class AuditChainError(ValueError):
    """A persisted audit log is unreadable or its hash chain is broken."""


def check_details(details: dict) -> dict:
    """Validate audit ``details``: string keys; values ``str``, ``list[str]`` or ``int``.

    The chain is re-verified in the browser (``static-api.js``), which must serialise the
    entry exactly as Python's ``json.dumps`` does. Floats do not round-trip (Python ``1.0``
    and ``1e-07`` versus JavaScript ``1`` and ``1e-7``), nor do integers beyond 2**53 or
    nested objects, so they are refused here rather than breaking verification later.
    """
    for key, value in details.items():
        if not isinstance(key, str):
            raise TypeError(f"audit detail keys must be str, got {key!r}")
        ok = (isinstance(value, str)
              or (isinstance(value, int) and not isinstance(value, bool)
                  and abs(value) <= _MAX_SAFE_INT)
              or (isinstance(value, list) and all(isinstance(v, str) for v in value)))
        if not ok:
            raise TypeError(f"audit detail '{key}' must be str, list[str] or a safe int, "
                            f"got {type(value).__name__} {value!r}")
    return details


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

    def __init__(self, path: str | Path | None = None, write: bool = True) -> None:
        """Open the log, loading and verifying ``path`` if it exists.

        With ``write=False`` an existing file is read but new entries stay in memory until
        :meth:`save` (the CLI export writes nothing unless its approvals pass). Raises :class:`AuditChainError` when the file
        cannot be parsed or its chain does not verify, so a tampered log is never extended.
        """
        self.path = Path(path) if path else None
        self.write = write
        self._entries: list[AuditEntry] = []
        self._lock = threading.Lock()
        if self.path and self.path.exists():
            for n, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip():
                    try:
                        self._entries.append(AuditEntry(**json.loads(line)))
                    except (ValueError, TypeError) as exc:
                        raise AuditChainError(
                            f"audit log {self.path}: line {n} is not an audit entry") from exc
            broken = self.verify()
            if broken is not None:
                raise AuditChainError(
                    f"audit log {self.path}: hash chain broken at entry {broken}")
        self._saved = len(self._entries)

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
        details = check_details(dict(details or {}))
        # Sequence, previous hash, in-memory append and file write form one critical section:
        # two writers reading the same tail would otherwise fork the chain.
        with self._lock:
            seq = len(self._entries)
            ts = (timestamp or datetime.now(UTC)).isoformat()
            prev = self._entries[-1].entry_hash if self._entries else GENESIS_HASH
            h = AuditEntry.compute_hash(seq, ts, actor, action, subject, details, prev)
            entry = AuditEntry(seq, ts, actor, action, subject, details, prev, h)
            self._entries.append(entry)
            if self.write:
                self._flush()
        return entry

    def save(self) -> None:
        """Append every entry not yet in the file (for a log opened with ``write=False``)."""
        with self._lock:
            self._flush()

    def _flush(self) -> None:
        if not self.path or self._saved == len(self._entries):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            for entry in self._entries[self._saved:]:
                fh.write(json.dumps(asdict(entry), ensure_ascii=False, default=str) + "\n")
        self._saved = len(self._entries)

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

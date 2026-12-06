"""Persistent local spend ledger and single-run lock for live runs (live demo L2b).

Implements the adopted spending policy (DECISIONS LD-D4) as a conservative
application control (proposal LD-P16). It is **not an account-wide billing cap**:
other activity on the account is invisible to it, and provider billing controls
must be configured separately.

* **One active run.** ``SpendLedger.acquire()`` takes an exclusive, non-blocking
  ``flock`` on a separate, stable lock file (never on the ledger itself, which is
  replaced on every write). The lock is held for a whole trajectory, so at most
  one live run is active per ledger directory, across CLI processes and, later,
  the UI. The kernel releases it if the process dies, so there is no stale lock.
* **Reserve before any API call.** ``reserve`` checks the session and the
  development ceilings and durably records a reservation (temp file, fsync,
  rename, directory fsync) before the caller makes any request, token counts
  included.
* **What counts against the ceilings.** ``reserved`` (in progress, or never
  closed because the process was interrupted or killed) and ``ambiguous`` (an
  inference request may have been sent but its usage is unknown) count the full
  reservation. ``settled`` counts the estimate from provider-reported usage,
  which is 0 when no inference request was sent.
* **Fail closed.** A ledger that cannot be read, is oversized or malformed, or
  has an unknown version stops every new run; it is never reset. A missing
  ledger file means no runs yet. Deleting the file resets the accounting; this
  module does not defend against that.
* **Safe file access.** The ledger and lock files are opened non-blocking,
  without following a final symlink, and their type is checked on the opened
  descriptor before use, so a FIFO, device or symlink is refused at once rather
  than blocking (review M3L2B-R1-I1). Every operating-system failure becomes a
  ``LedgerError`` (review M3L2B-R1-I2). A failure after the new ledger replaced
  the old one (while confirming durability) is ``LedgerCommitUncertain``: the
  update is then visible, and callers must read the ledger back rather than
  assume the old state.

POSIX only (``fcntl``). Nothing here reads the environment or a credential.
"""

from __future__ import annotations

import json
import os
import stat
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Iterator

from verilog_copilot import live_models as L
from verilog_copilot.models import is_safe_id
from verilog_copilot.repair_storage import RecordLoadError, _read_regular, parse_strict_json

LEDGER_VERSION = "1"
LEDGER_FILE = "spend_ledger.json"
LOCK_FILE = "live_run.lock"
MAX_LEDGER_BYTES = 1024 * 1024
MAX_ENTRIES = 5000
_MAX_NOTE_CHARS = 120


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LedgerError(Exception):
    """The ledger cannot be used safely; no new live run may start."""


class LedgerBusy(LedgerError):
    """Another live run holds the lock for this ledger directory."""


class BudgetUnavailable(LedgerError):
    """A new reservation would exceed the session or development ceiling."""


class LedgerCommitUncertain(LedgerError):
    """The new ledger replaced the old file, but its durability could not be
    confirmed. The update is visible now; it may not survive a crash."""


def _failure(what: str, exc: OSError) -> str:
    """A bounded message naming the failed step and the error type only."""
    return f"{what} ({type(exc).__name__})"


class EntryStatus(str, Enum):
    RESERVED = "reserved"
    AMBIGUOUS = "ambiguous"
    SETTLED = "settled"


@dataclass(frozen=True)
class LedgerEntry:
    """One trajectory's reservation. ``charged_microusd`` is set only when
    settled: the usage estimate, or 0 when no inference request was sent."""

    entry_id: str
    run_id: str
    session_id: str
    reserved_microusd: int
    status: EntryStatus
    charged_microusd: int | None
    pricing_checked_on: str
    created_at: str
    closed_at: str | None = None
    note: str = ""

    @property
    def committed_microusd(self) -> int:
        """What this entry counts against the ceilings."""
        return self.charged_microusd if self.status is EntryStatus.SETTLED else self.reserved_microusd


@dataclass(frozen=True)
class LedgerTotals:
    development_committed_microusd: int
    session_committed_microusd: int
    open_entries: int


_ENTRY_KEYS = tuple(LedgerEntry.__dataclass_fields__)


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _entry_from_json(data: object, where: str) -> LedgerEntry:
    if not isinstance(data, dict) or set(data) != set(_ENTRY_KEYS):
        raise LedgerError(f"{where}: unexpected entry fields")
    try:
        status = EntryStatus(data["status"])
    except ValueError:
        raise LedgerError(f"{where}: unknown status") from None
    entry = LedgerEntry(**{**data, "status": status})
    if not all(is_safe_id(v) for v in (entry.entry_id, entry.run_id, entry.session_id)):
        raise LedgerError(f"{where}: unsafe identifier")
    if not _is_int(entry.reserved_microusd) or entry.reserved_microusd <= 0:
        raise LedgerError(f"{where}: reserved_microusd must be a positive integer")
    if (entry.status is EntryStatus.SETTLED) != (entry.charged_microusd is not None):
        raise LedgerError(f"{where}: charged_microusd is set exactly when settled")
    if entry.charged_microusd is not None and (not _is_int(entry.charged_microusd) or entry.charged_microusd < 0):
        raise LedgerError(f"{where}: charged_microusd must be a non-negative integer")
    if (entry.status is EntryStatus.RESERVED) != (entry.closed_at is None):
        raise LedgerError(f"{where}: closed_at is set exactly when the entry is closed")
    for name in ("pricing_checked_on", "created_at", "note"):
        if not isinstance(getattr(entry, name), str):
            raise LedgerError(f"{where}: {name} must be text")
    if entry.closed_at is not None and not isinstance(entry.closed_at, str):
        raise LedgerError(f"{where}: closed_at must be text")
    if len(entry.note) > _MAX_NOTE_CHARS:
        raise LedgerError(f"{where}: note too long")
    return entry


def _entry_to_json(entry: LedgerEntry) -> dict:
    data = asdict(entry)
    data["status"] = entry.status.value
    return data


def _note(text: str) -> str:
    return "".join(ch for ch in text if ch.isprintable())[:_MAX_NOTE_CHARS]


class SpendLedger:
    """A ledger directory: ``spend_ledger.json`` plus ``live_run.lock``."""

    def __init__(self, directory: Path, *, clock: Callable[[], str] = _utc_now) -> None:
        self.directory = Path(directory)
        self._clock = clock

    @contextmanager
    def acquire(self) -> Iterator["HeldLedger"]:
        """Hold the single-run lock for the duration of the ``with`` block.
        Raises ``LedgerBusy`` at once if another run holds it."""
        import fcntl
        try:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError as exc:
            raise LedgerError(_failure("the ledger directory could not be created", exc)) from None
        if not self.directory.is_dir() or self.directory.is_symlink():
            raise LedgerError("the ledger directory is not a plain directory")
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            fd = os.open(self.directory / LOCK_FILE, flags, 0o600)
        except OSError as exc:
            raise LedgerError(_failure("the ledger lock file could not be opened", exc)) from None
        try:
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise LedgerError("the ledger lock file is not a regular file")
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise LedgerBusy("another live run is active (the ledger lock is held)") from None
            except OSError as exc:
                raise LedgerError(_failure("the ledger lock could not be taken", exc)) from None
            try:
                held = HeldLedger(self)
                held.entries()  # an unusable ledger stops the run before anything else happens
                yield held
            finally:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass  # closing the descriptor below releases the lock as well
        finally:
            os.close(fd)

    # --- file access (only while the lock is held) ------------------------------------------------

    def _read(self) -> list[LedgerEntry]:
        try:
            raw = _read_regular(self.directory / LEDGER_FILE, MAX_LEDGER_BYTES)
        except FileNotFoundError:
            return []
        except ValueError:
            raise LedgerError("the ledger is not a regular file within its size bound") from None
        except OSError as exc:  # including a symlink refused by O_NOFOLLOW
            raise LedgerError(_failure("the ledger cannot be read", exc)) from None
        try:
            data = parse_strict_json(raw)
        except RecordLoadError:
            raise LedgerError("the ledger is not strict JSON") from None
        if not isinstance(data, dict) or set(data) != {"ledger_version", "entries"}:
            raise LedgerError("the ledger has unexpected top-level fields")
        if data["ledger_version"] != LEDGER_VERSION:
            raise LedgerError("unsupported ledger version")
        if not isinstance(data["entries"], list) or len(data["entries"]) > MAX_ENTRIES:
            raise LedgerError("the ledger's entries are not a bounded list")
        entries = [_entry_from_json(item, f"entry {i}") for i, item in enumerate(data["entries"])]
        if len({e.entry_id for e in entries}) != len(entries) or len({e.run_id for e in entries}) != len(entries):
            raise LedgerError("the ledger has duplicate entry or run identifiers")
        return entries

    def _write(self, entries: list[LedgerEntry]) -> None:
        if len(entries) > MAX_ENTRIES:
            raise LedgerError("the ledger is full; archive it before further live runs")
        text = json.dumps({"ledger_version": LEDGER_VERSION, "entries": [_entry_to_json(e) for e in entries]},
                          indent=2) + "\n"
        data = text.encode("utf-8")
        if len(data) > MAX_LEDGER_BYTES:
            raise LedgerError("the ledger would exceed its size bound; archive it before further live runs")
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(prefix=f".{LEDGER_FILE}.", suffix=".tmp", dir=self.directory)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.directory / LEDGER_FILE)
            tmp = None
        except BaseException as exc:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            if isinstance(exc, OSError):  # the old ledger is unchanged
                raise LedgerError(_failure("the ledger was not updated", exc)) from None
            raise
        try:
            directory = os.open(self.directory, os.O_RDONLY)
            try:
                os.fsync(directory)  # the rename itself is durable before any request is made
            finally:
                os.close(directory)
        except OSError as exc:
            raise LedgerCommitUncertain(_failure("the ledger was updated but its durability was not confirmed",
                                                 exc)) from None


class HeldLedger:
    """The ledger while its lock is held (from ``SpendLedger.acquire``)."""

    def __init__(self, ledger: SpendLedger) -> None:
        self._ledger = ledger

    def entries(self) -> list[LedgerEntry]:
        return self._ledger._read()

    def totals(self, session_id: str) -> LedgerTotals:
        entries = self.entries()
        return LedgerTotals(
            development_committed_microusd=sum(e.committed_microusd for e in entries),
            session_committed_microusd=sum(e.committed_microusd for e in entries if e.session_id == session_id),
            open_entries=sum(1 for e in entries if e.status is not EntryStatus.SETTLED))

    def reserve(self, *, run_id: str, session_id: str, policy: L.SpendPolicy) -> LedgerEntry:
        """Durably reserve ``policy.trajectory_reservation_microusd`` for one run,
        or raise ``BudgetUnavailable`` naming the ceiling that would be exceeded."""
        if not is_safe_id(run_id) or not is_safe_id(session_id):
            raise LedgerError("run_id and session_id must be safe identifiers")
        problems = L.check_spend_policy(policy, None)
        if problems:
            raise LedgerError("invalid spend policy: " + "; ".join(problems))
        entries = self.entries()
        if any(e.run_id == run_id for e in entries):
            raise LedgerError("this run already has a reservation")
        amount = policy.trajectory_reservation_microusd
        development = sum(e.committed_microusd for e in entries)
        session = sum(e.committed_microusd for e in entries if e.session_id == session_id)
        if session + amount > policy.session_ceiling_microusd:
            raise BudgetUnavailable(
                f"session {session_id} has {session} µUSD committed; another {amount} µUSD reservation would "
                f"exceed its {policy.session_ceiling_microusd} µUSD ceiling")
        if development + amount > policy.development_ceiling_microusd:
            raise BudgetUnavailable(
                f"{development} µUSD is committed in total; another {amount} µUSD reservation would exceed the "
                f"{policy.development_ceiling_microusd} µUSD development ceiling")
        entry = LedgerEntry(entry_id=f"spend-{uuid.uuid4().hex}", run_id=run_id, session_id=session_id,
                            reserved_microusd=amount, status=EntryStatus.RESERVED, charged_microusd=None,
                            pricing_checked_on=policy.pricing.checked_on, created_at=self._ledger._clock())
        self._ledger._write([*entries, entry])
        return entry

    def settle(self, entry_id: str, charged_microusd: int, note: str) -> LedgerEntry:
        """Close a reservation with a known charge estimate (0 when nothing was sent)."""
        if not _is_int(charged_microusd) or charged_microusd < 0:
            raise LedgerError("charged_microusd must be a non-negative integer")
        return self._close(entry_id, EntryStatus.SETTLED, charged_microusd, note)

    def mark_ambiguous(self, entry_id: str, note: str) -> LedgerEntry:
        """Close a run whose charge is unknown; it keeps its full reservation."""
        return self._close(entry_id, EntryStatus.AMBIGUOUS, None, note)

    def _close(self, entry_id: str, status: EntryStatus, charged: int | None, note: str) -> LedgerEntry:
        entries = self.entries()
        index = next((i for i, e in enumerate(entries) if e.entry_id == entry_id), None)
        if index is None or entries[index].status is not EntryStatus.RESERVED:
            raise LedgerError("only an open reservation can be closed")
        closed = replace(entries[index], status=status, charged_microusd=charged,
                         closed_at=self._ledger._clock(), note=_note(note))
        entries[index] = closed
        self._ledger._write(entries)
        return closed


__all__ = ["BudgetUnavailable", "EntryStatus", "HeldLedger", "LEDGER_FILE", "LEDGER_VERSION", "LOCK_FILE",
           "LedgerBusy", "LedgerCommitUncertain", "LedgerEntry", "LedgerError", "LedgerTotals", "MAX_ENTRIES", "MAX_LEDGER_BYTES",
           "SpendLedger"]

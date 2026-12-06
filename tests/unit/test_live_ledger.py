"""Live demo L2b: the persistent spend ledger and single-run lock (PURE; no SDK,
no network). Uses the adopted LD-D4 values: US$25 development, US$5 per
session, US$1 reserved per trajectory."""

from __future__ import annotations

import contextlib
import dataclasses
import json
import os
import signal
import subprocess
import sys

import pytest

from verilog_copilot import live_models as L
from verilog_copilot import live_ledger
from verilog_copilot.live_ledger import (LEDGER_FILE, LOCK_FILE, MAX_LEDGER_BYTES, BudgetUnavailable, EntryStatus,
                                         LedgerBusy, LedgerCommitUncertain, LedgerError, SpendLedger)

POLICY = L.PROPOSED_SPEND_POLICY
USD = L.MICROUSD_PER_USD


def reserve(directory, run_id, session="s1", policy=POLICY):
    with SpendLedger(directory).acquire() as held:
        return held.reserve(run_id=run_id, session_id=session, policy=policy)


def entries(directory):
    with SpendLedger(directory).acquire() as held:
        return held.entries()


def test_a_reservation_is_durable_and_visible_to_a_new_ledger_object(tmp_path):
    entry = reserve(tmp_path, "run-1")
    assert entry.status is EntryStatus.RESERVED and entry.reserved_microusd == USD
    stored = json.loads((tmp_path / LEDGER_FILE).read_text())
    assert stored["ledger_version"] == "1" and stored["entries"][0]["entry_id"] == entry.entry_id
    assert entries(tmp_path) == [entry]


def test_settle_and_ambiguous_close_an_open_reservation_once(tmp_path):
    a, b = reserve(tmp_path, "run-a"), reserve(tmp_path, "run-b")
    with SpendLedger(tmp_path).acquire() as held:
        settled = held.settle(a.entry_id, 728, "estimate from provider-reported usage")
        ambiguous = held.mark_ambiguous(b.entry_id, "usage unavailable")
        with pytest.raises(LedgerError):
            held.settle(a.entry_id, 1, "again")
        with pytest.raises(LedgerError):
            held.settle(b.entry_id, -1, "negative")
        totals = held.totals("s1")
    assert (settled.status, settled.charged_microusd, settled.committed_microusd) == (EntryStatus.SETTLED, 728, 728)
    assert (ambiguous.status, ambiguous.charged_microusd, ambiguous.committed_microusd) == (
        EntryStatus.AMBIGUOUS, None, USD)
    assert (totals.development_committed_microusd, totals.session_committed_microusd, totals.open_entries) == (
        728 + USD, 728 + USD, 1)


def test_the_session_ceiling_counts_open_and_ambiguous_reservations(tmp_path):
    first = reserve(tmp_path, "run-0")
    for i in range(1, 5):
        reserve(tmp_path, f"run-{i}")
    with SpendLedger(tmp_path).acquire() as held:
        held.mark_ambiguous(first.entry_id, "usage unavailable")  # still counts its full reservation
    with pytest.raises(BudgetUnavailable, match="session s1"):
        reserve(tmp_path, "run-5")
    reserve(tmp_path, "run-other", session="s2")  # another session is unaffected
    assert len(entries(tmp_path)) == 6


def test_a_settled_run_counts_only_its_estimate(tmp_path):
    for i in range(5):
        entry = reserve(tmp_path, f"run-{i}")
        with SpendLedger(tmp_path).acquire() as held:
            held.settle(entry.entry_id, 728, "usage")
    reserve(tmp_path, "run-5")  # 5 × 728 µUSD + 1 USD fits the 5 USD session ceiling


def test_the_development_ceiling_spans_sessions(tmp_path):
    # V1-B (declared change): the current development ceiling is US$20 (LD-D7), so 20 reservations fill it.
    for i in range(20):
        reserve(tmp_path, f"run-{i}", session=f"s{i // 5}")
    with pytest.raises(BudgetUnavailable, match="20000000 µUSD development ceiling"):
        reserve(tmp_path, "run-20", session="fresh")


def test_a_lower_configured_ceiling_applies(tmp_path):
    policy = dataclasses.replace(POLICY, session_ceiling_microusd=2 * USD)
    reserve(tmp_path, "run-0", policy=policy)
    reserve(tmp_path, "run-1", policy=policy)
    with pytest.raises(BudgetUnavailable):
        reserve(tmp_path, "run-2", policy=policy)


def test_invalid_reservations_are_refused(tmp_path):
    reserve(tmp_path, "run-1")
    with SpendLedger(tmp_path).acquire() as held:
        with pytest.raises(LedgerError):
            held.reserve(run_id="run-1", session_id="s1", policy=POLICY)  # one reservation per run
        with pytest.raises(LedgerError):
            held.reserve(run_id="../x", session_id="s1", policy=POLICY)
        with pytest.raises(LedgerError):
            held.reserve(run_id="run-2", session_id="s1",
                         policy=dataclasses.replace(POLICY, development_ceiling_microusd=30 * USD))


def test_the_lock_admits_one_holder_in_process(tmp_path):
    with SpendLedger(tmp_path).acquire():
        with pytest.raises(LedgerBusy):
            with SpendLedger(tmp_path).acquire():
                pass
    with SpendLedger(tmp_path).acquire():  # released on exit
        pass


def test_the_lock_admits_one_holder_across_processes_and_dies_with_its_holder(tmp_path):
    code = ("import fcntl, os, sys, time\n"
            f"fd = os.open({str(tmp_path / LOCK_FILE)!r}, os.O_RDWR | os.O_CREAT, 0o600)\n"
            "fcntl.flock(fd, fcntl.LOCK_EX)\nprint('locked', flush=True)\ntime.sleep(60)\n")
    child = subprocess.Popen([sys.executable, "-I", "-S", "-c", code], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == "locked"
        with pytest.raises(LedgerBusy):
            with SpendLedger(tmp_path).acquire():
                pass
    finally:
        child.kill()
        child.wait()
        child.stdout.close()
    with SpendLedger(tmp_path).acquire():  # the kernel released the dead holder's lock
        pass


GOOD_ENTRY = {"entry_id": "spend-1", "run_id": "run-1", "session_id": "s1", "reserved_microusd": USD,
              "status": "reserved", "charged_microusd": None, "pricing_checked_on": "2026-11-23",
              "created_at": "2026-11-28T00:00:00+00:00", "closed_at": None, "note": ""}


@pytest.mark.parametrize("content", [
    b"{not json",
    b'{"ledger_version": "2", "entries": []}',
    b'{"ledger_version": "1", "entries": [], "extra": 1}',
    b'{"ledger_version": "1", "ledger_version": "1", "entries": []}',
    b'{"ledger_version": "1", "entries": [{"reserved_microusd": NaN}]}',
    json.dumps({"ledger_version": "1", "entries": [{**GOOD_ENTRY, "status": "settled"}]}).encode(),
    json.dumps({"ledger_version": "1", "entries": [{**GOOD_ENTRY, "reserved_microusd": 0}]}).encode(),
    json.dumps({"ledger_version": "1", "entries": [{**GOOD_ENTRY, "status": "paid"}]}).encode(),
    json.dumps({"ledger_version": "1", "entries": [GOOD_ENTRY, {**GOOD_ENTRY, "entry_id": "spend-2"}]}).encode(),
    b" " * (MAX_LEDGER_BYTES + 1),
])
def test_an_unusable_ledger_stops_every_run_and_is_never_reset(tmp_path, content):
    (tmp_path / LEDGER_FILE).write_bytes(content)
    with pytest.raises(LedgerError):
        with SpendLedger(tmp_path).acquire():
            pass
    assert (tmp_path / LEDGER_FILE).read_bytes() == content


def test_a_symlinked_ledger_is_refused(tmp_path):
    target = tmp_path / "elsewhere.json"
    target.write_text(json.dumps({"ledger_version": "1", "entries": []}))
    os.symlink(target, tmp_path / LEDGER_FILE)
    with pytest.raises(LedgerError):
        with SpendLedger(tmp_path).acquire():
            pass


def test_a_valid_ledger_round_trips(tmp_path):
    (tmp_path / LEDGER_FILE).write_text(json.dumps({"ledger_version": "1", "entries": [GOOD_ENTRY]}))
    [entry] = entries(tmp_path)
    assert entry.entry_id == "spend-1" and entry.committed_microusd == USD


def test_no_temporary_file_is_left_behind(tmp_path):
    reserve(tmp_path, "run-1")
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([LEDGER_FILE, LOCK_FILE])


# --- review M3L2B-R1-I1/I2: special files and real operating-system failures ----------------------


class Hung(BaseException):
    """Raised by ``within`` when an operation blocks; a BaseException so nothing
    under test can turn it into an ordinary result."""


@contextlib.contextmanager
def within(seconds=2.0):
    """Fail (rather than hang the suite) if the block does not finish in time.
    SIGALRM interrupts a blocking open() of a FIFO."""
    def hung(signum, frame):
        raise Hung(f"blocked for more than {seconds} s")
    previous = signal.signal(signal.SIGALRM, hung)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


@pytest.mark.parametrize("name", [LEDGER_FILE, LOCK_FILE])
def test_a_fifo_ledger_or_lock_is_refused_at_once(tmp_path, name):
    os.mkfifo(tmp_path / name)
    with within():
        with pytest.raises(LedgerError):
            with SpendLedger(tmp_path).acquire():
                pass


def test_a_symlinked_lock_file_is_refused(tmp_path):
    (tmp_path / "elsewhere.lock").write_text("")
    os.symlink(tmp_path / "elsewhere.lock", tmp_path / LOCK_FILE)
    with pytest.raises(LedgerError):
        with SpendLedger(tmp_path).acquire():
            pass


def test_a_failed_replace_is_a_ledger_error_and_leaves_the_ledger_unchanged(tmp_path, monkeypatch):
    reserve(tmp_path, "run-1")
    before = (tmp_path / LEDGER_FILE).read_bytes()

    def refuse(src, dst):
        raise PermissionError("scripted replace failure")
    monkeypatch.setattr(live_ledger.os, "replace", refuse)
    with pytest.raises(LedgerError, match="not updated") as raised:
        reserve(tmp_path, "run-2")
    assert not isinstance(raised.value, LedgerCommitUncertain)
    assert (tmp_path / LEDGER_FILE).read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([LEDGER_FILE, LOCK_FILE])  # no temporary left


def test_a_directory_fsync_failure_after_replace_is_an_uncertain_commit(tmp_path, monkeypatch):
    import stat
    real_fsync = os.fsync

    def fsync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("scripted directory fsync failure")
        return real_fsync(fd)
    monkeypatch.setattr(live_ledger.os, "fsync", fsync)
    with pytest.raises(LedgerCommitUncertain):
        reserve(tmp_path, "run-1")
    monkeypatch.setattr(live_ledger.os, "fsync", real_fsync)
    [entry] = entries(tmp_path)  # the update is visible: callers must read back, not assume
    assert entry.run_id == "run-1" and entry.status is EntryStatus.RESERVED


def test_an_unusable_ledger_directory_is_a_ledger_error(tmp_path):
    (tmp_path / "file").write_text("")
    with pytest.raises(LedgerError):
        with SpendLedger(tmp_path / "file" / "ledger").acquire():
            pass


# --- demo v1 V1-B: the current US$20 total for every new reservation (contract demo_v1 §10) --------------


def fill(directory, count, *, settle_last=None, ambiguous=()):
    """``count`` US$1 reservations across sessions of five; optionally settle the last one at a charge and
    mark some ambiguous. Returns the ledger bytes."""
    with SpendLedger(directory).acquire() as held:
        made = [held.reserve(run_id=f"run-{i}", session_id=f"s{i // 5}", policy=L.CURRENT_SPEND_POLICY)
                for i in range(count)]
        for i in ambiguous:
            held.mark_ambiguous(made[i].entry_id, "test: usage unavailable")
        if settle_last is not None:
            held.settle(made[-1].entry_id, settle_last, "test: recorded estimate")
    return (directory / LEDGER_FILE).read_bytes()


def test_the_current_policy_is_us20_and_the_fail_closed_default():
    assert L.SpendPolicy() == L.CURRENT_SPEND_POLICY and L.PROPOSED_SPEND_POLICY is L.CURRENT_SPEND_POLICY
    assert (L.CURRENT_SPEND_POLICY.development_ceiling_microusd, L.CURRENT_SPEND_POLICY.session_ceiling_microusd,
            L.CURRENT_SPEND_POLICY.trajectory_reservation_microusd) == (20 * USD, 5 * USD, 1 * USD)
    assert L.HISTORICAL_SPEND_BOUNDS == dataclasses.replace(L.CURRENT_SPEND_POLICY,
                                                            development_ceiling_microusd=25 * USD)


def test_us19_committed_can_reserve_one_more_dollar(tmp_path):
    fill(tmp_path, 19, ambiguous=(0, 7))  # ambiguous and open entries count their full reservation
    entry = reserve(tmp_path, "run-19", session="fresh")
    assert entry.reserved_microusd == USD
    with SpendLedger(tmp_path).acquire() as held:
        assert held.totals("fresh").development_committed_microusd == 20 * USD


def test_us19_and_one_micro_dollar_committed_cannot(tmp_path):
    before = fill(tmp_path, 20, settle_last=1)  # 19 open reservations plus a settled 1 µUSD estimate
    with SpendLedger(tmp_path).acquire() as held:
        assert held.totals("fresh").development_committed_microusd == 19 * USD + 1
    with pytest.raises(BudgetUnavailable, match="19000001 µUSD is committed in total"):
        reserve(tmp_path, "run-next", session="fresh")
    assert (tmp_path / LEDGER_FILE).read_bytes() == before


def test_commitments_above_the_lowered_cap_stay_counted_and_refuse(tmp_path):
    """22 reservations made under the earlier US$25 ceiling (written directly, as the ledger holds them) stay
    in full: nothing is reset or refunded, and every new reservation is refused."""
    fill(tmp_path, 20)
    # two more open entries, as a ledger written while the ceiling was US$25 can hold them
    data = json.loads((tmp_path / LEDGER_FILE).read_text())
    data["entries"] += [dict(data["entries"][0], entry_id=f"spend-older{i}", run_id=f"older-{i}") for i in range(2)]
    (tmp_path / LEDGER_FILE).write_text(json.dumps(data))
    before = (tmp_path / LEDGER_FILE).read_bytes()
    with pytest.raises(BudgetUnavailable, match="22000000 µUSD is committed in total"):
        reserve(tmp_path, "run-new", session="fresh")
    assert (tmp_path / LEDGER_FILE).read_bytes() == before


@pytest.mark.parametrize("seeded", [False, True], ids=["no-ledger", "existing-ledger"])
def test_a_us25_policy_cannot_reserve(tmp_path, seeded):
    before = fill(tmp_path, 1) if seeded else None
    with SpendLedger(tmp_path).acquire() as held:
        with pytest.raises(LedgerError, match="current new-run bound \\(20000000 µUSD\\)"):
            held.reserve(run_id="run-old-policy", session_id="s9", policy=L.HISTORICAL_SPEND_BOUNDS)
    if seeded:
        assert (tmp_path / LEDGER_FILE).read_bytes() == before
    else:
        assert not (tmp_path / LEDGER_FILE).exists()

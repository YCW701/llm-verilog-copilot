"""Demo v1 V1-D2 correction R2: a Cancel form cancels only the job it was rendered for
(review M3-V1D2-R1-I1; contract ``docs/contracts/demo_v1/README.md`` §8.2).

The reviewer's reproduction: job A's job view is opened and its Cancel form left
unused; A finishes; a newer job B starts; ``GET /jobs/A`` is already 404; posting A's
unused form cancelled B. The nonce was valid and unused, so the one-time nonce could
not stop it. Now the form carries A's id and the job manager compares it with the
tracked job under the lock that starts and replaces jobs.

Evidence types: the real demo server on loopback with FAKE CHILD COMMANDS
(``test_demo_app.FakePopen``: the argv the job manager would run is recorded, and a
small Python script stands in for the CLI). This module reuses
``test_demo_v1_display``'s autouse guard (loopback only, no name lookup, no HDL tool or
Docker process). The ``make`` fixture's API key is a test sentinel that no fake child
reads. No test makes a paid call, runs Icarus or Docker, or touches the real ledger.
"""

from __future__ import annotations

import os
import secrets
import signal
import sys

import pytest

from demo import jobs as J
from test_demo_app import A, EXIT, SLEEP, FakePopen, cancel_fields, job_url, make  # noqa: F401
from test_demo_v1_display import offline  # noqa: F401
from test_demo_v1_pages import describe


GATE = "import os, time\nwhile not os.path.exists({path!r}):\n    time.sleep(0.02)\n"  # runs until the test opens it


class SeqPopen(FakePopen):
    """A FakePopen whose n-th launch runs the n-th script (the last one repeats)."""

    def __init__(self, *scripts: str) -> None:
        super().__init__(scripts[0])
        self.scripts = scripts

    def __call__(self, argv, **kw):
        self.script = self.scripts[min(len(self.calls), len(self.scripts) - 1)]
        return super().__call__(argv, **kw)


def start_b(demo, kind: str) -> None:
    """Start the newer job B through the server, as a user on another tab would."""
    if kind == "mock":
        fields = {**demo.form(), "mode": "mock", "sequence": "pass-first"}
    else:
        fields = describe(demo)
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == job_url(demo)


def finished_a_with_its_unused_cancel_form(demo, gate) -> tuple[str, dict]:
    """Job A, viewed while it runs (its Cancel form kept, never sent), then finished on its own."""
    assert demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})[0] == 303
    a = demo.jobs.job.job_id
    form = cancel_fields(demo)  # A is still running: it waits for the gate
    assert form["job"] == a  # the form names the job its page shows
    gate.touch()
    assert demo.wait()["exit_code"] == 0
    return a, form


def gated(tmp_path) -> tuple[str, object]:
    gate = tmp_path / "gate"
    return GATE.format(path=str(gate)), gate


@pytest.fixture
def kills(monkeypatch):
    """Every signal the job manager sends, still delivered."""
    sent, real_kill = [], os.kill
    monkeypatch.setattr(os, "kill", lambda pid, sig: (sent.append((pid, sig)), real_kill(pid, sig))[1])
    return sent


def untouched(demo, b: str) -> bool:
    snap = demo.jobs.snapshot()
    return snap["job_id"] == b and snap["state"] == "running" and snap["cancel_steps"] == []


# --- the reviewer's reproduction, with Mock and Describe successors ---------------------------------------


@pytest.mark.parametrize("kind", ["mock", "describe"])
def test_an_unused_cancel_form_from_a_finished_job_never_cancels_its_successor(make, kills, tmp_path, kind):
    script, gate = gated(tmp_path)
    demo = make(SeqPopen(script, SLEEP), live_session="demo-1")
    a, stale = finished_a_with_its_unused_cancel_form(demo, gate)
    start_b(demo, kind)
    b = demo.jobs.job.job_id
    assert b != a and demo.get(f"/jobs/{a}")[0] == 404  # A is no longer tracked
    status, headers, _ = demo.post("/cancel", stale)
    assert status == 303 and headers["Location"] == "/?notice=stale"
    assert untouched(demo, b) and kills == [] and len(demo.popen.calls) == 2
    _, _, page = demo.get(headers["Location"])
    assert A.esc(A.NOTICES["stale"][1]) in page and f'href="/jobs/{b}">View progress</a>' in page
    # B's own form still cancels B, and only B, with the usual redirect and signal
    status, headers, _ = demo.post("/cancel", cancel_fields(demo))
    assert status == 303 and headers["Location"] == f"/jobs/{b}"
    snap = demo.wait()
    assert snap["job_id"] == b and snap["cancel_steps"] == ["SIGINT sent to the command"]
    assert kills[0] == (demo.jobs.job.process.pid, signal.SIGINT)


def test_an_unused_cancel_form_of_the_finished_tracked_job_cancels_nothing(make, kills, tmp_path):
    script, gate = gated(tmp_path)
    demo = make(SeqPopen(script))
    a, stale = finished_a_with_its_unused_cancel_form(demo, gate)
    status, headers, _ = demo.post("/cancel", stale)
    assert status == 303 and headers["Location"] == "/?notice=nojob"
    snap = demo.jobs.snapshot()
    assert snap["job_id"] == a and snap["cancel_steps"] == [] and kills == [] and len(demo.popen.calls) == 1


# --- missing or altered targets never select another job ---------------------------------------------------


@pytest.mark.parametrize("target, status, location", [
    (None, 400, None),
    ("", 400, None),
    ("x", 400, None),
    ("ABCDEF0123456789", 400, None),          # job ids are lower-case hex
    ("0123456789abcdef0", 400, None),         # 17 digits
    ("0123456789abcde", 400, None),           # 15 digits
    (" 0123456789abcdef", 400, None),
    ("random", 303, "/?notice=stale"),        # well formed, but not the tracked job
], ids=["missing", "empty", "word", "upper-case", "too-long", "too-short", "space", "other-id"])
def test_a_cancel_naming_no_valid_tracked_job_cancels_nothing(make, kills, target, status, location):
    demo = make(SeqPopen(SLEEP))
    assert demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})[0] == 303
    b = demo.jobs.job.job_id
    fields = cancel_fields(demo)
    if target is None:
        del fields["job"]
    else:
        fields["job"] = secrets.token_hex(8) if target == "random" else target
    got, headers, _ = demo.post("/cancel", fields)
    assert got == status and headers.get("Location") == location
    assert untouched(demo, b) and kills == [] and len(demo.popen.calls) == 1
    # the nonce was consumed before the target was read (§8.5): the same body is a duplicate
    assert demo.post("/cancel", fields)[1]["Location"] == "/?notice=duplicate"
    assert untouched(demo, b)


# --- the manager's own precondition, and a forced interleaving ---------------------------------------------


def test_the_manager_cancels_only_the_job_it_is_named(make, kills):
    demo = make(SeqPopen(EXIT.format(code=0), SLEEP))
    with pytest.raises(J.JobError, match="no running job") as raised:
        demo.jobs.cancel(secrets.token_hex(8))  # nothing has run yet
    assert not isinstance(raised.value, J.StaleJobError)
    a = demo.jobs.start_mock("pass-first").job_id
    demo.wait()
    b = demo.jobs.start_mock("pass-first").job_id
    for name in (a, "", secrets.token_hex(8)):
        with pytest.raises(J.StaleJobError):
            demo.jobs.cancel(name)
        assert untouched(demo, b) and kills == []
    assert demo.jobs.cancel(b).job_id == b
    assert demo.wait()["cancel_steps"] == ["SIGINT sent to the command"]


class ReplacingLock:
    """The job manager's lock with one forced interleaving: just before ``cancel`` takes it, a newer job replaces
    the old one, as a start from another tab that wins the race with the cancel request would."""

    def __init__(self, lock, replace) -> None:
        self.lock, self.replace, self.fired = lock, replace, False

    def __enter__(self):
        if not self.fired and sys._getframe(1).f_code.co_name == "cancel":
            self.fired = True
            self.replace()  # takes the real lock itself, and releases it, before cancel can
        return self.lock.__enter__()

    def __exit__(self, *exc):
        return self.lock.__exit__(*exc)


def test_a_job_replaced_between_the_request_and_the_cancel_is_not_cancelled(make, kills, tmp_path):
    """The target is checked inside the lock, not before it: a successor started after A's form arrives (and after
    any snapshot the handler could have read) but before the cancel takes the lock still survives."""
    script, gate = gated(tmp_path)
    demo = make(SeqPopen(script, SLEEP))
    a, stale = finished_a_with_its_unused_cancel_form(demo, gate)
    started = []
    demo.jobs._lock = ReplacingLock(demo.jobs._lock, lambda: started.append(demo.jobs.start_mock("pass-first")))
    status, headers, _ = demo.post("/cancel", stale)
    assert demo.jobs._lock.fired and len(started) == 1 and started[0].job_id != a
    assert status == 303 and headers["Location"] == "/?notice=stale"
    assert untouched(demo, started[0].job_id) and kills == []

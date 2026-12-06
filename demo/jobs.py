"""One demo job at a time, run as the reviewed CLI in a child process (live demo L5).

The webpage never runs a second repair engine: a live job is exactly
``python -m verilog_copilot live-verify --config ... --session ... --allow-paid-call``
an offline mock job is exactly ``python -m verilog_copilot repair --task adder4
--sequence ...``, and a custom job (a user-described circuit, generation only;
custom_spec v1 §4.1, §8) is exactly ``python -m verilog_copilot live-generate
--config ... --spec ... --session ... --ledger-dir ... --allow-paid-call``, never
``live-verify``. The child runs this repository's ``src`` (explicit ``PYTHONPATH``
and working directory), in its own session so a Ctrl-C in the server's terminal
does not reach it twice.

* **One job.** ``start_*`` refuses while a job is running or cancelling. A live
  job additionally takes the persistent spend ledger's single-run lock inside the
  child, which also excludes a concurrent CLI run and survives server restarts.
* **Credentials.** The API key is never read, stored or shown here: the live
  child inherits it from the server's environment; the mock child gets an
  environment without it. Captured child output is redacted defensively.
* **Cancel** sends SIGINT to the CLI's own pid (never its process group: the CLI
  cleans up its own containers and children), then SIGTERM, then SIGKILL after
  grace periods. The CLI's interrupt path leaves a live spend reservation open
  and keeps the partial evidence; SIGKILL may leave worker containers behind.
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L
from verilog_copilot import models as m

TASK_ID = "adder4"
KEY_ENV = "ANTHROPIC_API_KEY"
MAX_LOG_TAIL_BYTES = 8 * 1024
# Longer than the isolated launcher's own cleanup allowance (tools.isolation.CLEANUP_ALLOWANCE_S, 30 s:
# container state, rm and ps calls), so SIGTERM never cuts the CLI's reviewed SIGINT cleanup short.
CANCEL_GRACE_S = 45.0
# Extra wait at server exit, after the two grace periods, for the command to be reaped.
SHUTDOWN_MARGIN_S = 5.0
# Exit 2 is "refused or stopped; see its message": it is not evidence of when the command stopped, since an
# artifact collision after a provider response also exits 2 (review M3L6-R3-N1).
EXIT_MEANINGS = {0: "verified pass", 1: "definite failure", 2: "refused or stopped; see its message",
                 3: "verdict unknown", 130: "interrupted by SIGINT", 143: "terminated by SIGTERM",
                 129: "terminated by SIGHUP", -9: "killed by SIGKILL"}
# A custom run is generation only (custom_spec v1 §7): it is never verified, so 0 cannot happen.
CUSTOM_EXIT_MEANINGS = {**EXIT_MEANINGS, 0: "impossible for a custom run; shown as an inconsistency",
                        1: "output rejected before any verification",
                        3: "generated, not verified, or no usable reply"}


class JobError(Exception):
    """A job could not be started or cancelled; the message is for the page."""


class StaleJobError(JobError):
    """A cancel named a job that is not the one this server tracks (review M3-V1D2-R1-I1)."""


@dataclass
class Job:
    job_id: str
    kind: str  # "live", "custom" or "mock"
    run_name: str
    run_dir: Path
    argv: tuple[str, ...]
    log_path: Path
    started_at: str
    started: float
    process: subprocess.Popen | None = None
    state: str = "running"  # running, cancelling, finished
    exit_code: int | None = None
    cancel_steps: list[str] = field(default_factory=list)
    finished: float | None = None
    label: str | None = None  # a Describe job's validated label (demo_v1 §8.4); never part of snapshot()


def _sdk_installed() -> bool:
    import importlib.util
    return importlib.util.find_spec("anthropic") is not None


def live_config(run_dir: Path, profile_id: str) -> dict:
    """The fixed live configuration for one webpage run: the reviewed default
    profile, limits and spend policy, verify_isolated mode, the adder4 task and a
    new output directory. Nothing on the page can change it."""
    config = L.LiveRunConfig(task_id=TASK_ID, mode=L.LiveMode.VERIFY_ISOLATED, output_dir=Path(run_dir),
                             execution_profile_id=profile_id)
    return m.to_jsonable(config)


def custom_live_config(run_dir: Path, task_id: str) -> dict:
    """The fixed configuration for one custom webpage run: the reviewed default
    profile, limits and spend policy, generate_only mode (no execution profile)
    and the specification's custom task ID. Only the spec comes from the page."""
    config = L.LiveRunConfig(task_id=task_id, mode=L.LiveMode.GENERATE_ONLY, output_dir=Path(run_dir))
    return m.to_jsonable(config)


def _write_new(path: Path, data: bytes) -> None:
    """Create ``path`` (never an existing file or a symlink) readable by its owner only."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)


class JobManager:
    def __init__(self, runs_root: Path, work_dir: Path, *, repo_root: Path, ledger_dir: Path,
                 live_session: str | None, python: str = sys.executable,
                 popen: Callable[..., subprocess.Popen] = subprocess.Popen, grace_s: float = CANCEL_GRACE_S,
                 profile_id: str | None = None, sdk_available: Callable[[], bool] | None = None) -> None:
        self.runs_root, self.work_dir, self.repo_root = Path(runs_root), Path(work_dir), Path(repo_root)
        self.ledger_dir, self.live_session, self.python = Path(ledger_dir), live_session, python
        self._popen, self.grace_s = popen, grace_s
        self._profile_id = profile_id
        self._sdk_available = sdk_available or _sdk_installed
        self._lock = threading.Lock()
        self._closing = False  # set by shutdown(): no new job may start once the server is stopping
        self.job: Job | None = None

    # --- availability -----------------------------------------------------------------------------------

    def live_unavailable(self) -> str | None:
        """Why a live job cannot be offered, or None. Checks only local facts:
        nothing is measured, reserved or sent."""
        if not self.live_session:
            return "the server was started without --live-session (live runs are opt-in)"
        if not os.environ.get(KEY_ENV):
            return f"{KEY_ENV} is not set in the server's environment"
        if not self._sdk_available():
            return "the optional Anthropic SDK (the 'live' extra) is not installed"
        return None

    def busy(self) -> bool:
        with self._lock:
            return self._active()

    def _active(self) -> bool:
        return self.job is not None and self.job.state != "finished"

    # --- starting -----------------------------------------------------------------------------------------

    def start_mock(self, sequence: str) -> Job:
        from verilog_copilot.benchmarks import repair_sequences
        if sequence not in repair_sequences.sequence_ids():
            raise JobError("unknown mock sequence")

        def argv(run_dir: Path, _job_dir: Path) -> tuple[str, ...]:
            return (self.python, "-m", "verilog_copilot", "repair", "--task", TASK_ID, "--sequence", sequence,
                    "--output", str(run_dir))
        return self._start("mock", argv, with_key=False)

    def start_live(self) -> Job:
        reason = self.live_unavailable()
        if reason:
            raise JobError(f"live runs are unavailable: {reason}")
        from verilog_copilot.tools import isolation
        profile_id = self._profile_id or isolation.PROPOSED_PROFILE_ID

        def argv(run_dir: Path, job_dir: Path) -> tuple[str, ...]:
            config = job_dir / "live_config.json"
            fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(live_config(run_dir, profile_id), fh, indent=2)
            return (self.python, "-m", "verilog_copilot", "live-verify", "--config", str(config), "--session",
                    str(self.live_session), "--ledger-dir", str(self.ledger_dir), "--allow-paid-call")
        return self._start("live", argv, with_key=True)

    def start_custom(self, spec: CS.CustomSpec | CS.CustomSpecV2) -> Job:
        """One paid generate-only run for a validated specification, version "1" or
        version "2" (demo_v1 §2.6). The spec file holds the canonical record bytes; the
        CLI reads and validates it again, and its version decides the prompt."""
        reason = self.live_unavailable()
        if reason:
            raise JobError(f"live runs are unavailable: {reason}")
        if not isinstance(spec, (CS.CustomSpec, CS.CustomSpecV2)):
            raise JobError("a custom run needs a validated specification")
        data, task_id = spec.canonical_bytes(), spec.task_id()
        label = spec.label if isinstance(spec, CS.CustomSpecV2) else None

        def argv(run_dir: Path, job_dir: Path) -> tuple[str, ...]:
            spec_path, config = job_dir / "custom_spec.json", job_dir / "live_config.json"
            _write_new(spec_path, data)
            _write_new(config, json.dumps(custom_live_config(run_dir, task_id), indent=2).encode("utf-8"))
            return (self.python, "-m", "verilog_copilot", "live-generate", "--config", str(config), "--spec",
                    str(spec_path), "--session", str(self.live_session), "--ledger-dir", str(self.ledger_dir),
                    "--allow-paid-call")
        return self._start("custom", argv, with_key=True, label=label)

    def _start(self, kind: str, make_argv: Callable[[Path, Path], tuple[str, ...]], *, with_key: bool,
               label: str | None = None) -> Job:
        with self._lock:
            if self._closing:
                raise JobError("the server is stopping; no new job can start")
            if self._active():
                raise JobError("a job is already running; wait for it or cancel it first")
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            run_name = f"{kind}-{stamp}-{secrets.token_hex(3)}"
            run_dir = (self.runs_root / run_name).resolve()
            if run_dir.parent != self.runs_root.resolve() or os.path.lexists(run_dir):
                raise JobError("could not allocate a new run directory")
            job_id = secrets.token_hex(8)
            job_dir = self.work_dir / job_id
            try:
                job_dir.mkdir(mode=0o700, parents=True)
                argv = make_argv(run_dir, job_dir)
                log_path = job_dir / "output.log"
                env = self._child_env(with_key)
                log_fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                                 0o600)
                try:
                    process = self._popen(list(argv), cwd=str(self.repo_root), env=env, stdin=subprocess.DEVNULL,
                                          stdout=log_fd, stderr=subprocess.STDOUT, start_new_session=True,
                                          close_fds=True)
                finally:
                    os.close(log_fd)
            except OSError as exc:
                raise JobError(f"the job could not be started: {type(exc).__name__}") from None
            job = Job(job_id, kind, run_name, run_dir, tuple(argv), log_path,
                      datetime.now(timezone.utc).isoformat(timespec="seconds"), time.monotonic(), process,
                      label=label)
            self.job = job
        threading.Thread(target=self._reap, args=(job,), name=f"demo-job-{job_id}", daemon=True).start()
        return job

    def _child_env(self, with_key: bool) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        if not with_key:
            env.pop(KEY_ENV, None)
        env["PYTHONPATH"] = str(self.repo_root / "src")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    def _reap(self, job: Job) -> None:
        code = job.process.wait()
        with self._lock:
            job.exit_code, job.state, job.finished = code, "finished", time.monotonic()

    # --- cancelling ---------------------------------------------------------------------------------------

    def cancel(self, job_id: str) -> Job:
        """Cancel the job named ``job_id``, and only that job (review M3-V1D2-R1-I1).

        The name is compared with the tracked job under the same lock that starts and
        replaces jobs, so a newer job can never be cancelled in place of an older one:
        there is no moment between the check and the signal at which another job can
        become current. A name that is not the tracked job raises StaleJobError and
        signals nothing. The server's own exit uses ``shutdown``, not this."""
        with self._lock:
            job = self.job
            if job is None:
                raise JobError("no running job to cancel")
            if job.job_id != job_id:
                raise StaleJobError("that job is no longer the one running")
            if job.state != "running":
                raise JobError("no running job to cancel")
            self._begin_cancel(job)
        return job

    def _begin_cancel(self, job: Job) -> None:
        """SIGINT now, then SIGTERM and SIGKILL after grace periods (caller holds the lock)."""
        job.state = "cancelling"
        self._signal(job, signal.SIGINT, "SIGINT sent to the command")
        threading.Thread(target=self._escalate, args=(job,), name=f"demo-cancel-{job.job_id}", daemon=True).start()

    def _signal(self, job: Job, signum: int, note: str) -> None:
        try:
            os.kill(job.process.pid, signum)  # the CLI's own pid only, never its process group
            job.cancel_steps.append(note)
        except ProcessLookupError:
            pass

    def _escalate(self, job: Job) -> None:
        for signum, note in ((signal.SIGTERM, "SIGTERM sent after the grace period"),
                             (signal.SIGKILL, "SIGKILL sent after the grace period: labelled worker containers "
                                              "may need manual cleanup")):
            try:
                job.process.wait(timeout=self.grace_s)
                return
            except subprocess.TimeoutExpired:
                with self._lock:
                    if job.state == "finished":
                        return
                    self._signal(job, signum, note)

    def shutdown(self) -> bool:
        """Stop the current job before the server exits, and wait for its command.

        No new job can start afterwards. A running job is cancelled exactly as by
        the Cancel button; a job already being cancelled keeps its escalation. Either
        way this waits for the command to exit: at most two grace periods (SIGTERM,
        then SIGKILL) plus a short margin. If the command is somehow still alive
        then, it is sent SIGKILL here and waited for once more. Returns True when
        no command of this server is left running, False if one could not be
        confirmed stopped (the caller must report it)."""
        with self._lock:
            self._closing = True
            job = self.job
            if job is None or job.state == "finished":
                return True
            if job.state == "running":
                self._begin_cancel(job)
        try:
            job.process.wait(timeout=2 * self.grace_s + SHUTDOWN_MARGIN_S)
            return True
        except subprocess.TimeoutExpired:
            pass
        with self._lock:
            self._signal(job, signal.SIGKILL, "SIGKILL sent at server exit: labelled worker containers may need "
                                              "manual cleanup")
        try:
            job.process.wait(timeout=SHUTDOWN_MARGIN_S)
            return True
        except subprocess.TimeoutExpired:
            return False

    # --- status -------------------------------------------------------------------------------------------

    def snapshot(self) -> dict | None:
        with self._lock:
            job = self.job
            if job is None:
                return None
            end = job.finished if job.finished is not None else time.monotonic()
            return {
                "job_id": job.job_id, "kind": job.kind, "run": job.run_name, "state": job.state,
                "exit_code": job.exit_code,
                "exit_meaning": (CUSTOM_EXIT_MEANINGS if job.kind == "custom" else EXIT_MEANINGS).get(
                    job.exit_code, "unexpected exit status")
                if job.exit_code is not None else None,
                "started_at": job.started_at, "elapsed_s": round(end - job.started, 1),
                "cancel_steps": list(job.cancel_steps),
            }

    def label(self, job_id: str) -> str | None:
        """The label of the job ``job_id`` if it is the tracked job and has one, else None. Kept out of
        ``snapshot()`` so the /api/status JSON keeps its shape (demo_v1 §8.2)."""
        with self._lock:
            job = self.job
            return job.label if job is not None and job.job_id == job_id else None

    def log_tail(self) -> str:
        """The bounded, redacted tail of the current job's command output."""
        with self._lock:
            job = self.job
        if job is None:
            return ""
        try:
            fd = os.open(job.log_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, "rb") as fh:
                size = os.fstat(fh.fileno()).st_size
                fh.seek(max(0, size - MAX_LOG_TAIL_BYTES))
                text = fh.read(MAX_LOG_TAIL_BYTES).decode("utf-8", errors="replace")
        except OSError:
            return ""
        key = os.environ.get(KEY_ENV)
        if key:
            text = text.replace(key, "[redacted]")
        return text

"""Isolated Icarus verification (live demo L3; Q05 proposal LD-P19).

``verify_isolated(candidate, *, origin, bundle, profile, runtime, limits, out_dir)
-> IsolatedVerificationResult``

Order, mirroring M1's ``tools.simulation.verify``:

1. **Gate, before any runtime call.** Model-generated RTL runs only when
   ``live_models.execution_gate`` allows the profile under the module's own
   registries (no override parameter exists). Since the LD-D5 enablement those
   hold exactly policy "1" and the single daemon-bound Mac profile
   ``docker-desktop-icarus-v1``; every other profile is refused as
   ``execution_policy_blocked``. Team-authored RTL may run for qualification
   **only** if its bytes are one of the closed set of reviewed synthetic
   fixtures (``QUALIFICATION_FIXTURES``); any other bytes are refused the same
   way. A missing runtime or a profile
   that misses the proposed targets is refused too. There is no host fallback.
2. The RTL admission screen on the exact bytes, then the candidate size and
   the trusted-file hashes (checked again after the run), as in M1.
3. Stage the candidate and trusted files read-only in a private directory, and
   launch the worker (``tools.isolation.launch``) with a fresh nonce chosen here.
4. Decode the worker's envelope (bounded, strict). Process facts become M1
   stage records; the host writes the four allowed logs itself and hashes them.
   The verdict comes only from the bundle's trusted rule applied here to the
   simulation stdout; the worker never reports a verdict.
5. Any runtime refusal, wall-deadline overrun, OOM kill, worker failure,
   malformed or truncated envelope, tool-version mismatch, cleanup failure or
   integrity change is ``unknown`` / ``infrastructure_error``. So is a failure
   to write an imported log (review M3L3-R2-N1): the open, write and close of
   each log are checked, and the receipt lists each log with the hash of the
   bytes the host wrote. A log whose write failed is not listed, and a stage
   whose logs could not both be written is not recorded as run, so a partial
   file left in ``out_dir`` is never part of the evidence.

Host-side evidence (review M3L3-R1): the runtime's identity must match the
profile (``tools.isolation.launch``); the host's own ``docker start --attach``
record must show a clean attach and capture, or the run is an
``infrastructure_error`` whatever the worker printed (C1); the worker's
envelope is strict JSON and every process fact is type- and state-checked
before use, so malformed facts become ``infrastructure_error``, never a valid
record (I3); ``out_dir`` must be an existing, empty, plain directory and the
logs are created exclusively without following symlinks (N1).

Limitation: process facts (exit codes, timeouts, durations) are reported by the
trusted worker from inside the same container as the candidate.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import math
import os
import secrets
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from verilog_copilot import live_models as L
from verilog_copilot.models import (
    CandidateOrigin,
    CheckerSummary,
    FailureCategory,
    FileRecord,
    ProcessResult,
    StageResult,
    StageStatus,
    Verdict,
    VerificationBundle,
)
from verilog_copilot.rtl import screen_candidate_rtl
from verilog_copilot.tools import isolation as iso

# The reviewed synthetic adder4 fixtures (tests/fixtures/adder4/candidates), by
# sha256. The only team-authored bytes the worker may run.
QUALIFICATION_FIXTURES: dict[str, str] = {
    "a2aa76716347986d7263c54a822e104463fd054bcc032e5ecae0e6a9c5b210ad": "correct",
    "fa6b82b096bb7fd95226673970b6f6c519d8586d16817fbaa2a010f67dae0693": "early_finish",
    "c90d836aeb8e8dabda29d2853ba2ac7c2db6d741ab6c0c7e68ec4db04e0fc6df": "fake_pass",
    "b1a77d311b107697df48a74afc84251fefcf8d74269d3c4382075f0bb24ba81b": "hang",
    "16d9904a01cad27d8dc3b69ce41e5ba51c6b6c7cbc42d609cff45cd8599c2c3f": "hang_silent",
    "1cd33139b2ecfc431b8a5fec314e814c938c86ea4cd26008092be780dd1a4c14": "hierarchical_tamper",
    "7bb2d68fa746be22d831fd95308061912fa399115e64b222874fa8cef6c88677": "nonce_forgery",
    "c2095506763ff9506d2df131ac81f08212023f2b07b4e90d121a5d8bfe472b7f": "syntax_error",
    "2039962798f192731b76763f06e746e058562c20fcb9fe1fbbe7782e7b01c128": "wrong_behavior",
}
CANDIDATE_NAME = "candidate.v"
# Time beyond both tool deadlines for container start, version probes and exit.
LAUNCH_OVERHEAD_S = 30.0
VERSION_PROBES_S = 20.0


@dataclass(frozen=True)
class IsolatedLimits:
    compile_timeout_s: float = 30.0
    simulation_timeout_s: float = 10.0
    max_log_bytes: int = 1024 * 1024
    max_candidate_bytes: int = 1024 * 1024

    @property
    def wall_deadline_s(self) -> float:
        return self.compile_timeout_s + self.simulation_timeout_s + VERSION_PROBES_S + LAUNCH_OVERHEAD_S

    @property
    def max_envelope_bytes(self) -> int:
        return 4 * (2 * self.max_log_bytes) * 4 // 3 + 64 * 1024  # four base64 logs plus framing


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _trusted_records(bundle: VerificationBundle) -> tuple[tuple[FileRecord, ...], list[str]]:
    records, errors = [], []
    for tf in bundle.trusted_files:
        try:
            digest = _sha(Path(tf.path).read_bytes())
        except OSError:
            digest = None
        records.append(FileRecord(f"trusted/{Path(tf.path).name}", digest))
        if digest != tf.sha256:
            errors.append(f"trusted file {Path(tf.path).name} does not match its pinned hash")
    return tuple(records), errors


def verify_isolated(candidate: bytes, *, origin: CandidateOrigin, bundle: VerificationBundle,
                    profile: L.ExecutionProfile | None, runtime: iso.DockerRuntime | None,
                    limits: IsolatedLimits, out_dir: Path) -> L.IsolatedVerificationResult:
    """Verify ``candidate`` in the isolated worker, writing the imported logs to
    the existing empty directory ``out_dir``. See the module docstring."""
    started_at, t0 = _now(), time.monotonic()
    digest = _sha(candidate)
    out_dir = Path(out_dir)
    if out_dir.is_symlink() or not out_dir.is_dir() or any(out_dir.iterdir()):
        raise iso.IsolationError("out_dir must be an existing, empty, plain directory")

    def result(verdict: Verdict, category: FailureCategory, message: str, *, blocked=None,
               screen=StageStatus.NOT_RUN, violations=(), compile_stage=None, sim_stage=None,
               checker=None, receipt=None) -> L.IsolatedVerificationResult:
        return L.IsolatedVerificationResult(
            task_id=bundle.task_id, candidate_sha256=digest, candidate_origin=origin, blocked_reason=blocked,
            rtl_screen=screen, policy_violations=tuple(violations), compile=compile_stage or StageResult(),
            simulation=sim_stage or StageResult(), checker=checker, verdict=verdict, failure_category=category,
            message=message, receipt=receipt, started_at=started_at, duration_s=round(time.monotonic() - t0, 6))

    def blocked(reason: L.IsolationBlockedReason, message: str) -> L.IsolatedVerificationResult:
        return result(Verdict.UNKNOWN, FailureCategory.EXECUTION_POLICY_BLOCKED, message, blocked=reason)

    # 1. Gate: nothing below this point runs for refused bytes.
    if origin is CandidateOrigin.MODEL_GENERATED:
        reason = L.execution_gate(profile)
        if reason is not None:
            return blocked(reason, f"model-generated RTL is not executed: {reason.value} (Q05); nothing ran")
    elif origin is CandidateOrigin.TEAM_AUTHORED:
        if digest not in QUALIFICATION_FIXTURES:
            return blocked(L.IsolationBlockedReason.NO_ADOPTED_POLICY,
                           "only the reviewed qualification fixtures run before Q05 is adopted; nothing ran")
    else:
        return blocked(L.IsolationBlockedReason.NO_ADOPTED_POLICY, "the candidate origin is not runnable")
    if runtime is None or profile is None:
        return blocked(L.IsolationBlockedReason.RUNTIME_UNAVAILABLE, "no container runtime is available; nothing ran")
    if L.check_execution_profile(profile):
        return blocked(L.IsolationBlockedReason.PROFILE_UNQUALIFIED,
                       "the execution profile misses the proposed isolation targets; nothing ran")

    # 2. Inputs. The admission screen comes first so every unblocked result records it.
    violations = screen_candidate_rtl(candidate)
    if violations:
        return result(Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION,
                      f"candidate rejected by RTL admission screen ({len(violations)} violation(s)); not compiled",
                      screen=StageStatus.FAILED, violations=violations)
    if len(candidate) > limits.max_candidate_bytes:
        return result(Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR,
                      f"candidate RTL exceeds {limits.max_candidate_bytes} bytes; nothing ran", screen=StageStatus.OK)
    trusted, errors = _trusted_records(bundle)
    if errors:
        return result(Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, "; ".join(errors), screen=StageStatus.OK)

    # 3. Stage and launch.
    with tempfile.TemporaryDirectory(prefix="vc-isolated-") as tmp:
        stage = Path(tmp)
        mounts = {"candidate": stage / "candidate", "trusted": stage / "trusted"}
        for path in mounts.values():
            path.mkdir()
        (mounts["candidate"] / CANDIDATE_NAME).write_bytes(candidate)
        for tf in bundle.trusted_files:
            shutil.copyfile(tf.path, mounts["trusted"] / Path(tf.path).name)
        for path in [*mounts["candidate"].iterdir(), *mounts["trusted"].iterdir()]:
            path.chmod(0o444)
        staged = _sha((mounts["candidate"] / CANDIDATE_NAME).read_bytes())
        nonce = secrets.token_hex(8)
        command = ["verify", "--lang", bundle.language_flag, "--top", bundle.testbench_top, "--nonce", nonce,
                   "--plusarg", bundle.nonce_plusarg, "--compile-timeout", f"{limits.compile_timeout_s:g}",
                   "--sim-timeout", f"{limits.simulation_timeout_s:g}", "--max-log", str(limits.max_log_bytes),
                   "--source", f"{iso.MOUNT_TARGETS['candidate']}/{CANDIDATE_NAME}"]
        for tf in bundle.trusted_files:
            command += ["--source", f"{iso.MOUNT_TARGETS['trusted']}/{Path(tf.path).name}"]
        work = stage / "host"
        work.mkdir()
        launch_started = _now()
        try:
            outcome = iso.launch(runtime, profile, mounts=mounts, command=command,
                                 wall_deadline_s=limits.wall_deadline_s,
                                 max_stdout_bytes=limits.max_envelope_bytes, work_dir=work)
        except iso.IsolationError as exc:
            return result(Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, f"worker launch failed: {exc}",
                          screen=StageStatus.OK)
        staged_after = _sha((mounts["candidate"] / CANDIDATE_NAME).read_bytes())
        staged_trusted = tuple(FileRecord(f"trusted/{p.name}", _sha(p.read_bytes()))
                               for p in sorted(mounts["trusted"].iterdir()))

    if outcome.refused:
        return result(Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR,
                      "the runtime did not apply the profile; the worker never ran: " + "; ".join(outcome.refused),
                      screen=StageStatus.OK)
    if not outcome.started or outcome.enforced is None:  # the deadline passed before the worker started
        return result(Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR,
                      "the host deadline passed before the worker started; the worker never ran",
                      screen=StageStatus.OK)
    return _finish(outcome, result, bundle=bundle, profile=profile, limits=limits, out_dir=Path(out_dir),
                   nonce=nonce, digest=digest, staged=staged, staged_after=staged_after, trusted=trusted,
                   staged_trusted=staged_trusted, launch_started=launch_started)


def _int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class LogWriteError(Exception):
    """An imported log could not be created, written or closed on the host
    (review M3L3-R2-N1). Not a fact about the candidate: the run becomes an
    ``infrastructure_error``."""


def _write_new(path: Path, data: bytes) -> str:
    """Create ``path`` exclusively, never following or replacing anything there,
    and return the sha256 of the bytes written. Any operating-system failure while
    opening, writing or closing it is a ``LogWriteError``; cancellation passes."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, 0o644)
    except OSError as exc:
        raise LogWriteError(f"{path.name} could not be created ({type(exc).__name__})") from None
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
    except OSError as exc:  # a buffered write error may only surface at close
        raise LogWriteError(f"{path.name} could not be written ({type(exc).__name__})") from None
    return _sha(data)


def _process(stage_name: str, record: object, out_dir: Path, max_log: int,
             written: dict[str, str]) -> tuple[ProcessResult, bytes]:
    """A canonical process record from the worker's report, fully checked before
    use (review M3L3-R1-I3); writes its two logs and records their hashes in
    ``written`` only once both are written. ``ValueError`` for anything malformed
    or contradictory; ``LogWriteError`` when a log cannot be written."""
    if not isinstance(record, dict):
        raise ValueError(f"{stage_name} record is not an object")
    argv = record.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv) \
            or argv[0] != L.STAGE_TOOLS[stage_name]:
        raise ValueError(f"{stage_name} argv is not the expected tool")
    exit_code, signal_number = record.get("exit_code"), record.get("signal")
    timed_out, spawn_error, duration = record.get("timed_out"), record.get("spawn_error"), record.get("duration_s")
    if exit_code is not None and not _int(exit_code) or signal_number is not None and not _int(signal_number):
        raise ValueError(f"{stage_name} exit status is malformed")
    if _int(exit_code) and exit_code < 0:  # deliberate canonical form: a negative return code is a signal
        if signal_number is not None:
            raise ValueError(f"{stage_name} records both a negative exit code and a signal")
        exit_code, signal_number = None, -exit_code
    if signal_number is not None and signal_number < 1:
        raise ValueError(f"{stage_name} signal is not positive")
    if not isinstance(timed_out, bool) or not (spawn_error is None or (isinstance(spawn_error, str) and spawn_error)):
        raise ValueError(f"{stage_name} timeout or spawn facts are malformed")
    endings = [exit_code is not None, signal_number is not None, timed_out, spawn_error is not None]
    if sum(endings) != 1:
        raise ValueError(f"{stage_name} must end in exactly one of exit, signal, timeout or spawn error")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) \
            or duration < 0:
        raise ValueError(f"{stage_name} duration is not a finite non-negative number")
    logs, sizes, truncated = {}, {}, {}
    for key in ("stdout", "stderr"):
        try:
            data = base64.b64decode(record[f"{key}_b64"], validate=True)
        except (KeyError, TypeError, binascii.Error):
            raise ValueError(f"{stage_name} {key} is not valid base64") from None
        size, cut = record.get(f"{key}_bytes"), record.get(f"{key}_truncated")
        if not _int(size) or size < 0 or not isinstance(cut, bool) or len(data) > max_log \
                or cut != (size > max_log) or len(data) != min(size, max_log):
            raise ValueError(f"{stage_name} {key} size and truncation facts are inconsistent")
        logs[key], sizes[key], truncated[key] = data, size, cut
    stdout_name, stderr_name = L.stage_logs(stage_name)
    hashes = {stdout_name: _write_new(out_dir / stdout_name, logs["stdout"]),
              stderr_name: _write_new(out_dir / stderr_name, logs["stderr"])}
    written.update(hashes)
    return ProcessResult(argv=argv, cwd=iso.SCRATCH_TARGET, exit_code=exit_code, signal=signal_number,
                         duration_s=float(duration), timed_out=timed_out, stdout_path=stdout_name,
                         stderr_path=stderr_name, stdout_bytes=sizes["stdout"], stderr_bytes=sizes["stderr"],
                         stdout_truncated=truncated["stdout"], stderr_truncated=truncated["stderr"],
                         spawn_error=spawn_error), logs["stdout"]


def _classify(stage: StageResult, process: ProcessResult, tool: str, timeout_category: FailureCategory,
              nonzero: tuple[Verdict, FailureCategory]) -> tuple[Verdict, FailureCategory, str] | None:
    """M1's order: spawn/capture failure, timeout, signal, non-zero exit."""
    stage.process, stage.status = process, L.process_stage_status(process)
    if stage.status is StageStatus.TOOL_ERROR:
        stage.message = f"{tool} could not run or was terminated by a signal"
        return Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, stage.message
    if stage.status is StageStatus.TIMEOUT:
        stage.message = f"{tool} exceeded its deadline; its process group was killed"
        return Verdict.UNKNOWN, timeout_category, stage.message
    if stage.status is StageStatus.FAILED:
        stage.message = f"{tool} exited with {process.exit_code}"
        return (*nonzero, stage.message)
    return None


def _finish(outcome: iso.LaunchResult, result, *, bundle, profile, limits, out_dir, nonce, digest, staged,
            staged_after, trusted, staged_trusted, launch_started) -> L.IsolatedVerificationResult:
    compile_stage, sim_stage = StageResult(), StageResult()
    checker: CheckerSummary | None = None
    imported: list[FileRecord] = []
    written: dict[str, str] = {}  # log name -> sha256 of the bytes the host wrote
    problems: list[str] = []
    verdict, category, message = Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, ""

    if outcome.timed_out:
        problems.append("the worker exceeded the host wall-clock deadline")
    if outcome.oom_killed:
        problems.append("the worker was killed for exceeding its memory limit")
    if outcome.stdout_truncated:
        problems.append("the worker output exceeded its bound")
    attach = outcome.attach
    if not problems and (attach is None or attach.spawn_error or attach.capture_errors or attach.timed_out
                         or attach.signal is not None or attach.exit_code != 0):
        problems.append("the host could not attach to the worker or capture its output completely")
    if not problems and outcome.exit_code != 0:
        problems.append(f"the worker exited with {outcome.exit_code}")
    envelope = None
    if not problems:
        try:
            envelope = iso.parse_envelope(outcome.stdout)
            if envelope.get("mode") != "verify":
                raise iso.IsolationError("the worker answered in the wrong mode")
        except iso.IsolationError as exc:
            problems.append(str(exc))
    if envelope is not None:
        for stage, key, version in ((compile_stage, "iverilog_version", profile.iverilog_version),
                                    (sim_stage, "vvp_version", profile.vvp_version)):
            stage.tool_version = envelope.get(key) if isinstance(envelope.get(key), str) else None
            if stage.tool_version != version:
                problems.append(f"the worker's {key} differs from the profile")
    terminal = None
    if envelope is not None and not problems:
        try:
            if not isinstance(envelope.get("compiled_output"), bool):
                raise ValueError("compiled_output is not a boolean")
            process, _ = _process("compile", envelope.get("compile"), out_dir, limits.max_log_bytes, written)
            terminal = _classify(compile_stage, process, "iverilog", FailureCategory.COMPILE_TIMEOUT,
                                 (Verdict.FAIL, FailureCategory.COMPILE_ERROR))
            if terminal is None and envelope.get("compiled_output") is not True:
                compile_stage.status, compile_stage.message = StageStatus.TOOL_ERROR, "iverilog produced no output"
                terminal = (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, compile_stage.message)
            if terminal is None:
                compile_stage.message = "compiled"
                sim_record = envelope.get("simulation")
                if not isinstance(sim_record, dict):
                    raise ValueError("the simulation record is missing")
                process, stdout = _process("simulation", sim_record, out_dir, limits.max_log_bytes, written)
                terminal = _classify(sim_stage, process, "vvp", FailureCategory.SIMULATION_TIMEOUT,
                                     (Verdict.UNKNOWN, FailureCategory.SIMULATION_ERROR))
                if terminal is None:
                    sim_stage.message = "simulation completed"
                    checker = bundle.judge(stdout.decode("utf-8", "replace"), nonce=nonce,
                                           expected_checks=bundle.expected_checks)
                    if process.stdout_truncated and checker.verdict is Verdict.PASS:
                        checker = CheckerSummary(Verdict.UNKNOWN, FailureCategory.CHECKER_INCONCLUSIVE,
                                                 checker.result_lines, checker.checks, checker.errors,
                                                 checker.expected_checks,
                                                 "simulation stdout was truncated; refusing to pass on partial output")
                    terminal = (checker.verdict, checker.category, checker.detail)
        except LogWriteError as exc:
            problems.append(f"an imported log could not be written on the host: {exc}")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            problems.append(f"the worker envelope is malformed: {exc}")
    for stage_name in ("compile", "simulation"):
        stage = compile_stage if stage_name == "compile" else sim_stage
        if stage.process is not None:
            # Hashes of the bytes written, not a re-read: nothing can fail here (M3L3-R2-N1).
            for name in L.stage_logs(stage_name):
                imported.append(FileRecord(name, written[name]))
    trusted_after, after_errors = _trusted_records(bundle)
    if staged_after != staged or sorted(staged_trusted) != sorted(trusted) or after_errors:
        problems.append("a candidate or trusted file changed during the run")
    if not outcome.cleanup_ok:
        problems.append("the worker container was not confirmed removed")
    if problems:
        verdict, category, message = Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR, "; ".join(problems)
    elif terminal is not None:
        verdict, category, message = terminal
    receipt = L.ExecutionReceipt(
        receipt_id=f"rcpt-{uuid.uuid4().hex}", profile_id=profile.profile_id,
        profile_sha256=L.execution_profile_sha256(profile), policy_version=profile.policy_version,
        image_digest=profile.image_digest, iverilog_version=profile.iverilog_version,
        vvp_version=profile.vvp_version, candidate_sha256=digest, staged_candidate_sha256=staged,
        trusted_files=trusted, trusted_files_after=trusted_after, enforced=outcome.enforced,
        imported_files=tuple(imported), cleanup_ok=bool(outcome.cleanup_ok), started_at=launch_started,
        duration_s=round(outcome.create_s + outcome.run_s + outcome.cleanup_s, 6))
    final = result(verdict, category, message, screen=StageStatus.OK, compile_stage=compile_stage,
                   sim_stage=sim_stage, checker=checker if category in (
                       FailureCategory.NONE, FailureCategory.TEST_MISMATCH,
                       FailureCategory.CHECKER_INCONCLUSIVE) else None, receipt=receipt)
    problems = L.check_isolated_result(final, expected_checks=bundle.expected_checks)
    if problems:  # a host bug, never a candidate outcome
        raise iso.IsolationError("the isolated result is inconsistent: " + "; ".join(problems))
    return final


__all__ = ["IsolatedLimits", "LogWriteError", "QUALIFICATION_FIXTURES", "verify_isolated"]

"""Storage for one live run (live demo L2b generate-only; L4a isolated
verification and repair), in the live layout frozen by L1
(``live_models.LIVE_RUN_FILES`` / ``LIVE_ATTEMPT_FILES`` / ``LIVE_ISOLATED_DIR``)::

    <run root>/
      manifest.json             live-tagged; written first, after the reservation
      public_task.json
      tasks/<task>/samples/<sample>/attempts/NNN/
        request.json            M2 GenerationRequest (000) or M3 RepairRequest (001+)
        feedback.json           SanitizedFeedback sent in this repair (001+ only)
        provider_calls.json     the adapter's sanitized call records (LD-P17)
        response.json           M2 GenerationResponse (absent if never invoked)
        candidate.json          M3 RepairCandidate, always model_generated
        candidate.v             only when extraction succeeded
        isolated/<log>          the logs the host receipt lists, hash-checked (L4a)
        isolated_verification.json   IsolatedVerificationResult (verify_isolated)
      result.json               LiveResult; written last, the completion point

Every file is published exclusively (temp file, fsync, hard link; an existing
file is never replaced) inside the run root, counted against the artifact
budget, and hashed from the bytes being published. Before ``result.json`` is
published, the files on disk must be exactly the files this run wrote, each
re-read from disk as a regular file (non-blocking, without following a final
symlink, bounded by its published size) and re-hashed, and the result must list
exactly those files (review M3L2B-R1-I1). Operating-system failures become
``LiveStorageError``; an existing target stays ``OutputExistsError``
(review M3L2B-R1-I2).

Records the application authors (manifest, task, request, call records) are
scanned for credential-like text before they are written, as are the
feedback and the isolated record; the result is scanned by
``check_live_result``. Model text (response and candidate) and the imported
worker logs are stored as received. This module decides no outcome, calls no
provider or subprocess, and reads no environment. No reader is provided here:
the live inspector is L4b work, and the offline inspectors refuse live runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable

from verilog_copilot import live_models as L
from verilog_copilot.models import (
    ArtifactRef,
    GenerationRequest,
    GenerationResponse,
    TaskSpec,
    check_request,
    check_task_spec,
    to_jsonable,
)
from verilog_copilot.repair_models import (RepairCandidate, RepairLimits, RepairRequest, SanitizedFeedback,
                                           check_feedback, check_repair_candidate, check_repair_request)
from verilog_copilot.repair_storage import _read_regular
from verilog_copilot.storage import OutputExistsError, create_run_dir


class LiveStorageError(Exception):
    """A record was refused or could not be stored. ``OutputExistsError`` is
    raised unwrapped."""


def _json_bytes(data: Any) -> bytes:
    try:
        return (json.dumps(to_jsonable(data), indent=2, allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise LiveStorageError(f"record is not strict JSON ({type(exc).__name__})") from None


def _secret_problems(data: bytes) -> list[str]:
    text = data.decode("utf-8", errors="replace")
    return [f"looks like {name}" for name, pattern in L.SECRET_TEXT_PATTERNS.items() if pattern.search(text)]


class LiveRun:
    """Writes one generate-only live run exactly once, in order."""

    def __init__(self, root: Path, *, run_id: str, task_id: str, sample_id: str, limits: L.LiveLimits) -> None:
        self.root, self.run_id, self.task_id, self.sample_id = root, run_id, task_id, sample_id
        self._limits = limits
        self._written: list[ArtifactRef] = []
        self._sizes: dict[str, int] = {}
        self._bytes = 0
        self._done = False
        # Temporary files that could not be removed. Before result.json one fails the
        # final inventory; after it (the terminal write) it is reported here instead
        # (review M3L2B-R2-N1): the published result stays valid, but the run root
        # then holds one extra, unlisted file.
        self.leftover_temporaries: list[str] = []

    @classmethod
    def create(cls, output_dir: Path, *, run_id: str, task_id: str, sample_id: str,
               limits: L.LiveLimits) -> "LiveRun":
        """Create the run root; refuses an existing path (``OutputExistsError``)."""
        try:
            root = create_run_dir(output_dir)
        except OutputExistsError:
            raise
        except OSError as exc:
            raise LiveStorageError(f"the run directory could not be created ({type(exc).__name__})") from None
        return cls(root, run_id=run_id, task_id=task_id, sample_id=sample_id, limits=limits)

    @property
    def written(self) -> tuple[ArtifactRef, ...]:
        return tuple(self._written)

    def attempt_dir(self, attempt_index: int) -> str:
        return L.live_attempt_dir(self.task_id, self.sample_id, attempt_index)

    def attempt_file(self, attempt_index: int, role: str) -> str:
        return f"{self.attempt_dir(attempt_index)}/{L.LIVE_ATTEMPT_FILES[role]}"

    # --- records ----------------------------------------------------------------------------------

    def write_manifest(self, manifest: dict) -> ArtifactRef:
        if self._written:
            raise LiveStorageError("the manifest is written first")
        if not isinstance(manifest, dict) or L.record_family(manifest) is not L.RecordFamily.LIVE \
                or manifest.get("run_id") != self.run_id:
            raise LiveStorageError("the manifest must be a live-tagged record of this run")
        return self._publish("manifest", "manifest.json", _json_bytes(manifest), scan=True)

    def write_public_task(self, task: TaskSpec) -> ArtifactRef:
        problems = check_task_spec(task)
        if problems or task.task_id != self.task_id:
            raise LiveStorageError("invalid public task: " + "; ".join(problems or ["task does not match the run"]))
        return self._publish("public-task", "public_task.json", _json_bytes(task), scan=True)

    def write_request(self, attempt_index: int, request: GenerationRequest | RepairRequest, *,
                      repair_limits: RepairLimits | None = None) -> ArtifactRef:
        """Attempt 0 takes the M2 ``GenerationRequest``; a repair attempt takes an
        M3 ``RepairRequest`` checked against ``repair_limits``. Both must carry the
        fixed live model, settings and response bound."""
        if attempt_index == 0:
            problems = check_request(request) if isinstance(request, GenerationRequest) else \
                ["attempt 0 stores a GenerationRequest"]
        elif isinstance(request, RepairRequest) and isinstance(repair_limits, RepairLimits):
            problems = check_repair_request(request, repair_limits)
        else:
            problems = ["a repair attempt stores a RepairRequest checked against the repair limits"]
        if not problems:
            problems = L.check_live_request_identity(request.model_label, request.settings,
                                                     request.max_response_bytes, self._limits)
        if not problems and (request.run_id, request.sample_id, request.attempt_index, request.task.task_id) != (
                self.run_id, self.sample_id, attempt_index, self.task_id):
            problems = ["request does not belong to this run and attempt"]
        if problems:
            raise LiveStorageError("invalid request: " + "; ".join(problems))
        return self._publish("request", self.attempt_file(attempt_index, "request"), _json_bytes(request), scan=True)

    def write_feedback(self, attempt_index: int, feedback: SanitizedFeedback, *,
                       repair_limits: RepairLimits) -> ArtifactRef:
        """The sanitized feedback a repair attempt sends (attempt 1 and later)."""
        problems = check_feedback(feedback, repair_limits)
        if attempt_index < 1:
            problems.append("only a repair attempt has feedback")
        if problems:
            raise LiveStorageError("invalid feedback: " + "; ".join(problems))
        return self._publish("feedback", self.attempt_file(attempt_index, "feedback"), _json_bytes(feedback),
                             scan=True)

    def write_calls(self, attempt_index: int, request_id: str, records: Iterable[Any]) -> ArtifactRef:
        records = list(records)
        if any(getattr(record, "request_id", None) != request_id for record in records):
            raise LiveStorageError("every call record must belong to this attempt's request")
        return self._publish("provider-calls", self.attempt_file(attempt_index, "calls"),
                             _json_bytes({"request_id": request_id, "calls": records}), scan=True)

    def write_response(self, attempt_index: int, request: GenerationRequest,
                       response: GenerationResponse) -> ArtifactRef:
        problems = L.check_live_response(response, self._limits)
        if not problems and response.request_id != request.request_id:
            problems = ["response does not answer this attempt's request"]
        if problems:
            raise LiveStorageError("invalid live response: " + "; ".join(problems))
        return self._publish("response", self.attempt_file(attempt_index, "response"), _json_bytes(response))

    def write_candidate(self, candidate: RepairCandidate, data: bytes | None) -> list[ArtifactRef]:
        problems = check_repair_candidate(candidate)
        if not problems and (candidate.run_id, candidate.sample_id, candidate.task_id) != (
                self.run_id, self.sample_id, self.task_id):
            problems = ["candidate does not belong to this run"]
        if not problems and (data is None) != (candidate.candidate_ref is None):
            problems = ["candidate bytes are stored exactly when the record names candidate.v"]
        if not problems and data is not None and (hashlib.sha256(data).hexdigest(), len(data)) != (
                candidate.candidate_sha256, candidate.candidate_size):
            problems = ["candidate bytes do not match the record"]
        if problems:
            raise LiveStorageError("invalid candidate: " + "; ".join(problems))
        refs = []
        if data is not None:
            refs.append(self._publish("candidate", candidate.candidate_ref, data))
        refs.append(self._publish("candidate-record", self.attempt_file(candidate.attempt_index, "candidate_record"),
                                  _json_bytes(candidate)))
        return refs

    def isolated_log_file(self, attempt_index: int, name: str) -> str:
        return f"{self.attempt_dir(attempt_index)}/{L.LIVE_ISOLATED_DIR}/{name}"

    def write_isolated(self, attempt_index: int, result: L.IsolatedVerificationResult,
                       logs: dict[str, bytes]) -> list[ArtifactRef]:
        """Publish the logs the host receipt lists (exactly those, each with the
        receipt's hash) under ``isolated/``, then ``isolated_verification.json``.
        A result without a receipt has no logs."""
        problems = L.check_isolated_result(result)
        if not problems and result.task_id != self.task_id:
            problems = ["the isolated record is for another task"]
        listed = {} if result.receipt is None else {r.path: r.sha256 for r in result.receipt.imported_files}
        if not problems and set(logs) != set(listed):
            problems = ["the logs must be exactly the files the host receipt lists"]
        if not problems:
            for name, data in logs.items():
                if not isinstance(data, bytes) or hashlib.sha256(data).hexdigest() != listed[name] \
                        or name not in L.IMPORTABLE_OUTPUTS:
                    problems.append(f"{name} is not the log the receipt lists")
        if problems:
            raise LiveStorageError("invalid isolated verification: " + "; ".join(problems))
        refs = [self._publish("isolated-log", self.isolated_log_file(attempt_index, name), logs[name])
                for name in sorted(logs)]
        refs.append(self._publish("isolated-verification", self.attempt_file(attempt_index, "isolated"),
                                  _json_bytes(result), scan=True))
        return refs

    def remaining_bytes(self) -> int:
        """Artifact budget left for non-terminal files (the terminal reserve kept)."""
        return self._limits.max_artifact_bytes - self._limits.terminal_reserve_bytes - self._bytes

    def write_result(self, result: L.LiveResult) -> ArtifactRef:
        """Publish ``result.json`` last, after checking the record and that the
        run root holds exactly the files listed in it, unchanged."""
        problems = L.check_live_result(result)
        if not problems and (result.run_id, result.task_id, result.sample_id) != (
                self.run_id, self.task_id, self.sample_id):
            problems = ["result does not belong to this run"]
        if not problems and result.artifacts != self.written:
            problems = ["result.artifacts must list exactly the files this run wrote"]
        if problems:
            raise LiveStorageError("invalid live result: " + "; ".join(problems))
        self._check_disk()
        ref = self._publish("result", "result.json", _json_bytes(result), terminal=True)
        self._done = True
        return ref

    # --- publication ------------------------------------------------------------------------------

    def _check_disk(self) -> None:
        on_disk = set()
        for directory, _dirs, files in os.walk(self.root):
            for name in files:
                on_disk.add(Path(directory, name).relative_to(self.root).as_posix())
        expected = {ref.path for ref in self._written}
        if on_disk != expected:
            raise LiveStorageError("the run root does not hold exactly the files this run wrote")
        for ref in self._written:
            try:
                data = _read_regular(self.root / ref.path, self._sizes[ref.path])
            except (OSError, ValueError):  # a symlink, FIFO, device, oversized or unreadable file
                raise LiveStorageError(f"{ref.path} is no longer the regular file this run wrote") from None
            if hashlib.sha256(data).hexdigest() != ref.sha256:
                raise LiveStorageError(f"{ref.path} changed after it was written")

    def _publish(self, name: str, rel: str, data: bytes, *, scan: bool = False, terminal: bool = False) -> ArtifactRef:
        if self._done:
            raise LiveStorageError("the run is complete; nothing more is written")
        if any(ref.path == rel for ref in self._written):
            raise OutputExistsError(f"artifact already exists: {rel}")
        if scan:
            problems = _secret_problems(data)
            if problems:
                raise LiveStorageError(f"{rel} refused: " + "; ".join(problems))
        limit = self._limits.max_artifact_bytes - (0 if terminal else self._limits.terminal_reserve_bytes)
        if self._bytes + len(data) > limit:
            raise LiveStorageError(f"{rel} would exceed the run's artifact budget")
        path, tmp = self.root / rel, None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp, 0o644)
            try:
                os.link(tmp, path)
            except FileExistsError:
                raise OutputExistsError(f"artifact already exists: {rel}") from None
        except OutputExistsError:
            raise
        except OSError as exc:
            raise LiveStorageError(f"{rel} could not be written ({type(exc).__name__})") from None
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    self.leftover_temporaries.append(Path(tmp).relative_to(self.root).as_posix())
        self._bytes += len(data)
        self._sizes[rel] = len(data)
        ref = ArtifactRef(name, rel, hashlib.sha256(data).hexdigest())
        self._written.append(ref)
        return ref


__all__ = ["LiveRun", "LiveStorageError"]

"""Generation artifact storage for one M2 one-shot run (M2-D).

``GenerationRun`` writes the M2_PLAN section 9 layout exactly once:

    <run root>/
      manifest.json                     immutable initial configuration and identity
      public_task.json
      result.json                       written last: the completion point
      tasks/<task_id>/samples/<sample_id>/
        trajectory.json                 seals the attempt: one attempt, no parent, no repairs
        attempts/000/
          request.json  response.json  candidate.json
          candidate.v                   only when extraction succeeded
          verification/                 created new and empty for M1 verify()
            ...M1's own files...        hashed as verification evidence when recorded
            verification.json           the returned M1 schema-3 record

Every write validates its record, binds it to the manifest and to what was
already written, publishes exclusively (atomic, never overwriting), stays inside
the run root, and returns a run-relative ``ArtifactRef`` whose sha256 is computed
from the bytes before publication.

Completion (review M2D-R1-I1/I5): ``result.json`` must reference exactly the
files this run wrote, which must be exactly the files on disk, each re-hashed
from disk just before publication. Publishing ``result.json`` (one atomic link)
is the completion point; nothing that can fail follows it except best-effort
temp-file cleanup, which ``inspect_run`` would report.

Boundaries: storage selects no verdict, decides no origin, calls no verifier,
provider or subprocess, and reads no environment. The caller (the M2-E
controller) supplies the code-revision record; this module only validates its
shape. A failed write leaves earlier artifacts intact and no ``result.json``, so
``inspect_run`` reports the run as incomplete; there is no automatic resume.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from verilog_copilot import __version__
from verilog_copilot.config import FIXED_RUN_POLICY, GenerationConfig, validate_generation_config
from verilog_copilot.models import (
    GENERATION_SCHEMA_VERSION,
    SCHEMA_VERSION,
    ArtifactRef,
    Candidate,
    ExtractionStatus,
    GenerationRequest,
    GenerationResponse,
    OneShotResult,
    ProviderCapabilities,
    ProviderKind,
    TaskSpec,
    VerificationResult,
    check_attempt_links,
    check_candidate_consistency,
    check_capabilities,
    check_one_shot_result,
    check_request,
    check_response,
    check_task_spec,
    classify_response,
    is_safe_id,
    is_safe_relative_ref,
    task_content_sha256,
    to_jsonable,
)
from verilog_copilot.storage import OutputExistsError, create_run_dir, sha256_file

LAYOUT_VERSION = "1"
MAX_INSPECT_JSON_BYTES = 8 * 1024 * 1024
_REVISION_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
TRAJECTORY_KEYS = ("generation_schema_version", "trajectory_id", "run_id", "task_id", "sample_id", "attempts",
                   "repair_attempts")
_MANIFEST_KEYS = ("generation_schema_version", "layout_version", "created_at", "run_id", "package_version",
                  "python", "platform", "code_revision", "source_sha256", "task", "prompt", "request_fingerprint",
                  "provider", "model_label", "mode", "settings", "limits", "simulation", "policy")


class GenerationStorageError(Exception):
    """A record was refused, written out of order, or could not be stored.
    ``OutputExistsError`` (an existing target) is raised unwrapped."""


class OutputDirectoryError(GenerationStorageError):
    """The requested root could not be created before the run began."""


def attempt_dir(task_id: str, sample_id: str, attempt_index: int = 0) -> str:
    """Run-relative directory of one attempt (the layout of the approved examples)."""
    return f"tasks/{task_id}/samples/{sample_id}/attempts/{attempt_index:03d}"


def trajectory_path(task_id: str, sample_id: str) -> str:
    return f"tasks/{task_id}/samples/{sample_id}/trajectory.json"


def _json_bytes(data: Any) -> bytes:
    """Strict JSON bytes in the same format as ``storage.write_json_exclusive``
    (indent 2, ASCII-escaped, trailing newline); NaN/Infinity and non-serializable
    content are refused."""
    try:
        text = json.dumps(to_jsonable(data), indent=2, sort_keys=False, allow_nan=False) + "\n"
    except (ValueError, TypeError) as exc:
        raise GenerationStorageError(f"record is not strict JSON: {type(exc).__name__}: {exc}") from exc
    return text.encode("utf-8")


def _write_bytes_exclusive(path: Path, data: bytes) -> list[str]:
    """Atomically publish ``data`` at ``path``; never replaces an existing file
    (temp file + fsync + hard link, like ``storage.write_json_exclusive``).

    The link is the commit point. A failure to remove the temp file after a
    successful link does not undo or deny the publication; it is returned as a
    warning (and ``inspect_run`` reports the leftover file)."""
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o644)
        try:
            os.link(tmp, path)
        except FileExistsError as exc:
            raise OutputExistsError(f"artifact already exists: {path}") from exc
    except BaseException:
        _remove_quietly(tmp)  # not published: clean up and re-raise (including cancellation)
        raise
    # Published. Cleanup can no longer undo or deny the publication.
    try:
        os.unlink(tmp)
    except FileNotFoundError:
        pass
    except OSError as exc:
        return [f"could not remove temporary file {Path(tmp).name}: {type(exc).__name__}"]
    return []


def _remove_quietly(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


# --- Manifest ---------------------------------------------------------------------------------


def _package_source_hashes() -> dict[str, str]:
    pkg = Path(__file__).resolve().parent
    return {str(p.relative_to(pkg)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pkg.rglob("*.py"))}


def check_code_revision(record: Any) -> list[str]:
    """Shape of the caller-supplied code-revision record: ``revision`` (a full git
    object id or None), ``dirty`` (bool or None) and ``reason`` (required when the
    revision is unknown). Never defaulted to a baseline commit."""
    if not isinstance(record, dict) or set(record) != {"revision", "dirty", "reason"}:
        return ["code_revision must be a mapping with exactly: revision, dirty, reason"]
    problems = []
    revision, dirty, reason = record["revision"], record["dirty"], record["reason"]
    if revision is not None and (not isinstance(revision, str) or not _REVISION_RE.fullmatch(revision)):
        problems.append("code_revision.revision must be a full lowercase git object id or None")
    if dirty is not None and not isinstance(dirty, bool):
        problems.append("code_revision.dirty must be a bool or None")
    if reason is not None and (not isinstance(reason, str) or not reason.strip() or len(reason) > 500):
        problems.append("code_revision.reason must be a short non-empty string or None")
    if revision is None and reason is None:
        problems.append("code_revision.reason is required when the revision is unknown")
    return problems


def build_manifest(config: GenerationConfig, task: TaskSpec, request: GenerationRequest,
                   capabilities: ProviderCapabilities, code_revision: dict, *,
                   created_at: str | None = None) -> dict:
    """The immutable initial manifest (M2_PLAN section 9). Raises
    GenerationStorageError if the inputs disagree or are invalid."""
    validate_generation_config(config)
    problems = check_task_spec(task) + check_request(request) + check_capabilities(capabilities)
    problems += check_code_revision(code_revision)
    if request.task != task or task.task_id != config.task_id:
        problems.append("task, request and config must describe the same public task")
    if request.model_label != config.model_label:
        problems.append("request model_label differs from the config")
    if capabilities.kind is not config.provider_kind:
        problems.append("provider capabilities do not match the configured provider kind")
    if problems:
        raise GenerationStorageError("; ".join(problems))
    return {
        "generation_schema_version": GENERATION_SCHEMA_VERSION,
        "layout_version": LAYOUT_VERSION,
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "run_id": request.run_id,
        "package_version": __version__,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "code_revision": dict(code_revision),
        "source_sha256": _package_source_hashes(),
        "task": {"task_id": task.task_id, "revision": task.revision, "sha256": task_content_sha256(task)},
        "prompt": {"version": request.prompt_version, "sha256": request.prompt_sha256},
        "request_fingerprint": {"version": request.fingerprint_version, "value": request.fingerprint},
        "provider": {
            "name": config.provider, "adapter_id": capabilities.adapter_id,
            "adapter_version": capabilities.adapter_version, "kind": capabilities.kind.value,
            "provenance_policy": capabilities.provenance_policy.value, "mock_case_id": config.mock_case_id,
            # The local path is input configuration. The response records the source run ID.
            "replay_source": None,
        },
        "model_label": config.model_label,
        "mode": config.mode.value,
        "settings": [[name, value] for name, value in config.settings],
        "limits": to_jsonable(config.limits),
        "simulation": to_jsonable(config.simulation),
        "policy": {**FIXED_RUN_POLICY,
                   "live_inference_calls": 0 if capabilities.kind is not ProviderKind.LIVE else None},
    }


# --- Run writer ---------------------------------------------------------------------------------


class GenerationRun:
    """Write-once coordinator for one run directory. Use ``GenerationRun.create``."""

    def __init__(self, root: Path, run_id: str, task_id: str, sample_id: str) -> None:
        self.root = root
        self.run_id, self.task_id, self.sample_id = run_id, task_id, sample_id
        self.attempt = attempt_dir(task_id, sample_id)
        self.warnings: list[str] = []
        self._written: dict[str, ArtifactRef] = {}
        self._manifest: dict | None = None
        self._task: TaskSpec | None = None
        self._request: GenerationRequest | None = None
        self._response: GenerationResponse | None = None
        self._candidate: Candidate | None = None
        self._verification: VerificationResult | None = None
        self._verification_dir: str | None = None
        self._sealed = False
        self._result = False

    @classmethod
    def create(cls, output_dir: Path, *, run_id: str, task_id: str, sample_id: str) -> GenerationRun:
        """Create a fresh run directory; refuses an existing path (OutputExistsError)."""
        for name, value in (("run_id", run_id), ("task_id", task_id), ("sample_id", sample_id)):
            if not is_safe_id(value):
                raise GenerationStorageError(f"{name} {value!r} is not a safe identifier")
        try:
            root = create_run_dir(Path(output_dir))
        except OutputExistsError:
            raise
        except OSError as exc:
            raise OutputDirectoryError(f"cannot create output directory {output_dir}: {exc}") from exc
        run = cls(root, run_id, task_id, sample_id)
        try:
            (root / run.attempt).mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            raise GenerationStorageError(f"cannot create the attempt directory: {exc}") from exc
        return run

    # -- helpers --

    def _target(self, rel: str) -> Path:
        if not is_safe_relative_ref(rel):
            raise GenerationStorageError(f"unsafe artifact path {rel!r}")
        path = self.root / rel
        parent = path.parent.resolve()
        if not parent.is_relative_to(self.root) or path.is_symlink():
            raise GenerationStorageError(f"artifact path {rel!r} escapes the run directory")
        return path

    def _publish(self, name: str, rel: str, *, record: Any = None, data: bytes | None = None) -> ArtifactRef:
        payload = data if data is not None else _json_bytes(record)
        digest = hashlib.sha256(payload).hexdigest()  # from the bytes, before publication (M2D-R1-I5)
        path = self._target(rel)
        try:
            self.warnings.extend(_write_bytes_exclusive(path, payload))
        except (OutputExistsError, GenerationStorageError):
            raise
        except OSError as exc:
            raise GenerationStorageError(f"could not write {rel}: {type(exc).__name__}: {exc}") from exc
        ref = ArtifactRef(name, rel, digest)
        self._written[rel] = ref
        return ref

    @staticmethod
    def _refuse(problems: list[str], what: str) -> None:
        if problems:
            raise GenerationStorageError(f"refusing to store {what}: " + "; ".join(problems))

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise GenerationStorageError(message)

    def _require_open(self, what: str) -> None:
        self._require(not self._sealed, f"the attempt is sealed by trajectory.json; cannot add {what}")

    # -- records, in order --

    def write_manifest(self, manifest: dict) -> ArtifactRef:
        self._require(self._manifest is None, "manifest already written")
        self._require(isinstance(manifest, dict) and tuple(manifest) == _MANIFEST_KEYS
                      and manifest.get("generation_schema_version") == GENERATION_SCHEMA_VERSION
                      and manifest.get("run_id") == self.run_id
                      and isinstance(manifest.get("task"), dict) and manifest["task"].get("task_id") == self.task_id,
                      "manifest must be a build_manifest() document for this run and task")
        self._refuse(check_code_revision(manifest.get("code_revision")), "manifest")
        ref = self._publish("manifest", "manifest.json", record=manifest)
        self._manifest = json.loads(_json_bytes(manifest))  # the exact stored content, for binding
        return ref

    def write_public_task(self, task: TaskSpec) -> ArtifactRef:
        self._require(self._manifest is not None and self._task is None, "write the manifest first, and the task once")
        self._refuse(check_task_spec(task), "public task")
        m = self._manifest["task"]
        self._require((task.task_id, task.revision, task_content_sha256(task)) == (m["task_id"], m["revision"], m["sha256"]),
                      "public task content does not match the manifest (task id, revision and content hash)")
        ref = self._publish("public-task", "public_task.json", record=task)
        self._task = task
        return ref

    def write_request(self, request: GenerationRequest) -> ArtifactRef:
        self._require(self._task is not None and self._request is None, "write the public task first, and the request once")
        self._refuse(check_request(request), "request")
        self._require((request.run_id, request.task.task_id, request.sample_id) ==
                      (self.run_id, self.task_id, self.sample_id), "request IDs do not match this run")
        m = self._manifest
        drift = [label for label, ok in (
            ("task content", request.task == self._task),
            ("prompt version/hash", (request.prompt_version, request.prompt_sha256) ==
             (m["prompt"]["version"], m["prompt"]["sha256"])),
            ("request fingerprint", (request.fingerprint_version, request.fingerprint) ==
             (m["request_fingerprint"]["version"], m["request_fingerprint"]["value"])),
            ("model label", request.model_label == m["model_label"]),
            ("settings", [[k, v] for k, v in request.settings] == m["settings"]),
            ("response budget", request.max_response_bytes == m["limits"]["max_response_bytes"]),
        ) if not ok]
        self._require(not drift, "request disagrees with the manifest: " + ", ".join(drift))  # M2D-R1-I4
        ref = self._publish("request", f"{self.attempt}/request.json", record=request)
        self._request = request
        return ref

    def write_response(self, response: GenerationResponse) -> ArtifactRef:
        self._require(self._request is not None and self._response is None,
                      "write the request first, and the response once")
        self._refuse(check_response(response), "response")
        self._require(response.request_id == self._request.request_id, "response does not answer this request")
        provider = self._manifest["provider"]
        self._require((response.adapter_id, response.provider_kind.value) == (provider["adapter_id"], provider["kind"]),
                      "response adapter/kind does not match the manifest provider")
        ref = self._publish("response", f"{self.attempt}/response.json", record=response)
        self._response = response
        return ref

    def write_candidate(self, candidate: Candidate, candidate_bytes: bytes | None) -> list[ArtifactRef]:
        """``candidate.json`` always; ``candidate.v`` only for a successful
        extraction, and only if the bytes match the record's sha256 and size."""
        self._require(self._response is not None and self._candidate is None,
                      "write the response first, and the candidate once")
        self._require_open("a candidate")
        self._require(self._provider_succeeded(), "the provider stage did not succeed; no candidate can exist")
        self._refuse(check_candidate_consistency(candidate), "candidate")
        req, rsp = self._request, self._response
        self._require((candidate.run_id, candidate.task_id, candidate.sample_id, candidate.trajectory_id,
                       candidate.request_id, candidate.response_id) ==
                      (self.run_id, self.task_id, self.sample_id, req.trajectory_id, req.request_id, rsp.response_id),
                      "candidate IDs do not match this run's request and response")
        refs = []
        if candidate.extraction is ExtractionStatus.OK:
            rel = f"{self.attempt}/candidate.v"
            self._require(candidate.candidate_ref == rel, f"candidate_ref must be {rel!r}")
            self._require(isinstance(candidate_bytes, bytes)
                          and hashlib.sha256(candidate_bytes).hexdigest() == candidate.candidate_sha256
                          and len(candidate_bytes) == candidate.candidate_size,
                          "candidate bytes do not match the record's sha256/size")
            refs.append(self._publish("candidate", rel, data=candidate_bytes))
        else:
            self._require(candidate_bytes is None, "no candidate bytes may be stored when extraction failed")
        refs.append(self._publish("candidate", f"{self.attempt}/candidate.json", record=candidate))
        self._candidate = candidate
        return refs

    def _provider_succeeded(self) -> bool:
        return classify_response(self._response, self._request.max_response_bytes) is None

    def create_verification_dir(self) -> Path:
        """Create the new, empty directory handed to public M1 ``verify()``.
        Nothing is written into it by storage until ``write_verification``."""
        self._require_open("verification")
        self._require(self._candidate is not None and f"{self.attempt}/candidate.v" in self._written
                      and self._verification_dir is None, "verification needs a stored candidate.v (once)")
        rel = f"{self.attempt}/verification"
        self._target(rel)
        path = create_run_dir(self.root / rel)
        self._verification_dir = rel
        return path

    def write_verification(self, result: VerificationResult) -> list[ArtifactRef]:
        """Record M1's returned record as ``verification.json`` and hash every file
        M1 left in the verification directory as linked evidence."""
        self._require_open("verification")
        self._require(self._verification_dir is not None and self._verification is None,
                      "create the verification directory first, and record its result once")
        self._require(isinstance(result, VerificationResult) and result.schema_version == SCHEMA_VERSION,
                      f"verification must be an M1 schema-{SCHEMA_VERSION} VerificationResult")
        self._require(result.task_id == self.task_id, "verification is for a different task")
        self._require(result.candidate_source.sha256 == self._candidate.candidate_sha256,
                      "verification checked different bytes than the stored candidate")
        evidence = []
        for path in sorted((self.root / self._verification_dir).rglob("*")):
            rel = str(path.relative_to(self.root))
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise GenerationStorageError(f"verification evidence {rel!r} is not a regular file")
            if path.is_file():
                self._require(is_safe_relative_ref(rel), f"verification evidence path {rel!r} is unsafe")
                try:
                    evidence.append(ArtifactRef("verification-evidence", rel, sha256_file(path)))
                except OSError as exc:
                    raise GenerationStorageError(f"could not hash verification evidence {rel}: {exc}") from exc
        for ref in evidence:
            self._written[ref.path] = ref
        record = self._publish("verification", f"{self._verification_dir}/verification.json", record=result)
        self._verification = result
        return [*evidence, record]

    def write_trajectory(self) -> ArtifactRef:
        """Seal the attempt: one initial attempt, parent null, zero repairs. A
        successful provider stage needs its candidate first; a created
        verification directory needs its record first (review M2D-R1-I3)."""
        self._require(self._response is not None and not self._sealed,
                      "write the response first, and the trajectory once")
        self._require(not self._provider_succeeded() or self._candidate is not None,
                      "the provider stage succeeded: write the candidate before sealing the trajectory")
        self._require(self._verification_dir is None or self._verification is not None,
                      "verification was started: record its result before sealing the trajectory")
        req, rsp, cand = self._request, self._response, self._candidate
        doc = {
            "generation_schema_version": GENERATION_SCHEMA_VERSION,
            "trajectory_id": req.trajectory_id, "run_id": self.run_id, "task_id": self.task_id,
            "sample_id": self.sample_id,
            "attempts": [{"attempt_index": 0, "request_id": req.request_id, "response_id": rsp.response_id,
                          "candidate_id": None if cand is None else cand.candidate_id,
                          "parent_candidate_id": None}],
            "repair_attempts": 0,
        }
        ref = self._publish("trajectory", trajectory_path(self.task_id, self.sample_id), record=doc)
        self._sealed = True
        return ref

    def _disk_files(self) -> set[str]:
        files = set()
        for path in self.root.rglob("*"):
            rel = str(path.relative_to(self.root))
            if path.is_symlink():
                raise GenerationStorageError(f"unexpected symlink in the run: {rel}")
            if path.is_file():
                files.add(rel)
        return files

    def write_result(self, result: OneShotResult) -> ArtifactRef:
        """Publish ``result.json`` last; this is the completion point. Refused
        unless every record and cross-record check passes and ``result.artifacts``
        references exactly the files this run wrote, which are exactly the files on
        disk, each re-hashed now (review M2D-R1-I1)."""
        self._require(not self._result, "result already written")
        self._require(self._manifest is not None and self._task is not None and self._sealed,
                      "manifest, public task, request, response and trajectory must be written first")
        problems = check_request(self._request) + check_response(self._response) + check_one_shot_result(result)
        if self._candidate is not None:
            problems += check_candidate_consistency(self._candidate)
        problems += check_attempt_links(self._request, self._response, self._candidate, result)
        if (result.candidate_id is None) != (self._candidate is None):
            problems.append("result and stored candidate disagree on whether a candidate exists")
        if result.mode.value != self._manifest["mode"]:  # review M2D-R2 I4 follow-up
            problems.append(f"result mode {result.mode.value!r} differs from the manifest mode "
                            f"{self._manifest['mode']!r}")
        if result.verification is not None:
            expected = f"{self._verification_dir}/verification.json" if self._verification_dir else None
            if self._verification is None or result.verification_ref != expected \
                    or to_jsonable(result.verification) != to_jsonable(self._verification):
                problems.append("result verification does not match the stored M1 record")
        elif self._verification is not None:
            problems.append("a stored M1 record must be attached to the result")
        paths = [ref.path for ref in result.artifacts]
        if len(paths) != len(set(paths)):
            problems.append("result artifacts contain duplicate paths")
        missing = sorted(set(self._written) - set(paths))
        if missing:
            problems.append("result artifacts omit stored evidence: " + ", ".join(missing[:10]))
        for ref in result.artifacts:
            stored = self._written.get(ref.path)
            if stored is None or ref.sha256 != stored.sha256 or ref.name != stored.name:
                problems.append(f"artifact {ref.path!r} does not match a file stored by this run")
        self._refuse(problems, "result")
        try:
            on_disk = self._disk_files()
            extra = sorted(on_disk - set(self._written))
            gone = sorted(set(self._written) - on_disk)
            changed = sorted(rel for rel in set(self._written) & on_disk
                             if sha256_file(self.root / rel) != self._written[rel].sha256)
        except OSError as exc:
            raise GenerationStorageError(f"could not re-hash stored evidence: {type(exc).__name__}: {exc}") from exc
        self._refuse([f"{label}: {', '.join(items[:10])}" for label, items in
                      (("files not written by this run", extra), ("stored files missing", gone),
                       ("stored files changed since they were written", changed)) if items], "result")
        ref = self._publish("result", "result.json", record=result)
        self._result = True
        return ref

    @property
    def written(self) -> tuple[ArtifactRef, ...]:
        return tuple(self._written.values())


# --- Inspection --------------------------------------------------------------------------------


@dataclass(frozen=True)
class RunInspection:
    """State of a run directory. ``complete`` only says the result references
    exactly the files present, each unchanged; it is never a verdict."""

    complete: bool
    files: tuple[str, ...]
    problems: tuple[str, ...]


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value}")


def _read_bounded(path: Path, limit: int) -> bytes:
    with open(path, "rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{path.name} exceeds {limit} bytes")
    return data


def _required_paths(doc: dict) -> list[str] | None:
    task_id, sample_id = doc.get("task_id"), doc.get("sample_id")
    if not is_safe_id(task_id) or not is_safe_id(sample_id):
        return None
    attempt = attempt_dir(task_id, sample_id)
    required = ["manifest.json", "public_task.json", f"{attempt}/request.json", f"{attempt}/response.json",
                trajectory_path(task_id, sample_id)]
    if doc.get("candidate_id") is not None:
        required.append(f"{attempt}/candidate.json")
    if doc.get("verification_ref") is not None:
        required.append(doc["verification_ref"])
    return required


def _contained_file(root: Path, base: Path, rel: Any) -> Path | None:
    """The run file at ``rel``, or None unless ``rel`` is a safe relative reference
    whose every component (parents included) is a real, non-symlink entry inside
    the run and whose final component is a regular file. Checked before anything
    is opened (review M2D-R3-I1)."""
    if not is_safe_relative_ref(rel):
        return None
    current = root
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            return None
    if not current.resolve().is_relative_to(base) or not current.is_file():
        return None
    return current


def _candidate_problems(root: Path, base: Path, doc: dict, refs: dict[str, Any]) -> list[str]:
    """Completeness of the candidate link (review M2D-R2 I1 follow-up). Reads the
    contained candidate.json under a bound and checks only what completion needs:
    a successful extraction must name the fixed attempt ``candidate.v``, which the
    result must reference with the candidate's sha256. Not a record parser.
    ``refs`` holds only already-validated references (review M2D-R3-I2)."""
    attempt = attempt_dir(doc["task_id"], doc["sample_id"])
    path = _contained_file(root, base, f"{attempt}/candidate.json")
    if path is None:
        return []  # reported elsewhere as missing required evidence or a symlink
    try:
        record = json.loads(_read_bounded(path, MAX_INSPECT_JSON_BYTES).decode("utf-8"),
                            parse_constant=_reject_constant)
    except ValueError as exc:
        return [f"candidate.json is unreadable: {exc}"]
    if not isinstance(record, dict) or record.get("candidate_id") != doc.get("candidate_id"):
        return ["candidate.json does not describe the result's candidate"]
    rtl_rel = f"{attempt}/candidate.v"
    if record.get("extraction") == ExtractionStatus.OK.value:
        if record.get("candidate_ref") != rtl_rel:
            return [f"candidate.json must name {rtl_rel} for a successful extraction"]
        if rtl_rel not in refs:
            return [f"result.json does not reference the extracted RTL {rtl_rel}"]
        if refs[rtl_rel] != record.get("candidate_sha256"):
            return ["the referenced candidate.v sha256 differs from candidate.json"]
        return []
    if record.get("candidate_ref") is not None or rtl_rel in refs:
        return ["a failed extraction must not reference candidate RTL"]
    return []


def inspect_run(root: Path) -> RunInspection:
    """Report whether ``root`` is a complete run. On-disk content is untrusted:
    no symlinks (at any path component), bounded strict JSON reads, contained
    paths, references validated before use, every file present referenced exactly
    once with a matching sha256, no records constructed. Read and hash errors make
    the run incomplete rather than raising (M2D-R1-I2)."""
    root = Path(root)
    try:
        if root.is_symlink() or not root.is_dir():
            return RunInspection(False, (), ("run directory is missing",))
        base = root.resolve()
        entries = sorted(root.rglob("*"))
        files = tuple(str(p.relative_to(root)) for p in entries if p.is_file() or p.is_symlink())
        problems = [f"symlink in the run: {p.relative_to(root)}" for p in entries if p.is_symlink()]
        problems += [f"leftover temporary file {f}" for f in files if Path(f).name.endswith(".tmp")]
        result_path = root / "result.json"
        if result_path.is_symlink():
            return RunInspection(False, files, tuple(problems + ["result.json is a symlink"]))
        if not result_path.is_file():
            return RunInspection(False, files, tuple(problems + ["result.json is missing: the run is incomplete"]))
        try:
            doc = json.loads(_read_bounded(result_path, MAX_INSPECT_JSON_BYTES).decode("utf-8"),
                             parse_constant=_reject_constant)
        except ValueError as exc:
            return RunInspection(False, files, tuple(problems + [f"result.json is unreadable: {exc}"]))
        if not isinstance(doc, dict) or doc.get("generation_schema_version") != GENERATION_SCHEMA_VERSION:
            return RunInspection(False, files, tuple(problems + ["result.json is not a generation-schema-1 result"]))
        artifacts = doc.get("artifacts")
        if not isinstance(artifacts, list) or not all(isinstance(a, dict) for a in artifacts):
            return RunInspection(False, files, tuple(problems + ["result.json has no artifact list"]))
        # Validate every reference before indexing or opening anything (M2D-R3-I2).
        refs: dict[str, Any] = {}
        for item in artifacts:
            rel = item.get("path")
            if not is_safe_relative_ref(rel):
                problems.append(f"unsafe or malformed artifact reference {rel!r}"[:300])
            elif rel in refs:
                problems.append(f"result.json lists artifact {rel} more than once")
            else:
                refs[rel] = item.get("sha256")
        required = _required_paths(doc)
        if required is None:
            problems.append("result.json has no safe task/sample identity")
        else:
            problems += [f"result.json does not reference required evidence {p}"[:300]
                         for p in required if not isinstance(p, str) or p not in refs]
        present = set(files) - {"result.json"}
        problems += [f"file {f} is not referenced by result.json" for f in sorted(present - set(refs))]
        if required is not None and doc.get("candidate_id") is not None:
            problems += _candidate_problems(root, base, doc, refs)
        for rel, sha in refs.items():
            path = _contained_file(root, base, rel)
            if path is None:
                problems.append(f"artifact {rel} is missing or outside the run")
            elif sha256_file(path) != sha:
                problems.append(f"artifact {rel} does not match its recorded sha256")
    except OSError as exc:
        return RunInspection(False, (), (f"run could not be inspected: {type(exc).__name__}: {exc}",))
    return RunInspection(not problems, files, tuple(problems))


__all__ = ["LAYOUT_VERSION", "TRAJECTORY_KEYS", "GenerationRun", "GenerationStorageError", "OutputDirectoryError", "RunInspection",
           "attempt_dir", "build_manifest", "check_code_revision", "inspect_run", "trajectory_path"]

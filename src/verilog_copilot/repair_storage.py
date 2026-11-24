"""Repair trajectory storage, artifact budget and inspection (M3-D, repair schema "1").

``RepairRun`` writes the M3_PLAN section 6 layout exactly once:

    <repair run>/
      manifest.json  public_task.json
      tasks/<task>/samples/<sample>/
        attempts/000/   request.json (M2 GenerationRequest) response.json candidate.json [candidate.v] [verification/]
        attempts/00k/   feedback.json request.json (RepairRequest) [response.json candidate.json candidate.v verification/]
        trajectory.json   sealed RepairTrajectory, published with the result
      result.json        RepairResult, published last: the completion point

Writing rules:

* Strict order. Attempt k+1 starts only after attempt k is closed with its
  ``RepairAttempt`` summary, which is validated immediately against the stored
  request, response, candidate and verification records.
* Lineage by bytes. A repair request's ``previous_candidate_text`` must encode to
  exactly the previous attempt's stored ``candidate.v`` (so M3-B line numbers
  refer to those bytes); its parent is that attempt's candidate; ``feedback.json``
  is the request's feedback. A repair follows only a repairable attempt.
* No second verification of repeated bytes. A verification directory is refused
  for a candidate whose sha256 repeats an earlier attempt's.
* Budget. Every published byte counts, including the M1 evidence ``verify()``
  writes. Stage files must fit in ``max_artifact_bytes - terminal_reserve_bytes``
  (``ArtifactBudgetError`` otherwise); only ``trajectory.json`` and ``result.json``
  may use the reserve. M3-E checks ``remaining_stage_bytes`` before a stage.
* Completion. ``finish`` publishes the sealed trajectory and then ``result.json``
  only if ``check_repair_result``, ``check_repair_lineage`` and
  ``check_repair_trajectory`` pass together and the result references exactly the
  files written, which are exactly the files on disk, each re-hashed. A run that
  stops early (cancellation, a refused write) keeps its evidence and has no
  result; inspection reports it incomplete.

Inspection treats the directory as untrusted (review M3A-R2-N1): bounded strict
JSON, non-blocking no-follow regular-file reads, every path component checked,
and every stored record loaded by a strict recursive type-checked converter (the
record type comes from the file's place in the layout, never from its content)
before any validator runs. ``complete`` is never a verdict or a grant of trust.

Like M2 storage, this module selects no verdict, decides no origin and runs no
verifier, provider or subprocess. It reuses the approved M2 publication
primitives from ``generation_storage`` (some are module-private there).
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import json
import math
import os
import platform
import stat
import sys
import types
import typing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from verilog_copilot import __version__
from verilog_copilot import models as m
from verilog_copilot import repair_models as r
from verilog_copilot.generation_storage import (
    GenerationStorageError,
    OutputDirectoryError,
    _json_bytes,
    _package_source_hashes,
    _write_bytes_exclusive,
    check_code_revision,
)
from verilog_copilot.models import (
    ArtifactRef,
    GenerationRequest,
    GenerationResponse,
    ProviderCapabilities,
    TaskSpec,
    VerificationResult,
)
from verilog_copilot.repair_models import (
    AttemptOutcome,
    RepairAttempt,
    RepairCandidate,
    RepairConfig,
    RepairLimits,
    RepairRequest,
    RepairResult,
    RepairTrajectory,
    SanitizedFeedback,
)
from verilog_copilot.storage import OutputExistsError, create_run_dir

REPAIR_LAYOUT_VERSION = r.REPAIR_LAYOUT_VERSION
MAX_INSPECT_JSON_BYTES = 8 * 1024 * 1024
_MAX_INT_DIGITS = 20
MANIFEST_KEYS = ("repair_schema_version", "layout_version", "created_at", "run_id", "package_version", "python",
                 "platform", "code_revision", "source_sha256", "task", "initial_request", "provider", "model_label",
                 "settings", "limits")
_RESULT = "result.json"
_TERMINAL = ("trajectory", "result")


class RepairStorageError(GenerationStorageError):
    """A repair record was refused, written out of order, or could not be stored."""


class ArtifactBudgetError(RepairStorageError):
    """Publishing would exceed the retained-artifact budget. The controller stops
    with ``artifact_budget_exhausted``; earlier evidence is kept."""


def trajectory_ref(task_id: str, sample_id: str) -> str:
    return f"tasks/{task_id}/samples/{sample_id}/{r.REPAIR_TRAJECTORY_FILE}"


# =============================================================================
# Manifest
# =============================================================================


def build_repair_manifest(config: RepairConfig, task: TaskSpec, initial_request: GenerationRequest,
                          capabilities: ProviderCapabilities, code_revision: dict, *,
                          created_at: str | None = None) -> dict:
    """The immutable repair-run manifest. Raises ``RepairStorageError`` if the
    inputs are invalid or disagree."""
    problems = r.check_repair_config(config) + m.check_task_spec(task) + m.check_request(initial_request)
    problems += m.check_capabilities(capabilities) + check_code_revision(code_revision)
    if not problems:
        if initial_request.task != task or task.task_id != config.task_id:
            problems.append("task, initial request and config must describe the same public task")
        if (initial_request.model_label, initial_request.settings) != (config.model_label, config.settings):
            problems.append("initial request model label/settings differ from the config")
        if initial_request.max_response_bytes > config.limits.max_response_bytes:
            problems.append("initial request response bound exceeds the repair limits")
        if capabilities.kind is not r.REPAIR_ALLOWED_PROVIDERS[config.provider]:
            problems.append("provider capabilities do not match the configured repair provider")
    if problems:
        raise RepairStorageError("; ".join(problems))
    return {
        "repair_schema_version": r.REPAIR_SCHEMA_VERSION,
        "layout_version": REPAIR_LAYOUT_VERSION,
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "run_id": initial_request.run_id,
        "package_version": __version__,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "code_revision": dict(code_revision),
        "source_sha256": _package_source_hashes(),
        "task": {"task_id": task.task_id, "revision": task.revision, "sha256": m.task_content_sha256(task)},
        "initial_request": {"prompt_version": initial_request.prompt_version,
                            "prompt_sha256": initial_request.prompt_sha256,
                            "fingerprint_version": initial_request.fingerprint_version,
                            "fingerprint": initial_request.fingerprint},
        "provider": {"name": config.provider, "adapter_id": capabilities.adapter_id,
                     "adapter_version": capabilities.adapter_version, "kind": capabilities.kind.value,
                     "provenance_policy": capabilities.provenance_policy.value,
                     "fixture_sequence_id": config.fixture_sequence_id},
        "model_label": config.model_label,
        "settings": [[name, value] for name, value in config.settings],
        "limits": m.to_jsonable(config.limits),
    }


_MANIFEST_TASK_KEYS = ("task_id", "revision", "sha256")
_MANIFEST_INITIAL_KEYS = ("prompt_version", "prompt_sha256", "fingerprint_version", "fingerprint")
_MANIFEST_PROVIDER_KEYS = ("name", "adapter_id", "adapter_version", "kind", "provenance_policy",
                           "fixture_sequence_id")


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


_MODULE_PART_RE = __import__("re").compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")


def _is_module_path(value: Any) -> bool:
    """A recorded package-relative module path such as ``providers/__init__.py``."""
    if not isinstance(value, str) or not value.endswith(".py") or value.startswith("/") or "\\" in value:
        return False
    parts = value.split("/")
    return all(_MODULE_PART_RE.fullmatch(part) and part not in (".", "..") for part in parts)


def _encoding_problem(record: Any) -> str | None:
    """Why ``record`` cannot be canonically serialized as UTF-8 JSON (for example a
    decoded unpaired surrogate such as ``"\\ud800"``), or None. Canonical bytes
    are what task hashes and fingerprints are computed from (review M3D-R2-I1)."""
    try:
        m.canonical_json_bytes(record)
    except UnicodeEncodeError:
        return "contains text that cannot be encoded as UTF-8"
    except (ValueError, TypeError) as exc:
        return f"is not canonically serializable: {type(exc).__name__}"
    return None


def _keys(doc: Any, keys: tuple[str, ...]) -> bool:
    return isinstance(doc, dict) and tuple(doc) == keys


def check_repair_manifest(manifest: Any) -> list[str]:
    """Shape and value checks of a repair manifest (review M3D-R1-I2). Used by the
    writer before publication and by inspection. Recorded source hashes are
    checked for syntax only, so historical runs stay inspectable."""
    if not _keys(manifest, MANIFEST_KEYS):
        return ["manifest keys differ from the repair manifest"]
    problems = []
    if manifest["repair_schema_version"] != r.REPAIR_SCHEMA_VERSION:
        problems.append(f"manifest repair_schema_version must be {r.REPAIR_SCHEMA_VERSION!r}")
    if manifest["layout_version"] != REPAIR_LAYOUT_VERSION:
        problems.append(f"unsupported manifest layout_version {manifest['layout_version']!r}")
    for key in ("created_at", "package_version", "python", "platform"):
        if not isinstance(manifest[key], str) or not manifest[key]:
            problems.append(f"manifest {key} must be non-empty text")
    if not m.is_safe_id(manifest["run_id"]):
        problems.append("manifest run_id is not a safe identifier")
    problems += [f"manifest {p}" for p in check_code_revision(manifest["code_revision"])]
    hashes = manifest["source_sha256"]
    if not isinstance(hashes, dict) or not hashes or not all(
            _is_module_path(k) and _is_sha256(v) for k, v in hashes.items()):
        problems.append("manifest source_sha256 must map safe module paths to sha256 values")
    task = manifest["task"]
    if not _keys(task, _MANIFEST_TASK_KEYS) or not m.is_safe_id(task["task_id"]) \
            or not m.is_safe_id(task["revision"]) or not _is_sha256(task["sha256"]):
        problems.append("manifest task must name a safe task, revision and sha256")
    initial = manifest["initial_request"]
    if not _keys(initial, _MANIFEST_INITIAL_KEYS) or not m.is_safe_id(initial["prompt_version"]) \
            or not _is_sha256(initial["prompt_sha256"]) or initial["fingerprint_version"] != m.FINGERPRINT_VERSION \
            or not _is_sha256(initial["fingerprint"]):
        problems.append("manifest initial_request must record the prompt identity and fingerprint")
    provider = manifest["provider"]
    if not _keys(provider, _MANIFEST_PROVIDER_KEYS):
        problems.append("manifest provider has the wrong shape")
    else:
        kind = r.REPAIR_ALLOWED_PROVIDERS.get(provider["name"]) if isinstance(provider["name"], str) else None
        if kind is None or provider["kind"] != kind.value \
                or provider["provenance_policy"] != m.PROVIDER_PROVENANCE_POLICIES[kind].value:
            problems.append("manifest provider name, kind and provenance policy disagree")
        if not (m.is_safe_id(provider["adapter_id"]) and m.is_safe_id(provider["adapter_version"])):
            problems.append("manifest provider adapter identity is unsafe")
        if provider["name"] == "mock" and not m.is_safe_id(provider["fixture_sequence_id"]):
            problems.append("manifest mock provider needs a safe fixture_sequence_id")
    if not isinstance(manifest["model_label"], str) or not r._MODEL_LABEL_RE.fullmatch(manifest["model_label"]):
        problems.append("manifest model_label is not a safe label")
    settings = manifest["settings"]
    if not isinstance(settings, list) or not all(
            isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], str) for pair in settings):
        problems.append("manifest settings must be [name, value] pairs")
    limits, load_problems = load_record(RepairLimits, manifest["limits"])
    if load_problems or r.check_repair_limits(limits):
        problems.append("manifest limits are not valid repair limits")
    return problems


def manifest_binding_problems(manifest: dict, task: TaskSpec, initial: GenerationRequest, limits: RepairLimits,
                              responses: list[GenerationResponse], run_id: str) -> list[str]:
    """The manifest must describe the records actually stored (review M3D-R1-I2)."""
    problems = []
    if manifest["run_id"] != run_id:
        problems.append("manifest run_id differs from the run")
    if (manifest["task"]["task_id"], manifest["task"]["revision"], manifest["task"]["sha256"]) != (
            task.task_id, task.revision, m.task_content_sha256(task)):
        problems.append("manifest task differs from the stored public task")
    if tuple(manifest["initial_request"][k] for k in _MANIFEST_INITIAL_KEYS) != (
            initial.prompt_version, initial.prompt_sha256, initial.fingerprint_version, initial.fingerprint):
        problems.append("manifest initial_request differs from the stored initial request")
    if manifest["model_label"] != initial.model_label or manifest["settings"] != [[k, v] for k, v in initial.settings]:
        problems.append("manifest model label or settings differ from the stored initial request")
    if manifest["limits"] != m.to_jsonable(limits):
        problems.append("manifest limits differ from the result's limits")
    provider = manifest["provider"]
    for response in responses:
        if (response.adapter_id, response.adapter_version, response.provider_kind.value) != (
                provider["adapter_id"], provider["adapter_version"], provider["kind"]):
            problems.append(f"response {response.response_id} was not produced by the manifest's provider")
    return problems


def response_outcome_problems(request: GenerationRequest | RepairRequest, response: GenerationResponse | None,
                              summary: RepairAttempt) -> list[str]:
    """Bind one stored response to its attempt's recorded outcome (review
    M3D-R1-I3): same request and model label; the provider stage succeeded
    exactly when the response classifies as usable; a failed provider stage is
    the attempt's terminal category and has no candidate or verification."""
    if summary.outcome is AttemptOutcome.NOT_INVOKED:
        return [] if response is None else ["a never-invoked attempt has no response"]
    if response is None:
        return ["an invoked attempt needs its stored response"]
    problems = []
    if response.request_id != request.request_id or response.model_label != request.model_label:
        problems.append("response does not answer this request with its model label")
    category = m.classify_response(response, request.max_response_bytes)
    provider_stage = summary.stages[0].status if summary.stages else None
    if (category is None) != (provider_stage is m.StageStatus.OK):
        problems.append("response classification disagrees with the attempt's provider stage")
    if category is not None:
        if summary.category != category.value or summary.terminal_stage is not m.GenerationStage.PROVIDER:
            problems.append(f"the response classifies as {category.value}; the attempt must end there")
        if summary.candidate_id is not None or summary.verification is not None:
            problems.append("a failed provider stage cannot have a candidate or verification")
    return problems


def _inventory(root: Path) -> tuple[list[str], list[str]]:
    """Regular files under ``root`` and problems for any symlink or other
    non-regular, non-directory object (review M3D-R1-N1). Nothing is followed or
    opened."""
    files, problems = [], []
    for path in sorted(root.rglob("*")):
        rel = str(path.relative_to(root))
        mode = os.lstat(path).st_mode
        if stat.S_ISLNK(mode):
            problems.append(f"symlink in the run: {rel}")
        elif stat.S_ISREG(mode):
            files.append(rel)
        elif not stat.S_ISDIR(mode):
            problems.append(f"non-regular filesystem object in the run: {rel}")
    return files, problems


# =============================================================================
# Writer
# =============================================================================


@dataclass
class _Attempt:
    index: int
    request: GenerationRequest | RepairRequest | None = None
    response: GenerationResponse | None = None
    candidate: RepairCandidate | None = None
    candidate_bytes: bytes | None = None
    verification_dir: str | None = None
    verification: VerificationResult | None = None
    verification_ref: str | None = None
    summary: RepairAttempt | None = None


class RepairRun:
    """Write-once coordinator for one repair run directory. Use ``RepairRun.create``."""

    def __init__(self, root: Path, run_id: str, task_id: str, sample_id: str, limits: RepairLimits) -> None:
        self.root = root
        self.run_id, self.task_id, self.sample_id = run_id, task_id, sample_id
        self.limits = limits
        self.warnings: list[str] = []
        self._written: dict[str, ArtifactRef] = {}
        self._sizes: dict[str, int] = {}
        self._manifest: dict | None = None
        self._task: TaskSpec | None = None
        self._attempts: list[_Attempt] = []
        self._finished = False

    @classmethod
    def create(cls, output_dir: Path, *, run_id: str, task_id: str, sample_id: str,
               limits: RepairLimits) -> RepairRun:
        """Create a fresh run directory; an existing path is refused untouched."""
        for name, value in (("run_id", run_id), ("task_id", task_id), ("sample_id", sample_id)):
            if not m.is_safe_id(value):
                raise RepairStorageError(f"{name} {value!r} is not a safe identifier")
        problems = r.check_repair_limits(limits)
        if problems:
            raise RepairStorageError("invalid repair limits: " + "; ".join(problems))
        try:
            root = create_run_dir(Path(output_dir))
        except OutputExistsError:
            raise
        except OSError as exc:
            raise OutputDirectoryError(f"cannot create output directory {output_dir}: {exc}") from exc
        return cls(root, run_id, task_id, sample_id, limits)

    # -- budget --

    @property
    def bytes_used(self) -> int:
        return sum(self._sizes.values())

    @property
    def stage_capacity(self) -> int:
        return self.limits.max_artifact_bytes - self.limits.terminal_reserve_bytes

    @property
    def remaining_stage_bytes(self) -> int:
        """Bytes a further stage may still retain before the terminal reserve."""
        return max(0, self.stage_capacity - self.bytes_used)

    def _charge(self, rel: str, size: int, *, terminal: bool) -> None:
        limit = self.limits.max_artifact_bytes if terminal else self.stage_capacity
        if self.bytes_used + size > limit:
            raise ArtifactBudgetError(f"storing {rel} ({size} bytes) would exceed the "
                                      f"{'total' if terminal else 'stage'} artifact budget of {limit} bytes "
                                      f"({self.bytes_used} already used)")

    # -- helpers --

    def _target(self, rel: str) -> Path:
        if not m.is_safe_relative_ref(rel):
            raise RepairStorageError(f"unsafe artifact path {rel!r}")
        path = self.root / rel
        if not path.parent.resolve().is_relative_to(self.root) or path.is_symlink():
            raise RepairStorageError(f"artifact path {rel!r} escapes the run directory")
        return path

    def _publish(self, name: str, rel: str, *, record: Any = None, data: bytes | None = None,
                 terminal: bool = False) -> ArtifactRef:
        payload = data if data is not None else _json_bytes(record)
        self._charge(rel, len(payload), terminal=terminal)
        digest = hashlib.sha256(payload).hexdigest()
        path = self._target(rel)
        try:
            self.warnings.extend(_write_bytes_exclusive(path, payload))
        except (OutputExistsError, GenerationStorageError):
            raise
        except OSError as exc:
            raise RepairStorageError(f"could not write {rel}: {type(exc).__name__}: {exc}") from exc
        ref = ArtifactRef(name, rel, digest)
        self._written[rel] = ref
        self._sizes[rel] = len(payload)
        return ref

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise RepairStorageError(message)

    @staticmethod
    def _refuse(problems: list[str], what: str) -> None:
        if problems:
            raise RepairStorageError(f"refusing to store {what}: " + "; ".join(problems))

    def _dir(self, index: int) -> str:
        return r.repair_attempt_dir(self.task_id, self.sample_id, index)

    def _current(self, what: str) -> _Attempt:
        self._require(not self._finished, f"the run is finished; cannot add {what}")
        self._require(bool(self._attempts) and self._attempts[-1].summary is None,
                      f"begin an attempt before writing {what}")
        return self._attempts[-1]

    def _initial_request(self) -> GenerationRequest:
        return self._attempts[0].request

    # -- run records --

    def write_manifest(self, manifest: dict) -> ArtifactRef:
        self._require(self._manifest is None, "manifest already written")
        self._refuse(check_repair_manifest(manifest), "manifest")
        self._require(manifest["run_id"] == self.run_id and manifest["task"]["task_id"] == self.task_id
                      and manifest["limits"] == m.to_jsonable(self.limits),
                      "manifest must be a build_repair_manifest() document for this run, task and limits")
        ref = self._publish("manifest", "manifest.json", record=manifest)
        self._manifest = json.loads(_json_bytes(manifest))
        return ref

    def write_public_task(self, task: TaskSpec) -> ArtifactRef:
        self._require(self._manifest is not None and self._task is None, "write the manifest first, and the task once")
        encoding = _encoding_problem(task)
        self._refuse([f"public task {encoding}"] if encoding else m.check_task_spec(task), "public task")
        t = self._manifest["task"]
        self._require((task.task_id, task.revision, m.task_content_sha256(task)) == (t["task_id"], t["revision"],
                                                                                      t["sha256"]),
                      "public task does not match the manifest")
        ref = self._publish("public-task", "public_task.json", record=task)
        self._task = task
        return ref

    # -- attempts, in order --

    def begin_attempt(self, index: int) -> Path:
        """Create attempt ``index``'s directory. Attempt k+1 needs attempt k closed."""
        self._require(self._task is not None and not self._finished, "write the manifest and task first")
        self._require(index == len(self._attempts) and index <= self.limits.max_repairs,
                      f"the next attempt is {len(self._attempts)} (at most {self.limits.max_repairs})")
        self._require(not self._attempts or self._attempts[-1].summary is not None,
                      "close the previous attempt before beginning the next")
        if index:
            previous = self._attempts[-1].summary
            self._require(previous.outcome is AttemptOutcome.COMPLETED and r.is_repairable(previous),
                          "a repair attempt follows only a completed, repairable attempt")
        rel = self._dir(index)
        self._target(rel)
        try:
            (self.root / rel).mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            raise RepairStorageError(f"cannot create {rel}: {exc}") from exc
        self._attempts.append(_Attempt(index))
        return self.root / rel

    def write_request(self, request: GenerationRequest | RepairRequest) -> list[ArtifactRef]:
        attempt = self._current("a request")
        self._require(attempt.request is None, "the request is written once per attempt")
        rel = self._dir(attempt.index)
        if attempt.index == 0:
            self._require(isinstance(request, GenerationRequest), "attempt 0 stores the initial M2 GenerationRequest")
            self._refuse(m.check_request(request), "initial request")
            self._require((request.run_id, request.task.task_id, request.sample_id) ==
                          (self.run_id, self.task_id, self.sample_id), "request IDs do not match this run")
            mi = self._manifest["initial_request"]
            self._require(request.task == self._task and request.model_label == self._manifest["model_label"]
                          and [[k, v] for k, v in request.settings] == self._manifest["settings"]
                          and (request.prompt_version, request.prompt_sha256, request.fingerprint_version,
                               request.fingerprint) == (mi["prompt_version"], mi["prompt_sha256"],
                                                        mi["fingerprint_version"], mi["fingerprint"])
                          and request.max_response_bytes <= self.limits.max_response_bytes,
                          "initial request disagrees with the manifest")
            refs = [self._publish("request", f"{rel}/request.json", record=request)]
        else:
            self._require(isinstance(request, RepairRequest), "repair attempts store a RepairRequest")
            self._refuse(r.check_repair_request(request, self.limits), "repair request")
            initial = self._initial_request()
            previous = self._attempts[attempt.index - 1]
            self._require((request.run_id, request.sample_id, request.trajectory_id, request.attempt_index) ==
                          (self.run_id, self.sample_id, initial.trajectory_id, attempt.index),
                          "repair request IDs or index do not match this attempt")
            self._require(request.task == self._task and (request.model_label, request.settings) ==
                          (initial.model_label, initial.settings), "repair request task/model/settings drifted")
            self._require(previous.candidate is not None and previous.candidate_bytes is not None
                          and request.parent_candidate_id == previous.candidate.candidate_id
                          and request.previous_candidate_text.encode("utf-8") == previous.candidate_bytes,
                          "the repair request must carry the previous attempt's stored candidate bytes and ID")
            self._require(request.feedback.category == previous.summary.category,
                          "feedback category differs from the previous attempt's outcome")
            refs = [self._publish("feedback", f"{rel}/{r.REPAIR_ATTEMPT_FILES['feedback']}", record=request.feedback),
                    self._publish("request", f"{rel}/request.json", record=request)]
        attempt.request = request
        return refs

    def write_response(self, response: GenerationResponse) -> ArtifactRef:
        attempt = self._current("a response")
        self._require(attempt.request is not None and attempt.response is None,
                      "write the request first, and the response once")
        if attempt.index == 0:
            problems = m.check_response(response)
            if not problems and (response.request_id, response.model_label) != (
                    attempt.request.request_id, attempt.request.model_label):
                problems.append("response does not answer this request with its model label")  # M3D-R1-I3
        else:
            problems = r.check_repair_response_link(attempt.request, response)
        self._refuse(problems, "response")
        provider = self._manifest["provider"]
        self._require((response.adapter_id, response.adapter_version, response.provider_kind.value) ==
                      (provider["adapter_id"], provider["adapter_version"], provider["kind"]),
                      "response adapter/kind does not match the manifest provider")
        ref = self._publish("response", f"{self._dir(attempt.index)}/response.json", record=response)
        attempt.response = response
        return ref

    def write_candidate(self, candidate: RepairCandidate, candidate_bytes: bytes | None) -> list[ArtifactRef]:
        attempt = self._current("a candidate")
        self._require(attempt.response is not None and attempt.candidate is None,
                      "write the response first, and the candidate once")
        self._require(m.classify_response(attempt.response, attempt.request.max_response_bytes) is None,
                      "the provider stage did not succeed; no candidate can exist")
        self._refuse(r.check_repair_candidate(candidate, self.limits), "candidate")
        parent = None if attempt.index == 0 else self._attempts[attempt.index - 1].candidate.candidate_id
        self._require((candidate.run_id, candidate.task_id, candidate.sample_id, candidate.trajectory_id,
                       candidate.attempt_index, candidate.parent_candidate_id, candidate.request_id,
                       candidate.response_id) ==
                      (self.run_id, self.task_id, self.sample_id, self._initial_request().trajectory_id, attempt.index,
                       parent, attempt.request.request_id, attempt.response.response_id),
                      "candidate IDs, index or parent do not match this attempt")
        refs = []
        if candidate.extraction is m.ExtractionStatus.OK:
            rel = r.candidate_file_ref(self.task_id, self.sample_id, attempt.index)
            self._require(candidate.candidate_ref == rel and isinstance(candidate_bytes, bytes)
                          and hashlib.sha256(candidate_bytes).hexdigest() == candidate.candidate_sha256
                          and len(candidate_bytes) == candidate.candidate_size,
                          "candidate bytes, path, sha256 or size do not match the record")
            refs.append(self._publish("candidate", rel, data=candidate_bytes))
            attempt.candidate_bytes = candidate_bytes
        else:
            self._require(candidate_bytes is None, "no candidate bytes may be stored when extraction failed")
        refs.append(self._publish("candidate", f"{self._dir(attempt.index)}/candidate.json", record=candidate))
        attempt.candidate = candidate
        return refs

    def create_verification_dir(self) -> Path:
        """The new, empty directory handed to M1 ``verify()``. Refused for bytes an
        earlier attempt already had (the first repeat halts before verification)."""
        attempt = self._current("verification")
        self._require(attempt.candidate_bytes is not None and attempt.verification_dir is None,
                      "verification needs a stored candidate.v (once)")
        sha = attempt.candidate.candidate_sha256
        self._require(all(a.candidate is None or a.candidate.candidate_sha256 != sha for a in self._attempts[:-1]),
                      "these candidate bytes repeat an earlier attempt; they are not verified again")
        rel = f"{self._dir(attempt.index)}/{r.REPAIR_VERIFICATION_DIR}"
        self._target(rel)
        path = create_run_dir(self.root / rel)
        attempt.verification_dir = rel
        return path

    def write_verification(self, result: VerificationResult) -> list[ArtifactRef]:
        """Record M1's returned record and hash and count every file M1 left in the
        verification directory. Evidence beyond the stage budget is refused
        (``ArtifactBudgetError``); it stays on disk and the run stays incomplete."""
        attempt = self._current("verification")
        self._require(attempt.verification_dir is not None and attempt.verification is None,
                      "create the verification directory first, and record its result once")
        self._require(isinstance(result, VerificationResult) and result.schema_version == m.SCHEMA_VERSION,
                      f"verification must be an M1 schema-{m.SCHEMA_VERSION} VerificationResult")
        self._require(result.task_id == self.task_id
                      and result.candidate_source.sha256 == attempt.candidate.candidate_sha256,
                      "verification is for a different task or different bytes")
        evidence, sizes = [], {}
        for path in sorted((self.root / attempt.verification_dir).rglob("*")):
            rel = str(path.relative_to(self.root))
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise RepairStorageError(f"verification evidence {rel!r} is not a regular file")
            if path.is_file():
                self._require(m.is_safe_relative_ref(rel), f"verification evidence path {rel!r} is unsafe")
                try:
                    data_hash, size = _hash_regular(path, self.limits.max_artifact_bytes)
                except (OSError, ValueError) as exc:
                    raise RepairStorageError(f"could not hash verification evidence {rel}: {exc}") from exc
                evidence.append(ArtifactRef("verification-evidence", rel, data_hash))
                sizes[rel] = size
        total = sum(sizes.values())
        if self.bytes_used + total > self.stage_capacity:
            raise ArtifactBudgetError(f"M1 evidence ({total} bytes) exceeds the remaining stage budget "
                                      f"({self.remaining_stage_bytes} bytes)")
        for ref in evidence:
            self._written[ref.path] = ref
            self._sizes[ref.path] = sizes[ref.path]
        rel = f"{attempt.verification_dir}/verification.json"
        record = self._publish("verification", rel, record=result)
        attempt.verification, attempt.verification_ref = result, rel
        return [*evidence, record]

    def close_attempt(self, summary: RepairAttempt) -> None:
        """Close the current attempt with its summary, validated now against what
        this run stored for it."""
        attempt = self._current("an attempt summary")
        problems = r.check_repair_attempt(summary, self.limits)
        self._refuse(problems, "attempt summary")
        request = attempt.request
        self._require(request is not None, "write the request before closing the attempt")
        cand = attempt.candidate
        expected = {
            "attempt_index": attempt.index, "request_id": request.request_id,
            "request_fingerprint": request.fingerprint,
            "feedback_sha256": None if attempt.index == 0 else request.feedback_sha256,
            "parent_candidate_id": None if attempt.index == 0 else self._attempts[attempt.index - 1].candidate.candidate_id,
            "response_id": None if attempt.response is None else attempt.response.response_id,
            "candidate_id": None if cand is None else cand.candidate_id,
            "candidate_sha256": None if cand is None else cand.candidate_sha256,
            "origin": None if cand is None else cand.origin,
            "verification_ref": attempt.verification_ref,
        }
        drift = [key for key, value in expected.items() if getattr(summary, key) != value]
        self._require(not drift, "attempt summary disagrees with the stored records: " + ", ".join(drift))
        self._require(m.to_jsonable(summary.verification) == m.to_jsonable(attempt.verification),
                      "attempt summary's M1 record differs from the stored verification.json")
        self._require((summary.outcome is AttemptOutcome.NOT_INVOKED) == (attempt.response is None),
                      "only a never-invoked attempt has no response")
        self._refuse(response_outcome_problems(request, attempt.response, summary), "attempt summary")
        self._require(attempt.verification_dir is None or attempt.verification is not None,
                      "verification was started: record its result before closing the attempt")
        if summary.outcome is AttemptOutcome.HALTED:
            self._require(attempt.verification_dir is None, "a halted attempt has no verification")
        if cand is not None:
            self._refuse(r._candidate_stage_problems(cand, summary), "attempt summary")
        elif attempt.response is not None:
            self._require(m.classify_response(attempt.response, request.max_response_bytes) is not None
                          or summary.outcome is AttemptOutcome.HALTED,
                          "a successful provider stage needs its candidate record before closing")
        attempt.summary = summary

    # -- completion --

    def pending_artifacts(self, trajectory: RepairTrajectory) -> tuple[ArtifactRef, ...]:
        """Exactly the references ``result.artifacts`` must list: every stored file
        plus the trajectory about to be published."""
        payload = _json_bytes(trajectory)
        ref = ArtifactRef("trajectory", trajectory_ref(self.task_id, self.sample_id), hashlib.sha256(payload).hexdigest())
        return (*self._written.values(), ref)

    def finish(self, trajectory: RepairTrajectory, result: RepairResult) -> ArtifactRef:
        """Publish the sealed trajectory and then ``result.json`` (the completion
        point) after the full joint validation."""
        self._require(not self._finished, "the run is already finished")
        self._require(self._task is not None and self._attempts and all(a.summary is not None for a in self._attempts),
                      "every attempt must be closed before finishing")
        summaries = tuple(a.summary for a in self._attempts)
        problems = r.check_repair_result(result)
        if not problems:
            problems += r.check_repair_trajectory(trajectory, result)
            requests = tuple(a.request for a in self._attempts[1:])
            candidates = tuple(a.candidate for a in self._attempts if a.candidate is not None)
            problems += r.check_repair_lineage(self._initial_request(), requests, candidates, result)
            if (result.run_id, result.task_id, result.sample_id) != (self.run_id, self.task_id, self.sample_id):
                problems.append("result belongs to a different run")
            if result.attempts != summaries:
                problems.append("result attempts differ from the closed attempt summaries")
            if result.limits != self.limits:
                problems.append("result limits differ from the run limits")
            responses = [a.response for a in self._attempts if a.response is not None]
            problems += manifest_binding_problems(self._manifest, self._task, self._initial_request(), self.limits,
                                                  responses, self.run_id)
            expected = self.pending_artifacts(trajectory)
            if tuple(sorted(result.artifacts, key=lambda a: a.path)) != tuple(sorted(expected, key=lambda a: a.path)):
                problems.append("result artifacts must be exactly the stored files plus the trajectory")
        self._refuse(problems, "result")
        disk = self._disk_problems()
        self._refuse(disk, "result")
        self._publish("trajectory", trajectory_ref(self.task_id, self.sample_id), record=trajectory, terminal=True)
        ref = self._publish("result", _RESULT, record=result, terminal=True)
        self._finished = True
        return ref

    def _disk_problems(self) -> list[str]:
        try:
            files, inventory_problems = _inventory(self.root)
            if inventory_problems:
                return inventory_problems
            on_disk = set(files)
            extra = sorted(on_disk - set(self._written))
            gone = sorted(set(self._written) - on_disk)
            changed = sorted(rel for rel in set(self._written) & on_disk
                             if _hash_regular(self.root / rel, self.limits.max_artifact_bytes)[0]
                             != self._written[rel].sha256)
        except (OSError, ValueError) as exc:
            return [f"could not re-hash stored evidence: {type(exc).__name__}: {exc}"]
        return [f"{label}: {', '.join(items[:10])}" for label, items in
                (("files not written by this run", extra), ("stored files missing", gone),
                 ("stored files changed since they were written", changed)) if items]

    @property
    def written(self) -> tuple[ArtifactRef, ...]:
        return tuple(self._written.values())


# =============================================================================
# Safe reads and the strict typed loader (review M3A-R2-N1)
# =============================================================================


def _open_regular(path: Path) -> int:
    """A descriptor for a regular file opened non-blocking without following a
    final symlink; ValueError for anything else."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{path.name} is not a regular file")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _read_regular(path: Path, limit: int) -> bytes:
    fd = _open_regular(path)
    try:
        chunks, remaining = [], limit + 1
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1 << 16))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if len(data) > limit:
        raise ValueError(f"{path.name} exceeds {limit} bytes")
    return data


def _hash_regular(path: Path, limit: int) -> tuple[str, int]:
    fd = _open_regular(path)
    digest, size = hashlib.sha256(), 0
    try:
        while True:
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError(f"{path.name} exceeds {limit} bytes")
            digest.update(chunk)
    finally:
        os.close(fd)
    return digest.hexdigest(), size


class RecordLoadError(ValueError):
    """Stored JSON does not have the exact shape of the expected record."""


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise RecordLoadError(f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def _bounded_int(text: str) -> int:
    if len(text.lstrip("-")) > _MAX_INT_DIGITS:
        raise RecordLoadError("integer has too many digits")
    return int(text)


def _reject_constant(text: str) -> None:
    raise RecordLoadError(f"non-standard JSON constant {text}")


def parse_strict_json(data: bytes) -> Any:
    """Strict JSON: UTF-8, no duplicate keys, no NaN/Infinity, bounded integers."""
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_constant,
                          parse_int=_bounded_int)
    except RecursionError as exc:
        raise RecordLoadError("JSON nesting is too deep") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecordLoadError(f"not strict UTF-8 JSON: {exc}") from exc


_HINTS: dict[type, dict[str, Any]] = {}


def _hints(cls: type) -> dict[str, Any]:
    if cls not in _HINTS:
        _HINTS[cls] = typing.get_type_hints(cls)
    return _HINTS[cls]


def _convert(tp: Any, value: Any, where: str) -> Any:
    origin, args = typing.get_origin(tp), typing.get_args(tp)
    if tp is Any:
        if value is None or isinstance(value, (bool, str)) or (isinstance(value, int)) or (
                isinstance(value, float) and math.isfinite(value)):
            return value
        raise RecordLoadError(f"{where}: expected a JSON scalar")
    if origin in (typing.Union, types.UnionType):
        if value is None:
            if type(None) in args:
                return None
            raise RecordLoadError(f"{where}: null is not allowed")
        options = [a for a in args if a is not type(None)]
        if len(options) != 1:
            raise RecordLoadError(f"{where}: ambiguous union type")
        return _convert(options[0], value, where)
    if tp is type(None):
        if value is not None:
            raise RecordLoadError(f"{where}: expected null")
        return None
    if isinstance(tp, type) and dataclasses.is_dataclass(tp):
        if not isinstance(value, dict):
            raise RecordLoadError(f"{where}: expected an object for {tp.__name__}")
        names = [f.name for f in dataclasses.fields(tp) if f.init]
        if set(value) != set(names):
            missing, extra = sorted(set(names) - set(value)), sorted(set(value) - set(names))
            raise RecordLoadError(f"{where}: {tp.__name__} keys differ (missing {missing}, extra {extra})")
        hints = _hints(tp)
        return tp(**{name: _convert(hints[name], value[name], f"{where}.{name}") for name in names})
    if isinstance(tp, type) and issubclass(tp, enum.Enum):
        if not isinstance(value, str):
            raise RecordLoadError(f"{where}: expected a {tp.__name__} value")
        try:
            return tp(value)
        except ValueError as exc:
            raise RecordLoadError(f"{where}: {value!r} is not a {tp.__name__}") from exc
    if origin is tuple:
        if not isinstance(value, list):
            raise RecordLoadError(f"{where}: expected an array")
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_convert(args[0], item, f"{where}[{i}]") for i, item in enumerate(value))
        if len(value) != len(args):
            raise RecordLoadError(f"{where}: expected {len(args)} items")
        return tuple(_convert(a, item, f"{where}[{i}]") for i, (a, item) in enumerate(zip(args, value)))
    if origin is list:
        if not isinstance(value, list):
            raise RecordLoadError(f"{where}: expected an array")
        return [_convert(args[0], item, f"{where}[{i}]") for i, item in enumerate(value)]
    if tp is bool:
        if not isinstance(value, bool):
            raise RecordLoadError(f"{where}: expected a boolean")
        return value
    if tp is int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise RecordLoadError(f"{where}: expected an integer")
        return value
    if tp is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise RecordLoadError(f"{where}: expected a finite number")
        return float(value)
    if tp is str:
        if not isinstance(value, str):
            raise RecordLoadError(f"{where}: expected a string")
        return value
    raise RecordLoadError(f"{where}: unsupported field type {tp!r}")


def load_record(cls: type, data: Any) -> tuple[Any | None, list[str]]:
    """Construct ``cls`` from parsed JSON only if every field and nested field has
    exactly the declared type; otherwise (None, problems). Never raises for
    hostile data."""
    try:
        return _convert(cls, data, cls.__name__), []
    except RecordLoadError as exc:
        return None, [str(exc)]
    except RecursionError:
        return None, [f"{cls.__name__}: nesting is too deep"]


# =============================================================================
# Inspection
# =============================================================================


@dataclass(frozen=True)
class RepairInspection:
    """``complete``: result.json exists, references exactly the files present,
    each unchanged, and every stored record loads with its exact type and passes
    the repair validators together. Never a verdict or a grant of trust."""

    complete: bool
    files: tuple[str, ...]
    problems: tuple[str, ...]


def _contained(root: Path, rel: Any) -> Path | None:
    if not m.is_safe_relative_ref(rel):
        return None
    current = root
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            return None
    return current


def _load_file(root: Path, rel: str, cls: type | None, problems: list[str]) -> Any:
    path = _contained(root, rel)
    if path is None:
        problems.append(f"{rel} is missing, unsafe or behind a symlink")
        return None
    try:
        doc = parse_strict_json(_read_regular(path, MAX_INSPECT_JSON_BYTES))
    except (OSError, ValueError) as exc:
        problems.append(f"{rel} is unreadable: {exc}")
        return None
    encoding = _encoding_problem(doc)
    if encoding is not None:
        # Every later hash, fingerprint and binding needs canonical UTF-8 bytes.
        problems.append(f"{rel} {encoding}")
        return None
    if cls is None:
        return doc
    record, load_problems = load_record(cls, doc)
    problems.extend(f"{rel}: {p}" for p in load_problems)
    return record


def inspect_repair_run(root: Path) -> RepairInspection:
    """Report whether ``root`` is a complete, internally consistent repair run.
    Hostile content yields problems, never an exception (review M3D-R1-I1)."""
    root = Path(root)
    try:
        if root.is_symlink() or not root.is_dir():
            return RepairInspection(False, (), ("run directory is missing",))
        file_list, problems = _inventory(root)
        files = tuple(file_list)
        problems += [f"leftover temporary file {f}" for f in files if Path(f).name.endswith(".tmp")]
        if _RESULT not in files:
            return RepairInspection(False, files, tuple(problems + [
                "result.json is missing: the run is incomplete (interrupted or stopped before completion)"]))
        result = _load_file(root, _RESULT, RepairResult, problems)
        if result is None:
            return RepairInspection(False, files, tuple(problems))
        result_problems = r.check_repair_result(result)
        problems += [f"result: {p}" for p in result_problems]
        refs: dict[str, str | None] = {}
        for ref in result.artifacts:
            if ref.path in refs:
                problems.append(f"result lists {ref.path} more than once")
            refs[ref.path] = ref.sha256
        problems += [f"file {f} is not referenced by result.json" for f in sorted(set(files) - {_RESULT} - set(refs))]
        problems += _hash_and_budget_problems(root, result, refs)
        if result_problems:
            # Paths and records derive from the result; an invalid result is not traversed.
            problems.append("stored records were not inspected because result.json is invalid")
        else:
            problems += _record_problems(root, result, refs)
    except OSError as exc:
        return RepairInspection(False, (), (f"run could not be inspected: {type(exc).__name__}: {exc}",))
    return RepairInspection(not problems, files, tuple(problems))


def _hash_and_budget_problems(root: Path, result: RepairResult, refs: dict[str, str | None]) -> list[str]:
    """Each referenced file unchanged, and the actual stored bytes within the
    recorded limits: total (terminal files included) and stage (terminal files
    excluded). Work stops once the validated total budget is exceeded (review
    M3D-R1-I4)."""
    problems = []
    limits_ok = not r.check_repair_limits(result.limits)
    cap = result.limits.max_artifact_bytes if limits_ok else MAX_INSPECT_JSON_BYTES
    terminal = {_RESULT}
    if m.is_safe_id(result.task_id) and m.is_safe_id(result.sample_id):
        terminal.add(trajectory_ref(result.task_id, result.sample_id))
    total = stage = 0
    try:
        total = _hash_regular(root / _RESULT, cap)[1]
    except (OSError, ValueError) as exc:
        return [f"result.json is unreadable: {exc}"]
    for rel, sha in refs.items():
        path = _contained(root, rel)
        if path is None:
            problems.append(f"artifact {rel} is missing, unsafe or behind a symlink")
            continue
        try:
            digest, size = _hash_regular(path, cap)
        except (OSError, ValueError) as exc:
            problems.append(f"artifact {rel} is unreadable: {exc}")
            continue
        if digest != sha:
            problems.append(f"artifact {rel} changed: it does not match its recorded sha256")
        total += size
        if rel not in terminal:
            stage += size
        if limits_ok and total > cap:
            return problems + [f"stored bytes exceed the recorded max_artifact_bytes ({cap})"]
    if limits_ok and stage > cap - result.limits.terminal_reserve_bytes:
        problems.append(f"stage evidence ({stage} bytes) uses the terminal reserve "
                        f"(stage capacity {cap - result.limits.terminal_reserve_bytes})")
    return problems


def _record_problems(root: Path, result: RepairResult, refs: dict[str, str | None]) -> list[str]:
    """Load every stored record with the type its layout position implies and run
    the repair validators and bindings together. Called only for a valid result,
    and every derived path is guarded."""
    problems: list[str] = []
    task_id, sample_id = result.task_id, result.sample_id
    required = ["manifest.json", "public_task.json", trajectory_ref(task_id, sample_id)]
    manifest = _load_file(root, "manifest.json", None, problems)
    manifest_problems = check_repair_manifest(manifest)
    problems += manifest_problems
    task = _load_file(root, "public_task.json", TaskSpec, problems)
    task_problems = m.check_task_spec(task) if task is not None else []
    problems += [f"public_task.json: {p}" for p in task_problems]
    if task_problems:
        task = None  # helpers that hash the task need a valid one; the problem is already reported
    trajectory = _load_file(root, trajectory_ref(task_id, sample_id), RepairTrajectory, problems)
    initial, repair_requests, candidates, responses = None, [], [], []
    for attempt in result.attempts:
        try:
            base = r.repair_attempt_dir(task_id, sample_id, attempt.attempt_index)
        except ValueError:
            problems.append(f"attempt {attempt.attempt_index!r} has no safe layout path")
            continue
        index = attempt.attempt_index
        required.append(f"{base}/request.json")
        if index == 0:
            initial = request = _load_file(root, f"{base}/request.json", GenerationRequest, problems)
            if initial is not None:
                problems += [f"attempt 0 request: {p}" for p in m.check_request(initial)]
        else:
            required.append(f"{base}/feedback.json")
            request = _load_file(root, f"{base}/request.json", RepairRequest, problems)
            feedback = _load_file(root, f"{base}/feedback.json", SanitizedFeedback, problems)
            if request is not None:
                problems += [f"attempt {index} request: {p}" for p in r.check_repair_request(request, result.limits)]
                repair_requests.append(request)
                if feedback is not None and feedback != request.feedback:
                    problems.append(f"attempt {index}: feedback.json differs from the request")
        response = None
        if attempt.response_id is not None:
            required.append(f"{base}/response.json")
            response = _load_file(root, f"{base}/response.json", GenerationResponse, problems)
            if response is not None:
                problems += [f"attempt {index} response: {p}" for p in m.check_response(response)]
                if response.response_id != attempt.response_id:
                    problems.append(f"attempt {index}: response.json is not the recorded response")
                responses.append(response)
        if request is not None and (response is not None or attempt.response_id is None):
            problems += [f"attempt {index}: {p}" for p in response_outcome_problems(request, response, attempt)]
        if attempt.candidate_id is not None:
            required.append(f"{base}/candidate.json")
            candidate = _load_file(root, f"{base}/candidate.json", RepairCandidate, problems)
            if candidate is not None:
                problems += [f"attempt {index} candidate: {p}"
                             for p in r.check_repair_candidate(candidate, result.limits)]
                candidates.append(candidate)
                if candidate.candidate_ref is not None:
                    required.append(candidate.candidate_ref)
                    if refs.get(candidate.candidate_ref) != candidate.candidate_sha256:
                        problems.append(f"attempt {index}: candidate.v hash differs from candidate.json")
        if attempt.verification_ref is not None:
            required.append(attempt.verification_ref)
            stored = _load_file(root, attempt.verification_ref, VerificationResult, problems)
            if stored is not None and m.to_jsonable(stored) != m.to_jsonable(attempt.verification):
                problems.append(f"attempt {index}: verification.json differs from the result")
    problems += [f"result does not reference required evidence {p}" for p in required if p not in refs]
    if task is not None and initial is not None and initial.task != task:
        problems.append("public_task.json differs from the initial request's task")
    if not manifest_problems and task is not None and initial is not None:
        problems += manifest_binding_problems(manifest, task, initial, result.limits, responses, result.run_id)
    if trajectory is not None:
        problems += [f"trajectory: {p}" for p in r.check_repair_trajectory(trajectory, result)]
    if initial is not None and not problems:
        problems += [f"lineage: {p}" for p in r.check_repair_lineage(initial, tuple(repair_requests),
                                                                     tuple(candidates), result)]
    return problems


__all__ = ["ArtifactBudgetError", "MANIFEST_KEYS", "REPAIR_LAYOUT_VERSION", "RecordLoadError", "RepairInspection",
           "RepairRun", "RepairStorageError", "build_repair_manifest", "check_repair_manifest", "inspect_repair_run",
           "load_record", "manifest_binding_problems", "parse_strict_json", "response_outcome_problems",
           "trajectory_ref"]

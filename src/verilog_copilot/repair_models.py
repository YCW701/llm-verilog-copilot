"""M3-A repair records and policy (repair schema "1"). Pure data and validation.

This module defines the record family for bounded simulation-guided repair
(docs/milestones/M3_PLAN.md; adopted offline defaults in DECISIONS section 8;
record-extension proposal in DECISIONS section 9). It is a separate family with
its own ``REPAIR_SCHEMA_VERSION``:

* M2 generation schema "1" keeps its meaning. ``models.check_request`` and
  ``models.check_candidate_consistency`` still accept only attempt 0 with no
  parent; later attempts are never admitted under schema 1.
* M1 verification records stay schema "3" and are embedded unchanged.
* The initial attempt of a repair trajectory reuses the M2 ``GenerationRequest``
  and ``Provider.generate``. Repairs use ``RepairRequest`` and the separate
  ``RepairProvider.generate_repair`` operation, which also returns an M2
  ``GenerationResponse``.

Boundaries: no I/O, no process launch, no provider SDK. This module imports only
``verilog_copilot.models`` (no tools, storage, controller or fixture code), so
offline adapters can depend on it. Like the M2 ``check_*`` functions, every
validator here checks consistency, never authority: execution trust is
re-derived by the controller from the closed reviewed-fixture registry.
"""

from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from verilog_copilot import models as m
from verilog_copilot.models import (
    Candidate,
    CandidateOrigin,
    ExtractionStatus,
    FailureCategory,
    GenerationCategory,
    GenerationRequest,
    GenerationResponse,
    GenerationStage,
    InterfaceStatus,
    Provenance,
    ProviderCapabilities,
    ProviderKind,
    StageRecord,
    StageStatus,
    TaskSpec,
    Verdict,
    VerificationResult,
)

REPAIR_SCHEMA_VERSION = "1"
REPAIR_FINGERPRINT_VERSION = "1"
FEEDBACK_VERSION = "1"
# The only file name a provider may see in a diagnostic (M3_PLAN section 5).
PUBLIC_CANDIDATE_LABEL = "candidate.v"
MAX_FEEDBACK_MESSAGE_CHARS = 512

# Mirrors config._MODEL_LABEL_RE. config imports tool code, so it is not imported
# here; a test pins the two patterns as equal.
_MODEL_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,127}")
# Absolute POSIX or Windows paths inside diagnostic text: an absolute path cannot
# be public feedback (DECISIONS section 8, "Repair input").
_ABSOLUTE_PATH_RE = re.compile(r"(?:^|[\s'\"(=:,\[<])(?:/[^\s/]|~/|[A-Za-z]:[\\/])")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> bool:
    """A real int or finite float, never a bool. Python ints are exact, so an
    oversized int is finite here and fails the later range check instead of
    raising OverflowError in math.isfinite (review M3A-R1-I2)."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


_SHA256_RE = re.compile(r"[0-9a-f]{64}")


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256_RE.fullmatch(value) is not None


def _utf8_len(text: object) -> int | None:
    """Encoded size of text, or None when it is not encodable text."""
    if not isinstance(text, str):
        return None
    try:
        return len(text.encode("utf-8"))
    except UnicodeEncodeError:
        return None


def _settings_problems(settings: object) -> list[str]:
    """A settings container is a tuple of (name, value) pairs with unique string
    names; duplicates would collapse in a provider view (review M3A-R1-I2)."""
    if not isinstance(settings, tuple) or not all(
            isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in settings):
        return ["settings must be a tuple of (name, value) pairs with string names"]
    names = [name for name, _ in settings]
    if len(set(names)) != len(names):
        return ["settings contain duplicate names"]
    return []


# =============================================================================
# Limits and configuration (DECISIONS section 8, adopted offline defaults)
# =============================================================================


@dataclass(frozen=True)
class RepairLimits:
    """Effective repair budgets. Each value may be lowered, never raised above
    ``DEFAULT_REPAIR_LIMITS`` without a recorded decision. All sizes count
    encoded bytes; times are seconds on a monotonic clock."""

    max_repairs: int = 2
    max_provider_calls: int = 3
    transport_retries: int = 0
    trajectory_deadline_s: float = 180.0
    compile_timeout_s: float = 30.0
    simulation_timeout_s: float = 10.0
    max_feedback_entries: int = 20
    max_feedback_bytes: int = 4 * 1024
    max_stream_bytes: int = 1024 * 1024
    max_artifact_bytes: int = 32 * 1024 * 1024
    # Proposed in DECISIONS section 9 (not fixed by section 8): space held back for
    # trajectory.json and result.json before any stage may start.
    terminal_reserve_bytes: int = 256 * 1024
    max_task_bytes: int = 64 * 1024
    max_prompt_bytes: int = 64 * 1024
    max_response_bytes: int = 1024 * 1024
    max_candidate_bytes: int = 1024 * 1024


DEFAULT_REPAIR_LIMITS = RepairLimits()
_INT_LIMITS = ("max_repairs", "max_provider_calls", "transport_retries", "max_feedback_entries",
               "max_feedback_bytes", "max_stream_bytes", "max_artifact_bytes", "terminal_reserve_bytes",
               "max_task_bytes", "max_prompt_bytes", "max_response_bytes", "max_candidate_bytes")
_TIME_LIMITS = ("trajectory_deadline_s", "compile_timeout_s", "simulation_timeout_s")


def check_repair_limits(limits: RepairLimits) -> list[str]:
    """Every reason ``limits`` is invalid; empty means valid."""
    if not isinstance(limits, RepairLimits):
        return [f"expected RepairLimits, got {type(limits).__name__}"]
    problems = []
    for name in _INT_LIMITS:
        value, ceiling = getattr(limits, name), getattr(DEFAULT_REPAIR_LIMITS, name)
        floor = 0 if name in ("max_repairs", "transport_retries") else 1
        if not _is_int(value) or not floor <= value <= ceiling:
            problems.append(f"limits.{name} must be an integer in [{floor}, {ceiling}]")
    for name in _TIME_LIMITS:
        value, ceiling = getattr(limits, name), getattr(DEFAULT_REPAIR_LIMITS, name)
        if not _is_finite_number(value) or not 0 < value <= ceiling:
            problems.append(f"limits.{name} must be a finite number in (0, {ceiling:g}]")
    if problems:
        return problems
    if limits.transport_retries != 0:
        problems.append("limits.transport_retries is fixed at 0")
    if limits.max_provider_calls != limits.max_repairs + 1:
        problems.append("limits.max_provider_calls must equal limits.max_repairs + 1 (one initial call)")
    for name in ("compile_timeout_s", "simulation_timeout_s"):
        if getattr(limits, name) > limits.trajectory_deadline_s:
            problems.append(f"limits.{name} cannot exceed limits.trajectory_deadline_s")
    if limits.max_stream_bytes > limits.max_artifact_bytes:
        problems.append("limits.max_stream_bytes cannot exceed limits.max_artifact_bytes")
    if limits.terminal_reserve_bytes >= limits.max_artifact_bytes:
        problems.append("limits.terminal_reserve_bytes must be smaller than limits.max_artifact_bytes")
    if limits.max_candidate_bytes > limits.max_response_bytes:
        problems.append("limits.max_candidate_bytes cannot exceed limits.max_response_bytes")
    if limits.max_feedback_bytes > limits.max_prompt_bytes:
        problems.append("limits.max_feedback_bytes cannot exceed limits.max_prompt_bytes")
    return problems


# Proposed (DECISIONS section 9): the initial fixture slice uses the scripted
# offline mock only. Replay and live repair need their own decisions.
REPAIR_ALLOWED_PROVIDERS: dict[str, ProviderKind] = {"mock": ProviderKind.OFFLINE_MOCK}
REPAIR_SUPPORTED_SETTINGS: dict[str, tuple[str, ...]] = {"mock": ()}


@dataclass(frozen=True)
class RepairConfig:
    """Private configuration of one repair run. Never part of a provider request.

    ``fixture_sequence_id`` names a reviewed scripted sequence (M3-C); it selects
    responses but grants no execution authority."""

    task_id: str
    provider: str
    model_label: str
    output_dir: Path
    fixture_sequence_id: str | None = None
    settings: tuple[tuple[str, Any], ...] = ()
    limits: RepairLimits = field(default_factory=RepairLimits)


def check_repair_config(config: RepairConfig) -> list[str]:
    if not isinstance(config, RepairConfig):
        return [f"expected RepairConfig, got {type(config).__name__}"]
    problems = []
    if not m.is_safe_id(config.task_id):
        problems.append("task_id is not a safe identifier")
    if not isinstance(config.provider, str) or config.provider not in REPAIR_ALLOWED_PROVIDERS:
        problems.append(f"provider must be one of: {', '.join(sorted(REPAIR_ALLOWED_PROVIDERS))}")
    if not isinstance(config.model_label, str) or not _MODEL_LABEL_RE.fullmatch(config.model_label):
        problems.append("model_label is not a safe label")
    if not isinstance(config.output_dir, Path) or config.output_dir == Path():
        problems.append("output_dir must be a non-empty Path")
    if config.provider == "mock" and not m.is_safe_id(config.fixture_sequence_id):
        problems.append("the mock repair provider requires a safe fixture_sequence_id")
    settings_problems = _settings_problems(config.settings)
    problems.extend(settings_problems)
    if not settings_problems:
        supported = REPAIR_SUPPORTED_SETTINGS.get(config.provider, ()) if isinstance(config.provider, str) else ()
        if any(name not in supported for name, _ in config.settings):
            problems.append("settings contain names the provider does not support")
    problems.extend(check_repair_limits(config.limits))
    return problems


# =============================================================================
# Repairability (DECISIONS section 8, "Repairable failures")
# =============================================================================

# Every terminal category an attempt can record -> whether it may trigger a repair.
# Repairability depends on where the failure happened, not on the verdict:
# extraction/interface failures and policy rejections are ``fail`` but are not
# repairable. A test iterates both enums so a new category forces a decision here.
REPAIRABLE_CATEGORIES: dict[str, bool] = {
    **{c.value: False for c in FailureCategory},
    **{c.value: False for c in GenerationCategory},
    FailureCategory.COMPILE_ERROR.value: True,
    FailureCategory.TEST_MISMATCH.value: True,
}


# =============================================================================
# Sanitized feedback (shape and bounds; the sanitizer itself is M3-B)
# =============================================================================


class FeedbackKind(str, Enum):
    COMPILER_DIAGNOSTIC = "compiler_diagnostic"
    CHECKER_SUMMARY = "checker_summary"


@dataclass(frozen=True)
class FeedbackEntry:
    """One provider-visible feedback item.

    A compiler diagnostic names only ``PUBLIC_CANDIDATE_LABEL`` with a positive
    line (and optional column). A checker summary carries aggregate counts only;
    individual vectors and expected outputs never appear."""

    kind: FeedbackKind
    message: str = ""
    file_label: str | None = None
    line: int | None = None
    column: int | None = None
    checks: int | None = None
    errors: int | None = None


@dataclass(frozen=True)
class SanitizedFeedback:
    category: str
    entries: tuple[FeedbackEntry, ...]
    truncated: bool
    omitted_entries: int = 0
    feedback_version: str = FEEDBACK_VERSION


def feedback_size_bytes(feedback: SanitizedFeedback) -> int | None:
    """Encoded size counted against ``max_feedback_bytes``: the canonical UTF-8
    JSON of the whole record, or None if it is not serializable."""
    try:
        return len(m.canonical_json_bytes(feedback))
    except (UnicodeEncodeError, ValueError, TypeError):
        return None


def _message_problems(index: int, message: object) -> list[str]:
    if not isinstance(message, str):
        return [f"feedback entry {index}: message must be text"]
    problems = []
    if _utf8_len(message) is None:
        problems.append(f"feedback entry {index}: message is not encodable as UTF-8")
    if len(message) > MAX_FEEDBACK_MESSAGE_CHARS:
        problems.append(f"feedback entry {index}: message exceeds {MAX_FEEDBACK_MESSAGE_CHARS} characters")
    if _CONTROL_RE.search(message):
        problems.append(f"feedback entry {index}: message contains control characters")
    if _ABSOLUTE_PATH_RE.search(message):
        problems.append(f"feedback entry {index}: message contains an absolute path")
    return problems


def check_feedback(feedback: SanitizedFeedback, limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> list[str]:
    """Structural and bound checks of provider-visible feedback. These checks are
    a backstop for the M3-B sanitizer, not a replacement for it."""
    if not isinstance(feedback, SanitizedFeedback):
        return [f"expected SanitizedFeedback, got {type(feedback).__name__}"]
    problems = []
    if not isinstance(feedback.category, str) or not REPAIRABLE_CATEGORIES.get(feedback.category, False):
        return [f"feedback category {feedback.category!r} is not repairable"]
    if feedback.feedback_version != FEEDBACK_VERSION:
        problems.append(f"feedback_version must be {FEEDBACK_VERSION!r}")
    if not isinstance(feedback.truncated, bool):
        problems.append("truncated must be a bool")
    if not _is_int(feedback.omitted_entries) or feedback.omitted_entries < 0:
        problems.append("omitted_entries must be a non-negative integer")
    elif feedback.omitted_entries > 0 and feedback.truncated is not True:
        problems.append("omitted entries require truncated=True")
    if not isinstance(feedback.entries, tuple):
        return problems + ["entries must be a tuple"]
    if len(feedback.entries) > limits.max_feedback_entries:
        problems.append(f"feedback has {len(feedback.entries)} entries; the limit is {limits.max_feedback_entries}")
    expected_kind = (FeedbackKind.COMPILER_DIAGNOSTIC if feedback.category == FailureCategory.COMPILE_ERROR.value
                     else FeedbackKind.CHECKER_SUMMARY)
    for i, entry in enumerate(feedback.entries):
        if not isinstance(entry, FeedbackEntry):
            problems.append(f"feedback entry {i} is not a FeedbackEntry")
            continue
        if entry.kind is not expected_kind:
            problems.append(f"feedback entry {i}: {feedback.category} feedback carries only {expected_kind.value}")
            continue
        problems.extend(_message_problems(i, entry.message))
        if entry.kind is FeedbackKind.COMPILER_DIAGNOSTIC:
            if entry.file_label != PUBLIC_CANDIDATE_LABEL:
                problems.append(f"feedback entry {i}: diagnostics name only {PUBLIC_CANDIDATE_LABEL!r}")
            if not _is_int(entry.line) or entry.line < 1:
                problems.append(f"feedback entry {i}: line must be a positive integer")
            if entry.column is not None and (not _is_int(entry.column) or entry.column < 1):
                problems.append(f"feedback entry {i}: column must be a positive integer or None")
            if not entry.message:
                problems.append(f"feedback entry {i}: a diagnostic needs message text")
            if entry.checks is not None or entry.errors is not None:
                problems.append(f"feedback entry {i}: diagnostics carry no checker counts")
        else:
            if (entry.file_label, entry.line, entry.column) != (None, None, None):
                problems.append(f"feedback entry {i}: a checker summary has no file, line or column")
            if not (_is_int(entry.checks) and _is_int(entry.errors) and 1 <= entry.errors <= entry.checks):
                problems.append(f"feedback entry {i}: checker counts need 1 <= errors <= checks")
    if feedback.category == FailureCategory.TEST_MISMATCH.value and len(feedback.entries) > 1:
        problems.append("test_mismatch feedback has at most one aggregate checker summary")
    size = feedback_size_bytes(feedback)
    if size is None:
        problems.append("feedback is not canonically serializable as UTF-8 JSON")
    elif size > limits.max_feedback_bytes:
        problems.append(f"feedback is {size} bytes; the limit is {limits.max_feedback_bytes}")
    return problems


# =============================================================================
# Repair request and the repair-provider operation
# =============================================================================


@dataclass(frozen=True)
class RepairRequest:
    """One repair request (attempt_index >= 1). Only ``provider_view()`` is sent
    to an adapter; it has no field for a verification bundle, run path, private
    checker, replay source or fixture sequence."""

    request_id: str
    run_id: str
    sample_id: str
    trajectory_id: str
    attempt_index: int
    parent_candidate_id: str
    previous_candidate_sha256: str
    previous_candidate_text: str
    task: TaskSpec
    task_sha256: str
    feedback: SanitizedFeedback
    feedback_sha256: str
    prompt_version: str
    prompt_text: str
    prompt_sha256: str
    model_label: str
    max_response_bytes: int
    settings: tuple[tuple[str, Any], ...]
    fingerprint_version: str
    fingerprint: str
    created_at: str
    repair_schema_version: str = REPAIR_SCHEMA_VERSION

    def provider_view(self) -> dict[str, Any]:
        """The complete provider-visible payload."""
        return {
            "request_id": self.request_id,
            "attempt_index": self.attempt_index,
            "task": m.to_jsonable(self.task),
            "previous_candidate_text": self.previous_candidate_text,
            "feedback": m.to_jsonable(self.feedback),
            "prompt_version": self.prompt_version,
            "prompt_text": self.prompt_text,
            "max_response_bytes": self.max_response_bytes,
            "settings": {name: value for name, value in self.settings},
        }


# Pinned by tests; adding a field is a reviewed contract change.
REPAIR_PROVIDER_VISIBLE_FIELDS = frozenset({
    "request_id", "attempt_index", "task", "previous_candidate_text", "feedback",
    "prompt_version", "prompt_text", "max_response_bytes", "settings"})


def feedback_sha256(feedback: SanitizedFeedback) -> str:
    return m.sha256_bytes(m.canonical_json_bytes(feedback))


def repair_request_fingerprint(task: TaskSpec, *, attempt_index: int, previous_candidate_sha256: str,
                               feedback: SanitizedFeedback, prompt_version: str, prompt_text: str,
                               model_label: str, max_response_bytes: int,
                               settings: tuple[tuple[str, Any], ...]) -> str:
    """Reproducibility key of a repair request. Like the M2 fingerprint it excludes
    IDs, timestamps, adapter identity and paths, and it is not proof of authorship."""
    return m.sha256_bytes(m.canonical_json_bytes({
        "repair_fingerprint_version": REPAIR_FINGERPRINT_VERSION,
        "task_id": task.task_id,
        "task_revision": task.revision,
        "task_sha256": m.task_content_sha256(task),
        "attempt_index": attempt_index,
        "previous_candidate_sha256": previous_candidate_sha256,
        "feedback_sha256": feedback_sha256(feedback),
        "prompt_version": prompt_version,
        "prompt_sha256": m.sha256_text(prompt_text),
        "model_label": model_label,
        "max_response_bytes": max_response_bytes,
        "settings": sorted([name, value] for name, value in settings),
    }))


def check_repair_request(request: RepairRequest, limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> list[str]:
    if not isinstance(request, RepairRequest):
        return [f"expected RepairRequest, got {type(request).__name__}"]
    # Field shapes first: hashing and fingerprinting below assume them (M3A-R1-I2).
    shape = []
    for name in ("prompt_text", "previous_candidate_text", "created_at"):
        if not isinstance(getattr(request, name), str):
            shape.append(f"{name} must be text")
    for name in ("prompt_version", "fingerprint_version", "repair_schema_version"):
        if not m.is_safe_id(getattr(request, name)):
            shape.append(f"{name} must be a safe identifier")
    for name in ("previous_candidate_sha256", "task_sha256", "feedback_sha256", "prompt_sha256", "fingerprint"):
        if not _is_sha256(getattr(request, name)):
            shape.append(f"{name} must be a sha256")
    shape.extend(_settings_problems(request.settings))
    if not isinstance(request.task, TaskSpec):
        shape.append("task must be a TaskSpec")
    if shape:
        return shape
    try:
        m.canonical_json_bytes(request)
    except (UnicodeEncodeError, ValueError, TypeError) as exc:
        return [f"request content is not canonically serializable: {type(exc).__name__}"]
    problems = m.check_task_spec(request.task)
    for name in ("request_id", "run_id", "sample_id", "trajectory_id", "parent_candidate_id"):
        if not m.is_safe_id(getattr(request, name)):
            problems.append(f"{name} is not a safe identifier")
    if not _is_int(request.attempt_index) or not 1 <= request.attempt_index <= limits.max_repairs:
        problems.append(f"repair attempt_index must be an integer in [1, {limits.max_repairs}]")
    previous = _utf8_len(request.previous_candidate_text) if isinstance(request.previous_candidate_text, str) else None
    if previous is None or previous == 0:
        problems.append("previous_candidate_text must be non-empty UTF-8 text")
    elif request.previous_candidate_sha256 != m.sha256_text(request.previous_candidate_text):
        problems.append("previous_candidate_sha256 does not match previous_candidate_text")
    if not problems and request.task_sha256 != m.task_content_sha256(request.task):
        problems.append("task_sha256 does not match the task content")
    feedback_problems = check_feedback(request.feedback, limits)
    problems.extend(f"feedback: {p}" for p in feedback_problems)
    if not feedback_problems and request.feedback_sha256 != feedback_sha256(request.feedback):
        problems.append("feedback_sha256 does not match the feedback")
    if request.prompt_sha256 != m.sha256_text(request.prompt_text):
        problems.append("prompt_sha256 does not match prompt_text")
    if not isinstance(request.model_label, str) or not _MODEL_LABEL_RE.fullmatch(request.model_label):
        problems.append("model_label is not a safe label")
    if not _is_int(request.max_response_bytes) or not 0 < request.max_response_bytes <= limits.max_response_bytes:
        problems.append(f"max_response_bytes must be an integer in [1, {limits.max_response_bytes}]")
    if request.fingerprint_version != REPAIR_FINGERPRINT_VERSION:
        problems.append(f"fingerprint_version must be {REPAIR_FINGERPRINT_VERSION!r}")
    elif not problems:
        expected = repair_request_fingerprint(
            request.task, attempt_index=request.attempt_index,
            previous_candidate_sha256=request.previous_candidate_sha256, feedback=request.feedback,
            prompt_version=request.prompt_version, prompt_text=request.prompt_text,
            model_label=request.model_label, max_response_bytes=request.max_response_bytes,
            settings=request.settings)
        if request.fingerprint != expected:
            problems.append("fingerprint does not match the request content")
    if request.repair_schema_version != REPAIR_SCHEMA_VERSION:
        problems.append(f"repair_schema_version must be {REPAIR_SCHEMA_VERSION!r}")
    return problems


def prompt_budget_problems(request: RepairRequest, limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> list[str]:
    """Reasons a prepared request cannot be sent within the text budgets. A
    non-empty result means the controller stops with ``prompt_budget_exceeded``
    and records the request as prepared but never invoked."""
    problems = []
    try:
        task_bytes = len(m.canonical_json_bytes(request.task))
    except (UnicodeEncodeError, ValueError, TypeError):
        task_bytes = None
    sizes = {
        "prompt_text": (_utf8_len(request.prompt_text), limits.max_prompt_bytes),
        "previous_candidate_text": (_utf8_len(request.previous_candidate_text), limits.max_candidate_bytes),
        "task": (task_bytes, limits.max_task_bytes),
        "feedback": (feedback_size_bytes(request.feedback), limits.max_feedback_bytes),
    }
    for name, (size, limit) in sizes.items():
        if size is None or size > limit:
            problems.append(f"{name} is {size} bytes; the limit is {limit}")
    return problems


def check_repair_response_link(request: RepairRequest, response: GenerationResponse) -> list[str]:
    """A repair response is an ordinary M2 ``GenerationResponse`` bound to a repair
    request. ``models.check_response`` applies unchanged."""
    problems = list(m.check_response(response))
    if response.request_id != request.request_id:
        problems.append("response does not answer this repair request")
    if response.model_label != request.model_label:
        problems.append("response model label differs from the repair request")
    return problems


@runtime_checkable
class RepairProvider(Protocol):
    """Provider contract for repair trajectories. ``generate`` is the unchanged M2
    operation used for attempt 0; ``generate_repair`` handles attempts >= 1. Both
    return normalized ``GenerationResponse`` records and never raise for
    provider-side problems."""

    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def generate(self, request: GenerationRequest) -> GenerationResponse: ...

    def generate_repair(self, request: RepairRequest) -> GenerationResponse: ...


# =============================================================================
# Candidates, attempts and results
# =============================================================================


@dataclass(frozen=True)
class RepairCandidate:
    """A candidate in a repair trajectory, attempt 0 included. Fields match the M2
    ``Candidate`` except the lineage rules and the schema tag. Each candidate has a
    fresh ID, even when its bytes repeat an earlier candidate's."""

    candidate_id: str
    run_id: str
    task_id: str
    sample_id: str
    trajectory_id: str
    attempt_index: int
    parent_candidate_id: str | None
    request_id: str
    response_id: str
    candidate_ref: str | None
    candidate_sha256: str | None
    candidate_size: int | None
    extraction: ExtractionStatus
    interface: InterfaceStatus
    admission: StageStatus
    origin: CandidateOrigin | None
    provenance: Provenance
    repair_schema_version: str = REPAIR_SCHEMA_VERSION


_SHARED_CANDIDATE_FIELDS = tuple(
    f.name for f in dataclasses.fields(Candidate)
    if f.name not in ("attempt_index", "parent_candidate_id", "generation_schema_version"))


def check_repair_candidate(candidate: RepairCandidate, limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> list[str]:
    """Provenance, origin and byte-record rules are exactly those of the M2
    candidate validator; only the lineage rules differ."""
    if not isinstance(candidate, RepairCandidate):
        return [f"expected RepairCandidate, got {type(candidate).__name__}"]
    # Field shapes the reused M2 validator relies on (review M3A-R1-I2).
    shape = []
    for name, kind in (("extraction", ExtractionStatus), ("interface", InterfaceStatus), ("admission", StageStatus),
                       ("provenance", Provenance)):
        if not isinstance(getattr(candidate, name), kind):
            shape.append(f"{name} must be a {kind.__name__}")
    if candidate.origin is not None and not isinstance(candidate.origin, CandidateOrigin):
        shape.append("origin must be a CandidateOrigin or None")
    if shape:
        return shape
    shared = Candidate(**{name: getattr(candidate, name) for name in _SHARED_CANDIDATE_FIELDS},
                       attempt_index=0, parent_candidate_id=None)
    problems = m.check_candidate_consistency(shared)
    # A stored candidate file belongs to its own attempt directory (review M3A-R1-I1).
    expected_ref = candidate_file_ref(candidate.task_id, candidate.sample_id, candidate.attempt_index)
    if candidate.candidate_ref is not None and candidate.candidate_ref != expected_ref:
        problems.append("candidate_ref must be this attempt's candidate.v layout path")
    index = candidate.attempt_index
    if not _is_int(index) or not 0 <= index <= limits.max_repairs:
        problems.append(f"attempt_index must be an integer in [0, {limits.max_repairs}]")
    elif index == 0 and candidate.parent_candidate_id is not None:
        problems.append("the initial candidate has no parent")
    elif index > 0 and not m.is_safe_id(candidate.parent_candidate_id):
        problems.append("a repair candidate needs its parent's candidate ID")
    elif index > 0 and candidate.parent_candidate_id == candidate.candidate_id:
        problems.append("a candidate cannot be its own parent")
    if candidate.repair_schema_version != REPAIR_SCHEMA_VERSION:
        problems.append(f"repair_schema_version must be {REPAIR_SCHEMA_VERSION!r}")
    return problems


class AttemptOutcome(str, Enum):
    """How an attempt ended. ``completed`` attempts have a terminal outcome under
    the M2 stage rules. ``halted`` attempts were invoked but stopped by the
    repair policy before verification (repeat, deadline or artifact budget).
    ``not_invoked`` attempts have a prepared request that was never sent."""

    COMPLETED = "completed"
    HALTED = "halted"
    NOT_INVOKED = "not_invoked"


class RepairStopReason(str, Enum):
    """Why the controller ended a completed trajectory. Kept separate from each
    attempt's verdict and category. Cancellation is deliberately absent: an
    interrupted run keeps partial evidence and publishes no result (as in M2)."""

    PASSED = "passed"
    REPAIR_BUDGET_EXHAUSTED = "repair_budget_exhausted"
    DEADLINE_EXCEEDED = "deadline_exceeded"
    REPEATED_CANDIDATE = "repeated_candidate"
    ARTIFACT_BUDGET_EXHAUSTED = "artifact_budget_exhausted"
    PROMPT_BUDGET_EXCEEDED = "prompt_budget_exceeded"
    PROVIDER_FAILURE = "provider_failure"
    NON_REPAIRABLE_OUTCOME = "non_repairable_outcome"


HALT_REASONS = frozenset({RepairStopReason.REPEATED_CANDIDATE, RepairStopReason.DEADLINE_EXCEEDED,
                          RepairStopReason.ARTIFACT_BUDGET_EXHAUSTED})
NOT_INVOKED_REASONS = frozenset({RepairStopReason.PROMPT_BUDGET_EXCEEDED, RepairStopReason.DEADLINE_EXCEEDED,
                                 RepairStopReason.ARTIFACT_BUDGET_EXHAUSTED})
# Stops between attempts: the last attempt completed with a repairable failure but
# no further request was prepared.
BETWEEN_ATTEMPT_REASONS = frozenset({RepairStopReason.DEADLINE_EXCEEDED,
                                     RepairStopReason.ARTIFACT_BUDGET_EXHAUSTED})
PROVIDER_STAGE_CATEGORIES = frozenset({GenerationCategory.PROVIDER_ERROR.value,
                                       GenerationCategory.RESPONSE_TRUNCATED.value,
                                       GenerationCategory.RESPONSE_TOO_LARGE.value})


@dataclass(frozen=True)
class RepairAttempt:
    """Outcome summary of one attempt, referencing its stored records by ID."""

    attempt_index: int
    outcome: AttemptOutcome
    request_id: str
    request_fingerprint: str
    response_id: str | None
    candidate_id: str | None
    parent_candidate_id: str | None
    candidate_sha256: str | None
    origin: CandidateOrigin | None
    stages: tuple[StageRecord, ...]
    terminal_stage: GenerationStage | None
    verdict: Verdict | None
    category: str | None
    verification: VerificationResult | None = None
    verification_ref: str | None = None
    feedback_sha256: str | None = None
    halt_reason: RepairStopReason | None = None
    repeat_of_candidate_id: str | None = None


def is_repairable(attempt: RepairAttempt) -> bool:
    """True only for a completed, executed, trusted verification that ended in a
    definite compile_error (simulation not run) or test_mismatch (checker counts
    with at least one error)."""
    if attempt.outcome is not AttemptOutcome.COMPLETED or attempt.verdict is not Verdict.FAIL \
            or not isinstance(attempt.category, str) or not REPAIRABLE_CATEGORIES.get(attempt.category, False):
        return False
    v = attempt.verification
    if attempt.terminal_stage is not GenerationStage.VERIFICATION or v is None \
            or attempt.origin is not CandidateOrigin.TEAM_AUTHORED \
            or v.candidate_origin is not CandidateOrigin.TEAM_AUTHORED \
            or v.failure_category.value != attempt.category or v.verdict is not Verdict.FAIL:
        return False
    if attempt.category == FailureCategory.COMPILE_ERROR.value:
        return v.compile.status is StageStatus.FAILED and v.simulation.status is StageStatus.NOT_RUN
    checker = v.checker
    return (v.compile.status is StageStatus.OK and v.simulation.status is StageStatus.OK and checker is not None
            and _is_int(checker.checks) and _is_int(checker.errors) and 1 <= checker.errors <= checker.checks)


def _as_one_shot(attempt: RepairAttempt) -> m.OneShotResult:
    """Express a completed attempt as an M2 one-shot record so the M2 stage rules
    validate it unchanged (verify mode, one call, no retries or repairs)."""
    task_id = attempt.verification.task_id if attempt.verification is not None else "task-attempt"
    return m.OneShotResult(
        run_id="run-attempt", task_id=task_id, sample_id="smp-attempt", trajectory_id="trj-attempt",
        request_id=attempt.request_id, response_id=attempt.response_id, candidate_id=attempt.candidate_id,
        mode=m.GenerationMode.VERIFY, stages=attempt.stages, terminal_stage=attempt.terminal_stage,
        verdict=attempt.verdict, category=attempt.category,
        verification=attempt.verification, verification_ref=attempt.verification_ref,
        provider_calls=1, transport_retries=0, repair_attempts=0,
        started_at="", finished_at="", duration_s=0.0)


def check_repair_attempt(attempt: RepairAttempt, limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> list[str]:
    if not isinstance(attempt, RepairAttempt):
        return [f"expected RepairAttempt, got {type(attempt).__name__}"]
    problems = []
    index = attempt.attempt_index
    if not _is_int(index) or not 0 <= index <= limits.max_repairs:
        return [f"attempt_index must be an integer in [0, {limits.max_repairs}]"]
    if not m.is_safe_id(attempt.request_id) or not _is_sha256(attempt.request_fingerprint):
        problems.append("an attempt needs a safe request_id and a sha256 request fingerprint")
    if index == 0 and (attempt.parent_candidate_id is not None or attempt.feedback_sha256 is not None):
        problems.append("attempt 0 has no parent and no feedback")
    if index > 0 and (not m.is_safe_id(attempt.parent_candidate_id) or not _is_sha256(attempt.feedback_sha256)):
        problems.append("a repair attempt names its parent candidate and feedback hash")
    if not isinstance(attempt.outcome, AttemptOutcome):
        return problems + ["outcome must be an AttemptOutcome"]
    # Field shapes before any use (review M3A-R1-I2).
    for name, kind in (("terminal_stage", GenerationStage), ("verdict", Verdict), ("category", str),
                       ("origin", CandidateOrigin), ("verification", VerificationResult), ("verification_ref", str),
                       ("halt_reason", RepairStopReason), ("response_id", str), ("candidate_id", str),
                       ("candidate_sha256", str), ("repeat_of_candidate_id", str)):
        value = getattr(attempt, name)
        if value is not None and not isinstance(value, kind):
            problems.append(f"{name} must be a {kind.__name__} or None")
    if not isinstance(attempt.stages, tuple) or not all(
            isinstance(s, StageRecord) and isinstance(s.status, StageStatus) for s in attempt.stages):
        return problems + ["stages must be a tuple of StageRecord values"]
    if problems:
        return problems
    if tuple(s.stage for s in attempt.stages) != m.GENERATION_STAGE_ORDER:
        return problems + ["stages must list every generation stage once, in order"]
    statuses = [s.status for s in attempt.stages]
    has_candidate = attempt.candidate_id is not None

    if attempt.outcome is AttemptOutcome.NOT_INVOKED:
        if index == 0:
            problems.append("the initial request is always invoked")
        if any(v is not None for v in (attempt.response_id, attempt.candidate_id, attempt.candidate_sha256,
                                        attempt.origin, attempt.terminal_stage, attempt.verdict, attempt.category,
                                        attempt.verification, attempt.verification_ref, attempt.halt_reason,
                                        attempt.repeat_of_candidate_id)):
            problems.append("a request that was never invoked has no response, candidate or outcome")
        if any(s is not StageStatus.NOT_RUN for s in statuses):
            problems.append("a request that was never invoked runs no stage")
        return problems

    if not m.is_safe_id(attempt.response_id):
        problems.append("an invoked attempt records its response_id")
    # As in M2: a candidate record exists once the provider stage succeeded, and it
    # carries a byte hash exactly when extraction succeeded (a failed extraction
    # such as empty, multiple-blocks or too-large keeps a record without bytes).
    extracted = statuses[m.GENERATION_STAGE_ORDER.index(GenerationStage.EXTRACTION)] is StageStatus.OK
    if has_candidate and not m.is_safe_id(attempt.candidate_id):
        problems.append("a candidate needs a safe ID")
    if (attempt.candidate_sha256 is not None) != (has_candidate and extracted) or (
            attempt.candidate_sha256 is not None and not _is_sha256(attempt.candidate_sha256)):
        problems.append("a candidate records a sha256 exactly when extraction succeeded")

    if attempt.outcome is AttemptOutcome.HALTED:
        if attempt.halt_reason not in HALT_REASONS:
            problems.append("a halted attempt needs a halt reason: repeat, deadline or artifact budget")
        if any(v is not None for v in (attempt.verdict, attempt.category, attempt.terminal_stage,
                                        attempt.verification, attempt.verification_ref)):
            problems.append("a halted attempt has no terminal outcome or verification")
        if statuses[0] is not StageStatus.OK:
            problems.append("an attempt halts only after a successful provider stage")
        ok_prefix = 0
        while ok_prefix < len(statuses) and statuses[ok_prefix] is StageStatus.OK:
            ok_prefix += 1
        if any(s is not StageStatus.NOT_RUN for s in statuses[ok_prefix:]) \
                or statuses[-1] is not StageStatus.NOT_RUN:
            problems.append("a halted attempt has ok stages followed only by not_run stages, never verification")
        extracted = ok_prefix > m.GENERATION_STAGE_ORDER.index(GenerationStage.EXTRACTION)
        if extracted != has_candidate:
            problems.append("a halted attempt has a candidate exactly when extraction succeeded")
        if attempt.halt_reason is RepairStopReason.REPEATED_CANDIDATE:
            if not has_candidate or not m.is_safe_id(attempt.repeat_of_candidate_id):
                problems.append("a repeated-candidate halt names the earlier candidate it repeats")
        elif attempt.repeat_of_candidate_id is not None:
            problems.append("only a repeated-candidate halt names a repeated candidate")
        if attempt.origin is not None and statuses[m.GENERATION_STAGE_ORDER.index(GenerationStage.PROVENANCE)] \
                is not StageStatus.OK:
            problems.append("an origin is recorded only after a successful provenance stage")
        return problems

    # Completed: the M2 stage, category and verdict rules apply unchanged.
    if attempt.halt_reason is not None or attempt.repeat_of_candidate_id is not None:
        problems.append("a completed attempt has no halt reason or repeated candidate")
    try:
        one_shot = m.check_one_shot_result(_as_one_shot(attempt))
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        one_shot = [f"attempt outcome is malformed: {type(exc).__name__}"]
    problems.extend(p for p in one_shot if "safe identifier" not in p)
    if attempt.category == GenerationCategory.GENERATION_ONLY.value:
        problems.append("repair trajectories always verify; generation_only is not an attempt outcome")
    provenance_ok = statuses[m.GENERATION_STAGE_ORDER.index(GenerationStage.PROVENANCE)] is StageStatus.OK
    if provenance_ok != (attempt.origin is not None):
        problems.append("an origin is recorded exactly when the provenance stage succeeded")
    if attempt.verification is not None and attempt.verification.candidate_origin is not attempt.origin:
        problems.append("the M1 record was verified with a different origin than the attempt's")
    if attempt.verification is not None and attempt.verification.candidate_source.sha256 != attempt.candidate_sha256:
        problems.append("the M1 record verified different bytes than the attempt's candidate")
    return problems


@dataclass(frozen=True)
class RepairResult:
    """Final record of one repair trajectory, published last. ``provider_calls``
    counts actual invocations; a prepared request that was never sent is counted
    in ``prepared_not_invoked`` instead. A dependent repair is never an
    independent pass@k sample."""

    run_id: str
    task_id: str
    sample_id: str
    trajectory_id: str
    attempts: tuple[RepairAttempt, ...]
    stop_reason: RepairStopReason
    final_verdict: Verdict
    final_category: str | None
    final_candidate_id: str | None
    provider_calls: int
    repairs_invoked: int
    prepared_not_invoked: int
    transport_retries: int
    limits: RepairLimits
    started_at: str
    finished_at: str
    duration_s: float
    artifacts: tuple[m.ArtifactRef, ...] = ()
    repair_schema_version: str = REPAIR_SCHEMA_VERSION


def expected_stop_reason(attempts: tuple[RepairAttempt, ...],
                         limits: RepairLimits) -> RepairStopReason | frozenset[RepairStopReason] | str:
    """Stop reason(s) consistent with how the last attempt ended, or a problem.

    * pass -> ``passed``; a provider-stage failure -> ``provider_failure``;
    * any other non-repairable completed outcome -> ``non_repairable_outcome``;
    * a repairable failure at the last permitted index -> ``repair_budget_exhausted``;
    * a repairable failure earlier -> deadline or artifact budget (stopped between attempts);
    * a halted attempt -> its halt reason; a never-invoked request -> prompt budget,
      deadline or artifact budget."""
    last = attempts[-1]
    if last.outcome is AttemptOutcome.NOT_INVOKED:
        return NOT_INVOKED_REASONS
    if last.outcome is AttemptOutcome.HALTED:
        return last.halt_reason if last.halt_reason in HALT_REASONS else "halted attempt without a halt reason"
    if last.verdict is Verdict.PASS:
        return RepairStopReason.PASSED
    if last.category in PROVIDER_STAGE_CATEGORIES:
        return RepairStopReason.PROVIDER_FAILURE
    if not is_repairable(last):
        return RepairStopReason.NON_REPAIRABLE_OUTCOME
    if last.attempt_index == limits.max_repairs:
        return RepairStopReason.REPAIR_BUDGET_EXHAUSTED
    return BETWEEN_ATTEMPT_REASONS


def final_outcome(attempts: tuple[RepairAttempt, ...]) -> tuple[Verdict, str | None, str | None]:
    """(verdict, category, candidate_id) reported for the trajectory: those of the
    last completed attempt, because a halted or never-invoked attempt verified
    nothing new. With no completed attempt the outcome is unknown with no
    category. Only a verified pass is a pass."""
    for attempt in reversed(attempts):
        if attempt.outcome is AttemptOutcome.COMPLETED:
            return attempt.verdict, attempt.category, attempt.candidate_id
    return Verdict.UNKNOWN, None, None


def decide_after_attempt(attempt: RepairAttempt, *, limits: RepairLimits, elapsed_s: float,
                         artifact_bytes_used: int, next_stage_reserve_bytes: int) -> RepairStopReason | None:
    """Pure policy used by the controller after a completed attempt: the stop
    reason, or None to prepare the next repair. Repairability and budgets are
    checked in a fixed order: outcome first, then repair budget, deadline and
    artifact budget."""
    if attempt.outcome is not AttemptOutcome.COMPLETED:
        raise ValueError("decide_after_attempt takes a completed attempt")
    if attempt.verdict is Verdict.PASS:
        return RepairStopReason.PASSED
    if attempt.category in PROVIDER_STAGE_CATEGORIES:
        return RepairStopReason.PROVIDER_FAILURE
    if not is_repairable(attempt):
        return RepairStopReason.NON_REPAIRABLE_OUTCOME
    if attempt.attempt_index >= limits.max_repairs:
        return RepairStopReason.REPAIR_BUDGET_EXHAUSTED
    if not _is_finite_number(elapsed_s) or elapsed_s >= limits.trajectory_deadline_s:
        return RepairStopReason.DEADLINE_EXCEEDED
    if not artifact_budget_allows(artifact_bytes_used, next_stage_reserve_bytes, limits):
        return RepairStopReason.ARTIFACT_BUDGET_EXHAUSTED
    return None


def artifact_budget_allows(used_bytes: int, next_stage_bytes: int, limits: RepairLimits) -> bool:
    """True when a stage needing ``next_stage_bytes`` of retained evidence fits
    after the terminal-metadata reserve."""
    if not _is_int(used_bytes) or not _is_int(next_stage_bytes) or used_bytes < 0 or next_stage_bytes < 0:
        return False
    return used_bytes + next_stage_bytes <= limits.max_artifact_bytes - limits.terminal_reserve_bytes


def stage_timeout_s(stage_cap_s: float, remaining_s: float) -> float | None:
    """Effective tool timeout: the stage cap limited by the remaining trajectory
    time, or None when no time remains (the stage must not start)."""
    if not _is_finite_number(stage_cap_s) or not _is_finite_number(remaining_s) or stage_cap_s <= 0:
        return None
    if remaining_s <= 0:
        return None
    return min(stage_cap_s, remaining_s)


def first_repeat(candidate_sha256: str, earlier: tuple[RepairAttempt, ...]) -> str | None:
    """Candidate ID of the first earlier attempt with the same extracted bytes."""
    for attempt in earlier:
        if attempt.candidate_sha256 is not None and attempt.candidate_sha256 == candidate_sha256:
            return attempt.candidate_id
    return None


def check_repair_result(result: RepairResult) -> list[str]:
    """Internal consistency of a repair result: attempts, counters, stop reason and
    final outcome agree. Consistency is not authority."""
    if not isinstance(result, RepairResult):
        return [f"expected RepairResult, got {type(result).__name__}"]
    problems = []
    for name in ("run_id", "task_id", "sample_id", "trajectory_id"):
        if not m.is_safe_id(getattr(result, name)):
            problems.append(f"{name} is not a safe identifier")
    limit_problems = check_repair_limits(result.limits)
    if limit_problems:
        return problems + [f"limits: {p}" for p in limit_problems]
    limits = result.limits
    attempts = result.attempts
    if not isinstance(attempts, tuple) or not attempts:
        return problems + ["a result records at least the initial attempt"]
    if not all(isinstance(a, RepairAttempt) for a in attempts):
        return problems + ["attempts must be RepairAttempt records"]
    # Counters and final fields are typed values, never bools (review M3A-R1-I2).
    for name in ("provider_calls", "repairs_invoked", "prepared_not_invoked", "transport_retries"):
        if not _is_int(getattr(result, name)) or getattr(result, name) < 0:
            problems.append(f"{name} must be a non-negative integer")
    if not isinstance(result.stop_reason, RepairStopReason):
        problems.append("stop_reason must be a RepairStopReason")
    if not isinstance(result.final_verdict, Verdict):
        problems.append("final_verdict must be a Verdict")
    for name in ("final_category", "final_candidate_id"):
        if getattr(result, name) is not None and not isinstance(getattr(result, name), str):
            problems.append(f"{name} must be text or None")
    for name in ("started_at", "finished_at"):
        if not isinstance(getattr(result, name), str):
            problems.append(f"{name} must be text")
    if not isinstance(result.artifacts, tuple) or not all(isinstance(a, m.ArtifactRef) for a in result.artifacts):
        problems.append("artifacts must be a tuple of ArtifactRef")
    if problems:
        return problems
    if len(attempts) > limits.max_repairs + 1:
        problems.append(f"{len(attempts)} attempts exceed the {limits.max_repairs + 1} permitted")
    if [a.attempt_index for a in attempts] != list(range(len(attempts))):
        return problems + ["attempt indexes must run 0, 1, 2, ... without gaps"]
    for attempt in attempts:
        problems.extend(f"attempt {attempt.attempt_index}: {p}" for p in check_repair_attempt(attempt, limits))
        # Verifier evidence belongs to its own attempt directory (review M3A-R1-I1).
        if attempt.verification_ref is not None and attempt.verification_ref != verification_file_ref(
                result.task_id, result.sample_id, attempt.attempt_index):
            problems.append(f"attempt {attempt.attempt_index}: verification_ref must be this attempt's layout path")
    if problems:
        return problems

    # Every attempt before the last ended in a repairable failure; the next one
    # repairs it.
    for previous, current in zip(attempts, attempts[1:]):
        if not is_repairable(previous):
            problems.append(f"attempt {current.attempt_index} follows a non-repairable attempt")
        if current.parent_candidate_id != previous.candidate_id:
            problems.append(f"attempt {current.attempt_index} does not name attempt "
                            f"{previous.attempt_index}'s candidate as its parent")
    # IDs are fresh; the first repeated hash halts before verification.
    for kind in ("request_id", "response_id", "candidate_id"):
        values = [getattr(a, kind) for a in attempts if getattr(a, kind) is not None]
        if len(set(values)) != len(values):
            problems.append(f"each attempt needs a fresh {kind}")
    for i, attempt in enumerate(attempts):
        if attempt.candidate_sha256 is None:
            continue
        repeat = first_repeat(attempt.candidate_sha256, attempts[:i])
        if repeat is not None and attempt.outcome is AttemptOutcome.COMPLETED:
            problems.append(f"attempt {i} repeats an earlier candidate but completed instead of halting")
        if attempt.halt_reason is RepairStopReason.REPEATED_CANDIDATE and repeat != attempt.repeat_of_candidate_id:
            problems.append(f"attempt {i} must name the first earlier candidate with the same bytes")
    for attempt in attempts:
        if attempt.verification is not None and attempt.verification.task_id != result.task_id:
            problems.append(f"attempt {attempt.attempt_index}: the M1 record is for a different task")
    if any(a.outcome is not AttemptOutcome.COMPLETED for a in attempts[:-1]):
        problems.append("only the last attempt may be halted or not invoked")

    # RepairStopReason is a str Enum, so test for it before plain problem strings.
    expected = expected_stop_reason(attempts, limits)
    if isinstance(expected, RepairStopReason):
        if result.stop_reason is not expected:
            problems.append(f"stop reason must be {expected.value!r}")
    elif isinstance(expected, frozenset):
        if result.stop_reason not in expected:
            problems.append(f"stop reason {getattr(result.stop_reason, 'value', result.stop_reason)!r} "
                            f"contradicts how the last attempt ended")
    else:
        problems.append(expected)
    verdict, category, candidate_id = final_outcome(attempts)
    if (result.final_verdict, result.final_category, result.final_candidate_id) != (verdict, category, candidate_id):
        problems.append("final verdict, category and candidate must be those of the last completed attempt")
    if (result.final_verdict is Verdict.PASS) != (result.stop_reason is RepairStopReason.PASSED):
        problems.append("the final verdict is pass exactly when the stop reason is passed")

    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    if result.provider_calls != len(invoked):
        problems.append("provider_calls must count the invoked attempts")
    if result.repairs_invoked != sum(1 for a in invoked if a.attempt_index > 0):
        problems.append("repairs_invoked must count the invoked repair attempts")
    if result.prepared_not_invoked != len(attempts) - len(invoked):
        problems.append("prepared_not_invoked must count the requests that were never sent")
    if result.provider_calls > limits.max_provider_calls or result.repairs_invoked > limits.max_repairs:
        problems.append("provider calls or repairs exceed the limits")
    if result.transport_retries != 0:
        problems.append("transport_retries is fixed at 0")
    for ref in result.artifacts:
        if not m.is_safe_id(ref.name) or not m.is_safe_relative_ref(ref.path) or \
                (ref.sha256 is not None and not _is_sha256(ref.sha256)):
            problems.append(f"artifact reference {ref.name!r} is unsafe or malformed")
    if not _is_finite_number(result.duration_s) or result.duration_s < 0:
        problems.append("duration_s must be a finite non-negative number")
    if result.repair_schema_version != REPAIR_SCHEMA_VERSION:
        problems.append(f"repair_schema_version must be {REPAIR_SCHEMA_VERSION!r}")
    return problems


def _candidate_stage_problems(candidate: RepairCandidate, attempt: RepairAttempt) -> list[str]:
    """Bind the candidate's extraction/interface/admission states to the attempt's
    stage records, with the same agreement rule as M2's check_attempt_links
    (review M3A-R1-I1): ok <-> ok, not_run <-> not_run, and a failure <-> a failed
    stage carrying that failure's category."""
    stages = {record.stage: record for record in attempt.stages}
    failures = (
        (GenerationStage.EXTRACTION, candidate.extraction, ExtractionStatus.OK, ExtractionStatus.NOT_RUN,
         m.EXTRACTION_FAILURE_CATEGORIES.get(candidate.extraction)),
        (GenerationStage.INTERFACE, candidate.interface, InterfaceStatus.OK, InterfaceStatus.NOT_RUN,
         m.INTERFACE_FAILURE_CATEGORIES.get(candidate.interface)),
        (GenerationStage.ADMISSION, candidate.admission, StageStatus.OK, StageStatus.NOT_RUN,
         m.ADMISSION_REJECTION_OUTCOME[2] if candidate.admission is StageStatus.FAILED else None),
    )
    problems = []
    for stage, value, ok, not_run, failure in failures:
        record = stages.get(stage)
        if record is None:
            continue
        if value is ok:
            agrees = record.status is StageStatus.OK
        elif value is not_run:
            agrees = record.status is StageStatus.NOT_RUN
        else:
            agrees = (failure is not None and record.status is StageStatus.FAILED
                      and record.category == failure.value)
        if not agrees:
            problems.append(f"attempt {attempt.attempt_index}: candidate {stage.value} state disagrees with the "
                            f"attempt's {stage.value} stage")
    return problems


def check_repair_lineage(initial_request: GenerationRequest, repair_requests: tuple[RepairRequest, ...],
                         candidates: tuple[RepairCandidate, ...], result: RepairResult) -> list[str]:
    """Cross-record bindings of one trajectory (the storage-facing contract):
    requests, candidates and attempt summaries agree on IDs, indexes, parents,
    hashes, feedback and the fixed model label/settings/task. Run it after the
    per-record validators; malformed containers are reported, not raised."""
    if not isinstance(initial_request, GenerationRequest) or not isinstance(result, RepairResult) \
            or not isinstance(result.attempts, tuple) or not all(isinstance(a, RepairAttempt) for a in result.attempts):
        return ["lineage needs a GenerationRequest and a RepairResult of RepairAttempt records"]
    if not isinstance(repair_requests, tuple) or not all(isinstance(q, RepairRequest) for q in repair_requests) \
            or not isinstance(candidates, tuple) or not all(isinstance(c, RepairCandidate) for c in candidates):
        return ["lineage needs tuples of RepairRequest and RepairCandidate records"]
    problems = []
    ids = (result.run_id, result.sample_id, result.trajectory_id)
    attempts = {a.attempt_index: a for a in result.attempts}
    if (initial_request.run_id, initial_request.sample_id, initial_request.trajectory_id) != ids \
            or initial_request.task.task_id != result.task_id:
        problems.append("the initial request belongs to a different run, sample, trajectory or task")
    if initial_request.attempt_index != 0 or 0 not in attempts or attempts[0].request_id != initial_request.request_id \
            or attempts[0].request_fingerprint != initial_request.fingerprint:
        problems.append("attempt 0 must reference the initial M2 request and its fingerprint")

    by_index = {c.attempt_index: c for c in candidates}
    if len(by_index) != len(candidates):
        problems.append("at most one candidate per attempt")
    for index, attempt in attempts.items():
        candidate = by_index.get(index)
        if (candidate is None) != (attempt.candidate_id is None):
            problems.append(f"attempt {index}: candidate record and attempt summary disagree")
            continue
        if candidate is None:
            continue
        if (candidate.run_id, candidate.sample_id, candidate.trajectory_id) != ids \
                or candidate.task_id != result.task_id:
            problems.append(f"attempt {index}: candidate belongs to a different run, sample, trajectory or task")
        if (candidate.candidate_id, candidate.request_id, candidate.response_id, candidate.candidate_sha256,
                candidate.parent_candidate_id, candidate.origin) != (
                attempt.candidate_id, attempt.request_id, attempt.response_id, attempt.candidate_sha256,
                attempt.parent_candidate_id, attempt.origin):
            problems.append(f"attempt {index}: candidate record and attempt summary disagree")
        problems.extend(_candidate_stage_problems(candidate, attempt))
    if set(by_index) - set(attempts):
        problems.append("a candidate references an attempt the result does not record")

    requests = {r.attempt_index: r for r in repair_requests}
    if len(requests) != len(repair_requests) or set(requests) != set(attempts) - {0}:
        problems.append("each repair attempt needs exactly one repair request")
    for index, request in requests.items():
        attempt, previous = attempts.get(index), attempts.get(index - 1)
        if attempt is None or previous is None:
            continue
        if (request.run_id, request.sample_id, request.trajectory_id) != ids or request.task != initial_request.task:
            problems.append(f"attempt {index}: repair request belongs to a different run, sample or task")
        if (request.model_label, request.settings) != (initial_request.model_label, initial_request.settings):
            problems.append(f"attempt {index}: model label and settings stay fixed for a trajectory")
        if (request.request_id, request.fingerprint, request.feedback_sha256) != (
                attempt.request_id, attempt.request_fingerprint, attempt.feedback_sha256):
            problems.append(f"attempt {index}: repair request and attempt summary disagree")
        if (request.parent_candidate_id, request.previous_candidate_sha256) != (
                previous.candidate_id, previous.candidate_sha256):
            problems.append(f"attempt {index}: the request does not repair attempt {index - 1}'s candidate")
        if request.feedback.category != previous.category:
            problems.append(f"attempt {index}: feedback category differs from attempt {index - 1}'s outcome")
        elif request.feedback.category == FailureCategory.TEST_MISMATCH.value and request.feedback.entries:
            checker = previous.verification.checker if previous.verification is not None else None
            entry = request.feedback.entries[0]
            if checker is None or (entry.checks, entry.errors) != (checker.checks, checker.errors):
                problems.append(f"attempt {index}: checker counts differ from attempt {index - 1}'s verification")
    return problems


# =============================================================================
# Storage-facing layout (M3_PLAN section 6). Names only; writing is M3-D.
# =============================================================================

REPAIR_LAYOUT_VERSION = "1"
REPAIR_RUN_FILES = ("manifest.json", "public_task.json", "result.json")
REPAIR_ATTEMPT_FILES: dict[str, str] = {
    "request": "request.json",        # GenerationRequest (attempt 0) or RepairRequest
    "feedback": "feedback.json",      # SanitizedFeedback (repair attempts only)
    "response": "response.json",      # GenerationResponse
    "candidate_record": "candidate.json",
    "candidate": "candidate.v",
}
REPAIR_VERIFICATION_DIR = "verification"
REPAIR_TRAJECTORY_FILE = "trajectory.json"


@dataclass(frozen=True)
class TrajectoryEntry:
    """One attempt's place in trajectory.json: its directory and lineage IDs."""

    attempt_index: int
    attempt_dir: str
    request_id: str
    response_id: str | None
    candidate_id: str | None
    parent_candidate_id: str | None


@dataclass(frozen=True)
class RepairTrajectory:
    """Ordered attempt references and parent links (trajectory.json). ``sealed``
    is set only when the final result is published; an interrupted run keeps an
    unsealed trajectory and no result."""

    run_id: str
    task_id: str
    sample_id: str
    trajectory_id: str
    entries: tuple[TrajectoryEntry, ...]
    sealed: bool
    repair_schema_version: str = REPAIR_SCHEMA_VERSION


def check_repair_trajectory(trajectory: RepairTrajectory, result: RepairResult | None = None) -> list[str]:
    """Trajectory consistency; with ``result`` it must be sealed and agree with
    every attempt summary. Without a result it must be unsealed (interrupted)."""
    if not isinstance(trajectory, RepairTrajectory):
        return [f"expected RepairTrajectory, got {type(trajectory).__name__}"]
    problems = []
    for name in ("run_id", "task_id", "sample_id", "trajectory_id"):
        if not m.is_safe_id(getattr(trajectory, name)):
            problems.append(f"{name} is not a safe identifier")
    entries = trajectory.entries
    if not isinstance(entries, tuple) or not all(isinstance(e, TrajectoryEntry) for e in entries):
        return problems + ["entries must be a tuple of TrajectoryEntry records"]
    if [e.attempt_index for e in entries] != list(range(len(entries))):
        return problems + ["trajectory entries must run 0, 1, 2, ... without gaps"]
    if len(entries) > DEFAULT_REPAIR_LIMITS.max_repairs + 1:
        problems.append("the trajectory records more attempts than the limits permit")
    for i, entry in enumerate(entries):
        try:
            expected_dir = repair_attempt_dir(trajectory.task_id, trajectory.sample_id, i)
        except ValueError:
            expected_dir = None
        if entry.attempt_dir != expected_dir:
            problems.append(f"entry {i}: attempt_dir must be the layout path for attempt {i}")
        previous = entries[i - 1].candidate_id if i else None
        if entry.parent_candidate_id != previous:
            problems.append(f"entry {i}: parent must be the previous attempt's candidate")
    if trajectory.repair_schema_version != REPAIR_SCHEMA_VERSION:
        problems.append(f"repair_schema_version must be {REPAIR_SCHEMA_VERSION!r}")
    if result is None:
        if trajectory.sealed is not False:
            problems.append("a trajectory without a published result must stay unsealed")
        return problems
    if trajectory.sealed is not True:
        problems.append("a published result requires a sealed trajectory")
    if (trajectory.run_id, trajectory.task_id, trajectory.sample_id, trajectory.trajectory_id) != (
            result.run_id, result.task_id, result.sample_id, result.trajectory_id):
        problems.append("trajectory and result belong to different runs")
    summary = tuple((a.attempt_index, a.request_id, a.response_id, a.candidate_id, a.parent_candidate_id)
                    for a in result.attempts)
    if tuple((e.attempt_index, e.request_id, e.response_id, e.candidate_id, e.parent_candidate_id)
             for e in entries) != summary:
        problems.append("trajectory entries and result attempts disagree")
    return problems


def candidate_file_ref(task_id: object, sample_id: object, attempt_index: object) -> str | None:
    """Expected ``candidate_ref`` for an attempt, or None if the IDs are unusable."""
    try:
        return f"{repair_attempt_dir(task_id, sample_id, attempt_index)}/{REPAIR_ATTEMPT_FILES['candidate']}"
    except ValueError:
        return None


def verification_file_ref(task_id: object, sample_id: object, attempt_index: object) -> str | None:
    """Expected ``verification_ref`` for an attempt, or None if the IDs are unusable."""
    try:
        return f"{repair_attempt_dir(task_id, sample_id, attempt_index)}/{REPAIR_VERIFICATION_DIR}/verification.json"
    except ValueError:
        return None


def repair_attempt_dir(task_id: str, sample_id: str, attempt_index: int) -> str:
    """Run-relative attempt directory, the same shape as M2's attempts/000."""
    if not m.is_safe_id(task_id) or not m.is_safe_id(sample_id) or not _is_int(attempt_index) \
            or not 0 <= attempt_index <= DEFAULT_REPAIR_LIMITS.max_repairs:
        raise ValueError("unsafe task/sample ID or attempt index outside the repair limits")
    return f"tasks/{task_id}/samples/{sample_id}/attempts/{attempt_index:03d}"


__all__ = [
    "AttemptOutcome", "DEFAULT_REPAIR_LIMITS", "FeedbackEntry", "FeedbackKind", "PUBLIC_CANDIDATE_LABEL",
    "REPAIRABLE_CATEGORIES", "REPAIR_ALLOWED_PROVIDERS", "REPAIR_ATTEMPT_FILES", "REPAIR_PROVIDER_VISIBLE_FIELDS",
    "REPAIR_SCHEMA_VERSION", "RepairAttempt", "RepairCandidate", "RepairConfig", "RepairLimits", "RepairProvider",
    "RepairRequest", "RepairResult", "RepairStopReason", "RepairTrajectory", "SanitizedFeedback", "TrajectoryEntry",
    "artifact_budget_allows",
    "check_feedback", "check_repair_attempt", "check_repair_candidate", "check_repair_config",
    "check_repair_limits", "check_repair_lineage", "check_repair_request", "check_repair_response_link",
    "check_repair_result", "check_repair_trajectory", "decide_after_attempt", "expected_stop_reason", "feedback_sha256",
    "feedback_size_bytes", "final_outcome", "first_repeat", "is_repairable", "prompt_budget_problems",
    "repair_attempt_dir", "repair_request_fingerprint", "stage_timeout_s",
]

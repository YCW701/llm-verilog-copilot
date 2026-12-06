"""Provider-neutral result records.

The M1 dataclasses are the first concrete implementation of the semantic
contracts in docs/ARCHITECTURE.md section 3 (ProcessResult, VerificationBundle,
VerificationResult). Incompatible changes must bump SCHEMA_VERSION.

The M2 generation records at the end of this module form a separate document
family with its own GENERATION_SCHEMA_VERSION; they embed M1 records unchanged.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any, Callable

SCHEMA_VERSION = "3"
# Version history:
#   1  initial M1 harness.
#   2  M1 correction: ProcessResult.capture_errors; VerificationResult.candidate_origin,
#      rtl_screen, policy_violations; categories candidate_policy_violation and
#      execution_policy_blocked; signal-terminated tools classified as infrastructure_error.
#   3  M1 R2 correction: StageResult.version_probe (the ``-V`` probe's ProcessResult);
#      a version probe that cannot be recorded makes the result unknown/infrastructure_error.


class StageStatus(str, Enum):
    """Outcome of one tool stage (compile or simulate), independent of verdict."""

    NOT_RUN = "not_run"
    OK = "ok"
    FAILED = "failed"
    TIMEOUT = "timeout"
    TOOL_ERROR = "tool_error"


class Verdict(str, Enum):
    """Outcome of verifying (or admitting) one candidate.

    ``pass`` means the trusted checker confirmed functional correctness.
    ``fail`` means a definite failed verification or admission outcome; the
    accompanying failure category gives the reason. It covers functional
    defects (``test_mismatch``, ``compile_error``) and also policy rejections
    (``candidate_policy_violation``) of RTL outside the restricted supported
    subset, which may be functionally correct. Route and report on the
    category, never on ``fail`` alone. ``unknown`` means correctness could not
    be established (timeouts, inconclusive checker output, infrastructure
    problems, blocked execution)."""

    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


class CandidateOrigin(str, Enum):
    """Who wrote the candidate RTL. Execution of ``model_generated`` RTL is blocked
    until an execution-safety policy is adopted (DECISIONS Q05)."""

    TEAM_AUTHORED = "team_authored"
    MODEL_GENERATED = "model_generated"


class FailureCategory(str, Enum):
    NONE = "none"
    CANDIDATE_POLICY_VIOLATION = "candidate_policy_violation"
    EXECUTION_POLICY_BLOCKED = "execution_policy_blocked"
    COMPILE_ERROR = "compile_error"
    COMPILE_TIMEOUT = "compile_timeout"
    TEST_MISMATCH = "test_mismatch"
    SIMULATION_TIMEOUT = "simulation_timeout"
    SIMULATION_ERROR = "simulation_error"
    CHECKER_INCONCLUSIVE = "checker_inconclusive"
    MISSING_TOOL = "missing_tool"
    INFRASTRUCTURE_ERROR = "infrastructure_error"


@dataclass
class ProcessResult:
    """Evidence from one bounded subprocess execution."""

    argv: list[str]
    cwd: str
    exit_code: int | None
    signal: int | None
    duration_s: float
    timed_out: bool
    stdout_path: str
    stderr_path: str
    stdout_bytes: int
    stderr_bytes: int
    stdout_truncated: bool
    stderr_truncated: bool
    spawn_error: str | None = None
    # Non-empty when stdout/stderr evidence could not be fully recorded.
    capture_errors: list[str] = field(default_factory=list)


@dataclass
class StageResult:
    status: StageStatus = StageStatus.NOT_RUN
    # First version line from the tool's -V probe; None if not recognized.
    tool_version: str | None = None
    process: ProcessResult | None = None
    # Evidence from the tool's -V probe (run before compilation).
    version_probe: ProcessResult | None = None
    message: str = ""


@dataclass
class FileRecord:
    path: str
    sha256: str | None


@dataclass
class CheckerSummary:
    """What the trusted checker reported, as interpreted by the verdict rule."""

    verdict: Verdict
    category: FailureCategory
    result_lines: int
    checks: int | None
    errors: int | None
    expected_checks: int
    detail: str


@dataclass(frozen=True)
class TrustedFile:
    path: Path
    sha256: str


@dataclass(frozen=True)
class VerificationBundle:
    """Trusted verification assets for one task. Never shown to a provider."""

    task_id: str
    description: str
    dut_top: str
    testbench_top: str
    trusted_files: tuple[TrustedFile, ...]
    expected_checks: int
    language_flag: str
    nonce_plusarg: str
    # judge(stdout_text, nonce=..., expected_checks=...) -> CheckerSummary
    judge: Callable[..., CheckerSummary]


@dataclass
class VerificationResult:
    task_id: str
    candidate_source: FileRecord
    candidate_copy: FileRecord
    trusted_files: list[FileRecord]
    compile: StageResult
    simulation: StageResult
    verdict: Verdict
    failure_category: FailureCategory
    message: str
    started_at: str
    duration_s: float
    checker: CheckerSummary | None = None
    candidate_origin: CandidateOrigin | None = None
    # Admission screen of the candidate copy: not_run, ok, or failed.
    rtl_screen: StageStatus = StageStatus.NOT_RUN
    policy_violations: list[str] = field(default_factory=list)
    schema_version: str = SCHEMA_VERSION
    integrity_errors: list[str] = field(default_factory=list)


def to_jsonable(obj: Any) -> Any:
    """Convert dataclasses/enums/paths into plain JSON-compatible values."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj) if not callable(getattr(obj, f.name))}
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    return obj


# =============================================================================
# M2 generation contracts -- generation schema "1"
# =============================================================================
#
# M2-A contract: decisions M2-P1..P5 adopted November 16, 2026; DECISIONS section 7;
# technically approved for records/configuration in
# docs/reviews/M2A_CONTRACTS_REVIEW_R4.md. Each decision-dependent choice lives in a
# named table tagged with its M2-P ID, so a recorded change edits one table and its
# test rather than the record shapes.
#
# Boundaries:
# * Pure data and validation only: no I/O, no provider SDK, no process launch.
# * Provider-visible data is public task/prompt content only (TaskSpec,
#   GenerationRequest.provider_view()). Verification bundles, checker paths,
#   output directories and replay sources never enter these records' public views.
# * M1 records are embedded unchanged and keep SCHEMA_VERSION "3".
# * The check_* functions verify a record's internal consistency. They are NOT an
#   authority: execution trust must be re-derived by the controller from the closed
#   reviewed-fixture registry, never read back from a stored record's ``origin``.

GENERATION_SCHEMA_VERSION = "1"
FINGERPRINT_VERSION = "1"
TASK_HASH_VERSION = "1"
# Generation diagnostics share M1's bounded-output rule: 20 entries plus one marker.
MAX_GENERATION_DIAGNOSTICS = 20
MAX_PROVIDER_ERROR_MESSAGE_CHARS = 500

# Harness-generated identifiers and path segments. Starts with an alphanumeric, so
# "", ".", ".." and leading "-" are impossible; no separators.
_SAFE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
# Simple Verilog identifiers only ('$' and escaped identifiers are outside the
# restricted subset, DECISIONS M1-D4).
_VERILOG_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_ID_PREFIXES = frozenset({"run", "smp", "trj", "req", "rsp", "cand"})

# IEEE 1364-2005 keywords (Annex B), transcribed once; includes the 2001 and 2005
# additions such as signed, unsigned, uwire and the configuration keywords. Verilog
# is case-sensitive, so only these exact spellings are reserved. Shared by
# ``custom_spec`` (which re-exports it under the same name) and ``rtl``'s
# model-selected interface observer (contract demo_v1 §5.2).
VERILOG_2005_KEYWORDS = frozenset("""
always and assign automatic begin buf bufif0 bufif1 case casex casez cell cmos config deassign default
defparam design disable edge else end endcase endconfig endfunction endgenerate endmodule endprimitive
endspecify endtable endtask event for force forever fork function generate genvar highz0 highz1 if ifnone
incdir include initial inout input instance integer join large liblist library localparam macromodule
medium module nand negedge nmos nor noshowcancelled not notif0 notif1 or output parameter pmos posedge
primitive pull0 pull1 pulldown pullup pulsestyle_ondetect pulsestyle_onevent rcmos real realtime reg
release repeat rnmos rpmos rtran rtranif0 rtranif1 scalared showcancelled signed small specify specparam
strong0 strong1 supply0 supply1 table task time tran tranif0 tranif1 tri tri0 tri1 triand trior trireg
unsigned use uwire vectored wait wand weak0 weak1 while wire wor xnor xor
""".split())

# User-described circuits (custom_spec v1 §2.4, demo_v1 §3.2): ``custom-`` plus
# exactly 16 lowercase hex digits. The one definition; ``live_models`` and
# ``custom_spec`` use it under their existing names.
CUSTOM_TASK_ID_RE = re.compile(r"custom-[0-9a-f]{16}")
# The task revision of a custom specification version "2" (demo_v1 §3.1). Only such
# a task may have an open (model-selected) interface.
CUSTOM_V2_TASK_REVISION = "u2"


def is_custom_task_id(value: object) -> bool:
    """True for ``custom-`` plus exactly 16 lowercase hex digits (full match)."""
    return isinstance(value, str) and CUSTOM_TASK_ID_RE.fullmatch(value) is not None


def is_open_interface_task(task: object) -> bool:
    """The one narrow exception to "a task declares its ports" (demo_v1 §3.2): a
    custom task at revision ``u2`` with ``ports == ()`` and neither clock nor
    reset. The model chooses such a task's ports; ``rtl.observe_interface``
    reads them back from the candidate."""
    return (isinstance(task, TaskSpec) and is_custom_task_id(task.task_id)
            and task.revision == CUSTOM_V2_TASK_REVISION and task.ports == () and isinstance(task.ports, tuple)
            and task.clock is None and task.reset is None)


def is_safe_id(value: object) -> bool:
    """True for a bounded identifier usable as a single path segment."""
    return isinstance(value, str) and _SAFE_ID_RE.fullmatch(value) is not None


def new_id(prefix: str) -> str:
    """Allocate a unique harness identifier such as ``cand-<32 hex>``.

    IDs identify attempts; content hashes identify bytes. Identical candidate bytes
    from different requests therefore keep distinct IDs."""
    if prefix not in _ID_PREFIXES:
        raise ValueError(f"unknown ID prefix {prefix!r}")
    return f"{prefix}-{uuid.uuid4().hex}"


def is_safe_relative_ref(value: object) -> bool:
    """True for a relative POSIX artifact reference with only safe segments."""
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    path = PurePosixPath(value)
    # Must already be canonical: PurePosixPath silently folds "a//b" and "./a".
    return str(path) == value and not path.is_absolute() and all(is_safe_id(part) for part in path.parts)


def _is_count(value: object) -> bool:
    """A non-negative int that is not a bool."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256_RE.fullmatch(value) is not None


def canonical_json_bytes(obj: Any) -> bytes:
    """Deterministic UTF-8 JSON used for content hashes and fingerprints."""
    return json.dumps(to_jsonable(obj), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def _utf8_or_none(text: str) -> bytes | None:
    """UTF-8 bytes of ``text``, or None if it is not encodable (for example a lone
    surrogate from decoded JSON). Validators report that instead of raising
    (review M2C-R1-F1)."""
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        return None


def _bounded(items: tuple[str, ...]) -> bool:
    return len(items) <= MAX_GENERATION_DIAGNOSTICS + 1


# --- Enumerations --------------------------------------------------------------


class ProviderKind(str, Enum):
    """Transport class of an adapter. ``live`` is defined for the record shape
    (DECISIONS C16 plans a live adapter) but M2 configuration rejects it."""

    OFFLINE_MOCK = "offline_mock"
    OFFLINE_REPLAY = "offline_replay"
    LIVE = "live"


class ProvenancePolicy(str, Enum):
    """How an adapter's output may be trusted.

    * ``reviewed_fixture_registry``: canned responses from a closed registry of
      reviewed team fixtures (mock). Still requires byte-exact fixture evidence.
    * ``preserve_recorded_origin``: replay; the original response's provenance is
      retained, so recorded model output stays model-generated.
    * ``model_output``: live inference; always model-generated."""

    REVIEWED_FIXTURE_REGISTRY = "reviewed_fixture_registry"
    PRESERVE_RECORDED_ORIGIN = "preserve_recorded_origin"
    MODEL_OUTPUT = "model_output"


class GenerationMode(str, Enum):
    GENERATE_ONLY = "generate_only"
    VERIFY = "verify"


class PortDirection(str, Enum):
    INPUT = "input"
    OUTPUT = "output"
    INOUT = "inout"


class ResponseStatus(str, Enum):
    OK = "ok"
    ERROR = "error"


class FinishReason(str, Enum):
    STOP = "stop"
    LENGTH = "length"  # provider-side truncation: never compiled as complete
    ERROR = "error"


class ProviderErrorCode(str, Enum):
    """Normalized provider/service failures. No retries in M2."""

    CASE_NOT_FOUND = "case_not_found"
    UNSUPPORTED_SETTING = "unsupported_setting"
    RESPONSE_TOO_LARGE = "response_too_large"
    REPLAY_FINGERPRINT_MISMATCH = "replay_fingerprint_mismatch"
    REPLAY_RECORD_INVALID = "replay_record_invalid"
    SERVICE_UNAVAILABLE = "service_unavailable"
    INTERNAL_ERROR = "internal_error"


class ExtractionStatus(str, Enum):
    """M2-P3 (adopted) extraction outcomes. Failures terminate with the category
    given by EXTRACTION_FAILURE_CATEGORIES."""

    NOT_RUN = "not_run"
    OK = "ok"
    EMPTY_RESPONSE = "empty_response"
    MALFORMED_FENCE = "malformed_fence"
    MULTIPLE_BLOCKS = "multiple_blocks"
    UNSUPPORTED_FENCE_LANGUAGE = "unsupported_fence_language"
    INVALID_ENCODING = "invalid_encoding"
    TOO_LARGE = "too_large"


class ExtractionMethod(str, Enum):
    NONE = "none"
    RAW = "raw"
    FENCED = "fenced"


class InterfaceStatus(str, Enum):
    """M2-P3 (adopted). ``ok`` means the declared interface matches; it does not
    imply functional correctness or synthesizability."""

    NOT_RUN = "not_run"
    OK = "ok"
    MISMATCH = "mismatch"
    UNSUPPORTED = "unsupported"


class ProvenanceSource(str, Enum):
    MOCK_CASE = "mock_case"
    REPLAY_RECORD = "replay_record"
    LIVE_RESPONSE = "live_response"


class GenerationStage(str, Enum):
    PROVIDER = "provider"
    EXTRACTION = "extraction"
    INTERFACE = "interface"
    ADMISSION = "admission"
    PROVENANCE = "provenance"
    VERIFICATION = "verification"


GENERATION_STAGE_ORDER: tuple[GenerationStage, ...] = tuple(GenerationStage)


class GenerationCategory(str, Enum):
    """Terminal categories produced by the generation envelope. Values are disjoint
    from M1 FailureCategory, so one ``category`` field can carry either."""

    PROVIDER_ERROR = "provider_error"
    RESPONSE_TRUNCATED = "response_truncated"
    RESPONSE_TOO_LARGE = "response_too_large"
    CANDIDATE_TOO_LARGE = "candidate_too_large"
    EXTRACTION_ERROR = "extraction_error"
    INTERFACE_MISMATCH = "interface_mismatch"
    UNSUPPORTED_INTERFACE = "unsupported_interface"
    PROVENANCE_BLOCKED = "provenance_blocked"
    GENERATION_ONLY = "generation_only"


# M2-P4 (adopted): category -> (terminal stage, that stage's status, verdict).
# Provider/service problems, unsupported forms and blocked provenance are
# ``unknown``; definite rejected responses/interfaces are ``fail`` and are kept
# distinct from M1's ``test_mismatch``. Generation without verification is never a
# functional pass.
GENERATION_OUTCOMES: dict[GenerationCategory, tuple[GenerationStage, StageStatus, Verdict]] = {
    GenerationCategory.PROVIDER_ERROR: (GenerationStage.PROVIDER, StageStatus.TOOL_ERROR, Verdict.UNKNOWN),
    GenerationCategory.RESPONSE_TRUNCATED: (GenerationStage.PROVIDER, StageStatus.FAILED, Verdict.UNKNOWN),
    GenerationCategory.RESPONSE_TOO_LARGE: (GenerationStage.PROVIDER, StageStatus.FAILED, Verdict.UNKNOWN),
    # Oversize is a harness bound, not evidence about the design: unknown, like
    # M1's oversize-candidate handling (unknown / infrastructure_error).
    GenerationCategory.CANDIDATE_TOO_LARGE: (GenerationStage.EXTRACTION, StageStatus.FAILED, Verdict.UNKNOWN),
    GenerationCategory.EXTRACTION_ERROR: (GenerationStage.EXTRACTION, StageStatus.FAILED, Verdict.FAIL),
    GenerationCategory.INTERFACE_MISMATCH: (GenerationStage.INTERFACE, StageStatus.FAILED, Verdict.FAIL),
    GenerationCategory.UNSUPPORTED_INTERFACE: (GenerationStage.INTERFACE, StageStatus.FAILED, Verdict.UNKNOWN),
    GenerationCategory.PROVENANCE_BLOCKED: (GenerationStage.PROVENANCE, StageStatus.FAILED, Verdict.UNKNOWN),
    GenerationCategory.GENERATION_ONLY: (GenerationStage.VERIFICATION, StageStatus.NOT_RUN, Verdict.UNKNOWN),
}

# M2-P3/M2-P4 (adopted): failed extraction/interface statuses -> terminal category.
EXTRACTION_FAILURE_CATEGORIES: dict[ExtractionStatus, GenerationCategory] = {
    ExtractionStatus.EMPTY_RESPONSE: GenerationCategory.EXTRACTION_ERROR,
    ExtractionStatus.MALFORMED_FENCE: GenerationCategory.EXTRACTION_ERROR,
    ExtractionStatus.MULTIPLE_BLOCKS: GenerationCategory.EXTRACTION_ERROR,
    ExtractionStatus.UNSUPPORTED_FENCE_LANGUAGE: GenerationCategory.EXTRACTION_ERROR,
    ExtractionStatus.INVALID_ENCODING: GenerationCategory.EXTRACTION_ERROR,
    ExtractionStatus.TOO_LARGE: GenerationCategory.CANDIDATE_TOO_LARGE,
}
INTERFACE_FAILURE_CATEGORIES: dict[InterfaceStatus, GenerationCategory] = {
    InterfaceStatus.MISMATCH: GenerationCategory.INTERFACE_MISMATCH,
    InterfaceStatus.UNSUPPORTED: GenerationCategory.UNSUPPORTED_INTERFACE,
}

# M2-P4 (adopted): the M1 admission screen, applied before verification, keeps
# M1's own category and verdict (fail / candidate_policy_violation).
ADMISSION_REJECTION_OUTCOME: tuple[GenerationStage, StageStatus, FailureCategory, Verdict] = (
    GenerationStage.ADMISSION, StageStatus.FAILED, FailureCategory.CANDIDATE_POLICY_VIOLATION, Verdict.FAIL,
)

# M2-P1 (adopted): adapter kind -> provenance policy it must declare.
PROVIDER_PROVENANCE_POLICIES: dict[ProviderKind, ProvenancePolicy] = {
    ProviderKind.OFFLINE_MOCK: ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY,
    ProviderKind.OFFLINE_REPLAY: ProvenancePolicy.PRESERVE_RECORDED_ORIGIN,
    ProviderKind.LIVE: ProvenancePolicy.MODEL_OUTPUT,
}


# Provider kind of a response -> the provenance source its candidate must record
# (review M2A-R1-I3). A live response can never back a mock-case candidate.
PROVENANCE_SOURCE_FOR_KIND: dict[ProviderKind, ProvenanceSource] = {
    ProviderKind.OFFLINE_MOCK: ProvenanceSource.MOCK_CASE,
    ProviderKind.OFFLINE_REPLAY: ProvenanceSource.REPLAY_RECORD,
    ProviderKind.LIVE: ProvenanceSource.LIVE_RESPONSE,
}

# M2-P2 (adopted): the original (provider kind, provenance) pairs a replay may
# record (review M2A-R3-I1). Replay-of-replay is not supported in M2: a replay
# record must point at the response that was actually produced (mock or live),
# so `offline_replay` / `replay_record` are rejected as original values.
SUPPORTED_REPLAY_ORIGINS: dict[ProviderKind, ProvenanceSource] = {
    ProviderKind.OFFLINE_MOCK: ProvenanceSource.MOCK_CASE,
    ProviderKind.LIVE: ProvenanceSource.LIVE_RESPONSE,
}


# --- Public task ---------------------------------------------------------------


@dataclass(frozen=True)
class PortSpec:
    """One port. ``msb``/``lsb`` are both None for a scalar; otherwise the declared
    packed range is kept as written ([3:0] differs from [0:3])."""

    name: str
    direction: PortDirection
    signed: bool = False
    msb: int | None = None
    lsb: int | None = None

    @property
    def width(self) -> int:
        if self.msb is None or self.lsb is None:
            return 1
        return abs(self.msb - self.lsb) + 1


@dataclass(frozen=True)
class TaskSpec:
    """Public task description: the only task data a provider may see.

    It deliberately has no field for checker/reference paths or source; private
    verification material stays in ``VerificationBundle``."""

    task_id: str
    revision: str
    description: str
    top_module: str
    ports: tuple[PortSpec, ...]
    language_profile: str = "verilog-2005"
    parameters: tuple[str, ...] = ()
    clock: str | None = None
    reset: str | None = None
    constraints: tuple[str, ...] = ()


# Public allowlists. Adding a field to either record must be a deliberate,
# reviewed contract change (tests pin these sets).
TASK_SPEC_PUBLIC_FIELDS = frozenset(f.name for f in dataclasses.fields(TaskSpec))
PROVIDER_VISIBLE_REQUEST_FIELDS = frozenset(
    {"request_id", "task", "prompt_version", "prompt_text", "max_response_bytes", "settings"})
SUPPORTED_LANGUAGE_PROFILES = frozenset({"verilog-2005"})


def check_port_spec(port: PortSpec) -> list[str]:
    problems = []
    if not isinstance(port.name, str) or not _VERILOG_IDENT_RE.fullmatch(port.name):
        problems.append(f"port name {port.name!r} is not a simple Verilog identifier")
    if not isinstance(port.direction, PortDirection):
        problems.append(f"port {port.name!r}: direction must be a PortDirection")
    if not isinstance(port.signed, bool):
        problems.append(f"port {port.name!r}: signed must be a bool")
    if (port.msb is None) != (port.lsb is None):
        problems.append(f"port {port.name!r}: msb and lsb must both be set or both be None")
    for bound in (port.msb, port.lsb):
        if bound is not None and (isinstance(bound, bool) or not isinstance(bound, int) or bound < 0):
            problems.append(f"port {port.name!r}: range bounds must be non-negative integers")
    return problems


def check_task_spec(task: TaskSpec) -> list[str]:
    """Structural checks for a public task in the initial M2 profile."""
    if not isinstance(task, TaskSpec):
        return [f"expected TaskSpec, got {type(task).__name__}"]
    problems = []
    if not is_safe_id(task.task_id):
        problems.append(f"task_id {task.task_id!r} is not a safe identifier")
    if not is_safe_id(task.revision):
        problems.append(f"revision {task.revision!r} is not a safe identifier")
    if not isinstance(task.description, str) or not task.description.strip():
        problems.append("description must be non-empty public text")
    if not isinstance(task.top_module, str) or not _VERILOG_IDENT_RE.fullmatch(task.top_module):
        problems.append(f"top_module {task.top_module!r} is not a simple Verilog identifier")
    if task.language_profile not in SUPPORTED_LANGUAGE_PROFILES:
        problems.append(f"language_profile {task.language_profile!r} is not supported")
    if is_open_interface_task(task):
        pass  # demo_v1 §3.2: a model-selected interface; nothing else is relaxed
    elif not isinstance(task.ports, tuple) or not task.ports:
        problems.append("ports must be a non-empty tuple")
    else:
        names = [p.name for p in task.ports]
        if len(set(names)) != len(names):
            problems.append("duplicate port names")
        for port in task.ports:
            problems.extend(check_port_spec(port))
    if task.parameters:
        problems.append("parameters are unsupported in the initial M2 task profile")
    inputs = {p.name for p in task.ports if p.direction is PortDirection.INPUT}
    for role, name in (("clock", task.clock), ("reset", task.reset)):
        if name is not None and name not in inputs:
            problems.append(f"{role} {name!r} must name an input port")
    if not isinstance(task.constraints, tuple) or not all(isinstance(c, str) for c in task.constraints):
        problems.append("constraints must be a tuple of strings")
    return problems


def task_content_sha256(task: TaskSpec) -> str:
    """Versioned hash of the public task content (not of any private material)."""
    return sha256_bytes(canonical_json_bytes({"task_hash_version": TASK_HASH_VERSION, "task": task}))


# --- Provider contract records -------------------------------------------------


@dataclass(frozen=True)
class ProviderCapabilities:
    adapter_id: str
    adapter_version: str
    kind: ProviderKind
    supported_settings: tuple[str, ...]
    max_response_bytes: int
    provenance_policy: ProvenancePolicy


def check_capabilities(caps: ProviderCapabilities) -> list[str]:
    problems = []
    if not is_safe_id(caps.adapter_id) or not is_safe_id(caps.adapter_version):
        problems.append("adapter_id and adapter_version must be safe identifiers")
    if not isinstance(caps.kind, ProviderKind):
        problems.append("kind must be a ProviderKind")
    elif caps.provenance_policy is not PROVIDER_PROVENANCE_POLICIES[caps.kind]:
        problems.append(f"{caps.kind.value} adapters must declare provenance policy "
                        f"{PROVIDER_PROVENANCE_POLICIES[caps.kind].value}")
    if list(caps.supported_settings) != sorted(set(caps.supported_settings)):
        problems.append("supported_settings must be a sorted tuple without duplicates")
    if isinstance(caps.max_response_bytes, bool) or not isinstance(caps.max_response_bytes, int) \
            or caps.max_response_bytes <= 0:
        problems.append("max_response_bytes must be a positive integer")
    return problems


def unsupported_settings(settings: tuple[tuple[str, Any], ...], caps: ProviderCapabilities) -> list[str]:
    """Names of requested settings the adapter does not support. Callers reject a
    request with any; settings are never silently dropped."""
    return sorted(name for name, _ in settings if name not in caps.supported_settings)


@dataclass(frozen=True)
class GenerationRequest:
    """One provider request. Only ``provider_view()`` is sent to an adapter."""

    request_id: str
    run_id: str
    sample_id: str
    trajectory_id: str
    attempt_index: int
    task: TaskSpec
    task_sha256: str
    prompt_version: str
    prompt_text: str
    prompt_sha256: str
    model_label: str
    max_response_bytes: int
    settings: tuple[tuple[str, Any], ...]
    fingerprint_version: str
    fingerprint: str
    created_at: str
    generation_schema_version: str = GENERATION_SCHEMA_VERSION

    def provider_view(self) -> dict[str, Any]:
        """The complete provider-visible payload: public task, prompt, limits."""
        return {
            "request_id": self.request_id,
            "task": to_jsonable(self.task),
            "prompt_version": self.prompt_version,
            "prompt_text": self.prompt_text,
            "max_response_bytes": self.max_response_bytes,
            "settings": {name: value for name, value in self.settings},
        }


def request_fingerprint(task: TaskSpec, *, prompt_version: str, prompt_text: str, model_label: str,
                        max_response_bytes: int, settings: tuple[tuple[str, Any], ...]) -> str:
    """Reproducibility key shared by every adapter (M2-P4, adopted).

    Covers public task identity/content hash, exact prompt and version, model
    label, settings and output limit. Excludes per-run IDs, timestamps, adapter
    identity and local paths, so a replay matches the request it was recorded
    from. It is not proof of authorship."""
    return sha256_bytes(canonical_json_bytes({
        "fingerprint_version": FINGERPRINT_VERSION,
        "task_id": task.task_id,
        "task_revision": task.revision,
        "task_sha256": task_content_sha256(task),
        "prompt_version": prompt_version,
        "prompt_sha256": sha256_text(prompt_text),
        "model_label": model_label,
        "max_response_bytes": max_response_bytes,
        "settings": sorted([name, value] for name, value in settings),
    }))


def check_request(request: GenerationRequest) -> list[str]:
    try:  # hashes and the fingerprint below need canonical UTF-8 JSON (review M2C-R1-F1)
        canonical_json_bytes(request)
    except (UnicodeEncodeError, ValueError, TypeError) as exc:
        return [f"request content is not canonically serializable: {type(exc).__name__}"]
    problems = check_task_spec(request.task)
    for name in ("request_id", "run_id", "sample_id", "trajectory_id"):
        if not is_safe_id(getattr(request, name)):
            problems.append(f"{name} is not a safe identifier")
    if request.attempt_index != 0:
        problems.append("M2 requests are initial attempts (attempt_index 0)")
    if request.task_sha256 != task_content_sha256(request.task):
        problems.append("task_sha256 does not match the task content")
    if request.prompt_sha256 != sha256_text(request.prompt_text):
        problems.append("prompt_sha256 does not match prompt_text")
    if request.fingerprint_version != FINGERPRINT_VERSION:
        problems.append(f"fingerprint_version must be {FINGERPRINT_VERSION!r}")
    expected = request_fingerprint(request.task, prompt_version=request.prompt_version,
                                   prompt_text=request.prompt_text, model_label=request.model_label,
                                   max_response_bytes=request.max_response_bytes, settings=request.settings)
    if request.fingerprint != expected:
        problems.append("fingerprint does not match the request content")
    if request.generation_schema_version != GENERATION_SCHEMA_VERSION:
        problems.append(f"generation_schema_version must be {GENERATION_SCHEMA_VERSION!r}")
    return problems


@dataclass(frozen=True)
class ProviderError:
    code: ProviderErrorCode
    message: str


@dataclass(frozen=True)
class Usage:
    """Token usage when an adapter reports it. Offline adapters leave usage null
    unless explicitly simulated (``simulated=True``)."""

    input_tokens: int | None
    output_tokens: int | None
    simulated: bool


@dataclass(frozen=True)
class ResponseSource:
    """Original provenance of a replayed response, kept separate from the replay
    event's own IDs. New recordings use the original run ID as ``source_run_ref``."""

    source_run_ref: str
    original_response_id: str
    original_adapter_id: str
    original_kind: ProviderKind
    original_model_label: str
    original_response_sha256: str
    original_provenance: ProvenanceSource


@dataclass(frozen=True)
class GenerationResponse:
    response_id: str
    request_id: str
    adapter_id: str
    adapter_version: str
    provider_kind: ProviderKind
    model_label: str
    status: ResponseStatus
    finish_reason: FinishReason
    raw_text: str | None
    raw_sha256: str | None
    raw_bytes: int | None
    error: ProviderError | None
    latency_s: float
    provider_request_id: str | None
    usage: Usage | None
    source: ResponseSource | None
    created_at: str
    generation_schema_version: str = GENERATION_SCHEMA_VERSION


def check_response_source(source: ResponseSource) -> list[str]:
    """Internal consistency of a replay's original-source record (M2A-R3-I1).

    The original provider kind and the original provenance must describe the
    same thing: a live original is live model output, never a mock case."""
    kind, prov = source.original_kind, source.original_provenance
    if kind not in SUPPORTED_REPLAY_ORIGINS:
        return [f"replay of original kind {getattr(kind, 'value', kind)!r} is not supported "
                "(replay-of-replay is unsupported in M2)"]
    if prov is not SUPPORTED_REPLAY_ORIGINS[kind]:
        return [f"original provenance {getattr(prov, 'value', prov)!r} contradicts original kind "
                f"{kind.value!r} (expected {SUPPORTED_REPLAY_ORIGINS[kind].value!r})"]
    return []


def check_response(response: GenerationResponse) -> list[str]:
    problems = []
    for name in ("response_id", "request_id"):
        if not is_safe_id(getattr(response, name)):
            problems.append(f"{name} is not a safe identifier")
    if response.status is ResponseStatus.OK:
        if response.raw_text is None or response.error is not None:
            problems.append("ok responses carry raw_text and no error")
        elif (encoded := _utf8_or_none(response.raw_text)) is None:
            problems.append("raw_text is not encodable as UTF-8")
        elif response.raw_sha256 != sha256_bytes(encoded) or response.raw_bytes != len(encoded):
            problems.append("raw_sha256/raw_bytes do not match raw_text")
        if response.finish_reason is FinishReason.ERROR:
            problems.append("ok responses cannot finish with reason 'error'")
    else:
        if response.raw_text is not None or response.raw_sha256 is not None or response.raw_bytes is not None:
            problems.append("error responses carry no raw text")
        if response.error is None:
            problems.append("error responses need a normalized ProviderError")
        elif len(response.error.message) > MAX_PROVIDER_ERROR_MESSAGE_CHARS:
            problems.append("provider error message exceeds its bound")
        if response.finish_reason is not FinishReason.ERROR:
            problems.append("error responses finish with reason 'error'")
    if response.provider_kind is not ProviderKind.LIVE and response.usage is not None \
            and not response.usage.simulated:
        problems.append("offline adapters cannot report real token usage")
    if (response.source is not None and response.provider_kind is not ProviderKind.OFFLINE_REPLAY) or (
            response.provider_kind is ProviderKind.OFFLINE_REPLAY and response.status is ResponseStatus.OK
            and response.source is None):
        problems.append("successful replay responses require a ResponseSource; other providers cannot carry one")
    if response.source is not None:
        problems.extend(check_response_source(response.source))
    if response.latency_s < 0:
        problems.append("latency_s must be non-negative")
    if response.generation_schema_version != GENERATION_SCHEMA_VERSION:
        problems.append(f"generation_schema_version must be {GENERATION_SCHEMA_VERSION!r}")
    return problems


def classify_response(response: GenerationResponse, max_response_bytes: int) -> GenerationCategory | None:
    """Terminal category for a response that cannot proceed to extraction, or None."""
    if response.status is ResponseStatus.ERROR:
        if response.error is not None and response.error.code is ProviderErrorCode.RESPONSE_TOO_LARGE:
            return GenerationCategory.RESPONSE_TOO_LARGE
        return GenerationCategory.PROVIDER_ERROR
    if response.raw_bytes is None or response.raw_bytes > max_response_bytes:
        return GenerationCategory.RESPONSE_TOO_LARGE
    if response.finish_reason is FinishReason.LENGTH:
        return GenerationCategory.RESPONSE_TRUNCATED
    return None


# --- Candidate records -----------------------------------------------------------


@dataclass(frozen=True)
class ExtractionResult:
    """Where the candidate came from inside the raw response.

    The candidate is exactly ``raw_text.encode('utf-8')[span_start:span_end]``:
    extraction removes only the documented envelope and never rewrites bytes."""

    status: ExtractionStatus
    method: ExtractionMethod
    extractor_version: str
    span_start: int | None
    span_end: int | None
    candidate_sha256: str | None
    candidate_size: int | None
    diagnostics: tuple[str, ...] = ()


def check_extraction(result: ExtractionResult, raw_text: str | None = None) -> list[str]:
    problems = []
    has_span = None not in (result.span_start, result.span_end, result.candidate_sha256, result.candidate_size)
    if result.status is ExtractionStatus.OK:
        if not has_span or result.method is ExtractionMethod.NONE:
            problems.append("ok extraction needs a method, byte span, hash and size")
        elif not all(_is_count(v) for v in (result.span_start, result.span_end, result.candidate_size)) \
                or not _is_sha256(result.candidate_sha256):
            problems.append("span offsets and size must be non-negative integers and the hash a sha256")
        elif not result.span_start < result.span_end \
                or result.candidate_size != result.span_end - result.span_start:
            problems.append("byte span is empty or inconsistent with candidate_size")
        elif raw_text is not None:
            # Explicit bounds: Python slicing clamps at the end of the data, so an
            # out-of-range span would otherwise hash the shorter real slice
            # (review M2A-R1-I2).
            raw = _utf8_or_none(raw_text)
            if raw is None:
                problems.append("raw_text is not encodable as UTF-8")
            elif result.span_end > len(raw):
                problems.append(f"byte span ends at {result.span_end}, beyond the {len(raw)}-byte raw response")
            elif sha256_bytes(raw[result.span_start:result.span_end]) != result.candidate_sha256:
                problems.append("candidate_sha256 does not match the recorded span of the raw response")
    elif any(v is not None for v in (result.span_start, result.span_end, result.candidate_sha256,
                                       result.candidate_size)):
        problems.append("failed or skipped extraction must not record a candidate")
    if not _bounded(result.diagnostics):
        problems.append("extraction diagnostics exceed their bound")
    return problems


@dataclass(frozen=True)
class InterfaceCheck:
    status: InterfaceStatus
    expected_top: str
    expected_ports: tuple[PortSpec, ...]
    observed_top: str | None = None
    observed_ports: tuple[PortSpec, ...] | None = None
    diagnostics: tuple[str, ...] = ()


@dataclass(frozen=True)
class AdmissionCheck:
    """Result of M1's ``screen_candidate_rtl`` on the exact candidate bytes."""

    status: StageStatus
    violations: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReviewedFixtureEvidence:
    """Match between a candidate and an entry of the closed reviewed-fixture
    registry (supplied by M2-C)."""

    registry_id: str
    case_id: str
    fixture_ref: str
    expected_sha256: str
    observed_sha256: str

    @property
    def matched(self) -> bool:
        return _is_sha256(self.expected_sha256) and self.expected_sha256 == self.observed_sha256


@dataclass(frozen=True)
class Provenance:
    source: ProvenanceSource
    adapter_id: str
    case_id: str | None
    reviewed_fixture: ReviewedFixtureEvidence | None
    replay_source: ResponseSource | None
    basis: str


@dataclass(frozen=True)
class Candidate:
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
    generation_schema_version: str = GENERATION_SCHEMA_VERSION


def _team_authored_evidence_problems(candidate: Candidate) -> list[str]:
    prov = candidate.provenance
    if prov.source is ProvenanceSource.MOCK_CASE:
        pass
    elif prov.source is ProvenanceSource.REPLAY_RECORD and prov.replay_source is not None \
            and prov.replay_source.original_provenance is ProvenanceSource.MOCK_CASE \
            and prov.replay_source.original_kind is ProviderKind.OFFLINE_MOCK:
        pass
    else:
        return ["team_authored origin requires a reviewed mock case (directly or replayed)"]
    evidence = prov.reviewed_fixture
    if evidence is None:
        return ["team_authored origin requires reviewed-fixture evidence"]
    if not evidence.matched or evidence.observed_sha256 != candidate.candidate_sha256:
        return ["team_authored origin requires candidate bytes matching the reviewed fixture"]
    return []


def check_candidate_consistency(candidate: Candidate) -> list[str]:
    """Internal consistency of a candidate record.

    Consistency is not authority: a stored or replayed record that passes this
    check grants nothing. The controller must re-derive origin from the closed
    reviewed-fixture registry and the exact candidate bytes before any execution;
    ``Candidate.origin`` is an output it records, never an input it trusts."""
    problems = []
    for name in ("candidate_id", "run_id", "task_id", "sample_id", "trajectory_id", "request_id", "response_id"):
        if not is_safe_id(getattr(candidate, name)):
            problems.append(f"{name} is not a safe identifier")
    if candidate.attempt_index != 0 or candidate.parent_candidate_id is not None:
        problems.append("M2 candidates are initial attempts: attempt_index 0, no parent")
    has_bytes = candidate.extraction is ExtractionStatus.OK
    recorded = (candidate.candidate_ref, candidate.candidate_sha256, candidate.candidate_size)
    if has_bytes:
        if not is_safe_relative_ref(candidate.candidate_ref) or not _is_sha256(candidate.candidate_sha256) \
                or not isinstance(candidate.candidate_size, int) or candidate.candidate_size <= 0:
            problems.append("an extracted candidate needs a safe relative ref, sha256 and size")
    elif any(v is not None for v in recorded):
        problems.append("no candidate file/hash may be recorded when extraction did not succeed")
    if not has_bytes and (candidate.interface is not InterfaceStatus.NOT_RUN
                          or candidate.admission is not StageStatus.NOT_RUN):
        problems.append("interface/admission checks cannot run without candidate bytes")
    if candidate.origin is None:
        # Admission precedes provenance. A blocked candidate records successful
        # lexical admission with no origin or reviewed-fixture evidence. The
        # terminal stage and origin must subsequently agree in check_attempt_links.
        if has_bytes and candidate.admission is StageStatus.OK and candidate.provenance.reviewed_fixture is not None:
            problems.append("an admitted candidate with reviewed-fixture evidence needs a resolved origin")
    elif candidate.origin is CandidateOrigin.TEAM_AUTHORED:
        problems.extend(_team_authored_evidence_problems(candidate))
    prov = candidate.provenance
    if prov.replay_source is not None:
        problems.extend(check_response_source(prov.replay_source))
    # Either signal of live origin is enough; a contradictory pair is rejected above.
    if prov.source is ProvenanceSource.LIVE_RESPONSE or (
            prov.replay_source is not None
            and (prov.replay_source.original_provenance is ProvenanceSource.LIVE_RESPONSE
                 or prov.replay_source.original_kind is ProviderKind.LIVE)):
        if candidate.origin not in (None, CandidateOrigin.MODEL_GENERATED):
            problems.append("live model output (direct or replayed) is always model_generated")
    if (prov.replay_source is not None) != (prov.source is ProvenanceSource.REPLAY_RECORD):
        problems.append("replay provenance, and only replay provenance, carries a ResponseSource")
    if candidate.generation_schema_version != GENERATION_SCHEMA_VERSION:
        problems.append(f"generation_schema_version must be {GENERATION_SCHEMA_VERSION!r}")
    return problems


# --- One-shot result ---------------------------------------------------------------


@dataclass(frozen=True)
class StageRecord:
    """One generation stage. For ``verification``, ``ok`` means the public M1
    verifier was invoked and returned a record; the outcome is the category.
    Generate-only replay may save RTL after a failed provenance check."""

    stage: GenerationStage
    status: StageStatus
    category: str | None = None
    message: str = ""
    duration_s: float | None = None


@dataclass(frozen=True)
class ArtifactRef:
    name: str
    path: str
    sha256: str | None = None


@dataclass(frozen=True)
class OneShotResult:
    """Terminal record of one M2 one-shot attempt: one provider call, one sample,
    attempt 0, no transport retries, no repairs."""

    run_id: str
    task_id: str
    sample_id: str
    trajectory_id: str
    request_id: str
    response_id: str
    candidate_id: str | None
    mode: GenerationMode
    stages: tuple[StageRecord, ...]
    terminal_stage: GenerationStage
    verdict: Verdict
    category: str
    verification: VerificationResult | None
    verification_ref: str | None
    provider_calls: int
    transport_retries: int
    repair_attempts: int
    started_at: str
    finished_at: str
    duration_s: float
    artifacts: tuple[ArtifactRef, ...] = ()
    generation_schema_version: str = GENERATION_SCHEMA_VERSION


def _expected_terminal(result: OneShotResult) -> tuple[GenerationStage, StageStatus, Verdict] | str:
    """(stage, status, verdict) required by the category, or a problem string."""
    gen_values = {c.value: c for c in GenerationCategory}
    if result.category in gen_values:
        return GENERATION_OUTCOMES[gen_values[result.category]]
    stage, status, category, verdict = ADMISSION_REJECTION_OUTCOME
    if result.terminal_stage is stage and result.category == category.value:
        return stage, status, verdict
    if result.terminal_stage is GenerationStage.VERIFICATION:
        if result.verification is None:
            return "a verification outcome needs the embedded M1 VerificationResult"
        if result.category != result.verification.failure_category.value:
            return "category must equal the M1 verification category unchanged"
        return GenerationStage.VERIFICATION, StageStatus.OK, result.verification.verdict
    return f"category {result.category!r} is not valid at stage {result.terminal_stage.value}"


def _generation_only_without_authority(result: OneShotResult, record: StageRecord) -> bool:
    return (result.mode is GenerationMode.GENERATE_ONLY
            and result.category == GenerationCategory.GENERATION_ONLY.value
            and record.stage is GenerationStage.PROVENANCE
            and record.status is StageStatus.FAILED
            and record.category == GenerationCategory.PROVENANCE_BLOCKED.value)


def check_one_shot_result(result: OneShotResult) -> list[str]:
    """Internal consistency of a one-shot result (see check_candidate_consistency
    for why consistency is not authority)."""
    problems = []
    for name in ("run_id", "task_id", "sample_id", "trajectory_id", "request_id", "response_id"):
        if not is_safe_id(getattr(result, name)):
            problems.append(f"{name} is not a safe identifier")
    if (result.provider_calls, result.transport_retries, result.repair_attempts) != (1, 0, 0):
        problems.append("M2 one-shot: exactly one provider call, zero retries, zero repairs")
    if tuple(s.stage for s in result.stages) != GENERATION_STAGE_ORDER:
        return problems + ["stages must list every generation stage once, in order"]
    expected = _expected_terminal(result)
    if isinstance(expected, str):
        return problems + [expected]
    stage, status, verdict = expected
    if result.terminal_stage is not stage:
        problems.append(f"category {result.category!r} terminates at stage {stage.value}")
    if result.verdict is not verdict:
        problems.append(f"category {result.category!r} requires verdict {verdict.value}")
    t = GENERATION_STAGE_ORDER.index(result.terminal_stage)
    for i, record in enumerate(result.stages):
        if i < t and record.status is not StageStatus.OK and not _generation_only_without_authority(result, record):
            problems.append(f"stage {record.stage.value} precedes the terminal stage and must be ok")
        if i > t and record.status is not StageStatus.NOT_RUN:
            problems.append(f"stage {record.stage.value} follows the terminal stage and must be not_run")
    terminal = result.stages[t]
    if terminal.status is not status or terminal.category != result.category:
        problems.append("terminal stage record must carry the terminal status and category")
    runs_verifier = result.terminal_stage is GenerationStage.VERIFICATION and \
        result.category not in {c.value for c in GenerationCategory}
    if runs_verifier:
        if result.mode is not GenerationMode.VERIFY:
            problems.append("the verifier only runs in verify mode")
        if result.verification.task_id != result.task_id:
            problems.append("the embedded M1 record is for a different task (review M2A-R1-I3)")
        if result.verification.schema_version != SCHEMA_VERSION:
            problems.append(f"embedded M1 record must keep schema_version {SCHEMA_VERSION!r}")
        if not is_safe_relative_ref(result.verification_ref):
            problems.append("verification_ref must be a safe relative reference")
    elif result.verification is not None or result.verification_ref is not None:
        problems.append("no M1 record may be attached when the verifier did not run")
    if result.category == GenerationCategory.GENERATION_ONLY.value and result.mode is not GenerationMode.GENERATE_ONLY:
        problems.append("generation_only results come from generate_only mode")
    if (result.candidate_id is None) != (result.terminal_stage is GenerationStage.PROVIDER):
        problems.append("a candidate record exists exactly when the provider stage succeeded")
    for ref in result.artifacts:
        if not is_safe_id(ref.name) or not is_safe_relative_ref(ref.path) or \
                (ref.sha256 is not None and not _is_sha256(ref.sha256)):
            problems.append(f"artifact reference {ref.name!r} is unsafe or malformed")
    if result.duration_s < 0:
        problems.append("duration_s must be non-negative")
    if result.generation_schema_version != GENERATION_SCHEMA_VERSION:
        problems.append(f"generation_schema_version must be {GENERATION_SCHEMA_VERSION!r}")
    return problems


def check_attempt_links(request: GenerationRequest, response: GenerationResponse,
                        candidate: Candidate | None, result: OneShotResult) -> list[str]:
    """Cross-record consistency for one attempt: IDs and references resolve, and
    the candidate's statuses agree with the result's stage records.

    Like the other check_* functions this is consistency, not authority."""
    problems = []
    shared = ("run_id", "sample_id", "trajectory_id")
    for name in shared:
        if getattr(request, name) != getattr(result, name):
            problems.append(f"request and result disagree on {name}")
    if request.task.task_id != result.task_id:
        problems.append("request and result disagree on task_id")
    if response.request_id != request.request_id or result.request_id != request.request_id:
        problems.append("request_id does not resolve across request, response and result")
    if result.response_id != response.response_id:
        problems.append("result.response_id does not match the response")
    stages = {s.stage: s for s in result.stages}

    provider_category = classify_response(response, request.max_response_bytes)
    provider_ok = provider_category is None
    if provider_ok != (stages[GenerationStage.PROVIDER].status is StageStatus.OK):
        problems.append("provider stage status disagrees with the response")
    elif not provider_ok and result.category != provider_category.value:
        problems.append(f"response classifies as {provider_category.value}, result says {result.category}")

    if candidate is None:
        if result.candidate_id is not None:
            problems.append("result references a candidate record that was not supplied")
        return problems
    if candidate.candidate_id != result.candidate_id:
        problems.append("result.candidate_id does not match the candidate")
    if (candidate.request_id, candidate.response_id) != (request.request_id, response.response_id):
        problems.append("candidate does not reference this request and response")
    if candidate.task_id != result.task_id or any(getattr(candidate, n) != getattr(result, n) for n in shared):
        problems.append("candidate and result disagree on task/run/sample/trajectory IDs")
    # The candidate's provenance must describe the response it came from
    # (review M2A-R1-I3): same transport kind, same adapter, same replay source.
    prov = candidate.provenance
    expected_source = PROVENANCE_SOURCE_FOR_KIND.get(response.provider_kind)
    if prov.source is not expected_source:
        problems.append(f"candidate provenance {getattr(prov.source, 'value', prov.source)!r} contradicts a "
                        f"{getattr(response.provider_kind, 'value', response.provider_kind)!r} response")
    if prov.adapter_id != response.adapter_id:
        problems.append("candidate provenance names a different adapter than the response")
    if prov.replay_source != response.source:
        problems.append("candidate replay source differs from the response's recorded source")

    def agree(stage: GenerationStage, ok: bool, not_run: bool, failure: str | None) -> None:
        record = stages[stage]
        expected = StageStatus.OK if ok else StageStatus.NOT_RUN if not_run else None
        if expected is not None and record.status is not expected:
            problems.append(f"{stage.value} stage status disagrees with the candidate record")
        if expected is None and (record.status is StageStatus.OK or record.status is StageStatus.NOT_RUN
                                 or record.category != failure):
            problems.append(f"{stage.value} stage outcome disagrees with the candidate record")

    ext = candidate.extraction
    agree(GenerationStage.EXTRACTION, ext is ExtractionStatus.OK, ext is ExtractionStatus.NOT_RUN,
          EXTRACTION_FAILURE_CATEGORIES[ext].value if ext in EXTRACTION_FAILURE_CATEGORIES else None)
    itf = candidate.interface
    agree(GenerationStage.INTERFACE, itf is InterfaceStatus.OK, itf is InterfaceStatus.NOT_RUN,
          INTERFACE_FAILURE_CATEGORIES[itf].value if itf in INTERFACE_FAILURE_CATEGORIES else None)
    adm = candidate.admission
    agree(GenerationStage.ADMISSION, adm is StageStatus.OK, adm is StageStatus.NOT_RUN,
          ADMISSION_REJECTION_OUTCOME[2].value if adm is StageStatus.FAILED else None)
    # Playback of a stored mock can complete in generate-only mode even when
    # the original authorship cannot be authenticated from the recording.
    untrusted_playback = (
        result.mode is GenerationMode.GENERATE_ONLY and result.category == GenerationCategory.GENERATION_ONLY.value
        and candidate.origin is None and prov.source is ProvenanceSource.REPLAY_RECORD
        and prov.reviewed_fixture is None and prov.replay_source is not None
        and prov.replay_source.original_kind is ProviderKind.OFFLINE_MOCK
    )
    provenance_stage = stages[GenerationStage.PROVENANCE]
    if _generation_only_without_authority(result, provenance_stage) != untrusted_playback:
        problems.append("only stored mock playback without an origin can continue after a failed provenance check")
    if (provenance_stage.status is StageStatus.OK) != (candidate.origin is not None):
        problems.append("an origin is recorded exactly when the provenance stage succeeded")
    if result.verification is not None:
        if result.verification.task_id != request.task.task_id:
            problems.append("the embedded M1 record is for a different task than the request")
        if result.verification.candidate_origin is not candidate.origin:
            problems.append("the M1 record was verified with a different origin than the candidate's")
        if result.verification.candidate_source.sha256 != candidate.candidate_sha256:
            problems.append("the M1 record verified different bytes than the candidate's")
    return problems

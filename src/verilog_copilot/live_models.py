"""Live demo L1 contracts: live schema "1" and isolated-verification schema "1".

Pure data and validation for the proposed live Claude demo
(docs/milestones/M3_LIVE_DEMO_PLAN.md, slice L1; proposals in DECISIONS section 10).
Nothing here calls a provider, launches a process or reads a credential.

Compatibility with the approved offline records (none of them change):

* M1 ``VerificationResult`` stays schema "3" and keeps refusing model-generated RTL.
  An isolated run has its own record, ``IsolatedVerificationResult``. It reuses
  M1's ``StageResult``, ``CheckerSummary`` and ``FailureCategory`` but is never a
  ``VerificationResult``, so the offline repair validators and writer, which
  type-check that class, cannot accept it.
* M2 generation schema "1" and M3 repair schema "1" keep their meaning. Offline
  repair still allows only the scripted mock, and ``repair_models.is_repairable``
  still requires team-authored verification. Live runs get their own
  configuration (``LiveRunConfig``, no fixture sequence), limits (``LiveLimits``),
  attempt/result envelope and repairability rule (``is_live_repairable``).
* Live model output is always ``model_generated``, including after repair and
  replay. Permission to execute it in isolation is a separate fact: an adopted
  policy plus a qualified execution profile. Both registries were empty in L1
  (Q05 open); since the LD-D5 enablement they hold exactly policy "1" and the
  single daemon-bound Mac profile, so only that host can execute or repair.

Consistency is not authority. The ``check_*`` functions validate a record's
internal consistency. A deserialized receipt or result grants nothing: the live
controller (L4) must derive execution authority from the host's own launch and
the registries below, never from stored JSON.

Boundaries: imports only ``verilog_copilot.models`` and
``verilog_copilot.repair_models`` (no tools, config, storage, controller or
SDK). A test pins this.
"""

from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

from verilog_copilot import models as m
from verilog_copilot.models import (
    ArtifactRef,
    CandidateOrigin,
    CheckerSummary,
    FailureCategory,
    FileRecord,
    GenerationCategory,
    GenerationResponse,
    GenerationStage,
    ProcessResult,
    ProviderKind,
    ResponseStatus,
    StageRecord,
    StageResult,
    StageStatus,
    Usage,
    Verdict,
)
from verilog_copilot.repair_models import (
    DEFAULT_REPAIR_LIMITS,
    PROVIDER_STAGE_CATEGORIES,
    AttemptOutcome,
    RepairStopReason,
)

LIVE_SCHEMA_VERSION = "1"
ISOLATED_SCHEMA_VERSION = "1"
LIVE_LAYOUT_VERSION = "1"
# Version of the proposed execution-isolation policy (DECISIONS LD-P3/LD-P9).
EXECUTION_POLICY_VERSION = "1"

# Mirrors config._MODEL_LABEL_RE; config imports tool code, so it is not imported.
_MODEL_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,127}")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_MAX_LABEL_CHARS = 200
_MIB = 1024 * 1024


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    """A real int or finite float, never a bool."""
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and math.isfinite(value))


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256_RE.fullmatch(value) is not None


def _is_text(value: object) -> bool:
    """A str that encodes as UTF-8, so canonical JSON and hashes cannot raise
    (a lone surrogate from decoded JSON is rejected; review M3L1-R1-I3)."""
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _is_label(value: object) -> bool:
    """Bounded single-line UTF-8 text such as a tool version or runtime name."""
    return _is_text(value) and 0 < len(value) <= _MAX_LABEL_CHARS and not _CONTROL_RE.search(value)


def _is_true(value: object) -> bool:
    return value is True


# =============================================================================
# Model profile and settings (DECISIONS C16/C19; LD-P2)
# =============================================================================

LIVE_PROVIDER = "anthropic"
LIVE_API = "messages"
LIVE_MODEL = "claude-opus-5-5"
LIVE_EFFORT = "high"
# The adapter (L2) reads the key from this backend environment variable. Only the
# name is part of the contract: no record has a field that could hold the value.
CREDENTIAL_ENV_VAR = "ANTHROPIC_API_KEY"
LIVE_SUPPORTED_TASKS = ("adder4",)
# A user-described task (custom_spec v1 §4.2): generate_only only, never verified.
# custom_spec.is_custom_task_id uses the same pattern; it cannot be imported
# here, because custom_spec imports this module.
CUSTOM_TASK_ID_RE = m.CUSTOM_TASK_ID_RE  # the one definition lives in models (demo_v1 §3.2)


def is_custom_live_task_id(value: object) -> bool:
    """``custom-`` plus exactly 16 lowercase hex digits (full match)."""
    return m.is_custom_task_id(value)


@dataclass(frozen=True)
class LiveModelProfile:
    """The selected live profile. C19 fixes the model and effort; a different
    value is rejected, never silently substituted."""

    provider: str = LIVE_PROVIDER
    api: str = LIVE_API
    model: str = LIVE_MODEL
    effort: str = LIVE_EFFORT


SELECTED_PROFILE = LiveModelProfile()


def check_live_profile(profile: LiveModelProfile) -> list[str]:
    if not isinstance(profile, LiveModelProfile):
        return [f"expected LiveModelProfile, got {type(profile).__name__}"]
    problems = []
    for name in ("provider", "api", "model", "effort"):
        if getattr(profile, name) != getattr(SELECTED_PROFILE, name):
            problems.append(f"profile.{name} must be {getattr(SELECTED_PROFILE, name)!r} (DECISIONS C16/C19)")
    return problems


# Allowlist of request settings, sorted by name. Model and effort identity plus the
# output-token cap travel in the M2/M3 request ``settings`` so the existing request
# fingerprint covers them unchanged. Every other setting (sampling controls,
# thinking configuration, tools, service tier, ...) is rejected. L2 must re-check
# this list against the official Opus 5.5 documentation before the first call.
LIVE_SETTING_NAMES = ("effort", "max_output_tokens")


def live_settings(limits: LiveLimits, profile: LiveModelProfile = SELECTED_PROFILE) -> tuple[tuple[str, Any], ...]:
    """The exact settings every live request carries."""
    return (("effort", profile.effort), ("max_output_tokens", limits.max_output_tokens))


def check_live_settings(settings: object, limits: LiveLimits) -> list[str]:
    if not isinstance(settings, tuple) or not all(
            isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in settings):
        return ["settings must be a tuple of (name, value) pairs with string names"]
    names = tuple(name for name, _ in settings)
    if names != LIVE_SETTING_NAMES:
        unsupported = sorted(set(names) - set(LIVE_SETTING_NAMES))
        detail = f"; unsupported: {', '.join(unsupported)}" if unsupported else ""
        return [f"live settings must be exactly {', '.join(LIVE_SETTING_NAMES)}, in that order{detail}"]
    if settings != live_settings(limits):
        return ["live settings must carry the selected effort and limits.max_output_tokens"]
    return []


def check_live_request_identity(model_label: object, settings: object, max_response_bytes: object,
                                limits: LiveLimits) -> list[str]:
    """Live-profile fields shared by the initial ``GenerationRequest`` and a
    ``RepairRequest``. The M2/M3 request validators still check the rest."""
    problems = []
    if model_label != LIVE_MODEL:
        problems.append(f"model_label must be {LIVE_MODEL!r}")
    problems.extend(check_live_settings(settings, limits))
    if max_response_bytes != limits.max_response_bytes:
        problems.append("max_response_bytes must equal limits.max_response_bytes")
    return problems


def check_live_response(response: GenerationResponse, limits: LiveLimits) -> list[str]:
    """A normalized live response: the M2 response rules plus live identity.

    Usage is the provider's report or None when unavailable (never zero, never
    simulated). Thinking blocks are not response text: the adapter keeps only text
    blocks, so ``raw_text`` is never thinking content."""
    if not isinstance(response, GenerationResponse):
        return [f"expected GenerationResponse, got {type(response).__name__}"]
    problems = m.check_response(response)
    if response.provider_kind is not ProviderKind.LIVE:
        problems.append("a live response has provider_kind 'live'")
    if response.model_label != LIVE_MODEL:
        problems.append(f"model_label must be {LIVE_MODEL!r}")
    if response.source is not None:
        problems.append("a live response has no replay source")
    problems.extend(_usage_problems(response.usage, limits))
    if response.status is ResponseStatus.OK and _is_int(response.raw_bytes) \
            and response.raw_bytes > limits.max_response_bytes:
        problems.append("raw_bytes exceeds limits.max_response_bytes")
    return problems


def _usage_problems(usage: object, limits: LiveLimits) -> list[str]:
    if usage is None:
        return []
    if not isinstance(usage, Usage):
        return ["usage must be a Usage record or None"]
    problems = []
    if usage.simulated is not False:
        problems.append("live usage is the provider's report, never simulated")
    for name in ("input_tokens", "output_tokens"):
        value = getattr(usage, name)
        if value is not None and (not _is_int(value) or value < 0):
            problems.append(f"usage.{name} must be a non-negative integer or None")
    if _is_int(usage.output_tokens) and usage.output_tokens > limits.max_output_tokens:
        problems.append("usage.output_tokens exceeds limits.max_output_tokens")
    return problems


# =============================================================================
# Live limits (LD-P5, proposed; Q02 must confirm before paid calls)
# =============================================================================


@dataclass(frozen=True)
class LiveLimits:
    """Live trajectory budgets. A separate type from ``RepairLimits``: offline
    defaults (180 s trajectory) are unchanged, and neither validator accepts the
    other's type. Each value may be lowered, never raised above
    ``PROPOSED_LIVE_LIMITS``. Sizes are encoded bytes; times are monotonic seconds.

    Inference calls and token-count preflight calls are counted separately. Both
    the counted input tokens and the byte limits apply."""

    max_repairs: int = 2
    max_inference_calls: int = 3
    transport_retries: int = 0
    max_token_count_calls: int = 3
    max_input_tokens: int = 16_384
    max_output_tokens: int = 8_192  # covers thinking plus text
    inference_timeout_s: float = 90.0
    token_count_timeout_s: float = 10.0
    trajectory_deadline_s: float = 600.0
    compile_timeout_s: float = 30.0
    simulation_timeout_s: float = 10.0
    max_transport_bytes: int = 2 * _MIB  # all streamed content, including thinking/events
    # Retained from the adopted offline evidence limits (DECISIONS section 8 / M3-P6).
    max_feedback_entries: int = DEFAULT_REPAIR_LIMITS.max_feedback_entries
    max_feedback_bytes: int = DEFAULT_REPAIR_LIMITS.max_feedback_bytes
    max_stream_bytes: int = DEFAULT_REPAIR_LIMITS.max_stream_bytes
    max_artifact_bytes: int = DEFAULT_REPAIR_LIMITS.max_artifact_bytes
    terminal_reserve_bytes: int = DEFAULT_REPAIR_LIMITS.terminal_reserve_bytes
    max_task_bytes: int = DEFAULT_REPAIR_LIMITS.max_task_bytes
    max_prompt_bytes: int = DEFAULT_REPAIR_LIMITS.max_prompt_bytes
    max_response_bytes: int = DEFAULT_REPAIR_LIMITS.max_response_bytes
    max_candidate_bytes: int = DEFAULT_REPAIR_LIMITS.max_candidate_bytes


PROPOSED_LIVE_LIMITS = LiveLimits()
_LIVE_INT_LIMITS = tuple(f.name for f in dataclasses.fields(LiveLimits) if f.type == "int")
_LIVE_TIME_LIMITS = tuple(f.name for f in dataclasses.fields(LiveLimits) if f.type == "float")
_ZERO_FLOOR = ("max_repairs", "transport_retries")


def check_live_limits(limits: LiveLimits) -> list[str]:
    if not isinstance(limits, LiveLimits):
        return [f"expected LiveLimits, got {type(limits).__name__}"]
    problems = []
    for name in _LIVE_INT_LIMITS:
        value, ceiling = getattr(limits, name), getattr(PROPOSED_LIVE_LIMITS, name)
        floor = 0 if name in _ZERO_FLOOR else 1
        if not _is_int(value) or not floor <= value <= ceiling:
            problems.append(f"limits.{name} must be an integer in [{floor}, {ceiling}]")
    for name in _LIVE_TIME_LIMITS:
        value, ceiling = getattr(limits, name), getattr(PROPOSED_LIVE_LIMITS, name)
        if not _is_number(value) or not 0 < value <= ceiling:
            problems.append(f"limits.{name} must be a finite number in (0, {ceiling:g}]")
    if problems:
        return problems
    if limits.transport_retries != 0:
        problems.append("limits.transport_retries is fixed at 0")
    if limits.max_inference_calls != limits.max_repairs + 1:
        problems.append("limits.max_inference_calls must equal limits.max_repairs + 1 (one initial call)")
    if limits.max_token_count_calls != limits.max_inference_calls:
        problems.append("limits.max_token_count_calls must equal limits.max_inference_calls "
                        "(one input-token preflight per inference call)")
    for name in ("inference_timeout_s", "token_count_timeout_s", "compile_timeout_s", "simulation_timeout_s"):
        if getattr(limits, name) > limits.trajectory_deadline_s:
            problems.append(f"limits.{name} cannot exceed limits.trajectory_deadline_s")
    if limits.max_response_bytes > limits.max_transport_bytes:
        problems.append("limits.max_response_bytes cannot exceed limits.max_transport_bytes")
    if limits.max_stream_bytes > limits.max_artifact_bytes:
        problems.append("limits.max_stream_bytes cannot exceed limits.max_artifact_bytes")
    if limits.terminal_reserve_bytes >= limits.max_artifact_bytes:
        problems.append("limits.terminal_reserve_bytes must be smaller than limits.max_artifact_bytes")
    if limits.max_candidate_bytes > limits.max_response_bytes:
        problems.append("limits.max_candidate_bytes cannot exceed limits.max_response_bytes")
    if limits.max_feedback_bytes > limits.max_prompt_bytes:
        problems.append("limits.max_feedback_bytes cannot exceed limits.max_prompt_bytes")
    return problems


# =============================================================================
# Spend reservation (LD-P5, proposed; not approved spend)
# =============================================================================

MICROUSD_PER_USD = 1_000_000
_TOKENS_PER_MTOK = 1_000_000


@dataclass(frozen=True)
class PricingSnapshot:
    """Base per-million-token rates used for a conservative local reservation.
    A dated planning input, not an invoice: recheck before use."""

    model: str = LIVE_MODEL
    input_microusd_per_mtok: int = 4 * MICROUSD_PER_USD
    output_microusd_per_mtok: int = 20 * MICROUSD_PER_USD
    checked_on: str = "2026-11-23"
    source_url: str = "https://platform.claude.com/docs/en/about-claude/pricing"


@dataclass(frozen=True)
class SpendPolicy:
    """Local spend controls: the defaults are the current new-run policy (LD-D7:
    US$20 total, with LD-D4's US$5 per session and US$1 per run). A local ledger is
    not an account-wide billing cap."""

    development_ceiling_microusd: int = 20 * MICROUSD_PER_USD
    session_ceiling_microusd: int = 5 * MICROUSD_PER_USD
    trajectory_reservation_microusd: int = 1 * MICROUSD_PER_USD
    pricing: PricingSnapshot = field(default_factory=PricingSnapshot)


# The bound for every new run, configuration and reservation (LD-D7, contract demo_v1 §10).
CURRENT_SPEND_POLICY = SpendPolicy()
# Upper bounds for validating stored records only: results written under LD-D4's US$25
# total stay readable. Never pass these to authorize a new run or reservation.
HISTORICAL_SPEND_BOUNDS = SpendPolicy(development_ceiling_microusd=25 * MICROUSD_PER_USD)
# The older exported name; an alias of the current policy.
PROPOSED_SPEND_POLICY = CURRENT_SPEND_POLICY


def _ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def worst_case_inference_microusd(limits: LiveLimits, pricing: PricingSnapshot) -> int:
    """Base-rate ceiling of every permitted inference call at its token caps,
    rounded up. Token-count preflight calls are not priced here; they are counted
    separately."""
    per_call = (limits.max_input_tokens * pricing.input_microusd_per_mtok
                + limits.max_output_tokens * pricing.output_microusd_per_mtok)
    return _ceil_div(limits.max_inference_calls * per_call, _TOKENS_PER_MTOK)


def usage_estimate_microusd(input_tokens: int, output_tokens: int, pricing: PricingSnapshot) -> int:
    """Estimate from provider-reported usage, rounded up. Recorded separately
    from the usage itself, together with the pricing date."""
    return _ceil_div(input_tokens * pricing.input_microusd_per_mtok
                     + output_tokens * pricing.output_microusd_per_mtok, _TOKENS_PER_MTOK)


def check_pricing(pricing: PricingSnapshot) -> list[str]:
    if not isinstance(pricing, PricingSnapshot):
        return [f"expected PricingSnapshot, got {type(pricing).__name__}"]
    problems = []
    if pricing.model != LIVE_MODEL:
        problems.append(f"pricing.model must be {LIVE_MODEL!r}")
    for name in ("input_microusd_per_mtok", "output_microusd_per_mtok"):
        if not _is_int(getattr(pricing, name)) or getattr(pricing, name) <= 0:
            problems.append(f"pricing.{name} must be a positive integer")
    if not isinstance(pricing.checked_on, str) or not _DATE_RE.fullmatch(pricing.checked_on):
        problems.append("pricing.checked_on must be a YYYY-MM-DD date")
    if not isinstance(pricing.source_url, str) or not pricing.source_url.startswith("https://"):
        problems.append("pricing.source_url must be an https URL")
    return problems


def check_spend_policy(policy: SpendPolicy, limits: LiveLimits, *,
                       bounds: SpendPolicy = CURRENT_SPEND_POLICY) -> list[str]:
    """Problems with ``policy``. Each amount is bounded by ``bounds``: the current
    new-run policy unless a reader of stored records names
    ``HISTORICAL_SPEND_BOUNDS`` explicitly."""
    if not isinstance(policy, SpendPolicy):
        return [f"expected SpendPolicy, got {type(policy).__name__}"]
    problems = check_pricing(policy.pricing)
    names = ("trajectory_reservation_microusd", "session_ceiling_microusd", "development_ceiling_microusd")
    which = "historical record" if bounds == HISTORICAL_SPEND_BOUNDS else "current new-run"
    for name in names:
        value, bound = getattr(policy, name), getattr(bounds, name)
        if not _is_int(value) or not 0 < value <= bound:
            problems.append(f"spend.{name} must be a positive integer no larger than the {which} bound "
                            f"({bound} µUSD)")
    if problems:
        return problems
    if not policy.trajectory_reservation_microusd <= policy.session_ceiling_microusd \
            <= policy.development_ceiling_microusd:
        problems.append("spend ceilings must satisfy trajectory <= session <= development")
    if isinstance(limits, LiveLimits) and not check_live_limits(limits) and \
            policy.trajectory_reservation_microusd < worst_case_inference_microusd(limits, policy.pricing):
        problems.append("spend.trajectory_reservation_microusd is below the worst-case inference ceiling")
    return problems


# =============================================================================
# Live run configuration (private; never sent to a provider)
# =============================================================================


class LiveMode(str, Enum):
    """``generate_only`` saves RTL without launching any HDL tool.
    ``verify_isolated`` may execute only through a qualified isolated profile."""

    GENERATE_ONLY = "generate_only"
    VERIFY_ISOLATED = "verify_isolated"


@dataclass(frozen=True)
class LiveRunConfig:
    """Private configuration of one live run.

    Unlike ``RepairConfig`` there is no fixture-sequence, mock-case or replay
    field: a live run never pretends to be a reviewed fixture. There is no
    credential field either. ``execution_profile_id`` names a private execution
    profile; naming one grants nothing (see ``execution_gate``)."""

    task_id: str
    mode: LiveMode
    output_dir: Path
    execution_profile_id: str | None = None
    profile: LiveModelProfile = field(default_factory=LiveModelProfile)
    limits: LiveLimits = field(default_factory=LiveLimits)
    spend: SpendPolicy = field(default_factory=SpendPolicy)


def check_live_config(config: LiveRunConfig) -> list[str]:
    if not isinstance(config, LiveRunConfig):
        return [f"expected LiveRunConfig, got {type(config).__name__}"]
    problems = []
    custom = is_custom_live_task_id(config.task_id)
    if config.task_id not in LIVE_SUPPORTED_TASKS and not custom:
        problems.append(f"task_id must be one of: {', '.join(LIVE_SUPPORTED_TASKS)}, or a custom task id "
                        "(custom- plus 16 lowercase hex digits)")
    if custom and config.mode is not LiveMode.GENERATE_ONLY:
        problems.append("a custom task runs only in generate_only mode: no trusted checker exists for it")
    if not isinstance(config.mode, LiveMode):
        problems.append("mode must be a LiveMode")
    if not isinstance(config.output_dir, Path) or config.output_dir == Path():
        problems.append("output_dir must be a non-empty Path")
    if config.mode is LiveMode.VERIFY_ISOLATED and not m.is_safe_id(config.execution_profile_id):
        problems.append("verify_isolated mode needs a safe execution_profile_id")
    if config.mode is LiveMode.GENERATE_ONLY and config.execution_profile_id is not None:
        problems.append("generate_only mode takes no execution profile")
    problems.extend(check_live_profile(config.profile))
    problems.extend(check_live_limits(config.limits))
    problems.extend(check_spend_policy(config.spend, config.limits))
    return problems


class LiveConfigError(ValueError):
    """Invalid live configuration; ``problems`` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


# Keys that suggest a credential or a fixture identity. Rejected with a specific
# reason at any nesting level, before the strict-field check. Values are never echoed.
_CREDENTIAL_KEY_RE = re.compile(
    r"(?i)(api[_-]?key|secret|passw(or)?d|authori[sz]ation|bearer|credential|auth[_-]?token|access[_-]?token)")
_FIXTURE_KEYS = frozenset({"fixture_sequence_id", "mock_case_id", "replay_source", "sequence"})


def _key_problems(value: object, where: str) -> list[str]:
    problems = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            name = str(key)
            if _CREDENTIAL_KEY_RE.search(name):
                problems.append(f"{where}{name}: credentials are read from the backend environment "
                                f"({CREDENTIAL_ENV_VAR}), never from configuration")
            elif name in _FIXTURE_KEYS:
                problems.append(f"{where}{name}: a live run is not a fixture sequence, mock case or replay")
            problems.extend(_key_problems(item, f"{where}{name}."))
    return problems


def _strict(mapping: object, cls: type, where: str, problems: list[str]) -> dict[str, Any] | None:
    if not isinstance(mapping, Mapping):
        problems.append(f"{where or 'configuration'} must be an object")
        return None
    names = {f.name for f in dataclasses.fields(cls)}
    unknown = sorted(str(k) for k in mapping if k not in names)
    if unknown:
        problems.append(f"{where or 'configuration'} has unknown fields: {', '.join(unknown)}")
        return None
    return dict(mapping)


def load_live_config(mapping: Mapping[str, Any]) -> LiveRunConfig:
    """Build and validate a ``LiveRunConfig`` from plain JSON data, or raise
    ``LiveConfigError`` listing every problem."""
    problems = _key_problems(mapping, "")
    if problems:
        raise LiveConfigError(problems)
    top = _strict(mapping, LiveRunConfig, "", problems)
    if top is None:
        raise LiveConfigError(problems)
    nested: dict[str, Any] = {}
    for name, cls in (("profile", LiveModelProfile), ("limits", LiveLimits)):
        if name in top:
            values = _strict(top[name], cls, name, problems)
            nested[name] = cls(**values) if values is not None else None
    if "spend" in top:
        spend = _strict(top["spend"], SpendPolicy, "spend", problems)
        if spend is not None and "pricing" in spend:
            pricing = _strict(spend["pricing"], PricingSnapshot, "spend.pricing", problems)
            spend["pricing"] = PricingSnapshot(**pricing) if pricing is not None else None
        nested["spend"] = SpendPolicy(**spend) if spend is not None else None
    if problems:
        raise LiveConfigError(problems)
    for name in ("task_id", "mode", "output_dir"):
        if name not in top:
            problems.append(f"{name} is required")
    if problems:
        raise LiveConfigError(problems)
    try:
        mode = LiveMode(top["mode"])
    except ValueError:
        raise LiveConfigError([f"mode must be one of: {', '.join(v.value for v in LiveMode)}"]) from None
    output_dir = top["output_dir"]
    config = LiveRunConfig(
        task_id=top["task_id"], mode=mode,
        output_dir=Path(output_dir) if isinstance(output_dir, str) and output_dir else output_dir,
        execution_profile_id=top.get("execution_profile_id"), **nested)
    problems = check_live_config(config)
    if problems:
        raise LiveConfigError(problems)
    return config


# Text patterns of credential material. Records and evidence must never match.
SECRET_TEXT_PATTERNS: dict[str, re.Pattern[str]] = {
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}"),
    "x_api_key_header": re.compile(r"(?i)\bx-api-key\s*[:=]"),
    "bearer_authorization": re.compile(r"(?i)\bauthorization\s*[:=]\s*bearer\b"),
}


def secret_like_problems(record: object) -> list[str]:
    """Names of credential patterns found in a record's canonical JSON (or in a
    string). The matched text is never returned."""
    try:
        text = record if isinstance(record, str) else m.canonical_json_bytes(record).decode("utf-8")
    except (TypeError, ValueError):
        return ["record is not canonically serializable for a credential scan"]
    return [f"credential-like text found: {name}" for name, pattern in SECRET_TEXT_PATTERNS.items()
            if pattern.search(text)]


# =============================================================================
# Execution isolation (LD-P3; Q05 open)
# =============================================================================


class IsolationBlockedReason(str, Enum):
    """Why model-generated RTL was not executed. A blocked run is ``unknown`` /
    ``execution_policy_blocked`` with no process: there is no host fallback."""

    NO_ADOPTED_POLICY = "no_adopted_policy"
    RUNTIME_UNAVAILABLE = "runtime_unavailable"
    PROFILE_UNQUALIFIED = "profile_unqualified"


# Proposed first qualification targets (M3_LIVE_DEMO_PLAN section 5). Not proven
# sufficient; a change needs recorded evidence and review.
PROFILE_TARGETS: dict[str, Any] = {
    "max_cpus": 1.0,
    "max_memory_bytes": 512 * _MIB,
    "swap_bytes": 0,
    "max_pids": 64,
    "max_scratch_bytes": 256 * _MIB,
    "network": "none",
    "seccomp": ("runtime-default",),
}
# Named worker mounts: read-only candidate and trusted inputs plus a size-limited
# writable scratch. No home, repository, runtime socket or device mount exists.
ISOLATION_MOUNTS = ("candidate", "trusted", "scratch")
# The only worker outputs the host may import (size/hash checked; no executables).
IMPORTABLE_OUTPUTS = ("compile.stdout.log", "compile.stderr.log", "simulation.stdout.log",
                      "simulation.stderr.log")


@dataclass(frozen=True)
class ExecutionProfile:
    """A private execution profile the host would launch (L3 qualifies one)."""

    profile_id: str
    policy_version: str
    runtime: str
    runtime_version: str
    image_digest: str
    iverilog_version: str
    vvp_version: str
    cpus: float = 1.0
    memory_bytes: int = 512 * _MIB
    swap_bytes: int = 0
    pids_limit: int = 64
    scratch_bytes: int = 256 * _MIB
    network: str = "none"
    read_only_root: bool = True
    run_as_non_root: bool = True
    drop_all_capabilities: bool = True
    no_new_privileges: bool = True
    seccomp: str = "runtime-default"
    mounts: tuple[str, ...] = ISOLATION_MOUNTS
    inherited_env: tuple[str, ...] = ()


def check_execution_profile(profile: ExecutionProfile) -> list[str]:
    """The profile meets the proposed targets. Meeting them is necessary, not
    sufficient: qualification is a separate, reviewed registry entry."""
    if not isinstance(profile, ExecutionProfile):
        return [f"expected ExecutionProfile, got {type(profile).__name__}"]
    problems = []
    if not m.is_safe_id(profile.profile_id):
        problems.append("profile_id is not a safe identifier")
    if profile.policy_version != EXECUTION_POLICY_VERSION:
        problems.append(f"policy_version must be {EXECUTION_POLICY_VERSION!r}")
    for name in ("runtime", "runtime_version", "iverilog_version", "vvp_version"):
        if not _is_label(getattr(profile, name)):
            problems.append(f"{name} must be bounded single-line text")
    if not _is_sha256(profile.image_digest):
        problems.append("image_digest must be a pinned sha256 digest")
    if not _is_number(profile.cpus) or not 0 < profile.cpus <= PROFILE_TARGETS["max_cpus"]:
        problems.append(f"cpus must be in (0, {PROFILE_TARGETS['max_cpus']:g}]")
    for name, target in (("memory_bytes", "max_memory_bytes"), ("pids_limit", "max_pids"),
                         ("scratch_bytes", "max_scratch_bytes")):
        if not _is_int(getattr(profile, name)) or not 0 < getattr(profile, name) <= PROFILE_TARGETS[target]:
            problems.append(f"{name} must be an integer in [1, {PROFILE_TARGETS[target]}]")
    if profile.swap_bytes != 0 or not _is_int(profile.swap_bytes):
        problems.append("swap_bytes must be 0 (no extra swap allowance)")
    if profile.network != PROFILE_TARGETS["network"]:
        problems.append("network must be 'none'")
    for name in ("read_only_root", "run_as_non_root", "drop_all_capabilities", "no_new_privileges"):
        if not _is_true(getattr(profile, name)):
            problems.append(f"{name} must be true")
    if profile.seccomp not in PROFILE_TARGETS["seccomp"]:
        problems.append(f"seccomp must be one of: {', '.join(PROFILE_TARGETS['seccomp'])}")
    if not isinstance(profile.mounts, tuple) or profile.mounts != ISOLATION_MOUNTS:
        problems.append(f"mounts must be exactly {', '.join(ISOLATION_MOUNTS)}")
    if not isinstance(profile.inherited_env, tuple) or profile.inherited_env != ():
        problems.append("the worker inherits no host environment")
    return problems


def execution_profile_sha256(profile: ExecutionProfile) -> str:
    """Digest of a profile that passes ``check_execution_profile`` (callers check
    first; ``execution_gate`` does)."""
    return m.sha256_bytes(m.canonical_json_bytes(profile))


# Entries are added only after team adoption and independent review of actual-host
# qualification evidence (L3), never by a run, a provider or stored JSON.
# DECISIONS LD-D5 (adopted November 30, 2026): execution policy "1" and the single
# daemon-bound Docker Desktop profile ``docker-desktop-icarus-v1`` on the
# development Mac, qualified in reviews/M3L3_ISOLATION_REVIEW_R2.md. The digest
# covers that daemon ID, engine/platform, worker image and Icarus versions, so any
# other host, daemon, engine, image or setting is still refused (profile_unqualified),
# and tools.isolation.launch checks the actual daemon and engine before each run.
# M1's ``tools.simulation.verify`` gate is separate and unchanged.
ADOPTED_EXECUTION_POLICIES: frozenset[str] = frozenset({"1"})
QUALIFIED_EXECUTION_PROFILES: frozenset[str] = frozenset({
    "f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952",  # docker-desktop-icarus-v1 (LD-D5)
})


def execution_gate(profile: ExecutionProfile | None, *,
                   adopted_policies: frozenset[str] = ADOPTED_EXECUTION_POLICIES,
                   qualified_profiles: frozenset[str] = QUALIFIED_EXECUTION_PROFILES,
                   ) -> IsolationBlockedReason | None:
    """None when model-generated RTL may run under ``profile``; otherwise why not.
    With the L1 registries this always blocks."""
    if EXECUTION_POLICY_VERSION not in adopted_policies:
        return IsolationBlockedReason.NO_ADOPTED_POLICY
    if profile is None:
        return IsolationBlockedReason.RUNTIME_UNAVAILABLE
    if check_execution_profile(profile) or profile.policy_version not in adopted_policies \
            or execution_profile_sha256(profile) not in qualified_profiles:
        return IsolationBlockedReason.PROFILE_UNQUALIFIED
    return None


@dataclass(frozen=True)
class EnforcedLimits:
    """Limits the host observed as actually applied to the launched worker."""

    cpus: float
    memory_bytes: int
    swap_bytes: int
    pids_limit: int
    scratch_bytes: int
    wall_deadline_s: float
    network_disabled: bool
    read_only_root: bool
    run_as_non_root: bool
    capabilities_dropped: bool
    no_new_privileges: bool


@dataclass(frozen=True)
class ExecutionReceipt:
    """Host-issued evidence of one isolated verification. The host builds it from
    the launch it performed; a provider or candidate cannot supply one, and a
    deserialized receipt is evidence to re-check, not authority."""

    receipt_id: str
    profile_id: str
    profile_sha256: str
    policy_version: str
    image_digest: str
    iverilog_version: str
    vvp_version: str
    candidate_sha256: str
    staged_candidate_sha256: str
    trusted_files: tuple[FileRecord, ...]
    trusted_files_after: tuple[FileRecord, ...]
    enforced: EnforcedLimits
    imported_files: tuple[FileRecord, ...]
    cleanup_ok: bool
    started_at: str
    duration_s: float
    issued_by: str = "host"
    isolated_schema_version: str = ISOLATED_SCHEMA_VERSION


def _file_records_ok(records: object, *, allowed: tuple[str, ...] | None = None) -> bool:
    if not isinstance(records, tuple) or not all(
            isinstance(r, FileRecord) and isinstance(r.path, str) for r in records):
        return False
    names = [r.path for r in records]
    if len(set(names)) != len(names):
        return False
    return all(m.is_safe_relative_ref(r.path) and _is_sha256(r.sha256)
               and (allowed is None or r.path in allowed) for r in records)


def check_execution_receipt(receipt: ExecutionReceipt) -> list[str]:
    if not isinstance(receipt, ExecutionReceipt):
        return [f"expected ExecutionReceipt, got {type(receipt).__name__}"]
    problems = []
    for name in ("receipt_id", "profile_id"):
        if not m.is_safe_id(getattr(receipt, name)):
            problems.append(f"{name} is not a safe identifier")
    for name in ("profile_sha256", "image_digest", "candidate_sha256", "staged_candidate_sha256"):
        if not _is_sha256(getattr(receipt, name)):
            problems.append(f"{name} must be a sha256")
    if receipt.policy_version != EXECUTION_POLICY_VERSION:
        problems.append(f"policy_version must be {EXECUTION_POLICY_VERSION!r}")
    for name in ("iverilog_version", "vvp_version", "started_at"):
        if not _is_label(getattr(receipt, name)):
            problems.append(f"{name} must be bounded single-line text")
    if receipt.candidate_sha256 != receipt.staged_candidate_sha256:
        problems.append("the staged candidate bytes differ from the candidate")
    if not _file_records_ok(receipt.trusted_files) or not receipt.trusted_files:
        problems.append("trusted_files must be non-empty, unique, relative and hashed")
    if receipt.trusted_files_after != receipt.trusted_files:
        problems.append("trusted files changed during the run")
    if not _file_records_ok(receipt.imported_files, allowed=IMPORTABLE_OUTPUTS):
        problems.append(f"imported_files must be unique, hashed and among: {', '.join(IMPORTABLE_OUTPUTS)}")
    problems.extend(_enforced_problems(receipt.enforced))
    if not isinstance(receipt.cleanup_ok, bool):
        problems.append("cleanup_ok must be a boolean")
    if not _is_number(receipt.duration_s) or receipt.duration_s < 0:
        problems.append("duration_s must be a non-negative finite number")
    if receipt.issued_by != "host":
        problems.append("a receipt is issued by the host")
    if receipt.isolated_schema_version != ISOLATED_SCHEMA_VERSION:
        problems.append(f"isolated_schema_version must be {ISOLATED_SCHEMA_VERSION!r}")
    return problems


def _enforced_problems(enforced: object) -> list[str]:
    if not isinstance(enforced, EnforcedLimits):
        return ["enforced must be an EnforcedLimits record"]
    problems = []
    if not _is_number(enforced.cpus) or not 0 < enforced.cpus <= PROFILE_TARGETS["max_cpus"]:
        problems.append("enforced.cpus exceeds the target")
    for name, target in (("memory_bytes", "max_memory_bytes"), ("pids_limit", "max_pids"),
                         ("scratch_bytes", "max_scratch_bytes")):
        value = getattr(enforced, name)
        if not _is_int(value) or not 0 < value <= PROFILE_TARGETS[target]:
            problems.append(f"enforced.{name} is missing or exceeds the target")
    if enforced.swap_bytes != 0 or not _is_int(enforced.swap_bytes):
        problems.append("enforced.swap_bytes must be 0")
    if not _is_number(enforced.wall_deadline_s) or enforced.wall_deadline_s <= 0:
        problems.append("enforced.wall_deadline_s must be positive")
    for name in ("network_disabled", "read_only_root", "run_as_non_root", "capabilities_dropped",
                 "no_new_privileges"):
        if not _is_true(getattr(enforced, name)):
            problems.append(f"enforced.{name} must be true")
    return problems


@dataclass(frozen=True)
class IsolatedVerificationResult:
    """Outcome of verifying one candidate in the isolated worker (or of refusing
    to). Categories and verdicts are M1's, with M1's meanings; this is a separate
    record family, never an M1 ``VerificationResult``. The origin is recorded,
    never upgraded: model output stays ``model_generated`` even when it passes."""

    task_id: str
    candidate_sha256: str
    candidate_origin: CandidateOrigin
    blocked_reason: IsolationBlockedReason | None
    rtl_screen: StageStatus
    policy_violations: tuple[str, ...]
    compile: StageResult
    simulation: StageResult
    checker: CheckerSummary | None
    verdict: Verdict
    failure_category: FailureCategory
    message: str
    receipt: ExecutionReceipt | None
    started_at: str
    duration_s: float
    isolated_schema_version: str = ISOLATED_SCHEMA_VERSION


# Category -> (verdict, allowed compile statuses, allowed simulation statuses);
# None means "any status". Mirrors M1's classification in tools/simulation.py: a
# signal (other than a timeout kill), spawn or capture failure is tool_error and
# only ever infrastructure_error; a non-zero exit is failed.
_RAN = (StageStatus.OK,)
_ISOLATED_OUTCOMES: dict[FailureCategory, tuple[Verdict, tuple | None, tuple | None]] = {
    FailureCategory.NONE: (Verdict.PASS, _RAN, _RAN),
    FailureCategory.COMPILE_ERROR: (Verdict.FAIL, (StageStatus.FAILED,), (StageStatus.NOT_RUN,)),
    FailureCategory.COMPILE_TIMEOUT: (Verdict.UNKNOWN, (StageStatus.TIMEOUT,), (StageStatus.NOT_RUN,)),
    FailureCategory.TEST_MISMATCH: (Verdict.FAIL, _RAN, _RAN),
    FailureCategory.SIMULATION_TIMEOUT: (Verdict.UNKNOWN, _RAN, (StageStatus.TIMEOUT,)),
    FailureCategory.SIMULATION_ERROR: (Verdict.UNKNOWN, _RAN, (StageStatus.FAILED,)),
    FailureCategory.CHECKER_INCONCLUSIVE: (Verdict.UNKNOWN, _RAN, _RAN),
    FailureCategory.MISSING_TOOL: (Verdict.UNKNOWN, None, None),
    FailureCategory.INFRASTRUCTURE_ERROR: (Verdict.UNKNOWN, None, None),
    FailureCategory.CANDIDATE_POLICY_VIOLATION: (Verdict.FAIL, (StageStatus.NOT_RUN,), (StageStatus.NOT_RUN,)),
    FailureCategory.EXECUTION_POLICY_BLOCKED: (Verdict.UNKNOWN, (StageStatus.NOT_RUN,), (StageStatus.NOT_RUN,)),
}
_CHECKER_CATEGORIES = {FailureCategory.NONE: (Verdict.PASS, FailureCategory.NONE),
                       FailureCategory.TEST_MISMATCH: (Verdict.FAIL, FailureCategory.TEST_MISMATCH),
                       FailureCategory.CHECKER_INCONCLUSIVE: (Verdict.UNKNOWN, FailureCategory.CHECKER_INCONCLUSIVE)}
_NO_RECEIPT_CATEGORIES = frozenset({FailureCategory.CANDIDATE_POLICY_VIOLATION,
                                    FailureCategory.EXECUTION_POLICY_BLOCKED})
_DEFINITE_CATEGORIES = frozenset({FailureCategory.NONE, FailureCategory.COMPILE_ERROR,
                                  FailureCategory.TEST_MISMATCH})
_UNATTRIBUTED_CATEGORIES = frozenset({FailureCategory.INFRASTRUCTURE_ERROR, FailureCategory.MISSING_TOOL})
# Stage name -> (tool the worker runs, the stage's two log names). One relative
# namespace: the process record names exactly the logs the receipt imports.
STAGE_TOOLS: dict[str, str] = {"compile": "iverilog", "simulation": "vvp"}


def stage_logs(stage_name: str) -> tuple[str, str]:
    return f"{stage_name}.stdout.log", f"{stage_name}.stderr.log"


def _process_shape_problems(where: str, process: object) -> list[str]:
    """Field types of a process record, checked before any use (review M3L1-R1-I3)."""
    if not isinstance(process, ProcessResult):
        return [f"{where} must be a ProcessResult or None"]
    problems = []
    if not isinstance(process.argv, list) or not process.argv or not all(_is_text(a) for a in process.argv):
        problems.append(f"{where}.argv must be a non-empty list of text")
    # The runner's canonical form (tools/process.run_process): a normal exit is a
    # non-negative exit_code; death by signal is exit_code None with a positive
    # signal number. Never both, never a raw negative return code (review M3L1-R2-I1).
    if process.exit_code is not None and (not _is_int(process.exit_code) or process.exit_code < 0):
        problems.append(f"{where}.exit_code must be a non-negative integer or None")
    if process.signal is not None and (not _is_int(process.signal) or process.signal < 1):
        problems.append(f"{where}.signal must be a positive integer or None")
    if process.exit_code is not None and process.signal is not None:
        problems.append(f"{where} records either a normal exit code or a signal, not both")
    for name in ("timed_out", "stdout_truncated", "stderr_truncated"):
        if not isinstance(getattr(process, name), bool):
            problems.append(f"{where}.{name} must be a boolean")
    for name in ("stdout_bytes", "stderr_bytes"):
        if not _is_int(getattr(process, name)) or getattr(process, name) < 0:
            problems.append(f"{where}.{name} must be a non-negative integer")
    if not _is_number(process.duration_s) or process.duration_s < 0:
        problems.append(f"{where}.duration_s must be a non-negative finite number")
    for name in ("cwd", "stdout_path", "stderr_path"):
        if not _is_text(getattr(process, name)):
            problems.append(f"{where}.{name} must be text")
    if process.spawn_error is not None and (not _is_text(process.spawn_error) or not process.spawn_error):
        problems.append(f"{where}.spawn_error must be non-empty text or None")
    if not isinstance(process.capture_errors, (list, tuple)) or not all(
            _is_text(e) for e in process.capture_errors):
        problems.append(f"{where}.capture_errors must be a list of text")
    if not problems and process.exit_code is None and process.signal is None and not process.timed_out \
            and process.spawn_error is None:
        problems.append(f"{where} finished without an exit code, signal, timeout or spawn error")
    return problems


def process_stage_status(process: ProcessResult) -> StageStatus:
    """The stage status M1 derives from a process record, in M1's order: spawn or
    capture failure, then timeout, then signal, then a non-zero exit."""
    if process.spawn_error or process.capture_errors:
        return StageStatus.TOOL_ERROR
    if process.timed_out:
        return StageStatus.TIMEOUT
    if process.signal is not None:
        return StageStatus.TOOL_ERROR
    if process.exit_code != 0:
        return StageStatus.FAILED
    return StageStatus.OK


def _stage_problems(stage_name: str, stage: StageResult) -> list[str]:
    """A stage's status must be the one its process facts imply (review M3L1-R1-I1);
    its process runs the stage's tool and names the stage's logs (M3L1-R1-I2)."""
    problems = []
    if not isinstance(stage.status, StageStatus):
        return [f"{stage_name}.status must be a StageStatus"]
    if stage.tool_version is not None and not _is_label(stage.tool_version):
        problems.append(f"{stage_name}.tool_version must be bounded single-line text or None")
    if stage.version_probe is not None and not isinstance(stage.version_probe, ProcessResult):
        problems.append(f"{stage_name}.version_probe must be a ProcessResult or None")
    if not _is_text(stage.message):
        problems.append(f"{stage_name}.message must be text")
    process = stage.process
    if process is None:
        if stage.status in (StageStatus.OK, StageStatus.FAILED, StageStatus.TIMEOUT):
            problems.append(f"{stage_name} ran but has no process record")
        return problems
    if stage.status is StageStatus.NOT_RUN:
        return problems + [f"{stage_name} did not run but has a process record"]
    shape = _process_shape_problems(f"{stage_name}.process", process)
    if shape:
        return problems + shape
    if Path(process.argv[0]).name != STAGE_TOOLS[stage_name]:
        problems.append(f"{stage_name}.process must run {STAGE_TOOLS[stage_name]}")
    if (process.stdout_path, process.stderr_path) != stage_logs(stage_name):
        problems.append(f"{stage_name}.process logs must be {' and '.join(stage_logs(stage_name))}")
    derived = process_stage_status(process)
    # tool_error with a clean process is M1's "exited 0 but produced no output".
    if stage.status is not derived and not (stage.status is StageStatus.TOOL_ERROR and derived is StageStatus.OK):
        problems.append(f"{stage_name} status {stage.status.value} contradicts its process record "
                        f"(exit {process.exit_code}, signal {process.signal}, timed_out {process.timed_out})")
    return problems


def _checker_problems(checker: object) -> list[str]:
    if not isinstance(checker, CheckerSummary):
        return ["checker must be a CheckerSummary or None"]
    problems = []
    if not isinstance(checker.verdict, Verdict) or not isinstance(checker.category, FailureCategory):
        problems.append("checker verdict and category must be their enum types")
    if not _is_int(checker.result_lines) or checker.result_lines < 0:
        problems.append("checker.result_lines must be a non-negative integer")
    for name in ("checks", "errors"):
        value = getattr(checker, name)
        if value is not None and (not _is_int(value) or value < 0):
            problems.append(f"checker.{name} must be a non-negative integer or None")
    if not _is_int(checker.expected_checks) or checker.expected_checks < 1:
        problems.append("checker.expected_checks must be a positive integer (the trusted checker's count)")
    if not _is_text(checker.detail):
        problems.append("checker.detail must be text")
    return problems


def check_isolated_result(result: IsolatedVerificationResult, *, expected_checks: int | None = None) -> list[str]:
    """Internal consistency of an isolated result. ``expected_checks``, when given,
    is the trusted checker's count and binds the checker summary. Consistency is
    not authority; see ``isolated_authority_problems``."""
    if not isinstance(result, IsolatedVerificationResult):
        return [f"expected IsolatedVerificationResult, got {type(result).__name__}"]
    problems = []
    if not m.is_safe_id(result.task_id):
        problems.append("task_id is not a safe identifier")
    if not _is_sha256(result.candidate_sha256):
        problems.append("candidate_sha256 must be a sha256")
    if not isinstance(result.candidate_origin, CandidateOrigin):
        problems.append("candidate_origin must be a CandidateOrigin")
    for name, kind in (("compile", StageResult), ("simulation", StageResult), ("verdict", Verdict),
                       ("failure_category", FailureCategory), ("rtl_screen", StageStatus)):
        if not isinstance(getattr(result, name), kind):
            problems.append(f"{name} must be a {kind.__name__}")
    if result.checker is not None:
        problems.extend(_checker_problems(result.checker))
    if result.blocked_reason is not None and not isinstance(result.blocked_reason, IsolationBlockedReason):
        problems.append("blocked_reason must be an IsolationBlockedReason or None")
    if result.receipt is not None and not isinstance(result.receipt, ExecutionReceipt):
        problems.append("receipt must be an ExecutionReceipt or None")
    if not isinstance(result.policy_violations, tuple) or not all(
            _is_text(v) for v in result.policy_violations):
        problems.append("policy_violations must be a tuple of text")
    if not _is_text(result.message) or not _is_text(result.started_at):
        problems.append("message and started_at must be text")
    if not _is_number(result.duration_s) or result.duration_s < 0:
        problems.append("duration_s must be a non-negative finite number")
    if expected_checks is not None and (not _is_int(expected_checks) or expected_checks < 1):
        problems.append("expected_checks must be a positive integer")
    if result.isolated_schema_version != ISOLATED_SCHEMA_VERSION:
        problems.append(f"isolated_schema_version must be {ISOLATED_SCHEMA_VERSION!r}")
    if problems:
        return problems
    for stage_name in STAGE_TOOLS:
        problems.extend(_stage_problems(stage_name, getattr(result, stage_name)))
    receipt = result.receipt
    if receipt is not None:
        problems.extend(f"receipt: {p}" for p in check_execution_receipt(receipt))
    if problems:
        return problems

    category = result.failure_category
    verdict, compile_ok, sim_ok = _ISOLATED_OUTCOMES[category]
    if result.verdict is not verdict:
        problems.append(f"{category.value} has verdict {verdict.value}")
    if compile_ok is not None and result.compile.status not in compile_ok:
        problems.append(f"{category.value} needs compile status {'/'.join(s.value for s in compile_ok)}")
    if sim_ok is not None and result.simulation.status not in sim_ok:
        problems.append(f"{category.value} needs simulation status {'/'.join(s.value for s in sim_ok)}")
    if result.compile.status is not StageStatus.OK and result.simulation.status is not StageStatus.NOT_RUN:
        problems.append("simulation runs only after a successful compilation")

    blocked = result.blocked_reason is not None
    if blocked != (category is FailureCategory.EXECUTION_POLICY_BLOCKED):
        problems.append("a blocked reason is recorded exactly for execution_policy_blocked")
    if blocked and result.rtl_screen is not StageStatus.NOT_RUN:
        problems.append("the gate precedes the admission screen: a blocked result screens nothing")
    if not blocked and result.rtl_screen not in (StageStatus.OK, StageStatus.FAILED):
        problems.append("an unblocked result records the admission screen as ok or failed")
    if (result.rtl_screen is StageStatus.FAILED) != (category is FailureCategory.CANDIDATE_POLICY_VIOLATION):
        problems.append("a failed admission screen is exactly candidate_policy_violation")
    if (category is FailureCategory.CANDIDATE_POLICY_VIOLATION) != bool(result.policy_violations):
        problems.append("policy violations are listed exactly for candidate_policy_violation")

    problems.extend(_checker_outcome_problems(result, category, expected_checks))
    problems.extend(_receipt_binding_problems(result, category))
    return problems


def _checker_outcome_problems(result: IsolatedVerificationResult, category: FailureCategory,
                              expected_checks: int | None) -> list[str]:
    """The trusted verdict rule (benchmarks/local_fixtures.judge_checker_output):
    a pass needs exactly one result marker, every expected check and zero errors;
    a mismatch needs a marker and at least one error (review M3L1-R1-I1)."""
    checker, rule = result.checker, _CHECKER_CATEGORIES.get(category)
    if rule is None:
        return [f"{category.value} has no checker summary"] if checker is not None else []
    if checker is None or (checker.verdict, checker.category) != rule:
        return [f"{category.value} needs a matching checker summary"]
    problems = []
    if expected_checks is not None and checker.expected_checks != expected_checks:
        problems.append("the checker summary's expected count differs from the trusted checker's")
    if category is FailureCategory.NONE and (
            checker.result_lines != 1 or checker.errors != 0 or checker.checks != checker.expected_checks):
        problems.append("a pass needs exactly one result marker, every expected check and zero errors")
    if category is FailureCategory.TEST_MISMATCH and not (
            checker.result_lines >= 1 and _is_int(checker.checks) and _is_int(checker.errors)
            and 1 <= checker.errors <= checker.checks):
        problems.append("a mismatch needs a result marker and checker counts with at least one error")
    return problems


def _receipt_binding_problems(result: IsolatedVerificationResult, category: FailureCategory) -> list[str]:
    """The receipt covers these bytes, these tools and exactly the logs of the
    stages that ran (review M3L1-R1-I2). Cleanup failure is infrastructure."""
    receipt, problems = result.receipt, []
    ran = [name for name in STAGE_TOOLS if getattr(result, name).process is not None]
    if category in _NO_RECEIPT_CATEGORIES:
        return [f"{category.value} launches no worker, so it has no receipt"] if receipt is not None else []
    if receipt is None:
        if ran:
            problems.append("a launched worker needs a host-issued receipt")
        if category in _DEFINITE_CATEGORIES:
            problems.append(f"{category.value} needs a host-issued receipt")
        return problems
    if receipt.candidate_sha256 != result.candidate_sha256:
        problems.append("the receipt covers different candidate bytes")
    for name, version in (("compile", receipt.iverilog_version), ("simulation", receipt.vvp_version)):
        stage = getattr(result, name)
        if stage.process is None:
            continue
        if stage.tool_version is None and category not in _UNATTRIBUTED_CATEGORIES:
            problems.append(f"{name} ran without a recorded tool version")
        elif stage.tool_version is not None and stage.tool_version != version:
            problems.append(f"{name} tool version differs from the receipt's")
    expected_logs = sorted(log for name in ran for log in stage_logs(name))
    if sorted(r.path for r in receipt.imported_files) != expected_logs:
        problems.append(f"the receipt must import exactly the logs of the stages that ran: "
                        f"{', '.join(expected_logs) or 'none'}")
    if receipt.cleanup_ok is not True and category is not FailureCategory.INFRASTRUCTURE_ERROR:
        problems.append("a worker whose cleanup did not complete is an infrastructure_error")
    return problems


def isolated_authority_problems(result: IsolatedVerificationResult, *, candidate_sha256: str,
                                trusted_files: tuple[FileRecord, ...], expected_checks: int,
                                profile: ExecutionProfile,
                                adopted_policies: frozenset[str] = ADOPTED_EXECUTION_POLICIES,
                                qualified_profiles: frozenset[str] = QUALIFIED_EXECUTION_PROFILES) -> list[str]:
    """Bind an isolated result to the host's own launch context: the bytes it
    staged, the trusted bundle hashes and checker count, the qualified profile it
    selected and the registries in force. Every argument must come from the host,
    never from the stored record. An empty list means the result may be relied on
    for a pass or a repair decision."""
    if not _is_int(expected_checks) or expected_checks < 1:
        return ["expected_checks must be the trusted checker's positive count"]
    problems = check_isolated_result(result, expected_checks=expected_checks)
    if problems:
        return problems
    profile_problems = check_execution_profile(profile)
    if profile_problems:
        return [f"host profile: {p}" for p in profile_problems]
    if result.candidate_sha256 != candidate_sha256:
        problems.append("the result covers different candidate bytes than the host staged")
    receipt = result.receipt
    if receipt is None:
        return problems + ["no host-issued receipt"]
    if receipt.trusted_files != trusted_files:
        problems.append("the receipt's trusted files differ from the host bundle")
    if receipt.policy_version not in adopted_policies or receipt.policy_version != profile.policy_version:
        problems.append("the receipt's policy version is not the adopted policy of the host profile")
    digest = execution_profile_sha256(profile)
    if digest not in qualified_profiles:
        problems.append("the host profile is not qualified")
    if (receipt.profile_sha256, receipt.profile_id) != (digest, profile.profile_id):
        problems.append("the receipt names a different execution profile than the host selected")
    for name in ("image_digest", "iverilog_version", "vvp_version"):
        if getattr(receipt, name) != getattr(profile, name):
            problems.append(f"the receipt's {name} differs from the host profile")
    enforced = receipt.enforced
    for name in ("cpus", "memory_bytes", "swap_bytes", "pids_limit", "scratch_bytes"):
        if getattr(enforced, name) != getattr(profile, name):
            problems.append(f"the enforced {name} differs from the host profile")
    return problems


# =============================================================================
# Live attempts and results (live schema "1")
# =============================================================================


class LiveStopReason(str, Enum):
    """Why a live trajectory stopped. The first eight keep their offline repair
    meanings (M3-P4); ``prompt_budget_exceeded`` also covers a counted-token
    preflight over ``max_input_tokens``. Values are disjoint from every category."""

    PASSED = "passed"
    REPAIR_BUDGET_EXHAUSTED = "repair_budget_exhausted"
    DEADLINE_EXCEEDED = "deadline_exceeded"
    REPEATED_CANDIDATE = "repeated_candidate"
    ARTIFACT_BUDGET_EXHAUSTED = "artifact_budget_exhausted"
    PROMPT_BUDGET_EXCEEDED = "prompt_budget_exceeded"
    PROVIDER_FAILURE = "provider_failure"
    NON_REPAIRABLE_OUTCOME = "non_repairable_outcome"
    # generate_only mode ended after saving RTL that was never executed.
    GENERATED_NOT_VERIFIED = "generated_not_verified"
    # verify_isolated mode, but the isolation gate refused execution.
    EXECUTION_BLOCKED = "execution_blocked"
    # The input-token count before an inference call failed; nothing was sent
    # (review M3L1-R1-I4). Not a provider_failure: no inference was invoked.
    TOKEN_COUNT_FAILED = "token_count_failed"


LIVE_HALT_REASONS = frozenset({LiveStopReason.REPEATED_CANDIDATE, LiveStopReason.DEADLINE_EXCEEDED,
                               LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED})
LIVE_NOT_INVOKED_REASONS = frozenset({LiveStopReason.PROMPT_BUDGET_EXCEEDED, LiveStopReason.DEADLINE_EXCEEDED,
                                      LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED, LiveStopReason.TOKEN_COUNT_FAILED})


class PreflightState(str, Enum):
    """The input-token preflight of one attempt, derived from its counts:
    ``not_counted`` (0 count calls), ``count_failed`` (1 call, no count),
    ``within_limit`` or ``over_limit``. Only ``within_limit`` may be invoked."""

    NOT_COUNTED = "not_counted"
    COUNT_FAILED = "count_failed"
    WITHIN_LIMIT = "within_limit"
    OVER_LIMIT = "over_limit"


# Stop reasons a never-invoked last attempt can have, by its preflight state.
NOT_INVOKED_STOPS: dict[PreflightState, frozenset[LiveStopReason]] = {
    # The byte prompt budget, the deadline or the artifact budget stopped it before counting.
    PreflightState.NOT_COUNTED: frozenset({LiveStopReason.PROMPT_BUDGET_EXCEEDED, LiveStopReason.DEADLINE_EXCEEDED,
                                           LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED}),
    PreflightState.COUNT_FAILED: frozenset({LiveStopReason.TOKEN_COUNT_FAILED}),
    PreflightState.OVER_LIMIT: frozenset({LiveStopReason.PROMPT_BUDGET_EXCEEDED}),
    # Counted within the cap, then the deadline or artifact budget stopped it before sending.
    PreflightState.WITHIN_LIMIT: frozenset({LiveStopReason.DEADLINE_EXCEEDED,
                                            LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED}),
}
LIVE_BETWEEN_ATTEMPT_REASONS = frozenset({LiveStopReason.DEADLINE_EXCEEDED,
                                          LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED})
LIVE_REPAIRABLE_CATEGORIES = frozenset({FailureCategory.COMPILE_ERROR.value, FailureCategory.TEST_MISMATCH.value})


@dataclass(frozen=True)
class LiveAttempt:
    """One attempt of a live trajectory. Stage records use the M2 generation
    stages; the verification stage's evidence is an ``IsolatedVerificationResult``.
    ``token_count_calls``/``counted_input_tokens`` record the input-token
    preflight; ``usage`` is the provider's report, None when unavailable."""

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
    isolated: IsolatedVerificationResult | None = None
    isolated_ref: str | None = None
    feedback_sha256: str | None = None
    halt_reason: LiveStopReason | None = None
    repeat_of_candidate_id: str | None = None
    token_count_calls: int = 0
    counted_input_tokens: int | None = None
    usage: Usage | None = None


_STAGE_INDEX = {stage: i for i, stage in enumerate(m.GENERATION_STAGE_ORDER)}
_VERIFY = _STAGE_INDEX[GenerationStage.VERIFICATION]


def _terminal_rule(category: str) -> tuple[GenerationStage, StageStatus, Verdict] | None:
    """Expected (terminal stage, its status, verdict) for a non-verification
    category, per the adopted M2 outcome table."""
    try:
        return m.GENERATION_OUTCOMES[GenerationCategory(category)]
    except ValueError:
        pass
    if category == FailureCategory.CANDIDATE_POLICY_VIOLATION.value:
        stage, status, _, verdict = m.ADMISSION_REJECTION_OUTCOME
        return stage, status, verdict
    return None


def check_live_attempt(attempt: LiveAttempt, limits: LiveLimits = PROPOSED_LIVE_LIMITS) -> list[str]:
    if not isinstance(attempt, LiveAttempt):
        return [f"expected LiveAttempt, got {type(attempt).__name__}"]
    index = attempt.attempt_index
    if not _is_int(index) or not 0 <= index <= limits.max_repairs:
        return [f"attempt_index must be an integer in [0, {limits.max_repairs}]"]
    problems = []
    for name, kind in (("outcome", AttemptOutcome), ("terminal_stage", GenerationStage), ("verdict", Verdict),
                       ("category", str), ("origin", CandidateOrigin), ("isolated", IsolatedVerificationResult),
                       ("halt_reason", LiveStopReason), ("usage", Usage)):
        value = getattr(attempt, name)
        if value is not None and not isinstance(value, kind):
            problems.append(f"{name} must be a {kind.__name__} or None")
    if attempt.outcome is None:
        problems.append("outcome is required")
    if not isinstance(attempt.stages, tuple) or not all(
            isinstance(s, StageRecord) and isinstance(s.status, StageStatus) for s in attempt.stages) \
            or tuple(s.stage for s in attempt.stages) != m.GENERATION_STAGE_ORDER:
        problems.append("stages must list every generation stage once, in order")
    if problems:
        return problems
    if not m.is_safe_id(attempt.request_id) or not _is_sha256(attempt.request_fingerprint):
        problems.append("an attempt needs a safe request_id and a sha256 request fingerprint")
    if index == 0 and (attempt.parent_candidate_id is not None or attempt.feedback_sha256 is not None):
        problems.append("attempt 0 has no parent and no feedback")
    if index > 0 and (not m.is_safe_id(attempt.parent_candidate_id) or not _is_sha256(attempt.feedback_sha256)):
        problems.append("a repair attempt names its parent candidate and feedback hash")
    if attempt.origin not in (None, CandidateOrigin.MODEL_GENERATED):
        problems.append("live model output is always model_generated")
    if attempt.token_count_calls not in (0, 1) or not _is_int(attempt.token_count_calls):
        problems.append("token_count_calls is 0 or 1 per attempt")
    counted = attempt.counted_input_tokens
    if counted is not None and (not _is_int(counted) or counted < 0 or attempt.token_count_calls != 1):
        problems.append("counted_input_tokens needs one token-count call and a non-negative integer")
    problems.extend(_usage_problems(attempt.usage, limits))
    statuses = [s.status for s in attempt.stages]
    for record in attempt.stages:
        terminal = attempt.outcome is AttemptOutcome.COMPLETED and record.stage is attempt.terminal_stage
        if (record.category is not None) != terminal or (terminal and record.category != attempt.category):
            problems.append(f"stage {record.stage.value} records the attempt category exactly when terminal")
            break

    if attempt.outcome is AttemptOutcome.NOT_INVOKED:
        # Attempt 0 may be prepared and never sent, e.g. after an over-limit or
        # failed input-token count (review M3L1-R1-I4).
        if any(v is not None for v in (attempt.response_id, attempt.candidate_id, attempt.candidate_sha256,
                                        attempt.origin, attempt.terminal_stage, attempt.verdict, attempt.category,
                                        attempt.isolated, attempt.isolated_ref, attempt.halt_reason,
                                        attempt.repeat_of_candidate_id, attempt.usage)):
            problems.append("a request that was never invoked has no response, candidate, usage or outcome")
        if any(s is not StageStatus.NOT_RUN for s in statuses):
            problems.append("a request that was never invoked runs no stage")
        return problems

    if not m.is_safe_id(attempt.response_id):
        problems.append("an invoked attempt records its response_id")
    if _is_int(counted) and counted > limits.max_input_tokens:
        problems.append("an invoked request cannot exceed limits.max_input_tokens")
    if attempt.token_count_calls != 1 or counted is None:
        problems.append("an invoked request was preceded by an input-token count")
    has_candidate = attempt.candidate_id is not None
    if has_candidate and not m.is_safe_id(attempt.candidate_id):
        problems.append("a candidate needs a safe ID")
    if has_candidate != (statuses[_STAGE_INDEX[GenerationStage.PROVIDER]] is StageStatus.OK):
        problems.append("a candidate record exists exactly when the provider stage succeeded")
    extracted = statuses[_STAGE_INDEX[GenerationStage.EXTRACTION]] is StageStatus.OK
    if (attempt.candidate_sha256 is not None) != (has_candidate and extracted) or (
            attempt.candidate_sha256 is not None and not _is_sha256(attempt.candidate_sha256)):
        problems.append("a candidate records a sha256 exactly when extraction succeeded")
    provenance_ok = statuses[_STAGE_INDEX[GenerationStage.PROVENANCE]] is StageStatus.OK
    if provenance_ok != (attempt.origin is not None):
        problems.append("an origin is recorded exactly when the provenance stage succeeded")

    if attempt.outcome is AttemptOutcome.HALTED:
        if attempt.halt_reason not in LIVE_HALT_REASONS:
            problems.append("a halted attempt needs a halt reason: repeat, deadline or artifact budget")
        if any(v is not None for v in (attempt.verdict, attempt.category, attempt.terminal_stage,
                                        attempt.isolated, attempt.isolated_ref)):
            problems.append("a halted attempt has no terminal outcome or verification")
        ok_prefix = 0
        while ok_prefix < len(statuses) and statuses[ok_prefix] is StageStatus.OK:
            ok_prefix += 1
        if ok_prefix == 0 or ok_prefix > _VERIFY or any(s is not StageStatus.NOT_RUN for s in statuses[ok_prefix:]):
            problems.append("a halted attempt has ok stages followed only by not_run stages, never verification")
        if (attempt.halt_reason is LiveStopReason.REPEATED_CANDIDATE) != (attempt.repeat_of_candidate_id is not None):
            problems.append("exactly a repeated-candidate halt names the earlier candidate it repeats")
        if attempt.repeat_of_candidate_id is not None and (
                not m.is_safe_id(attempt.repeat_of_candidate_id) or attempt.candidate_sha256 is None):
            problems.append("a repeated candidate has bytes and names a safe earlier candidate")
        return problems

    # Completed.
    if attempt.halt_reason is not None or attempt.repeat_of_candidate_id is not None:
        problems.append("a completed attempt has no halt reason or repeated candidate")
    if attempt.terminal_stage is None or attempt.verdict is None or not isinstance(attempt.category, str):
        return problems + ["a completed attempt has a terminal stage, verdict and category"]
    terminal = _STAGE_INDEX[attempt.terminal_stage]
    if any(s is not StageStatus.OK for s in statuses[:terminal]) or any(
            s is not StageStatus.NOT_RUN for s in statuses[terminal + 1:]):
        problems.append("stages before the terminal stage are ok and stages after it are not_run")
    isolated = attempt.isolated
    if attempt.terminal_stage is GenerationStage.VERIFICATION and attempt.category != \
            GenerationCategory.GENERATION_ONLY.value:
        if isolated is None:
            return problems + ["a verification outcome needs its isolated record"]
        if statuses[_VERIFY] is not StageStatus.OK:
            problems.append("a returned isolated record marks the verification stage ok")
        problems.extend(f"isolated: {p}" for p in check_isolated_result(isolated))
        if attempt.category != isolated.failure_category.value or attempt.verdict is not isolated.verdict:
            problems.append("the attempt outcome must copy the isolated record's verdict and category")
        if isolated.candidate_sha256 != attempt.candidate_sha256:
            problems.append("the isolated record verified different bytes than the attempt's candidate")
        if isolated.candidate_origin is not CandidateOrigin.MODEL_GENERATED or \
                attempt.origin is not CandidateOrigin.MODEL_GENERATED:
            problems.append("live candidates are verified as model_generated")
        # check_live_result binds the exact layout path; it knows the sample ID.
        if not m.is_safe_relative_ref(attempt.isolated_ref):
            problems.append("isolated_ref must be a safe relative reference")
        return problems
    if isolated is not None or attempt.isolated_ref is not None:
        problems.append("only a verification outcome has an isolated record")
    rule = _terminal_rule(attempt.category)
    if rule is None:
        return problems + [f"category {attempt.category!r} is not a generation-stage outcome"]
    stage, status, verdict = rule
    if (attempt.terminal_stage, statuses[terminal], attempt.verdict) != (stage, status, verdict):
        problems.append(f"{attempt.category} ends at {stage.value}/{status.value} with verdict {verdict.value}")
    return problems


def has_repairable_live_evidence(attempt: LiveAttempt) -> bool:
    """Consistency half of live repairability: a completed, model-generated
    attempt whose consistent isolated record shows a definite compile error
    (simulation not run) or a checker mismatch, with a receipt bound to the same
    bytes. It does not consult the policy/profile registries; use
    ``is_live_repairable`` before preparing a repair."""
    if not isinstance(attempt, LiveAttempt) or check_live_attempt(attempt):
        return False
    isolated = attempt.isolated
    if attempt.outcome is not AttemptOutcome.COMPLETED or attempt.verdict is not Verdict.FAIL \
            or attempt.category not in LIVE_REPAIRABLE_CATEGORIES \
            or attempt.terminal_stage is not GenerationStage.VERIFICATION or isolated is None \
            or attempt.origin is not CandidateOrigin.MODEL_GENERATED \
            or isolated.candidate_origin is not CandidateOrigin.MODEL_GENERATED \
            or isolated.blocked_reason is not None or isolated.receipt is None \
            or isolated.receipt.candidate_sha256 != attempt.candidate_sha256:
        return False
    if attempt.category == FailureCategory.COMPILE_ERROR.value:
        return isolated.compile.status is StageStatus.FAILED and isolated.simulation.status is StageStatus.NOT_RUN
    checker = isolated.checker
    return (isolated.compile.status is StageStatus.OK and isolated.simulation.status is StageStatus.OK
            and checker is not None and _is_int(checker.checks) and _is_int(checker.errors)
            and 1 <= checker.errors <= checker.checks)


def is_live_repairable(attempt: LiveAttempt, *, trusted_files: tuple[FileRecord, ...] | None = None,
                       expected_checks: int | None = None, profile: ExecutionProfile | None = None,
                       adopted_policies: frozenset[str] = ADOPTED_EXECUTION_POLICIES,
                       qualified_profiles: frozenset[str] = QUALIFIED_EXECUTION_PROFILES) -> bool:
    """True only for repairable evidence that binds to the host's own launch
    context (trusted files, checker count, selected profile) under an adopted
    policy and a qualified profile. Fails closed: without the host context, or
    with the L1 registries (Q05 open), it is always False."""
    if trusted_files is None or expected_checks is None or profile is None             or not has_repairable_live_evidence(attempt):
        return False
    return not isolated_authority_problems(
        attempt.isolated, candidate_sha256=attempt.candidate_sha256, trusted_files=trusted_files,
        expected_checks=expected_checks, profile=profile, adopted_policies=adopted_policies,
        qualified_profiles=qualified_profiles)


@dataclass(frozen=True)
class LiveResult:
    """Final record of one live trajectory, published last.

    ``inference_calls`` counts invoked model requests; ``token_count_calls``
    counts input-token preflight operations separately. Usage totals are None
    when any invoked call's usage is unavailable (never zero). The estimate is
    derived from reported usage and the recorded pricing date."""

    run_id: str
    task_id: str
    sample_id: str
    trajectory_id: str
    mode: LiveMode
    profile: LiveModelProfile
    attempts: tuple[LiveAttempt, ...]
    stop_reason: LiveStopReason
    final_verdict: Verdict
    final_category: str | None
    final_candidate_id: str | None
    inference_calls: int
    token_count_calls: int
    repairs_invoked: int
    prepared_not_invoked: int
    transport_retries: int
    usage_input_tokens: int | None
    usage_output_tokens: int | None
    reserved_microusd: int
    estimated_microusd: int | None
    limits: LiveLimits
    spend: SpendPolicy
    started_at: str
    finished_at: str
    duration_s: float
    artifacts: tuple[ArtifactRef, ...] = ()
    live_schema_version: str = LIVE_SCHEMA_VERSION


def expected_live_stop_reasons(attempts: tuple[LiveAttempt, ...], limits: LiveLimits,
                               mode: LiveMode) -> frozenset[LiveStopReason] | str:
    """Stop reasons consistent with how the last attempt ended, or a problem."""
    last = attempts[-1]
    if last.outcome is AttemptOutcome.HALTED:
        return frozenset({last.halt_reason})
    if last.outcome is AttemptOutcome.NOT_INVOKED:
        return NOT_INVOKED_STOPS[preflight_state(last, limits)]
    if last.verdict is Verdict.PASS:
        return frozenset({LiveStopReason.PASSED})
    if last.category in PROVIDER_STAGE_CATEGORIES:
        return frozenset({LiveStopReason.PROVIDER_FAILURE})
    if last.category == GenerationCategory.GENERATION_ONLY.value:
        if mode is not LiveMode.GENERATE_ONLY:
            return "generation_only is an outcome of generate_only mode only"
        return frozenset({LiveStopReason.GENERATED_NOT_VERIFIED})
    if last.isolated is not None and last.isolated.blocked_reason is not None:
        return frozenset({LiveStopReason.EXECUTION_BLOCKED})
    if has_repairable_live_evidence(last):
        if last.attempt_index >= limits.max_repairs:
            return frozenset({LiveStopReason.REPAIR_BUDGET_EXHAUSTED})
        return LIVE_BETWEEN_ATTEMPT_REASONS
    return frozenset({LiveStopReason.NON_REPAIRABLE_OUTCOME})


def preflight_state(attempt: LiveAttempt, limits: LiveLimits) -> PreflightState:
    """The input-token preflight state of a validated attempt."""
    if attempt.token_count_calls == 0:
        return PreflightState.NOT_COUNTED
    if attempt.counted_input_tokens is None:
        return PreflightState.COUNT_FAILED
    if attempt.counted_input_tokens > limits.max_input_tokens:
        return PreflightState.OVER_LIMIT
    return PreflightState.WITHIN_LIMIT


_RESULT_COUNTS = ("inference_calls", "token_count_calls", "repairs_invoked", "prepared_not_invoked",
                  "transport_retries", "reserved_microusd")


def _identity_problems(attempts: tuple[LiveAttempt, ...]) -> list[str]:
    """Unique request/response/candidate IDs and the first-repeat rule across the
    trajectory (review M3L1-R1-I5): bytes already seen may appear again only as a
    halted repeat naming the earlier candidate, which ends the trajectory before
    any verification of those bytes."""
    problems = []
    for name in ("request_id", "response_id", "candidate_id"):
        values = [getattr(a, name) for a in attempts if getattr(a, name) is not None]
        if len(set(values)) != len(values):
            problems.append(f"{name} values must be unique across the trajectory")
    seen: dict[str, str] = {}
    for a in attempts:
        digest, repeat = a.candidate_sha256, a.halt_reason is LiveStopReason.REPEATED_CANDIDATE
        if digest is None:
            continue
        if digest in seen:
            if not repeat or a.repeat_of_candidate_id != seen[digest]:
                problems.append(f"attempt {a.attempt_index} repeats the bytes of candidate {seen[digest]}: it must "
                                "halt as repeated_candidate naming that candidate, without verification")
        elif repeat:
            problems.append(f"attempt {a.attempt_index} is halted as a repeat, but no earlier candidate has its bytes")
        else:
            seen[digest] = a.candidate_id
    return problems


def check_live_result(result: LiveResult, *, spend_bounds: SpendPolicy = CURRENT_SPEND_POLICY) -> list[str]:
    """Problems with ``result``. A writer keeps the current spend bounds; a reader
    of stored results passes ``HISTORICAL_SPEND_BOUNDS``."""
    if not isinstance(result, LiveResult):
        return [f"expected LiveResult, got {type(result).__name__}"]
    problems = []
    for name in ("run_id", "task_id", "sample_id", "trajectory_id"):
        if not m.is_safe_id(getattr(result, name)):
            problems.append(f"{name} is not a safe identifier")
    if not isinstance(result.mode, LiveMode) or not isinstance(result.stop_reason, LiveStopReason) \
            or not isinstance(result.final_verdict, Verdict):
        problems.append("mode, stop_reason and final_verdict must be their enum types")
    problems.extend(check_live_profile(result.profile))
    limit_problems = check_live_limits(result.limits)
    problems.extend(limit_problems)
    problems.extend(check_spend_policy(result.spend, result.limits, bounds=spend_bounds))
    if result.live_schema_version != LIVE_SCHEMA_VERSION:
        problems.append(f"live_schema_version must be {LIVE_SCHEMA_VERSION!r}")
    for name in _RESULT_COUNTS:
        if not _is_int(getattr(result, name)) or getattr(result, name) < 0:
            problems.append(f"{name} must be a non-negative integer")
    for name in ("usage_input_tokens", "usage_output_tokens", "estimated_microusd"):
        value = getattr(result, name)
        if value is not None and (not _is_int(value) or value < 0):
            problems.append(f"{name} must be a non-negative integer or None")
    if not _is_text(result.started_at) or not _is_text(result.finished_at):
        problems.append("started_at and finished_at must be text")
    attempts = result.attempts
    if limit_problems or problems:
        return problems
    if not isinstance(attempts, tuple) or not attempts:
        return problems + ["attempts must be a non-empty tuple"]
    for attempt in attempts:
        problems.extend(f"attempt {getattr(attempt, 'attempt_index', '?')}: {p}"
                        for p in check_live_attempt(attempt, result.limits))
    if problems:
        return problems
    try:
        m.canonical_json_bytes(result)
    except (TypeError, ValueError):
        return ["the result is not canonically serializable as UTF-8 JSON"]

    if [a.attempt_index for a in attempts] != list(range(len(attempts))):
        problems.append("attempt indexes must be 0, 1, 2, ... in order")
    problems.extend(_identity_problems(attempts))
    for earlier, later in zip(attempts, attempts[1:]):
        if not has_repairable_live_evidence(earlier):
            problems.append(f"attempt {later.attempt_index} follows an attempt without repairable isolated evidence")
        if later.parent_candidate_id != earlier.candidate_id:
            problems.append(f"attempt {later.attempt_index} must name the previous candidate as its parent")
    for attempt in attempts:
        expected_ref = _isolated_ref_or_none(result.task_id, result.sample_id, attempt.attempt_index)
        if attempt.isolated is not None and (attempt.isolated_ref != expected_ref
                                             or attempt.isolated.task_id != result.task_id):
            problems.append(f"attempt {attempt.attempt_index}: isolated record must be this attempt's layout path")
    if result.mode is LiveMode.GENERATE_ONLY:
        if len(attempts) != 1 or any(a.isolated is not None for a in attempts):
            problems.append("generate_only runs have one attempt and no isolated record")
    elif any(a.category == GenerationCategory.GENERATION_ONLY.value for a in attempts):
        problems.append("verify_isolated runs never end an attempt as generation_only")

    expected = expected_live_stop_reasons(attempts, result.limits, result.mode)
    if isinstance(expected, str):
        problems.append(expected)
    elif result.stop_reason not in expected:
        problems.append(f"stop_reason {result.stop_reason.value} is inconsistent with the last attempt")

    completed = [a for a in attempts if a.outcome is AttemptOutcome.COMPLETED]
    final = completed[-1] if completed else None
    if (result.final_verdict, result.final_category, result.final_candidate_id) != (
            (final.verdict, final.category, final.candidate_id) if final else (Verdict.UNKNOWN, None, None)):
        problems.append("the final outcome is that of the last completed attempt")
    if (result.final_verdict is Verdict.PASS) != (result.stop_reason is LiveStopReason.PASSED):
        problems.append("the final verdict is pass exactly when the stop reason is passed")

    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    not_invoked = len(attempts) - len(invoked)
    repairs = sum(1 for a in invoked if a.attempt_index > 0)  # zero when nothing was invoked
    if (result.inference_calls, result.repairs_invoked, result.prepared_not_invoked) != (
            len(invoked), repairs, not_invoked):
        problems.append("inference_calls, repairs_invoked and prepared_not_invoked must match the attempts")
    if result.inference_calls > result.limits.max_inference_calls:
        problems.append("inference_calls exceeds limits.max_inference_calls")
    if result.token_count_calls != sum(a.token_count_calls for a in attempts) or \
            result.token_count_calls > result.limits.max_token_count_calls:
        problems.append("token_count_calls must equal the attempts' preflight calls, within the limit")
    if result.transport_retries != 0:
        problems.append("transport_retries is fixed at 0")
    usages = [a.usage for a in invoked]
    totals = []
    for name in ("input_tokens", "output_tokens"):
        values = [getattr(u, name) if u is not None else None for u in usages]
        totals.append(None if any(v is None for v in values) else sum(values))
    if (result.usage_input_tokens, result.usage_output_tokens) != tuple(totals):
        problems.append("usage totals are the sum of reported usage, or None when any is unavailable")
    if result.reserved_microusd != result.spend.trajectory_reservation_microusd:
        problems.append("reserved_microusd must equal the spend policy's trajectory reservation")
    expected_estimate = None if None in totals else usage_estimate_microusd(*totals, result.spend.pricing)
    if result.estimated_microusd != expected_estimate:
        problems.append("estimated_microusd is derived from reported usage, or None when it is unavailable")
    if not _is_number(result.duration_s) or result.duration_s < 0:
        problems.append("duration_s must be a non-negative finite number")
    if not isinstance(result.artifacts, tuple) or not all(isinstance(a, ArtifactRef) for a in result.artifacts):
        problems.append("artifacts must be a tuple of ArtifactRef")
    problems.extend(secret_like_problems(result))
    return problems


# =============================================================================
# Layout (L4 writes it; frozen here) and record-family dispatch
# =============================================================================

LIVE_RUN_FILES = ("manifest.json", "public_task.json", "result.json")
LIVE_ATTEMPT_FILES: dict[str, str] = {
    "request": "request.json",
    "response": "response.json",
    "candidate_record": "candidate.json",
    "candidate": "candidate.v",
    "feedback": "feedback.json",
    "isolated": "isolated_verification.json",
    # L2b (proposal LD-P17): the adapter's sanitized per-operation call records
    # (token count and inference: outcome, failure kind, HTTP status, byte counts,
    # duration). Untagged; the live manifest's family governs it.
    "calls": "provider_calls.json",
}
# Imported worker logs live in their own directory, distinct from the offline
# repair layout's ``verification/`` (an M1 record), so no reader can mistake one
# for the other.
LIVE_ISOLATED_DIR = "isolated"


def live_attempt_dir(task_id: str, sample_id: str, attempt_index: int) -> str:
    if not m.is_safe_id(task_id) or not m.is_safe_id(sample_id) or not _is_int(attempt_index) \
            or not 0 <= attempt_index <= PROPOSED_LIVE_LIMITS.max_repairs:
        raise ValueError("unsafe task/sample ID or attempt index outside the live limits")
    return f"tasks/{task_id}/samples/{sample_id}/attempts/{attempt_index:03d}"


def isolated_verification_ref(task_id: str, sample_id: str, attempt_index: int) -> str:
    return f"{live_attempt_dir(task_id, sample_id, attempt_index)}/{LIVE_ATTEMPT_FILES['isolated']}"


def _isolated_ref_or_none(task_id: object, sample_id: object, attempt_index: object) -> str | None:
    try:
        return isolated_verification_ref(task_id, sample_id, attempt_index)  # type: ignore[arg-type]
    except ValueError:
        return None


class RecordFamily(str, Enum):
    M1_VERIFICATION = "m1_verification"
    GENERATION = "generation"
    REPAIR = "repair"
    LIVE = "live"
    ISOLATED = "isolated"


# Top-level tag field -> (family, the one supported version). Each stored record
# carries exactly one tag at its top level; nested records keep their own.
RECORD_FAMILY_TAGS: dict[str, tuple[RecordFamily, str]] = {
    "schema_version": (RecordFamily.M1_VERIFICATION, m.SCHEMA_VERSION),
    "generation_schema_version": (RecordFamily.GENERATION, m.GENERATION_SCHEMA_VERSION),
    "repair_schema_version": (RecordFamily.REPAIR, "1"),
    "live_schema_version": (RecordFamily.LIVE, LIVE_SCHEMA_VERSION),
    "isolated_schema_version": (RecordFamily.ISOLATED, ISOLATED_SCHEMA_VERSION),
}


class RecordFamilyError(ValueError):
    pass


def record_family(data: Mapping[str, Any]) -> RecordFamily:
    """The record family of a decoded JSON object, from its single top-level
    schema tag. Missing, multiple or unsupported tags are refused, so a reader
    never interprets a record under another family's rules."""
    if not isinstance(data, Mapping):
        raise RecordFamilyError("a stored record is a JSON object")
    tags = [name for name in RECORD_FAMILY_TAGS if name in data]
    if not tags:
        raise RecordFamilyError("no schema tag")
    if len(tags) > 1:
        raise RecordFamilyError(f"ambiguous schema tags: {', '.join(tags)}")
    family, version = RECORD_FAMILY_TAGS[tags[0]]
    if data[tags[0]] != version:
        raise RecordFamilyError(f"unsupported {tags[0]} {data[tags[0]]!r} (supported: {version!r})")
    return family


__all__ = [
    "ADOPTED_EXECUTION_POLICIES", "CREDENTIAL_ENV_VAR", "EXECUTION_POLICY_VERSION", "EnforcedLimits",
    "ExecutionProfile", "ExecutionReceipt", "IMPORTABLE_OUTPUTS", "ISOLATED_SCHEMA_VERSION", "ISOLATION_MOUNTS",
    "IsolatedVerificationResult", "IsolationBlockedReason", "LIVE_ATTEMPT_FILES", "LIVE_EFFORT",
    "LIVE_ISOLATED_DIR", "LIVE_LAYOUT_VERSION", "LIVE_MODEL", "LIVE_PROVIDER", "LIVE_REPAIRABLE_CATEGORIES",
    "CUSTOM_TASK_ID_RE", "is_custom_live_task_id", "LIVE_RUN_FILES", "LIVE_SCHEMA_VERSION", "LIVE_SETTING_NAMES",
    "LIVE_SUPPORTED_TASKS",
    "LiveAttempt",
    "LiveConfigError", "LiveLimits", "LiveMode", "LiveModelProfile", "LiveResult", "LiveRunConfig",
    "LiveStopReason", "NOT_INVOKED_STOPS", "PROFILE_TARGETS", "PreflightState", "STAGE_TOOLS", "PROPOSED_LIVE_LIMITS", "PROPOSED_SPEND_POLICY",
    "CURRENT_SPEND_POLICY", "HISTORICAL_SPEND_BOUNDS",
    "PricingSnapshot", "QUALIFIED_EXECUTION_PROFILES", "RECORD_FAMILY_TAGS", "RecordFamily", "RecordFamilyError",
    "SECRET_TEXT_PATTERNS", "SELECTED_PROFILE", "SpendPolicy", "check_execution_profile",
    "check_execution_receipt", "check_isolated_result", "check_live_attempt", "check_live_config",
    "check_live_limits", "check_live_profile", "check_live_request_identity", "check_live_response",
    "check_live_result", "check_live_settings", "check_pricing", "check_spend_policy", "execution_gate",
    "execution_profile_sha256", "expected_live_stop_reasons", "has_repairable_live_evidence",
    "is_live_repairable", "isolated_authority_problems", "isolated_verification_ref", "live_attempt_dir",
    "live_settings", "load_live_config", "preflight_state", "process_stage_status", "stage_logs", "record_family", "secret_like_problems", "usage_estimate_microusd",
    "worst_case_inference_microusd",
]

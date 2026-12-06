"""Live demo service: generate-only (L2b) and isolated verification with
bounded live repair (L4a).

``run_live_demo`` is the application service the CLI uses now and the
localhost UI will use later (plan §3). Both modes share one trajectory:

* **generate_only** (L2b, unchanged): one public request to the live provider,
  the reviewed extraction, interface and admission checks, and storage of the
  model-generated candidate. No HDL tool is ever launched.
* **verify_isolated** (L4a): each admitted candidate is verified by the
  reviewed isolated backend (``tools.isolated_simulation.verify_isolated``)
  under the host's own measured execution profile, and a repairable failure
  (compile error or checker mismatch, with host authority) leads to a live
  repair request carrying sanitized feedback, up to ``limits.max_repairs``.

Order of one run (each step is skipped once the run has stopped):

1. Validate the configuration, the provider's capabilities and, for
   verify_isolated, the **host verifier** (``HostVerifier``: the profile the
   host measured from its runtime, the runtime and the trusted bundle; never
   built from configuration or stored JSON). If the isolation gate is closed
   for that profile, the run is refused here, before anything is reserved, so
   no paid call is made for a candidate that cannot be verified. Refuse an
   existing output path. Nothing is written or reserved yet.
2. Take the single-run ledger lock and durably reserve the trajectory's spend
   reservation (``live_ledger``). A refusal here creates no run directory.
3. Record the Git state, then create the run and write its live manifest,
   public task and first request.
4. Per attempt, preflight: the prompt byte budget, then the time left for a
   token count, then the input-token count and its limit, then the time left
   for inference. In verify_isolated mode the time kept for inference also
   leaves the candidate's whole verification (``verification_time_s``): a
   candidate that could not be verified is never paid for. A request is sent
   only when every check passed; at most one count and one inference per
   attempt, no retries.
5. Inference (``generate`` for attempt 0, ``generate_repair`` after), with a
   timeout of at most ``inference_timeout_s`` and at most the time left minus
   the reserves. Store the call records and the response; extract, check the
   interface and screen the candidate; store it as ``model_generated`` (live
   output is never relabelled, even when its bytes match a reviewed fixture).
6. verify_isolated only: bytes already seen halt the attempt as
   ``repeated_candidate``; too little artifact budget or time halts it before
   verification. Otherwise the candidate is verified with origin
   ``model_generated`` in a private temporary directory outside the run. The
   host then binds the result to its own launch context: every log the receipt
   lists is read back (bounded, regular file) and hash-checked, and a pass,
   compile error or mismatch must pass ``isolated_authority_problems`` with the
   bundle's pinned trusted-file hashes, its checker count and the measured
   profile. Evidence that does not bind is never relied on: the host records an
   ``unknown`` / ``infrastructure_error`` result in its place, naming why. The
   logs the receipt lists are published under the attempt's ``isolated/``
   directory, then the isolated record.
7. Stop on pass, execution blocked, a non-repairable outcome or exhausted
   repairs. A repair needs ``is_live_repairable`` with the host context; before
   preparing it the run must still have time for a whole attempt and artifact
   budget for its records, else it stops (``deadline_exceeded`` /
   ``artifact_budget_exhausted``). The feedback comes from
   ``live_feedback.build_live_feedback``; the repair request carries only the
   public task, the previous candidate's text and that feedback.
8. Publish the ``LiveResult`` last, close the reservation from the adapter's
   call records (``_charge``) and release the lock.

**Custom tasks** (custom_spec v1 §4.2–§4.3, L7 slice C1b): a configuration
whose task id is ``custom-<16 hex>`` runs only with its ``custom_spec``, in
generate_only mode with no profile and no verifier. Step 1 rebuilds the spec
through ``custom_spec.validate`` (a directly constructed ``CustomSpec`` is
never trusted as is) and requires its derived id to equal the configuration's;
every mismatch is refused there, before anything is reserved. The task is the
spec's derived task, the prompt is ``rtl-custom-v1`` and the manifest's
``task_source`` names the spec's version and hash. Registry runs record
``{"kind": "registry"}``; their request, prompt and behavior are unchanged.
A custom run never reaches an HDL tool: generate_only stops after attempt 0.

**Version "2" specifications** (demo_v1 §4-§6, slice V1-C2): a ``CustomSpecV2``
is rebuilt through ``custom_spec.validate_v2`` the same way, and everything
after step 1 uses only the rebuilt spec. Its task is the revision ``u2`` task,
the prompt is ``rtl-custom-v2``, and ``task_source`` embeds the exact nine-key
record (``{"kind", "custom_spec_version": "2", "spec_sha256", "record"}``) in
the manifest, which is written before the public task, the request and any
provider call. The interface stage uses ``rtl.read_interface``: a model-selected
task (no declared ports) is read by ``observe_interface`` and its diagnostic,
which lists every observed port, is stored as the interface stage message; a
declared task is compared by ``validate_interface`` as before. There is still
one token count and at most one inference; nothing plans the interface first.

An exception other than cancellation still closes the reservation from the
call records before it propagates; if that close also fails, a note is added
to the original exception, which is never replaced. Cancellation
(KeyboardInterrupt, a termination signal) leaves the reservation open, so it
keeps counting in full; an active worker container is still removed by the
backend's cleanup. If closing fails after the result was published, the run is
still returned with a ``ledger_warning`` and ``ledger_entry`` as the ledger
actually records it, read back after the failure (review M3L2B-R1-I2).
"""

from __future__ import annotations

import hashlib
import platform
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence

from verilog_copilot import __version__, custom_spec as CS, live_feedback as LF, live_models as L, models as m, rtl
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.controller import collect_code_revision
from verilog_copilot.live_ledger import (EntryStatus, HeldLedger, LedgerCommitUncertain, LedgerEntry, LedgerError,
                                         SpendLedger)
from verilog_copilot.live_storage import LiveRun
from verilog_copilot.models import (CandidateOrigin, FailureCategory, FileRecord, StageResult, StageStatus, Verdict,
                                    VerificationBundle)
from verilog_copilot.prompts import (CUSTOM_PROMPT_VERSION, CUSTOM_V2_PROMPT_VERSION, PROMPT_VERSION,
                                     render_custom_prompt, render_custom_v2_prompt, render_prompt)
from verilog_copilot.providers.base import error_response
from verilog_copilot.repair_models import (AttemptOutcome, RepairCandidate, RepairRequest, candidate_file_ref,
                                           prompt_budget_problems)
from verilog_copilot.repair_prompts import build_repair_request
from verilog_copilot.repair_storage import _read_regular
from verilog_copilot.storage import OutputExistsError
from verilog_copilot.tools import isolation as iso
from verilog_copilot.tools.isolated_simulation import IsolatedLimits, verify_isolated

# Time kept free before each API call: the 0.25 s cleanup allowance of LD-P13
# plus local processing (proposal LD-P16).
STAGE_RESERVE_S = 1.0
# An inference call is not started with less time than this (proposal LD-P16).
MIN_INFERENCE_TIMEOUT_S = 10.0
# Artifact allowances (estimates; the run's publication budget stays the hard cap).
ISOLATED_RECORD_ALLOWANCE = 64 * 1024
ATTEMPT_RECORD_ALLOWANCE = 64 * 1024
# Outcomes that need host authority before they are relied on (pass or repair).
_DEFINITE = frozenset({FailureCategory.NONE, FailureCategory.COMPILE_ERROR, FailureCategory.TEST_MISMATCH})
_MAX_HOST_MESSAGE_CHARS = 2000


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LiveProvider(Protocol):
    """What the service needs from the live adapter (``AnthropicProvider``)."""

    calls: list[Any]

    @property
    def capabilities(self) -> m.ProviderCapabilities: ...

    def count_input_tokens(self, request: m.GenerationRequest | RepairRequest) -> Any: ...

    def generate(self, request: m.GenerationRequest, *, timeout_s: float | None = None) -> m.GenerationResponse: ...

    def generate_repair(self, request: RepairRequest, *, timeout_s: float | None = None) -> m.GenerationResponse: ...


@dataclass(frozen=True)
class HostVerifier:
    """The host's isolated execution context for verify_isolated mode.

    ``profile`` is the profile the host measured from its own runtime
    (``tools.isolation.proposed_profile``), ``runtime`` the Docker runtime and
    ``bundle`` the trusted verification bundle. A missing runtime or profile is
    allowed here and refused by the gate; naming a profile in the configuration
    grants nothing."""

    profile: L.ExecutionProfile | None
    runtime: iso.DockerRuntime | None
    bundle: VerificationBundle

    @property
    def trusted_files(self) -> tuple[FileRecord, ...]:
        """The trusted files as the receipt must list them, from the bundle's
        **pinned** hashes (not from the files on disk)."""
        return tuple(FileRecord(f"trusted/{Path(tf.path).name}", tf.sha256) for tf in self.bundle.trusted_files)


@dataclass(frozen=True)
class LiveDemoOutcome:
    """``ledger_warning`` is set when the run completed but closing its
    reservation failed. ``ledger_entry`` is then the entry as read back from the
    ledger after the failure (or the open reservation, if it could not be read),
    and the warning states that state."""

    result: L.LiveResult
    run_root: Path
    ledger_entry: LedgerEntry
    ledger_warning: str | None = None
    # Set when result.json was published but a temporary file could not be removed
    # afterwards, so the run root holds an extra, unlisted file (review M3L2B-R2-N1).
    storage_warning: str | None = None


def isolated_limits(limits: L.LiveLimits) -> IsolatedLimits:
    """The backend limits of one verification, from the live limits."""
    return IsolatedLimits(compile_timeout_s=limits.compile_timeout_s, simulation_timeout_s=limits.simulation_timeout_s,
                          max_log_bytes=limits.max_stream_bytes, max_candidate_bytes=limits.max_candidate_bytes)


def verification_time_s(limits: L.LiveLimits) -> float:
    """Trajectory time kept for one verification: the backend's wall deadline
    (both tool timeouts, version probes and launch overhead), its cleanup
    allowance and the stage reserve. 121 s at the proposed limits."""
    return isolated_limits(limits).wall_deadline_s + iso.CLEANUP_ALLOWANCE_S + STAGE_RESERVE_S


def verification_bytes(limits: L.LiveLimits) -> int:
    """Artifact budget kept for one verification: four logs and the record."""
    return 4 * limits.max_stream_bytes + ISOLATED_RECORD_ALLOWANCE


def attempt_bytes(limits: L.LiveLimits) -> int:
    """Conservative estimate of one attempt's records before verification
    (request with the previous candidate, response, candidate, feedback, call
    records). An estimate, not a cap: publication enforces the budget."""
    return (2 * limits.max_prompt_bytes + 2 * limits.max_candidate_bytes + 2 * limits.max_response_bytes
            + limits.max_candidate_bytes + limits.max_feedback_bytes + ATTEMPT_RECORD_ALLOWANCE)


def _verifier_problems(config: L.LiveRunConfig, verifier: object) -> list[str]:
    if not isinstance(verifier, HostVerifier):
        return ["verify_isolated mode needs the host's verifier (measured profile, runtime and trusted bundle)"]
    problems = []
    if not isinstance(verifier.bundle, VerificationBundle) or verifier.bundle.task_id != config.task_id:
        problems.append("the host verifier's trusted bundle must be for the configured task")
    profile = verifier.profile
    if profile is not None and getattr(profile, "profile_id", None) != config.execution_profile_id:
        problems.append("execution_profile_id must name the profile the host measured")
    reason = L.execution_gate(profile)
    if reason is None and verifier.runtime is None:
        reason = L.IsolationBlockedReason.RUNTIME_UNAVAILABLE
    if reason is not None:
        problems.append(f"the isolated execution gate is closed on this host ({reason.value}); nothing is reserved "
                        "and no paid call is made")
    if not L.check_live_limits(config.limits) and config.limits.max_repairs:
        floor = LF.feedback_budget_floor(LF.live_repair_limits(config.limits))
        if config.limits.max_feedback_bytes < floor:
            problems.append(f"limits.max_feedback_bytes must be at least {floor} bytes so every repairable outcome "
                            "has valid feedback")
    return problems


Spec = CS.CustomSpec | CS.CustomSpecV2


def resolve_custom_spec(config: object, custom_spec: object) -> tuple[Spec | None, list[str]]:
    """The validated specification of a custom-task configuration (contract
    §4.2), or why the pairing is refused. The spec is rebuilt from its record by
    ``custom_spec.validate`` (version "1") or ``custom_spec.validate_v2`` (version
    "2", demo_v1); its derived id must equal the configuration's. Callers use only
    the returned spec, never the object they passed in. A registry configuration
    takes no spec, and a custom one never falls back to the registry."""
    task_id = getattr(config, "task_id", None)
    custom_id = L.is_custom_live_task_id(task_id)
    if custom_spec is None:
        return None, (["a custom task needs its specification; there is no fallback to the task registry"]
                      if custom_id else [])
    if not custom_id:
        return None, ["a specification is only for custom task ids"]
    if not isinstance(custom_spec, (CS.CustomSpec, CS.CustomSpecV2)):
        return None, ["the custom specification must be a CustomSpec or CustomSpecV2"]
    rebuild = CS.validate if isinstance(custom_spec, CS.CustomSpec) else CS.validate_v2
    try:
        spec = rebuild(custom_spec.to_record())
    except CS.CustomSpecError as exc:
        return None, [f"the custom specification is invalid: {p.message}" for p in exc.problems]
    except (AttributeError, TypeError, ValueError):
        return None, ["the custom specification is invalid: its ports are not port records"]
    if spec.task_id() != task_id:
        return None, ["the custom specification and the configuration name different tasks"]
    return spec, []


def _task_source(spec: Spec | None) -> dict:
    """The manifest's ``task_source`` (custom_spec v1 §6.1; demo_v1 §6.1 for version "2",
    which also embeds the record: its label and origins are not in the public task)."""
    if spec is None:
        return {"kind": "registry"}
    if isinstance(spec, CS.CustomSpecV2):
        return {"kind": "custom", "custom_spec_version": CS.CUSTOM_SPEC_V2_VERSION,
                "spec_sha256": spec.spec_sha256(), "record": spec.to_record()}
    return {"kind": "custom", "custom_spec_version": CS.CUSTOM_SPEC_VERSION, "spec_sha256": spec.spec_sha256()}


def check_service_config(config: L.LiveRunConfig, session_id: object, provider: Any,
                         verifier: object = None, *, custom_spec: object = None) -> list[str]:
    """Problems that stop a run before anything is reserved or written."""
    problems = L.check_live_config(config)
    problems.extend(resolve_custom_spec(config, custom_spec)[1])
    verify_mode = isinstance(config, L.LiveRunConfig) and config.mode is L.LiveMode.VERIFY_ISOLATED
    if verify_mode:
        problems.extend(_verifier_problems(config, verifier))
    elif verifier is not None:
        problems.append("generate_only mode takes no host verifier")
    if not m.is_safe_id(session_id):
        problems.append("session_id must be a safe identifier")
    if isinstance(config, L.LiveRunConfig) and isinstance(config.spend, L.SpendPolicy):
        # L1 only forbids raising the ceilings. A lower reservation or other prices
        # would let the ledger under-count every run, so both are fixed here
        # (LD-D4 / proposal LD-P16); lowering a ceiling remains allowed.
        if config.spend.pricing != L.PricingSnapshot():
            problems.append("spend.pricing must be the reviewed pricing snapshot "
                            f"({L.PricingSnapshot().checked_on}); a pricing change needs review")
        if config.spend.trajectory_reservation_microusd != L.PROPOSED_SPEND_POLICY.trajectory_reservation_microusd:
            problems.append("spend.trajectory_reservation_microusd must be the adopted "
                            f"{L.PROPOSED_SPEND_POLICY.trajectory_reservation_microusd} µUSD (LD-D4)")
    caps = getattr(provider, "capabilities", None)
    if not isinstance(caps, m.ProviderCapabilities) or caps.kind is not m.ProviderKind.LIVE \
            or caps.provenance_policy is not m.ProvenancePolicy.MODEL_OUTPUT \
            or not isinstance(getattr(provider, "calls", None), list):
        problems.append("the provider must be a live adapter (model-output provenance) with call records")
    elif verify_mode and not callable(getattr(provider, "generate_repair", None)):
        problems.append("verify_isolated mode needs a provider that supports live repair requests")
    return problems


def build_live_request(task: m.TaskSpec, limits: L.LiveLimits, *, run_id: str, sample_id: str,
                       trajectory_id: str, request_id: str, created_at: str) -> m.GenerationRequest:
    """The attempt-0 request: the versioned one-shot prompt (``rtl-custom-v1`` for a
    custom task id, ``rtl-custom-v2`` for a revision ``u2`` custom task) and the fixed
    live profile. Each renderer refuses a task of the other revision."""
    if L.is_custom_live_task_id(task.task_id) and task.revision == m.CUSTOM_V2_TASK_REVISION:
        version, prompt = CUSTOM_V2_PROMPT_VERSION, render_custom_v2_prompt(task)
    elif L.is_custom_live_task_id(task.task_id):
        version, prompt = CUSTOM_PROMPT_VERSION, render_custom_prompt(task)
    else:
        version, prompt = PROMPT_VERSION, render_prompt(task)
    settings = L.live_settings(limits)
    return m.GenerationRequest(
        request_id=request_id, run_id=run_id, sample_id=sample_id, trajectory_id=trajectory_id, attempt_index=0,
        task=task, task_sha256=m.task_content_sha256(task), prompt_version=version, prompt_text=prompt,
        prompt_sha256=m.sha256_text(prompt), model_label=L.LIVE_MODEL, max_response_bytes=limits.max_response_bytes,
        settings=settings, fingerprint_version=m.FINGERPRINT_VERSION,
        fingerprint=m.request_fingerprint(task, prompt_version=version, prompt_text=prompt,
                                          model_label=L.LIVE_MODEL, max_response_bytes=limits.max_response_bytes,
                                          settings=settings),
        created_at=created_at)


def _charge(records: Sequence[Any], pricing: L.PricingSnapshot) -> tuple[int | None, str]:
    """The known charge of a run from the adapter's inference call records, or
    None when it is ambiguous. Token counts are not priced. An inference record
    with ``sdk_calls == 0`` failed before any request left the process."""
    sent = [r for r in records if getattr(r, "operation", None) != "count_tokens" and getattr(r, "sdk_calls", 1)]
    if not sent:
        return 0, "no inference request was sent"
    if all(isinstance(r.input_tokens, int) and isinstance(r.output_tokens, int) for r in sent):
        return (sum(L.usage_estimate_microusd(r.input_tokens, r.output_tokens, pricing) for r in sent),
                "estimate from provider-reported usage")
    return None, "an inference request may have been sent and its usage is unavailable"


def _close(held: HeldLedger, entry: LedgerEntry, records: Sequence[Any], pricing: L.PricingSnapshot) -> LedgerEntry:
    if entry.status is not EntryStatus.RESERVED:
        return entry
    charged, note = _charge(records, pricing)
    return held.mark_ambiguous(entry.entry_id, note) if charged is None else held.settle(entry.entry_id, charged, note)


def _execution(config: L.LiveRunConfig, verifier: HostVerifier | None) -> dict:
    if verifier is None:
        return {"hdl_tools": "never launched (generate_only)"}
    profile = verifier.profile
    return {"hdl_tools": "isolated worker only (verify_isolated); no host fallback",
            "profile_id": profile.profile_id, "profile_sha256": L.execution_profile_sha256(profile),
            "policy_version": profile.policy_version, "runtime": profile.runtime,
            "runtime_version": profile.runtime_version, "image_digest": profile.image_digest,
            "iverilog_version": profile.iverilog_version, "vvp_version": profile.vvp_version,
            "trusted_files": m.to_jsonable(verifier.trusted_files),
            "expected_checks": verifier.bundle.expected_checks,
            "verification_reserve_s": verification_time_s(config.limits)}


def _manifest(config: L.LiveRunConfig, task: m.TaskSpec, request: m.GenerationRequest, caps: m.ProviderCapabilities,
              revision: dict, entry: LedgerEntry, session_id: str, created_at: str, ledger_dir: Path,
              verifier: HostVerifier | None, spec: Spec | None = None) -> dict:
    timing = {"stage_reserve_s": STAGE_RESERVE_S, "min_inference_timeout_s": MIN_INFERENCE_TIMEOUT_S}
    if verifier is not None:
        timing["verification_reserve_s"] = verification_time_s(config.limits)
    return {
        "live_schema_version": L.LIVE_SCHEMA_VERSION,
        "layout_version": L.LIVE_LAYOUT_VERSION,
        "created_at": created_at,
        "run_id": request.run_id,
        "task_id": task.task_id,
        "sample_id": request.sample_id,
        "trajectory_id": request.trajectory_id,
        "package_version": __version__,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "code_revision": revision,
        "config": m.to_jsonable(config),
        "adapter": {"adapter_id": caps.adapter_id, "adapter_version": caps.adapter_version},
        "prompt": {"version": request.prompt_version, "sha256": request.prompt_sha256},
        "request_fingerprint": request.fingerprint,
        "spend": {"session_id": session_id, "ledger_entry_id": entry.entry_id,
                  "ledger_dir": str(Path(ledger_dir).resolve()),
                  "reserved_microusd": entry.reserved_microusd,
                  "pricing_checked_on": config.spend.pricing.checked_on},
        "timing": timing,
        "execution": _execution(config, verifier),
        "task_source": _task_source(spec),
    }


def _stages(records: dict[m.GenerationStage, m.StageRecord]) -> tuple[m.StageRecord, ...]:
    return tuple(records.get(s, m.StageRecord(s, m.StageStatus.NOT_RUN)) for s in m.GENERATION_STAGE_ORDER)


def run_live_demo(config: L.LiveRunConfig, *, session_id: str, provider: LiveProvider, ledger_dir: Path,
                  verifier: HostVerifier | None = None, monotonic: Callable[[], float] = time.monotonic,
                  clock: Callable[[], str] = _utc_now, source_dir: Path | None = None,
                  custom_spec: Spec | None = None) -> LiveDemoOutcome:
    """Run one live trajectory and return its published result.

    ``custom_spec`` is required for, and only for, a custom task id (contract
    §4.2). Raises ``LiveConfigError`` (bad configuration or pairing, or a closed
    isolation gate in verify_isolated mode), ``OutputExistsError``,
    ``live_ledger.LedgerError`` (busy, budget unavailable, unusable ledger) or a
    storage error; cancellation propagates."""
    problems = check_service_config(config, session_id, provider, verifier, custom_spec=custom_spec)
    if problems:
        raise L.LiveConfigError(problems)
    if Path(config.output_dir).exists():
        raise OutputExistsError(f"output path already exists, refusing to overwrite: {config.output_dir}")
    limits, caps = config.limits, provider.capabilities
    spec = resolve_custom_spec(config, custom_spec)[0]
    task = spec.to_task_spec() if spec is not None else local_tasks.get_task_spec(config.task_id)
    run_id, sample_id, trajectory_id = m.new_id("run"), m.new_id("smp"), m.new_id("trj")
    started_at, start = clock(), monotonic()
    deadline = start + limits.trajectory_deadline_s
    request = build_live_request(task, limits, run_id=run_id, sample_id=sample_id, trajectory_id=trajectory_id,
                                 request_id=m.new_id("req"), created_at=started_at)

    with SpendLedger(ledger_dir).acquire() as held:
        entry = held.reserve(run_id=run_id, session_id=session_id, policy=config.spend)
        first_call = len(provider.calls)
        try:
            revision = collect_code_revision(source_dir or Path(__file__).resolve().parent)
            run = LiveRun.create(config.output_dir, run_id=run_id, task_id=task.task_id, sample_id=sample_id,
                                 limits=limits)
            run.write_manifest(_manifest(config, task, request, caps, revision, entry, session_id, clock(),
                                         ledger_dir, verifier, spec))
            run.write_public_task(task)
            run.write_request(0, request)
            trajectory = _Trajectory(run, provider, caps, config, verifier, task, trajectory_id, deadline,
                                     monotonic, clock, first_call)
            attempts, stop = trajectory.execute(request)
            result = _result(run, config, attempts, stop, trajectory_id, started_at, clock(), monotonic() - start)
            run.write_result(result)
        except Exception as exc:
            try:
                _close(held, entry, provider.calls[first_call:], config.spend.pricing)
            except LedgerError as cleanup:  # never replace the original error
                add_note = getattr(exc, "add_note", None)  # Python 3.11+ (review M3L2B-R2-N2)
                if callable(add_note):
                    add_note(f"the spend reservation could not be closed: {cleanup}")
            raise
        warning = None
        try:
            entry = _close(held, entry, provider.calls[first_call:], config.spend.pricing)
        except LedgerError as exc:  # the run is complete: report what the ledger actually records
            entry, warning = _state_after_failed_close(held, entry, exc)
    storage_warning = None
    if run.leftover_temporaries:
        storage_warning = ("result.json was published, but these temporary files could not be removed and remain in "
                           "the run directory: " + ", ".join(run.leftover_temporaries))
    return LiveDemoOutcome(result, run.root, entry, warning, storage_warning)


def _state_after_failed_close(held: HeldLedger, entry: LedgerEntry, exc: LedgerError) -> tuple[LedgerEntry, str]:
    try:
        current = next((e for e in held.entries() if e.entry_id == entry.entry_id), None)
    except LedgerError:
        current = None
    if current is None:
        return entry, (f"closing the spend reservation failed ({exc}) and the ledger could not be read back; "
                       "treat the reservation as open: it counts in full")
    if current.status is EntryStatus.RESERVED:
        return current, f"closing the spend reservation failed ({exc}); it stays open and counts in full"
    note = "; this update may not survive a crash" if isinstance(exc, LedgerCommitUncertain) else ""
    return current, f"closing the spend reservation reported a failure ({exc}); the ledger records it as " \
                    f"{current.status.value}{note}"


@dataclass(frozen=True)
class _Repairable:
    """What a repair is prepared from: the previous candidate, its bytes, its
    host-bound isolated record and the logs the host holds for it."""

    candidate: RepairCandidate
    data: bytes
    isolated: L.IsolatedVerificationResult
    logs: dict


_Step = tuple[L.LiveAttempt, "L.LiveStopReason | None", "_Repairable | None"]


class _Trajectory:
    """One live trajectory: attempt 0 and up to ``limits.max_repairs`` repairs."""

    def __init__(self, run: LiveRun, provider: LiveProvider, caps: m.ProviderCapabilities, config: L.LiveRunConfig,
                 verifier: HostVerifier | None, task: m.TaskSpec, trajectory_id: str, deadline: float,
                 monotonic: Callable[[], float], clock: Callable[[], str], first_call: int) -> None:
        self.run, self.provider, self.caps, self.config = run, provider, caps, config
        self.verifier, self.task, self.trajectory_id = verifier, task, trajectory_id
        self.deadline, self.monotonic, self.clock, self.first_call = deadline, monotonic, clock, first_call
        self.limits = config.limits
        self.verify_mode = config.mode is L.LiveMode.VERIFY_ISOLATED
        self.repair_limits = LF.live_repair_limits(self.limits)
        # verify_isolated keeps time for the candidate's verification before paying for it.
        self.verify_s = verification_time_s(self.limits) if self.verify_mode else 0.0
        self.seen: dict[str, str] = {}  # candidate sha256 -> first candidate ID with those bytes

    def left(self) -> float:
        return self.deadline - self.monotonic()

    def execute(self, request: m.GenerationRequest) -> tuple[tuple[L.LiveAttempt, ...], L.LiveStopReason]:
        attempts: list[L.LiveAttempt] = []
        current: m.GenerationRequest | RepairRequest = request
        parent: str | None = None
        while True:
            attempt, stop, carry = self.attempt(len(attempts), current, parent)
            attempts.append(attempt)
            if stop is not None:
                return tuple(attempts), stop
            prepared = self.prepare_repair(len(attempts), carry)
            if isinstance(prepared, L.LiveStopReason):
                return tuple(attempts), prepared
            current, parent = prepared, carry.candidate.candidate_id

    # --- one attempt -------------------------------------------------------------------------------

    def attempt(self, index: int, request: m.GenerationRequest | RepairRequest, parent: str | None) -> _Step:
        limits, run = self.limits, self.run
        feedback_sha = request.feedback_sha256 if isinstance(request, RepairRequest) else None

        def calls() -> list[Any]:
            return [r for r in self.provider.calls[self.first_call:]
                    if getattr(r, "request_id", None) == request.request_id]

        def not_invoked(token_calls: int, counted: int | None, stop: L.LiveStopReason) -> _Step:
            run.write_calls(index, request.request_id, calls())
            return L.LiveAttempt(
                attempt_index=index, outcome=AttemptOutcome.NOT_INVOKED, request_id=request.request_id,
                request_fingerprint=request.fingerprint, response_id=None, candidate_id=None,
                parent_candidate_id=parent, candidate_sha256=None, origin=None, stages=_stages({}),
                terminal_stage=None, verdict=None, category=None, feedback_sha256=feedback_sha,
                token_count_calls=token_calls, counted_input_tokens=counted), stop, None

        # Preflight, in the order the L1 preflight states assume.
        over_budget = len(request.prompt_text.encode("utf-8")) > limits.max_prompt_bytes if index == 0 \
            else bool(prompt_budget_problems(request, self.repair_limits))
        if over_budget:
            return not_invoked(0, None, L.LiveStopReason.PROMPT_BUDGET_EXCEEDED)
        # In verify_isolated mode a count is made only when the whole attempt still fits.
        count_needs = limits.token_count_timeout_s + STAGE_RESERVE_S
        if self.verify_mode:
            count_needs += MIN_INFERENCE_TIMEOUT_S + STAGE_RESERVE_S + self.verify_s
        if self.left() < count_needs:
            return not_invoked(0, None, L.LiveStopReason.DEADLINE_EXCEEDED)
        count = self.provider.count_input_tokens(request)
        counted = getattr(count, "input_tokens", None)
        if not isinstance(counted, int) or isinstance(counted, bool) or counted < 0:
            return not_invoked(1, None, L.LiveStopReason.TOKEN_COUNT_FAILED)
        if counted > limits.max_input_tokens:
            return not_invoked(1, counted, L.LiveStopReason.PROMPT_BUDGET_EXCEEDED)
        timeout = min(limits.inference_timeout_s, self.left() - STAGE_RESERVE_S - self.verify_s)
        if timeout < MIN_INFERENCE_TIMEOUT_S:
            return not_invoked(1, counted, L.LiveStopReason.DEADLINE_EXCEEDED)

        sent_at = self.monotonic()
        if index == 0:
            response = self.provider.generate(request, timeout_s=timeout)
        else:
            response = self.provider.generate_repair(request, timeout_s=timeout)
        if not isinstance(response, m.GenerationResponse) or response.request_id != request.request_id \
                or L.check_live_response(response, limits):
            response = error_response(request, self.caps, m.ProviderError(
                m.ProviderErrorCode.INTERNAL_ERROR, "the provider returned an inconsistent response"),
                response_id=m.new_id("rsp"), latency_s=round(self.monotonic() - sent_at, 6), created_at=self.clock())
        run.write_calls(index, request.request_id, calls())
        run.write_response(index, request, response)
        return self.completed(index, request, response, counted, parent, feedback_sha)

    def completed(self, index: int, request: m.GenerationRequest | RepairRequest, response: m.GenerationResponse,
                  counted: int, parent: str | None, feedback_sha: str | None) -> _Step:
        run, limits = self.run, self.limits
        stages: dict[m.GenerationStage, m.StageRecord] = {}
        candidate: RepairCandidate | None = None

        def make(outcome: AttemptOutcome, *, terminal: m.GenerationStage | None = None, verdict: m.Verdict | None = None,
                 category: str | None = None, isolated: L.IsolatedVerificationResult | None = None,
                 halt: L.LiveStopReason | None = None, repeat_of: str | None = None) -> L.LiveAttempt:
            return L.LiveAttempt(
                attempt_index=index, outcome=outcome, request_id=request.request_id,
                request_fingerprint=request.fingerprint, response_id=response.response_id,
                candidate_id=candidate.candidate_id if candidate else None, parent_candidate_id=parent,
                candidate_sha256=candidate.candidate_sha256 if candidate else None,
                origin=candidate.origin if candidate else None, stages=_stages(stages), terminal_stage=terminal,
                verdict=verdict, category=category, isolated=isolated,
                isolated_ref=L.isolated_verification_ref(run.task_id, run.sample_id, index) if isolated else None,
                feedback_sha256=feedback_sha, halt_reason=halt, repeat_of_candidate_id=repeat_of,
                token_count_calls=1, counted_input_tokens=counted, usage=response.usage)

        def finish(stage: m.GenerationStage, status: m.StageStatus, verdict: m.Verdict, category: str,
                   message: str, stop: L.LiveStopReason) -> _Step:
            stages[stage] = m.StageRecord(stage, status, category, message)
            return make(AttemptOutcome.COMPLETED, terminal=stage, verdict=verdict, category=category), stop, None

        def stop(category: m.GenerationCategory, message: str, reason: L.LiveStopReason) -> _Step:
            stage, status, verdict = m.GENERATION_OUTCOMES[category]
            return finish(stage, status, verdict, category.value, message, reason)

        category = m.classify_response(response, request.max_response_bytes)
        if category is not None:
            message = response.error.message if response.error else response.finish_reason.value
            return stop(category, message, L.LiveStopReason.PROVIDER_FAILURE)
        stages[m.GenerationStage.PROVIDER] = m.StageRecord(m.GenerationStage.PROVIDER, m.StageStatus.OK)

        extraction = rtl.extract_rtl(response, max_response_bytes=limits.max_response_bytes,
                                     max_candidate_bytes=limits.max_candidate_bytes)
        candidate = RepairCandidate(
            candidate_id=m.new_id("cand"), run_id=request.run_id, task_id=request.task.task_id,
            sample_id=request.sample_id, trajectory_id=request.trajectory_id, attempt_index=index,
            parent_candidate_id=parent, request_id=request.request_id, response_id=response.response_id,
            candidate_ref=None, candidate_sha256=extraction.candidate_sha256,
            candidate_size=extraction.candidate_size, extraction=extraction.status,
            interface=m.InterfaceStatus.NOT_RUN, admission=m.StageStatus.NOT_RUN,
            origin=None,  # recorded at the provenance stage, as in the offline controller
            provenance=m.Provenance(m.ProvenanceSource.LIVE_RESPONSE, self.caps.adapter_id, None, None, None,
                                    "live model output; always model_generated"))
        non_repairable = L.LiveStopReason.NON_REPAIRABLE_OUTCOME
        if extraction.status is not m.ExtractionStatus.OK:
            run.write_candidate(candidate, None)
            return stop(m.EXTRACTION_FAILURE_CATEGORIES[extraction.status], " | ".join(extraction.diagnostics),
                        non_repairable)
        data = rtl.extracted_bytes(response, extraction)
        candidate = replace(candidate, candidate_ref=candidate_file_ref(request.task.task_id, request.sample_id, index))
        stages[m.GenerationStage.EXTRACTION] = m.StageRecord(
            m.GenerationStage.EXTRACTION, m.StageStatus.OK,
            message=(f"{extraction.method.value} {extraction.extractor_version} "
                     f"bytes [{extraction.span_start}, {extraction.span_end})"))

        interface = rtl.read_interface(data, request.task)  # observe-1 for a model-selected task (demo_v1 §5)
        candidate = replace(candidate, interface=interface.status)
        if interface.status is not m.InterfaceStatus.OK:
            run.write_candidate(candidate, data)
            return stop(m.INTERFACE_FAILURE_CATEGORIES[interface.status], " | ".join(interface.diagnostics),
                        non_repairable)
        stages[m.GenerationStage.INTERFACE] = m.StageRecord(m.GenerationStage.INTERFACE, m.StageStatus.OK,
                                                            message=" | ".join(interface.diagnostics))
        violations = rtl.screen_candidate_rtl(data)
        if violations:
            candidate = replace(candidate, admission=m.StageStatus.FAILED)
            run.write_candidate(candidate, data)
            stage, status, failure, verdict = m.ADMISSION_REJECTION_OUTCOME
            return finish(stage, status, verdict, failure.value, " | ".join(violations), non_repairable)
        # Live output is model_generated by construction; no registry lookup can relabel it.
        candidate = replace(candidate, admission=m.StageStatus.OK, origin=m.CandidateOrigin.MODEL_GENERATED)
        stages[m.GenerationStage.ADMISSION] = m.StageRecord(m.GenerationStage.ADMISSION, m.StageStatus.OK)
        stages[m.GenerationStage.PROVENANCE] = m.StageRecord(m.GenerationStage.PROVENANCE, m.StageStatus.OK,
                                                             message="live model output; always model_generated")
        run.write_candidate(candidate, data)
        if not self.verify_mode:
            return stop(m.GenerationCategory.GENERATION_ONLY, "candidate saved; no HDL tool was run",
                        L.LiveStopReason.GENERATED_NOT_VERIFIED)

        # verify_isolated: halts before verification, in the halted-attempt stage order.
        digest = candidate.candidate_sha256
        if digest in self.seen:
            return make(AttemptOutcome.HALTED, halt=L.LiveStopReason.REPEATED_CANDIDATE,
                        repeat_of=self.seen[digest]), L.LiveStopReason.REPEATED_CANDIDATE, None
        self.seen[digest] = candidate.candidate_id
        if run.remaining_bytes() < verification_bytes(limits):
            reason = L.LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED
            return make(AttemptOutcome.HALTED, halt=reason), reason, None
        if self.left() < self.verify_s:
            reason = L.LiveStopReason.DEADLINE_EXCEEDED
            return make(AttemptOutcome.HALTED, halt=reason), reason, None

        isolated, logs = self.verify(data, digest)
        run.write_isolated(index, isolated, logs)
        result_category = isolated.failure_category.value
        stages[m.GenerationStage.VERIFICATION] = m.StageRecord(
            m.GenerationStage.VERIFICATION, m.StageStatus.OK, result_category,
            f"isolated verification: {isolated.verdict.value} / {result_category}")
        attempt = make(AttemptOutcome.COMPLETED, terminal=m.GenerationStage.VERIFICATION, verdict=isolated.verdict,
                       category=result_category, isolated=isolated)
        if isolated.verdict is Verdict.PASS:
            return attempt, L.LiveStopReason.PASSED, None  # host authority was checked in verify()
        if isolated.blocked_reason is not None:
            return attempt, L.LiveStopReason.EXECUTION_BLOCKED, None
        verifier = self.verifier
        if L.is_live_repairable(attempt, trusted_files=verifier.trusted_files,
                                expected_checks=verifier.bundle.expected_checks, profile=verifier.profile):
            if index >= limits.max_repairs:
                return attempt, L.LiveStopReason.REPAIR_BUDGET_EXHAUSTED, None
            return attempt, None, _Repairable(candidate, data, isolated, logs)
        return attempt, non_repairable, None

    # --- isolated verification and host binding ----------------------------------------------------

    def verify(self, data: bytes, digest: str) -> tuple[L.IsolatedVerificationResult, dict]:
        """Verify ``data`` in the isolated worker and bind the result to the
        host's own launch context. Returns the result and the logs to publish."""
        verifier, limits = self.verifier, self.limits
        started_at, started = self.clock(), self.monotonic()
        logs: dict[str, bytes] = {}
        problems: list[str] = []
        with tempfile.TemporaryDirectory(prefix="vc-live-verify-") as tmp:
            out = Path(tmp) / "out"
            out.mkdir()
            result = verify_isolated(data, origin=CandidateOrigin.MODEL_GENERATED, bundle=verifier.bundle,
                                     profile=verifier.profile, runtime=verifier.runtime,
                                     limits=isolated_limits(limits), out_dir=out)
            receipt = getattr(result, "receipt", None)
            for record in getattr(receipt, "imported_files", ()) or ():
                name = getattr(record, "path", None)
                if name not in L.IMPORTABLE_OUTPUTS or name in logs:
                    problems.append(f"the receipt lists an unexpected log {name!r}")
                    continue
                try:
                    content = _read_regular(out / name, limits.max_stream_bytes)
                except (OSError, ValueError):
                    problems.append(f"{name} could not be read back as a bounded regular file")
                    continue
                if hashlib.sha256(content).hexdigest() != getattr(record, "sha256", None):
                    problems.append(f"{name} does not match the hash its receipt lists")
                    continue
                logs[name] = content
        if not isinstance(result, L.IsolatedVerificationResult) or L.check_isolated_result(result):
            problems.append("the backend returned an inconsistent isolated record")
        elif (result.task_id, result.candidate_sha256, result.candidate_origin) != (
                verifier.bundle.task_id, digest, CandidateOrigin.MODEL_GENERATED):
            problems.append("the isolated record is for another task, other bytes or another origin")
        elif result.failure_category in _DEFINITE:
            problems.extend(L.isolated_authority_problems(
                result, candidate_sha256=digest, trusted_files=verifier.trusted_files,
                expected_checks=verifier.bundle.expected_checks, profile=verifier.profile))
        if problems:
            return self.unbound(result, digest, problems, started_at, self.monotonic() - started), {}
        return result, logs

    def unbound(self, result: object, digest: str, problems: list[str], started_at: str,
                duration_s: float) -> L.IsolatedVerificationResult:
        """The host's own record when the backend's evidence does not bind to its
        launch context: ``unknown`` / ``infrastructure_error``, no stage, checker
        or receipt, and a message naming what the evidence claimed and why it is
        not relied on. Never a pass and never repairable."""
        claimed = (f"{getattr(getattr(result, 'verdict', None), 'value', '?')} / "
                   f"{getattr(getattr(result, 'failure_category', None), 'value', '?')}")
        message = (f"the host could not bind the isolated evidence (reported {claimed}) to its own launch context, "
                   "so it is not relied on: " + "; ".join(problems))
        if len(message) > _MAX_HOST_MESSAGE_CHARS:
            message = message[:_MAX_HOST_MESSAGE_CHARS - 3] + "..."
        return L.IsolatedVerificationResult(
            task_id=self.verifier.bundle.task_id, candidate_sha256=digest,
            candidate_origin=CandidateOrigin.MODEL_GENERATED, blocked_reason=None, rtl_screen=StageStatus.OK,
            policy_violations=(), compile=StageResult(), simulation=StageResult(), checker=None,
            verdict=Verdict.UNKNOWN, failure_category=FailureCategory.INFRASTRUCTURE_ERROR, message=message,
            receipt=None, started_at=started_at, duration_s=round(max(0.0, duration_s), 6))

    # --- between attempts --------------------------------------------------------------------------

    def prepare_repair(self, index: int, previous: _Repairable) -> RepairRequest | L.LiveStopReason:
        """The next repair request, written with its feedback, or the reason the
        trajectory stops before preparing it (no request is written then)."""
        limits, run = self.limits, self.run
        needs = (limits.token_count_timeout_s + STAGE_RESERVE_S + MIN_INFERENCE_TIMEOUT_S + STAGE_RESERVE_S
                 + self.verify_s)
        if self.left() < needs:
            return L.LiveStopReason.DEADLINE_EXCEEDED
        if run.remaining_bytes() < attempt_bytes(limits) + verification_bytes(limits):
            return L.LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED
        stdout_name, stderr_name = L.stage_logs("compile")
        # FeedbackBudgetError cannot occur: the floor is checked before the run (invariant).
        feedback = LF.build_live_feedback(previous.isolated, candidate=previous.data, bundle=self.verifier.bundle,
                                          compile_stdout=previous.logs.get(stdout_name),
                                          compile_stderr=previous.logs.get(stderr_name), limits=self.repair_limits)
        request = build_repair_request(
            self.task, previous_candidate_text=previous.data.decode("utf-8"),
            parent_candidate_id=previous.candidate.candidate_id, attempt_index=index, feedback=feedback,
            run_id=run.run_id, sample_id=run.sample_id, trajectory_id=self.trajectory_id, model_label=L.LIVE_MODEL,
            max_response_bytes=limits.max_response_bytes, settings=L.live_settings(limits),
            request_id=m.new_id("req"), created_at=self.clock(), limits=self.repair_limits)
        run.write_request(index, request, repair_limits=self.repair_limits)
        run.write_feedback(index, feedback, repair_limits=self.repair_limits)
        return request


def _result(run: LiveRun, config: L.LiveRunConfig, attempts: tuple[L.LiveAttempt, ...], stop: L.LiveStopReason,
            trajectory_id: str, started_at: str, finished_at: str, duration_s: float) -> L.LiveResult:
    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    completed = [a for a in attempts if a.outcome is AttemptOutcome.COMPLETED]
    final = completed[-1] if completed else None
    totals = []
    for name in ("input_tokens", "output_tokens"):
        values = [getattr(a.usage, name) if a.usage is not None else None for a in invoked]
        # None when any invoked call's usage is unavailable; 0 when nothing was invoked (L1 contract).
        totals.append(None if any(v is None for v in values) else sum(values))
    estimate = None if None in totals else L.usage_estimate_microusd(*totals, config.spend.pricing)
    return L.LiveResult(
        run_id=run.run_id, task_id=run.task_id, sample_id=run.sample_id, trajectory_id=trajectory_id,
        mode=config.mode, profile=config.profile, attempts=tuple(attempts), stop_reason=stop,
        final_verdict=final.verdict if final else m.Verdict.UNKNOWN,
        final_category=final.category if final else None,
        final_candidate_id=final.candidate_id if final else None,
        inference_calls=len(invoked), token_count_calls=sum(a.token_count_calls for a in attempts),
        repairs_invoked=sum(1 for a in invoked if a.attempt_index > 0),
        prepared_not_invoked=len(attempts) - len(invoked), transport_retries=0,
        usage_input_tokens=totals[0], usage_output_tokens=totals[1],
        reserved_microusd=config.spend.trajectory_reservation_microusd, estimated_microusd=estimate,
        limits=config.limits, spend=config.spend, started_at=started_at, finished_at=finished_at,
        duration_s=round(max(0.0, duration_s), 6), artifacts=run.written)


__all__ = ["HostVerifier", "LiveDemoOutcome", "LiveProvider", "MIN_INFERENCE_TIMEOUT_S", "STAGE_RESERVE_S",
           "attempt_bytes", "build_live_request", "check_service_config", "isolated_limits", "run_live_demo",
           "verification_bytes", "verification_time_s"]

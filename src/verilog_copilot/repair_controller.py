"""Bounded offline repair controller (M3-E1).

``run_repair(task, config, context)`` runs one repair trajectory for a reviewed
fixture sequence (``benchmarks.repair_sequences``) through the reviewed pieces:
the scripted ``RepairMockProvider`` (M3-C), M2 extraction/interface/admission
(``rtl``), per-attempt trust re-derived from the closed registry, the public M1
``verify`` boundary, sanitized feedback and the versioned repair prompt (M3-B),
the repair policy (M3-A) and ``RepairRun`` storage (M3-D).

Rules:

* **Before any run file:** the configuration is validated, the sequence must be
  registered for this task and run under its own repair count, the feedback
  budget must hold the worst-case minimal feedback record (review M3B-R2-N1:
  an unsupported budget is rejected before the run, so a feedback-budget error
  later is an invariant violation that leaves the run incomplete), and the Git
  revision is collected before the output directory is created.
* **Trust per attempt.** Execution permission is re-derived for every attempt
  from that attempt's scripted case: the response must be the registry's pinned
  bytes (sha256, size, finish reason) and the extracted candidate must be the
  case's reviewed bytes. Anything else is ``provenance_blocked`` and never runs.
  The sequence's expectations are never consulted at run time.
* **Stops** come from real outcomes and ``repair_models`` policy. The first
  repeated candidate halts before any further check. A repair request that does
  not fit the text budgets is stored but never sent (``prompt_budget_exceeded``).
* **Resources before verification.** ``verify`` starts only if the remaining
  trajectory time covers both version probes plus the compile and simulation
  caps, and the remaining stage budget covers a conservative evidence estimate;
  otherwise the attempt halts (``deadline_exceeded`` / ``artifact_budget_exhausted``).
  ``sim.vvp`` has no runtime bound in M1: storage refuses oversized evidence only
  after it is written, so the estimate is not a disk cap.
* Model-generated RTL is never executed: only reviewed mock content can obtain
  the ``team_authored`` origin here, and replay/live repair are not configurable.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from verilog_copilot import models as m
from verilog_copilot import repair_models as r
from verilog_copilot import rtl
from verilog_copilot.benchmarks import generation_registry, repair_sequences
from verilog_copilot.config import ConfigError, GenerationConfig, GenerationLimits
from verilog_copilot.controller import collect_code_revision
from verilog_copilot.feedback import build_feedback, minimum_feedback_bytes
from verilog_copilot.models import CandidateOrigin
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.repair_mock import RepairMockProvider
from verilog_copilot.repair_models import AttemptOutcome, RepairAttempt, RepairStopReason
from verilog_copilot.repair_prompts import build_repair_request
from verilog_copilot.repair_storage import RepairRun, build_repair_manifest
from verilog_copilot.tools.icarus import VERSION_PROBE_MAX_BYTES, VERSION_PROBE_TIMEOUT_S, IcarusTools
from verilog_copilot.tools.process import _PIPE_DRAIN_GRACE_S
from verilog_copilot.tools.simulation import SimulationLimits, verify

S = m.GENERATION_STAGE_ORDER
# Conservative retained-evidence estimate for one verification beyond its
# captured streams: version logs, the verification record and a sim.vvp allowance.
VERIFICATION_RECORD_ALLOWANCE = 64 * 1024
SIM_IMAGE_ALLOWANCE = 1024 * 1024
# One M1 verification launches up to four bounded processes: two version probes,
# compile and simulation. After each wait the runner kills and reaps the process
# group and joins two capture pumps with up to _PIPE_DRAIN_GRACE_S each; that
# cleanup is outside the stage caps and must be reserved too (review M3E-R1-I1).
VERIFICATION_PROCESSES = 4
REAP_MARGIN_S = 1.0
CLEANUP_ALLOWANCE_S = VERIFICATION_PROCESSES * (2 * _PIPE_DRAIN_GRACE_S + REAP_MARGIN_S)


@dataclass(frozen=True)
class RepairContext:
    """Trusted verification inputs. Never shown to a provider."""

    bundle: m.VerificationBundle
    tools: IcarusTools


def feedback_budget_floor(limits: r.RepairLimits) -> int:
    """Smallest ``max_feedback_bytes`` that always holds a valid feedback record:
    the category-only summary with the largest omitted count the captured
    streams can produce (review M3B-R2-N1)."""
    worst_omitted = 2 * limits.max_stream_bytes  # at most one diagnostic per byte, two streams
    return max(minimum_feedback_bytes(m.FailureCategory.COMPILE_ERROR.value, worst_omitted),
               minimum_feedback_bytes(m.FailureCategory.TEST_MISMATCH.value, 1))


def preflight_problems(task: m.TaskSpec, config: r.RepairConfig) -> list[str]:
    """Reasons the run must not start. Checked before any provider call or file."""
    problems = r.check_repair_config(config) + m.check_task_spec(task)
    if problems:
        return problems
    sequence = repair_sequences.get_sequence(config.fixture_sequence_id)
    if sequence is None:
        return [f"repair sequence {config.fixture_sequence_id!r} is not registered"]
    if sequence.task_id != task.task_id or task.task_id != config.task_id:
        problems.append("the sequence, task and configuration must name the same task")
    if (config.limits.max_repairs, config.limits.max_provider_calls) != (
            sequence.max_repairs, sequence.limits.max_provider_calls):
        problems.append(f"sequence {sequence.sequence_id!r} is designed for max_repairs={sequence.max_repairs}; "
                        "run it only under its own repair limit")
    floor = feedback_budget_floor(config.limits)
    if config.limits.max_feedback_bytes < floor:
        problems.append(f"limits.max_feedback_bytes must be at least {floor} so every feedback record fits")
    return problems


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stages(terminal: m.GenerationStage, status: m.StageStatus, category: str) -> tuple[m.StageRecord, ...]:
    t = S.index(terminal)
    return tuple(m.StageRecord(s, m.StageStatus.OK if i < t else status if i == t else m.StageStatus.NOT_RUN,
                               category if i == t else None) for i, s in enumerate(S))


def _prefix(through: m.GenerationStage) -> tuple[m.StageRecord, ...]:
    t = S.index(through)
    return tuple(m.StageRecord(s, m.StageStatus.OK if i <= t else m.StageStatus.NOT_RUN) for i, s in enumerate(S))


def _not_run() -> tuple[m.StageRecord, ...]:
    return tuple(m.StageRecord(s, m.StageStatus.NOT_RUN) for s in S)


def reviewed_trust(case_id: str | None, task: m.TaskSpec, response: m.GenerationResponse,
                   data: bytes) -> m.ReviewedFixtureEvidence | None:
    """Execution permission for one attempt, re-derived from the closed registry:
    the response must be the scripted case's pinned bytes and the candidate the
    case's reviewed bytes. Mirrors the M2 controller's reviewed-fixture rule."""
    case = generation_registry.get_case(case_id) if case_id is not None else None
    if case is None or case.task_id != task.task_id or case.response_sha256 != response.raw_sha256 \
            or case.response_bytes != response.raw_bytes or case.finish_reason is not response.finish_reason:
        return None
    return generation_registry.reviewed_evidence(case.case_id, data)


def verification_estimate(limits: r.RepairLimits, candidate_bytes: int) -> int:
    """Retained bytes to reserve before starting ``verify``: the candidate copy,
    four captured tool streams, four version-probe logs, the record and a
    ``sim.vvp`` allowance. An estimate, not a runtime disk cap."""
    return (candidate_bytes + 4 * limits.max_stream_bytes + 4 * VERSION_PROBE_MAX_BYTES
            + VERIFICATION_RECORD_ALLOWANCE + SIM_IMAGE_ALLOWANCE)


def verification_time_needed(limits: r.RepairLimits) -> float:
    """Trajectory time to reserve before starting ``verify``: both version-probe
    caps, the compile and simulation caps, and the runner's cleanup/drain
    allowance for every process (review M3E-R1-I1). 104 s at the default limits."""
    return (2 * VERSION_PROBE_TIMEOUT_S + limits.compile_timeout_s + limits.simulation_timeout_s
            + CLEANUP_ALLOWANCE_S)


def _invoke(call: Callable[[], m.GenerationResponse], request, caps: m.ProviderCapabilities) -> m.GenerationResponse:
    """One provider invocation. Provider exceptions and inconsistent envelopes
    become a normalized ``internal_error`` response, as in M2."""
    started = time.monotonic()

    def fail(message: str) -> m.GenerationResponse:
        return m.GenerationResponse(
            response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=caps.adapter_id,
            adapter_version=caps.adapter_version, provider_kind=caps.kind, model_label=request.model_label,
            status=m.ResponseStatus.ERROR, finish_reason=m.FinishReason.ERROR, raw_text=None, raw_sha256=None,
            raw_bytes=None, error=m.ProviderError(m.ProviderErrorCode.INTERNAL_ERROR, message),
            latency_s=time.monotonic() - started, provider_request_id=None, usage=None, source=None,
            created_at=_now())

    try:
        response = call()
    except Exception as exc:  # a provider bug must still leave a recorded invocation
        return fail(f"provider raised {type(exc).__name__}")
    if not isinstance(response, m.GenerationResponse) or response.request_id != request.request_id \
            or response.model_label != request.model_label or response.provider_kind is not caps.kind \
            or (response.adapter_id, response.adapter_version) != (caps.adapter_id, caps.adapter_version):
        return fail("provider returned an inconsistent response envelope")
    try:
        if m.check_response(response):
            return fail("provider response failed record validation")
        # The whole record must be canonical UTF-8 JSON, the storage read
        # boundary's requirement (review M3E-R1-I2). UnicodeEncodeError is a
        # ValueError.
        m.canonical_json_bytes(response)
    except (AttributeError, TypeError, ValueError):
        return fail("provider response could not be recorded")
    return response


@dataclass
class RepairOutcome:
    result: r.RepairResult
    run_root: Path


def run_repair(task: m.TaskSpec, config: r.RepairConfig, context: RepairContext, *,
               provider: r.RepairProvider | None = None,
               clock: Callable[[], float] = time.monotonic,
               verifier: Callable[..., m.VerificationResult] = verify,
               trust: Callable[..., m.ReviewedFixtureEvidence | None] = reviewed_trust) -> RepairOutcome:
    """Run one bounded repair trajectory and publish its result.

    ``provider``, ``clock``, ``verifier`` and ``trust`` are injection points for
    tests; production uses the scripted reviewed provider, the monotonic clock,
    the public M1 ``verify`` and registry-derived trust. Raises ``ConfigError``
    before creating anything when the preflight fails."""
    problems = preflight_problems(task, config)
    if problems:
        raise ConfigError(problems)
    if context.bundle.task_id != task.task_id or context.bundle.dut_top != task.top_module:
        raise ConfigError(["the verification context belongs to a different task"])
    limits = config.limits
    sequence = repair_sequences.get_sequence(config.fixture_sequence_id)
    provider = provider or RepairMockProvider(sequence.sequence_id)
    caps = provider.capabilities
    if caps.kind is not r.REPAIR_ALLOWED_PROVIDERS[config.provider]:
        raise ConfigError(["provider capabilities do not match the configured repair provider"])
    initial = build_generation_request(task, GenerationConfig(
        task.task_id, "mock", config.model_label, m.GenerationMode.VERIFY, config.output_dir,
        mock_case_id=sequence.case_ids[0], settings=config.settings,
        limits=GenerationLimits(max_task_bytes=limits.max_task_bytes, max_prompt_bytes=limits.max_prompt_bytes,
                                max_response_bytes=limits.max_response_bytes,
                                max_candidate_bytes=limits.max_candidate_bytes)))
    revision = collect_code_revision(Path(__file__).resolve().parent)  # before any run file
    manifest = build_repair_manifest(config, task, initial, caps, revision)
    run = RepairRun.create(config.output_dir, run_id=initial.run_id, task_id=task.task_id,
                           sample_id=initial.sample_id, limits=limits)
    run.write_manifest(manifest)
    run.write_public_task(task)
    started_at, start = _now(), clock()
    sim_limits = SimulationLimits(compile_timeout_s=limits.compile_timeout_s,
                                  simulation_timeout_s=limits.simulation_timeout_s,
                                  max_log_bytes=limits.max_stream_bytes, max_candidate_bytes=limits.max_candidate_bytes)
    summaries: list[RepairAttempt] = []
    seen: dict[str, str] = {}
    previous: dict | None = None
    stop: RepairStopReason | None = None

    def close(summary: RepairAttempt) -> RepairAttempt:
        run.close_attempt(summary)
        summaries.append(summary)
        return summary

    for k in range(limits.max_repairs + 1):
        case_id = repair_sequences.case_for_attempt(sequence, k)
        run.begin_attempt(k)
        if k == 0:
            request, fingerprint, feedback_hash, parent = initial, initial.fingerprint, None, None
        else:
            feedback = build_feedback(previous["verification"], limits)  # FeedbackBudgetError: invariant, run stays incomplete
            request = build_repair_request(task, previous_candidate_text=previous["text"],
                                           parent_candidate_id=previous["candidate_id"], attempt_index=k,
                                           feedback=feedback, run_id=initial.run_id, sample_id=initial.sample_id,
                                           trajectory_id=initial.trajectory_id, model_label=initial.model_label,
                                           max_response_bytes=initial.max_response_bytes, settings=initial.settings,
                                           limits=limits)
            fingerprint, feedback_hash, parent = request.fingerprint, request.feedback_sha256, previous["candidate_id"]
        run.write_request(request)
        common = dict(attempt_index=k, request_id=request.request_id, request_fingerprint=fingerprint,
                      parent_candidate_id=parent, feedback_sha256=feedback_hash)
        if k > 0:
            reason = (RepairStopReason.PROMPT_BUDGET_EXCEEDED if r.prompt_budget_problems(request, limits)
                      else RepairStopReason.DEADLINE_EXCEEDED if clock() - start >= limits.trajectory_deadline_s
                      else None)
            if reason is not None:  # prepared, stored, never sent
                close(RepairAttempt(outcome=AttemptOutcome.NOT_INVOKED, response_id=None, candidate_id=None,
                                    candidate_sha256=None, origin=None, stages=_not_run(), terminal_stage=None,
                                    verdict=None, category=None, **common))
                stop = reason
                break
        call = (lambda: provider.generate(initial)) if k == 0 else (lambda req=request: provider.generate_repair(req))
        response = _invoke(call, request, caps)
        run.write_response(response)
        common["response_id"] = response.response_id
        provider_category = m.classify_response(response, request.max_response_bytes)
        if provider_category is not None:
            stage, status, verdict = m.GENERATION_OUTCOMES[provider_category]
            close(RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=None, candidate_sha256=None, origin=None,
                                stages=_stages(stage, status, provider_category.value), terminal_stage=stage,
                                verdict=verdict, category=provider_category.value, **common))
            break
        extraction = rtl.extract_rtl(response, max_response_bytes=limits.max_response_bytes,
                                     max_candidate_bytes=limits.max_candidate_bytes)
        candidate_id = m.new_id("cand")
        base = dict(candidate_id=candidate_id, run_id=initial.run_id, task_id=task.task_id,
                    sample_id=initial.sample_id, trajectory_id=initial.trajectory_id, attempt_index=k,
                    parent_candidate_id=parent, request_id=request.request_id, response_id=response.response_id)
        provenance = m.Provenance(m.ProvenanceSource.MOCK_CASE, caps.adapter_id, case_id, None, None,
                                  "provenance not yet resolved")
        if extraction.status is not m.ExtractionStatus.OK:
            category = m.EXTRACTION_FAILURE_CATEGORIES[extraction.status]
            stage, status, verdict = m.GENERATION_OUTCOMES[category]
            run.write_candidate(r.RepairCandidate(**base, candidate_ref=None, candidate_sha256=None, candidate_size=None,
                                                  extraction=extraction.status, interface=m.InterfaceStatus.NOT_RUN,
                                                  admission=m.StageStatus.NOT_RUN, origin=None,
                                                  provenance=provenance), None)
            close(RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=candidate_id, candidate_sha256=None,
                                origin=None, stages=_stages(stage, status, category.value), terminal_stage=stage,
                                verdict=verdict, category=category.value, **common))
            break
        data = rtl.extracted_bytes(response, extraction)
        sha = hashlib.sha256(data).hexdigest()
        stored = dict(base, candidate_ref=r.candidate_file_ref(task.task_id, initial.sample_id, k),
                      candidate_sha256=sha, candidate_size=len(data), extraction=m.ExtractionStatus.OK)
        if sha in seen:  # first repeated bytes: halt before any further check
            run.write_candidate(r.RepairCandidate(**stored, interface=m.InterfaceStatus.NOT_RUN,
                                                  admission=m.StageStatus.NOT_RUN, origin=None,
                                                  provenance=provenance), data)
            close(RepairAttempt(outcome=AttemptOutcome.HALTED, candidate_id=candidate_id, candidate_sha256=sha,
                                origin=None, stages=_prefix(m.GenerationStage.EXTRACTION), terminal_stage=None,
                                verdict=None, category=None, halt_reason=RepairStopReason.REPEATED_CANDIDATE,
                                repeat_of_candidate_id=seen[sha], **common))
            break
        seen[sha] = candidate_id
        interface = rtl.validate_interface(data, task)
        if interface.status is not m.InterfaceStatus.OK:
            category = m.INTERFACE_FAILURE_CATEGORIES[interface.status]
            stage, status, verdict = m.GENERATION_OUTCOMES[category]
            run.write_candidate(r.RepairCandidate(**stored, interface=interface.status, admission=m.StageStatus.NOT_RUN,
                                                  origin=None, provenance=provenance), data)
            close(RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=candidate_id, candidate_sha256=sha,
                                origin=None, stages=_stages(stage, status, category.value), terminal_stage=stage,
                                verdict=verdict, category=category.value, **common))
            break
        violations = rtl.screen_candidate_rtl(data)
        if violations:
            stage, status, failure, verdict = m.ADMISSION_REJECTION_OUTCOME
            run.write_candidate(r.RepairCandidate(**stored, interface=m.InterfaceStatus.OK,
                                                  admission=m.StageStatus.FAILED, origin=None,
                                                  provenance=provenance), data)
            close(RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=candidate_id, candidate_sha256=sha,
                                origin=None, stages=_stages(stage, status, failure.value), terminal_stage=stage,
                                verdict=verdict, category=failure.value, **common))
            break
        evidence = trust(case_id, task, response, data)
        if evidence is None:
            category = m.GenerationCategory.PROVENANCE_BLOCKED
            stage, status, verdict = m.GENERATION_OUTCOMES[category]
            run.write_candidate(r.RepairCandidate(**stored, interface=m.InterfaceStatus.OK, admission=m.StageStatus.OK,
                                                  origin=None, provenance=replace(
                                                      provenance, basis="response and candidate are not the scripted "
                                                                        "case's reviewed bytes")), data)
            close(RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=candidate_id, candidate_sha256=sha,
                                origin=None, stages=_stages(stage, status, category.value), terminal_stage=stage,
                                verdict=verdict, category=category.value, **common))
            break
        run.write_candidate(r.RepairCandidate(**stored, interface=m.InterfaceStatus.OK, admission=m.StageStatus.OK,
                                              origin=CandidateOrigin.TEAM_AUTHORED, provenance=replace(
                                                  provenance, reviewed_fixture=evidence,
                                                  basis="closed registry matched the response and candidate bytes")),
                            data)
        halt = (RepairStopReason.DEADLINE_EXCEEDED
                if limits.trajectory_deadline_s - (clock() - start) < verification_time_needed(limits)
                else RepairStopReason.ARTIFACT_BUDGET_EXHAUSTED
                if run.remaining_stage_bytes < verification_estimate(limits, len(data)) else None)
        if halt is not None:
            close(RepairAttempt(outcome=AttemptOutcome.HALTED, candidate_id=candidate_id, candidate_sha256=sha,
                                origin=CandidateOrigin.TEAM_AUTHORED, stages=_prefix(m.GenerationStage.PROVENANCE),
                                terminal_stage=None, verdict=None, category=None, halt_reason=halt, **common))
            break
        directory = run.create_verification_dir()
        verification = verifier(run.root / stored["candidate_ref"], context.bundle, sim_limits, directory,
                                context.tools, origin=CandidateOrigin.TEAM_AUTHORED)
        references = run.write_verification(verification)
        category = verification.failure_category.value
        summary = close(RepairAttempt(
            outcome=AttemptOutcome.COMPLETED, candidate_id=candidate_id, candidate_sha256=sha,
            origin=CandidateOrigin.TEAM_AUTHORED,
            stages=_stages(m.GenerationStage.VERIFICATION, m.StageStatus.OK, category),
            terminal_stage=m.GenerationStage.VERIFICATION, verdict=verification.verdict, category=category,
            verification=verification, verification_ref=references[-1].path, **common))
        decision = r.decide_after_attempt(summary, limits=limits, elapsed_s=clock() - start,
                                          artifact_bytes_used=run.bytes_used,
                                          next_stage_reserve_bytes=verification_estimate(limits, len(data)))
        if decision is not None:
            stop = decision
            break
        previous = {"verification": verification, "text": data.decode("utf-8"), "candidate_id": candidate_id}

    attempts = tuple(summaries)
    expected = r.expected_stop_reason(attempts, limits)
    if stop is None:
        stop = expected if isinstance(expected, RepairStopReason) else None
    if stop is None:
        raise RuntimeError("the trajectory ended without a determinable stop reason")
    verdict, category, final_candidate = r.final_outcome(attempts)
    trajectory = r.RepairTrajectory(initial.run_id, task.task_id, initial.sample_id, initial.trajectory_id, tuple(
        r.TrajectoryEntry(a.attempt_index, r.repair_attempt_dir(task.task_id, initial.sample_id, a.attempt_index),
                          a.request_id, a.response_id, a.candidate_id, a.parent_candidate_id) for a in attempts), True)
    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    result = r.RepairResult(
        run_id=initial.run_id, task_id=task.task_id, sample_id=initial.sample_id, trajectory_id=initial.trajectory_id,
        attempts=attempts, stop_reason=stop, final_verdict=verdict, final_category=category,
        final_candidate_id=final_candidate, provider_calls=len(invoked),
        repairs_invoked=sum(1 for a in invoked if a.attempt_index > 0),
        prepared_not_invoked=len(attempts) - len(invoked), transport_retries=0, limits=limits,
        started_at=started_at, finished_at=_now(), duration_s=max(0.0, clock() - start),
        artifacts=run.pending_artifacts(trajectory))
    run.finish(trajectory, result)
    return RepairOutcome(result, run.root)


__all__ = ["RepairContext", "RepairOutcome", "feedback_budget_floor", "preflight_problems", "reviewed_trust",
           "run_repair", "verification_estimate", "verification_time_needed"]

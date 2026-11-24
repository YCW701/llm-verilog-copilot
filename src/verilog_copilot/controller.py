"""Run one offline generation attempt through the reviewed storage and M1 verifier."""

from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from verilog_copilot import models as m, rtl
from verilog_copilot.benchmarks import generation_registry
from verilog_copilot.config import ConfigError, GenerationConfig
from verilog_copilot.generation_storage import GenerationRun, build_manifest
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.base import Provider, error_response
from verilog_copilot.tools.icarus import IcarusTools
from verilog_copilot.tools.process import minimal_env, run_process
from verilog_copilot.tools.simulation import verify


@dataclass(frozen=True)
class VerificationContext:
    bundle: m.VerificationBundle
    tools: IcarusTools


def collect_code_revision(source_dir: Path) -> dict:
    """Read Git identity without mutating the checkout or inheriting secrets."""
    git = shutil.which("git")
    if git is None:
        return {"revision": None, "dirty": None, "reason": "Git executable unavailable"}
    git_path = Path(git).resolve()
    base = [str(git_path), "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]
    env = minimal_env()
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0"})
    revision = None
    try:
        with TemporaryDirectory(prefix="verilog-copilot-git-") as scratch:
            stdout, stderr = Path(scratch) / "stdout", Path(scratch) / "stderr"

            def query(*args: str, allow_truncated: bool = False) -> bytes | None:
                record = run_process([*base, *args], cwd=source_dir, timeout_s=5,
                                     stdout_path=stdout, stderr_path=stderr, max_log_bytes=8192, env=env)
                if (record.exit_code != 0 or record.timed_out or record.capture_errors
                        or (record.stdout_truncated and not allow_truncated) or record.spawn_error):
                    return None
                return stdout.read_bytes()

            if query("rev-parse", "--show-prefix") != b"src/verilog_copilot/\n":
                return {"revision": None, "dirty": None, "reason": "Package source is outside its Git checkout layout"}
            head = query("rev-parse", "--verify", "HEAD")
            if head is None or not re.fullmatch(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})", head.strip()):
                return {"revision": None, "dirty": None, "reason": "Git HEAD unavailable for the package source"}
            revision = head.strip().decode("ascii")
            status = query("status", "--porcelain=v1", "--untracked-files=normal", allow_truncated=True)
            if status is not None:
                return {"revision": revision, "dirty": bool(status), "reason": None}
    except OSError:
        return {"revision": revision, "dirty": None, "reason": "Git metadata capture failed"}
    return {"revision": revision, "dirty": None, "reason": "Git dirty state unavailable within capture limits"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _call_provider(provider: Provider, caps: m.ProviderCapabilities,
                   request: m.GenerationRequest) -> m.GenerationResponse:
    start = time.monotonic()

    def fail(message: str, code=m.ProviderErrorCode.INTERNAL_ERROR) -> m.GenerationResponse:
        return error_response(request, caps, m.ProviderError(code, message), response_id=m.new_id("rsp"),
                              latency_s=time.monotonic() - start, created_at=_now())

    try:
        response = provider.generate(request)
    except Exception as exc:
        return fail(f"provider raised {type(exc).__name__}")

    if (not isinstance(response, m.GenerationResponse)
            or response.request_id != request.request_id
            or response.provider_kind is not caps.kind
            or response.adapter_id != caps.adapter_id
            or response.adapter_version != caps.adapter_version
            or response.model_label != request.model_label
            or not isinstance(response.status, m.ResponseStatus)
            or not isinstance(response.finish_reason, m.FinishReason)):
        return fail("provider returned an inconsistent response envelope")
    if response.raw_text is not None:
        if not isinstance(response.raw_text, str):
            return fail("provider returned non-text content")
        limit = min(request.max_response_bytes, caps.max_response_bytes)
        if len(response.raw_text) > limit or (type(response.raw_bytes) is int and response.raw_bytes > limit):
            return fail("provider response exceeded the byte budget", m.ProviderErrorCode.RESPONSE_TOO_LARGE)
        try:
            size = len(response.raw_text.encode("utf-8"))
        except UnicodeEncodeError:
            return fail("provider response was not UTF-8 encodable")
        if size > limit:
            return fail("provider response exceeded the byte budget", m.ProviderErrorCode.RESPONSE_TOO_LARGE)
    try:
        if m.check_response(response):
            return fail("provider response failed record validation")
        m.canonical_json_bytes(response)
    except (AttributeError, TypeError, ValueError):
        return fail("provider response could not be recorded")
    return response


def _reviewed_fixture(config: GenerationConfig, task: m.TaskSpec, response: m.GenerationResponse,
                      data: bytes) -> m.ReviewedFixtureEvidence | None:
    case = generation_registry.get_case(config.mock_case_id)
    if (case is None or case.task_id != task.task_id or case.response_sha256 != response.raw_sha256
            or case.response_bytes != response.raw_bytes or case.finish_reason is not response.finish_reason):
        return None
    return generation_registry.reviewed_evidence(case.case_id, data)


def _resolve_origin(config: GenerationConfig, task: m.TaskSpec, response: m.GenerationResponse,
                    data: bytes) -> tuple[m.CandidateOrigin | None, m.ReviewedFixtureEvidence | None, str]:
    if response.provider_kind is m.ProviderKind.OFFLINE_REPLAY:
        if response.source.original_kind is m.ProviderKind.LIVE:
            return m.CandidateOrigin.MODEL_GENERATED, None, "replayed live output retains model-generated origin"
        # Even a byte-exact pin can occur in live output. The source bundle is
        # user-editable, so it cannot authenticate the producer of these bytes.
        return None, None, "recorded mock provenance does not establish trusted execution authority"
    evidence = _reviewed_fixture(config, task, response, data)
    if evidence is None:
        return None, None, "response and extracted bytes are not an exact match to the reviewed mock case"
    return m.CandidateOrigin.TEAM_AUTHORED, evidence, "closed registry matched the raw response and exact candidate bytes"


def run_one_shot(task: m.TaskSpec, provider: Provider, config: GenerationConfig,
                 verification_context: VerificationContext | None = None) -> m.OneShotResult:
    """Run one offline provider contract and persist its terminal result if storage succeeds."""
    request = build_generation_request(task, config)
    caps = provider.capabilities
    if caps.kind is not config.provider_kind:
        raise ConfigError(["provider capabilities do not match the configured offline adapter"])
    if config.mode is m.GenerationMode.VERIFY and (verification_context is None
            or verification_context.bundle.task_id != task.task_id
            or verification_context.bundle.dut_top != task.top_module):
        raise ConfigError(["verify mode requires the matching trusted verification context"])
    started_at, start = _now(), time.monotonic()
    revision = collect_code_revision(Path(__file__).resolve().parent)
    manifest = build_manifest(config, task, request, caps, revision)
    run = GenerationRun.create(config.output_dir, run_id=request.run_id, task_id=task.task_id,
                               sample_id=request.sample_id)
    run.write_manifest(manifest)
    run.write_public_task(task)
    run.write_request(request)
    response = _call_provider(provider, caps, request)
    run.write_response(response)

    stages: dict[m.GenerationStage, m.StageRecord] = {}
    candidate = None
    verification = None
    verification_ref = None

    def record(stage: m.GenerationStage, status: m.StageStatus = m.StageStatus.OK,
               category: str | None = None, message: str = "") -> None:
        stages[stage] = m.StageRecord(stage, status, category, message)

    def finish(stage: m.GenerationStage, status: m.StageStatus, verdict: m.Verdict,
               category: str, message: str) -> m.OneShotResult:
        record(stage, status, category, message)
        run.write_trajectory()
        result = m.OneShotResult(
            run_id=request.run_id, task_id=task.task_id, sample_id=request.sample_id,
            trajectory_id=request.trajectory_id, request_id=request.request_id, response_id=response.response_id,
            candidate_id=None if candidate is None else candidate.candidate_id, mode=config.mode,
            stages=tuple(stages.get(s, m.StageRecord(s, m.StageStatus.NOT_RUN)) for s in m.GENERATION_STAGE_ORDER),
            terminal_stage=stage, verdict=verdict, category=category,
            verification=verification, verification_ref=verification_ref, provider_calls=1, transport_retries=0,
            repair_attempts=0, started_at=started_at, finished_at=_now(), duration_s=time.monotonic() - start,
            artifacts=run.written,
        )
        run.write_result(result)
        return result

    def stop(category: m.GenerationCategory, message: str) -> m.OneShotResult:
        stage, status, verdict = m.GENERATION_OUTCOMES[category]
        return finish(stage, status, verdict, category.value, message)

    category = m.classify_response(response, request.max_response_bytes)
    if category is not None:
        message = response.error.message if response.error else response.finish_reason.value
        return stop(category, message)
    record(m.GenerationStage.PROVIDER)
    extraction = rtl.extract_rtl(response, max_response_bytes=config.limits.max_response_bytes,
                                 max_candidate_bytes=config.limits.max_candidate_bytes)
    candidate = m.Candidate(
        candidate_id=m.new_id("cand"), run_id=request.run_id, task_id=task.task_id, sample_id=request.sample_id,
        trajectory_id=request.trajectory_id, attempt_index=0, parent_candidate_id=None,
        request_id=request.request_id, response_id=response.response_id,
        candidate_ref=None, candidate_sha256=extraction.candidate_sha256, candidate_size=extraction.candidate_size,
        extraction=extraction.status, interface=m.InterfaceStatus.NOT_RUN, admission=m.StageStatus.NOT_RUN,
        origin=None, provenance=m.Provenance(m.PROVENANCE_SOURCE_FOR_KIND[caps.kind], caps.adapter_id,
                                             config.mock_case_id, None, response.source, "provenance not yet resolved"),
    )
    if extraction.status is not m.ExtractionStatus.OK:
        run.write_candidate(candidate, None)
        return stop(m.EXTRACTION_FAILURE_CATEGORIES[extraction.status], " | ".join(extraction.diagnostics))
    data = rtl.extracted_bytes(response, extraction)
    candidate = replace(candidate, candidate_ref=f"{run.attempt}/candidate.v")
    record(m.GenerationStage.EXTRACTION, message=(f"{extraction.method.value} {extraction.extractor_version} "
                                                  f"bytes [{extraction.span_start}, {extraction.span_end})"))

    interface = rtl.validate_interface(data, task)
    candidate = replace(candidate, interface=interface.status)
    if interface.status is not m.InterfaceStatus.OK:
        run.write_candidate(candidate, data)
        return stop(m.INTERFACE_FAILURE_CATEGORIES[interface.status], " | ".join(interface.diagnostics))
    record(m.GenerationStage.INTERFACE, message=" | ".join(interface.diagnostics))
    violations = rtl.screen_candidate_rtl(data)
    if violations:
        candidate = replace(candidate, admission=m.StageStatus.FAILED)
        run.write_candidate(candidate, data)
        stage, status, failure, verdict = m.ADMISSION_REJECTION_OUTCOME
        return finish(stage, status, verdict, failure.value, " | ".join(violations))
    candidate = replace(candidate, admission=m.StageStatus.OK)
    record(m.GenerationStage.ADMISSION)

    origin, evidence, basis = _resolve_origin(config, task, response, data)
    candidate = replace(candidate, origin=origin,
                        provenance=replace(candidate.provenance, reviewed_fixture=evidence, basis=basis))
    run.write_candidate(candidate, data)
    playback_only = caps.kind is m.ProviderKind.OFFLINE_REPLAY and config.mode is m.GenerationMode.GENERATE_ONLY
    if origin is None:
        if not playback_only:
            return stop(m.GenerationCategory.PROVENANCE_BLOCKED, basis)
        record(m.GenerationStage.PROVENANCE, m.StageStatus.FAILED,
               m.GenerationCategory.PROVENANCE_BLOCKED.value, basis)
    else:
        record(m.GenerationStage.PROVENANCE, message=basis)
    if config.mode is m.GenerationMode.GENERATE_ONLY:
        return stop(m.GenerationCategory.GENERATION_ONLY, "candidate saved without running verification")

    directory = run.create_verification_dir()
    verification = verify(run.root / candidate.candidate_ref, verification_context.bundle, config.simulation,
                          directory, verification_context.tools, origin=origin)
    verification_ref = run.write_verification(verification)[-1].path
    return finish(m.GenerationStage.VERIFICATION, m.StageStatus.OK, verification.verdict,
                  verification.failure_category.value, verification.message)

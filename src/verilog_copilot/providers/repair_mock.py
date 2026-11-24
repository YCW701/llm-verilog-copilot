"""Scripted offline repair provider (M3-C).

``RepairMockProvider(sequence_id)`` answers one repair trajectory from a closed
reviewed sequence (``benchmarks.repair_sequences``): ``generate`` answers the
initial M2 ``GenerationRequest`` with the case scripted for attempt 0, and
``generate_repair`` answers a ``RepairRequest`` with the case scripted for its
``attempt_index`` (read from the provider-visible view). Responses are the
closed registry's pinned bytes, loaded with their size/hash checks.

The provider selects text only. It never grants execution authority: the repair
controller (M3-E) re-derives trust for every attempt from the registry and the
exact extracted bytes. Like the M2 mock it never raises for provider-side
problems (invalid or out-of-script requests and integrity failures become
normalized error responses), makes no network or subprocess call, and reports
no usage or cost. Each call to either operation is one invocation (``calls``).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from verilog_copilot.benchmarks import generation_registry, repair_sequences
from verilog_copilot.benchmarks.generation_registry import RegistryIntegrityError
from verilog_copilot.models import (
    FinishReason,
    GenerationRequest,
    GenerationResponse,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderKind,
    ProvenancePolicy,
    ResponseStatus,
    new_id,
    sha256_text,
)
from verilog_copilot.providers.base import bounded_message, request_problem
from verilog_copilot.repair_models import RepairRequest, check_repair_request

ADAPTER_ID = "repair-mock"
ADAPTER_VERSION = "1"
MAX_RESPONSE_BYTES = 1024 * 1024


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RepairMockProvider:
    """Implements ``repair_models.RepairProvider`` for one reviewed sequence."""

    def __init__(self, sequence_id: str, *, fixture_root: Path = generation_registry.GENERATION_FIXTURE_ROOT,
                 clock: Callable[[], str] = _utc_now, id_factory: Callable[[str], str] = new_id) -> None:
        sequence = repair_sequences.get_sequence(sequence_id)
        if sequence is None:
            raise ValueError(f"repair sequence {sequence_id!r} is not registered")
        self.sequence = sequence
        self._root = Path(fixture_root)
        self._clock = clock
        self._new_id = id_factory
        self.calls = 0
        self._caps = ProviderCapabilities(ADAPTER_ID, ADAPTER_VERSION, ProviderKind.OFFLINE_MOCK, (),
                                          MAX_RESPONSE_BYTES, ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY)

    @property
    def capabilities(self) -> ProviderCapabilities:
        return self._caps

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        """Attempt 0 only, through the unchanged M2 request."""
        if not isinstance(request, GenerationRequest):
            raise TypeError(f"expected GenerationRequest, got {type(request).__name__}")
        self.calls += 1
        problem = request_problem(request, self._caps)
        task_id = request.task.task_id if problem is None else None
        return self._answer(request.request_id, request.model_label, request.max_response_bytes, 0, task_id, problem)

    def generate_repair(self, request: RepairRequest) -> GenerationResponse:
        """Attempts 1 and later, selected by the provider-visible attempt index."""
        if not isinstance(request, RepairRequest):
            raise TypeError(f"expected RepairRequest, got {type(request).__name__}")
        self.calls += 1
        problem = None
        problems = check_repair_request(request)
        if problems:
            problem = ProviderError(ProviderErrorCode.INTERNAL_ERROR,
                                    bounded_message("invalid repair request: " + "; ".join(problems)))
        elif any(name not in self._caps.supported_settings for name, _ in request.settings):
            problem = ProviderError(ProviderErrorCode.UNSUPPORTED_SETTING,
                                    f"{ADAPTER_ID} does not support the requested settings")
        view = request.provider_view() if problem is None else {}
        return self._answer(request.request_id, request.model_label, request.max_response_bytes,
                            view.get("attempt_index"), request.task.task_id if problem is None else None, problem)

    def _answer(self, request_id: str, model_label: str, max_response_bytes: int, attempt_index: object,
                task_id: str | None, problem: ProviderError | None) -> GenerationResponse:
        started = time.monotonic()
        response_id = self._new_id("rsp")

        def fail(code: ProviderErrorCode, message: str) -> GenerationResponse:
            return GenerationResponse(
                response_id=response_id, request_id=request_id, adapter_id=ADAPTER_ID,
                adapter_version=ADAPTER_VERSION, provider_kind=ProviderKind.OFFLINE_MOCK, model_label=model_label,
                status=ResponseStatus.ERROR, finish_reason=FinishReason.ERROR, raw_text=None, raw_sha256=None,
                raw_bytes=None, error=ProviderError(code, bounded_message(message)),
                latency_s=round(time.monotonic() - started, 6), provider_request_id=None, usage=None, source=None,
                created_at=self._clock())

        if problem is not None:
            return fail(problem.code, problem.message)
        case_id = repair_sequences.case_for_attempt(self.sequence, attempt_index)
        case = generation_registry.get_case(case_id) if case_id is not None else None
        if case is None or case.task_id != task_id or self.sequence.task_id != task_id:
            return fail(ProviderErrorCode.CASE_NOT_FOUND,
                        f"sequence {self.sequence.sequence_id!r} scripts no case for attempt {attempt_index!r} "
                        f"of task {task_id!r}")
        if case.error is not None:
            return fail(case.error.code, case.error.message)
        limit = min(max_response_bytes, self._caps.max_response_bytes)
        if case.response_bytes is None or case.response_bytes > limit:
            return fail(ProviderErrorCode.RESPONSE_TOO_LARGE, f"scripted case {case.case_id!r} exceeds {limit} bytes")
        try:
            text = generation_registry.load_response_text(case, max_bytes=limit, root=self._root)
        except RegistryIntegrityError as exc:
            return fail(ProviderErrorCode.INTERNAL_ERROR, f"registry integrity failure: {exc}")
        return GenerationResponse(
            response_id=response_id, request_id=request_id, adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
            provider_kind=ProviderKind.OFFLINE_MOCK, model_label=model_label, status=ResponseStatus.OK,
            finish_reason=case.finish_reason, raw_text=text, raw_sha256=sha256_text(text),
            raw_bytes=len(text.encode("utf-8")), error=None, latency_s=round(time.monotonic() - started, 6),
            provider_request_id=None, usage=None, source=None, created_at=self._clock())


__all__ = ["ADAPTER_ID", "ADAPTER_VERSION", "RepairMockProvider"]

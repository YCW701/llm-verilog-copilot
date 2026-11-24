"""Deterministic offline mock provider (M2-B).

``MockProvider(case_id)`` returns one canned response or normalized error from
the closed reviewed registry (``benchmarks.generation_registry``). The case is
fixed by configuration, never chosen by the request or response. One
``generate`` call is one invocation (counted in ``calls``); there are no retries,
no network, no subprocesses and no execution of response text. Mock usage and
cost are null. A canned response says nothing about any model's ability.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from verilog_copilot.benchmarks import generation_registry
from verilog_copilot.benchmarks.generation_registry import MockCase, RegistryIntegrityError
from verilog_copilot.models import (
    GenerationRequest,
    GenerationResponse,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderKind,
    ProvenancePolicy,
    ResponseStatus,
    is_safe_id,
    new_id,
    sha256_text,
)
from verilog_copilot.providers.base import error_response, request_problem

ADAPTER_ID = "mock"
ADAPTER_VERSION = "1"
MAX_RESPONSE_BYTES = 1024 * 1024  # M2-P5 response cap


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MockProvider:
    def __init__(self, case_id: str, *, registry: dict[str, MockCase] | None = None,
                 fixture_root: Path = generation_registry.GENERATION_FIXTURE_ROOT,
                 clock: Callable[[], str] = _utc_now, id_factory: Callable[[str], str] = new_id) -> None:
        if not is_safe_id(case_id):
            raise ValueError(f"mock case_id {case_id!r} is not a safe identifier")
        self.case_id = case_id
        self._registry = generation_registry.REGISTRY if registry is None else registry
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
        if not isinstance(request, GenerationRequest):  # a caller bug: no IDs to attach an error record to
            raise TypeError(f"expected GenerationRequest, got {type(request).__name__}")
        self.calls += 1
        started = time.monotonic()
        response_id = self._new_id("rsp")

        def fail(code: ProviderErrorCode, message: str) -> GenerationResponse:
            return error_response(request, self._caps, ProviderError(code, message), response_id=response_id,
                                  latency_s=round(time.monotonic() - started, 6), created_at=self._clock())

        problem = request_problem(request, self._caps)
        if problem is not None:
            return fail(problem.code, problem.message)
        case = generation_registry.get_case(self.case_id, self._registry)
        if case is None or case.task_id != request.task.task_id:
            return fail(ProviderErrorCode.CASE_NOT_FOUND,
                        f"mock case {self.case_id!r} is not registered for task {request.task.task_id!r}")
        if case.error is not None:
            return fail(case.error.code, case.error.message)
        limit = min(request.max_response_bytes, self._caps.max_response_bytes)
        if case.response_bytes is None or case.response_bytes > limit:
            return fail(ProviderErrorCode.RESPONSE_TOO_LARGE,
                        f"mock case {self.case_id!r} response exceeds the {limit}-byte limit")
        try:
            text = generation_registry.load_response_text(case, max_bytes=limit, root=self._root)
        except RegistryIntegrityError as exc:
            return fail(ProviderErrorCode.INTERNAL_ERROR, f"registry integrity failure: {exc}")
        return GenerationResponse(
            response_id=response_id, request_id=request.request_id, adapter_id=ADAPTER_ID,
            adapter_version=ADAPTER_VERSION, provider_kind=ProviderKind.OFFLINE_MOCK,
            model_label=request.model_label, status=ResponseStatus.OK,
            finish_reason=case.finish_reason,
            raw_text=text, raw_sha256=sha256_text(text), raw_bytes=len(text.encode("utf-8")), error=None,
            latency_s=round(time.monotonic() - started, 6), provider_request_id=None, usage=None, source=None,
            created_at=self._clock(),
        )

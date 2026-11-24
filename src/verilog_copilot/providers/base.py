"""Provider contract (M2-B): ``generate(request) -> response`` plus capabilities.

Adapters receive a validated ``GenerationRequest`` and return a
``GenerationResponse``. They never raise for provider-side problems: invalid or
unsupported requests and service failures become a normalized error response
(``ProviderError``), so every invocation leaves a record. Adapters never touch
the simulator, the verification bundle, shell commands or verdicts.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from verilog_copilot.models import (
    MAX_PROVIDER_ERROR_MESSAGE_CHARS,
    FinishReason,
    GenerationRequest,
    GenerationResponse,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ResponseStatus,
    check_request,
    unsupported_settings,
)


@runtime_checkable
class Provider(Protocol):
    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def generate(self, request: GenerationRequest) -> GenerationResponse: ...


def bounded_message(text: str) -> str:
    if len(text) <= MAX_PROVIDER_ERROR_MESSAGE_CHARS:
        return text
    return text[: MAX_PROVIDER_ERROR_MESSAGE_CHARS - 3] + "..."


def request_problem(request: GenerationRequest, caps: ProviderCapabilities) -> ProviderError | None:
    """Shared pre-generation checks every adapter applies."""
    problems = check_request(request)
    if problems:
        return ProviderError(ProviderErrorCode.INTERNAL_ERROR, bounded_message("invalid request: " + "; ".join(problems)))
    rejected = unsupported_settings(request.settings, caps)
    if rejected:
        return ProviderError(ProviderErrorCode.UNSUPPORTED_SETTING,
                             bounded_message(f"{caps.adapter_id} does not support settings: {', '.join(rejected)}"))
    return None


def error_response(request: GenerationRequest, caps: ProviderCapabilities, error: ProviderError, *,
                   response_id: str, latency_s: float, created_at: str) -> GenerationResponse:
    return GenerationResponse(
        response_id=response_id, request_id=request.request_id, adapter_id=caps.adapter_id,
        adapter_version=caps.adapter_version, provider_kind=caps.kind, model_label=request.model_label,
        status=ResponseStatus.ERROR, finish_reason=FinishReason.ERROR, raw_text=None, raw_sha256=None,
        raw_bytes=None, error=ProviderError(error.code, bounded_message(error.message)), latency_s=latency_s,
        provider_request_id=None, usage=None, source=None, created_at=created_at,
    )

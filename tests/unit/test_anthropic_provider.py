"""Live demo L2a: the Anthropic Messages API adapter, tested offline.

Evidence types:
* SDK + MOCK HTTP: the real ``anthropic`` SDK (tested release 2.13.0) runs against
  an ``httpx2.MockTransport``. Stream fixtures are serialized from the SDK's own
  raw event models, not hand-written. Skipped when the optional SDK is absent.
* PURE: request validation, credential, absent-SDK and import-boundary checks that
  need no SDK.
No test opens a network connection (socket connects are blocked), performs a
real name lookup (the in-process resolver and the child-process lookup are both
replaced; the lookup's own tests resolve only ``localhost`` and numeric
addresses), reads a real credential (the key is removed from the environment)
or makes a paid call.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

import live_examples as ex
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.providers import anthropic as provider
from verilog_copilot.repair_models import FeedbackEntry, FeedbackKind, SanitizedFeedback
from verilog_copilot.repair_prompts import build_repair_request

try:
    import anthropic as sdk
    import httpcore2
    import httpx2
    from anthropic import types as T
except ImportError:  # the optional 'live' extra is not installed
    sdk = None
needs_sdk = pytest.mark.skipif(sdk is None, reason="optional Anthropic SDK ('live' extra) not installed")

R = dataclasses.replace
REPO = Path(__file__).resolve().parents[2]
FAKE_KEY = "sk-ant-test-0000000000000000"  # never a real credential
ENV = {L.CREDENTIAL_ENV_VAR: FAKE_KEY}
K = provider.LiveFailureKind
# Saved before the offline fixture replaces them.
REAL_RESOLVE = provider.resolve_in_child
REAL_CREATE_CONNECTION = socket.create_connection


class NetworkAttempted(BaseException):
    """Raised by the offline guard. A BaseException, so neither the SDK nor the
    adapter can turn an accidental network access into an ordinary error result."""


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No network (DNS or connect) and no real credential in any test."""
    def refuse(*args, **kwargs):
        raise NetworkAttempted("network access attempted in an offline test")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(provider, "resolve_in_child", refuse)  # the child would do a real lookup
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)


def initial_request():
    return ex.live_request()


def repair_request():
    feedback = SanitizedFeedback("compile_error", (FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, "syntax error",
                                                                "candidate.v", 3),), False)
    return build_repair_request(
        ex.TASK, previous_candidate_text=ex.BROKEN_RTL.decode(), parent_candidate_id="cand-parent", attempt_index=1,
        feedback=feedback, run_id="run-r", sample_id="smp-r", trajectory_id="trj-r", model_label=L.LIVE_MODEL,
        max_response_bytes=ex.LIMITS.max_response_bytes, settings=L.live_settings(ex.LIMITS),
        request_id="req-repair", created_at=ex.T0)


# --- SSE fixtures from the SDK's own event models -----------------------------------------------


def _sse(events) -> bytes:
    out = []
    for event in events:
        data = event if isinstance(event, dict) else json.loads(event.model_dump_json())
        out.append(f"event: {data['type']}\ndata: {json.dumps(data)}\n\n")
    return "".join(out).encode()


def stream_events(texts=("```verilog\nmodule adder4;\nendmodule\n```\n",), *, stop="end_turn", model=L.LIVE_MODEL,
                  thinking=("",), usage=(12, 34), refusal_category=None):
    message = T.Message(id="msg_01abc", type="message", role="assistant", model=model, content=[],
                        stop_reason=None, stop_sequence=None, usage=T.Usage(input_tokens=usage[0], output_tokens=0))
    events, index = [T.RawMessageStartEvent(type="message_start", message=message)], 0
    for thought in thinking:
        events.append(T.RawContentBlockStartEvent(type="content_block_start", index=index,
                                                  content_block=T.ThinkingBlock(type="thinking", thinking="",
                                                                                signature="")))
        if thought:
            events.append(T.RawContentBlockDeltaEvent(type="content_block_delta", index=index,
                                                      delta=T.ThinkingDelta(type="thinking_delta", thinking=thought)))
        events.append(T.RawContentBlockStopEvent(type="content_block_stop", index=index))
        index += 1
    for text in texts:
        events.append(T.RawContentBlockStartEvent(type="content_block_start", index=index,
                                                  content_block=T.TextBlock(type="text", text="")))
        events.append(T.RawContentBlockDeltaEvent(type="content_block_delta", index=index,
                                                  delta=T.TextDelta(type="text_delta", text=text)))
        events.append(T.RawContentBlockStopEvent(type="content_block_stop", index=index))
        index += 1
    delta = {"stop_reason": stop, "stop_sequence": None}
    if refusal_category is not None:
        delta["stop_details"] = {"type": "refusal", "category": refusal_category, "explanation": "declined"}
    events.append({"type": "message_delta", "delta": delta, "usage": {"output_tokens": usage[1]}})
    events.append(T.RawMessageStopEvent(type="message_stop"))
    return _sse(events)


class Server:
    """An httpx2 MockTransport handler that records every request it receives."""

    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []

    def __call__(self, request):
        self.requests.append(request)
        response = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        return response(request) if callable(response) else response

    def transport(self):
        return httpx2.MockTransport(self)

    def bodies(self):
        return [json.loads(r.content) for r in self.requests]


class Chunks(httpx2.SyncByteStream if sdk else object):
    """A response body served as a stream, as a real network transport does (a
    Response built with ``content=`` is read eagerly and bypasses the adapter's
    transport wrapper)."""

    def __init__(self, body, size=512):
        self.body, self.size = body, size

    def __iter__(self):
        for start in range(0, len(self.body), self.size):
            yield self.body[start:start + self.size]


def sse_response(body=None, **kw):
    return httpx2.Response(200, headers={"content-type": "text/event-stream", "request-id": "req_x"},
                           stream=Chunks(body if body is not None else stream_events(**kw)))


def make(server=None, *, environ=ENV, limits=ex.LIMITS, **kw):
    return provider.AnthropicProvider(limits=limits, environ=environ,
                                      transport=server.transport() if server else None, **kw)


# --- capabilities, boundaries and pre-network refusals (PURE) ------------------------------------


def test_capabilities_declare_the_live_profile():
    caps = make().capabilities
    assert m.check_capabilities(caps) == []
    assert (caps.kind, caps.provenance_policy, caps.supported_settings) == (
        m.ProviderKind.LIVE, m.ProvenancePolicy.MODEL_OUTPUT, ("effort", "max_output_tokens"))
    assert caps.max_response_bytes == ex.LIMITS.max_response_bytes


def test_invalid_limits_are_refused_at_construction():
    with pytest.raises(ValueError, match="invalid live limits"):
        provider.AnthropicProvider(limits=R(ex.LIMITS, transport_retries=1))


def test_import_boundary_core_never_loads_the_sdk():
    code = ("import sys\n"
            "import verilog_copilot.cli, verilog_copilot.live_models, verilog_copilot.providers.mock\n"
            "import verilog_copilot.providers.repair_mock, verilog_copilot.providers.replay\n"
            "assert 'anthropic' not in sys.modules, 'core loaded the SDK'\n"
            "import verilog_copilot.providers.anthropic\n"
            "assert 'anthropic' not in sys.modules, 'the adapter module loaded the SDK on import'\n"
            "print('ok')")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and done.stdout.strip() == "ok", done.stderr


def test_missing_key_never_constructs_a_client_or_sends():
    p = make(environ={})
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.ERROR and response.error.code is m.ProviderErrorCode.INTERNAL_ERROR
    assert "ANTHROPIC_API_KEY" in response.error.message
    assert L.check_live_response(response, ex.LIMITS) == []
    call = p.calls[-1]
    assert (call.failure_kind, call.sdk_calls) == (K.MISSING_CREDENTIALS, 0)
    assert p.count_input_tokens(initial_request()).failure_kind is K.MISSING_CREDENTIALS


def test_empty_key_is_missing():
    assert make(environ={L.CREDENTIAL_ENV_VAR: ""}).generate(initial_request()).error is not None


def test_absent_sdk_is_a_normalized_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)  # makes ``import anthropic`` raise ImportError
    p = make()
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.ERROR and "live' extra" in response.error.message
    assert p.calls[-1].failure_kind is K.SDK_UNAVAILABLE


@pytest.mark.parametrize("change,needle", [
    (lambda r: R(r, model_label="claude-sonnet-5-5"), "model_label"),
    (lambda r: R(r, settings=(("effort", "high"), ("max_output_tokens", 8192), ("temperature", 0.2))), "settings"),
    (lambda r: R(r, settings=(("effort", "medium"), ("max_output_tokens", 8192))), "settings"),
    (lambda r: R(r, request_id="../bad"), "request_id"),
])
def test_invalid_requests_are_refused_before_any_network_call(change, needle):
    server = Server(sse_response()) if sdk else None
    p = make(server)
    response = p.generate(change(initial_request()))
    assert response.status is m.ResponseStatus.ERROR and needle in response.error.message
    assert p.calls[-1].failure_kind is K.INVALID_REQUEST and p.calls[-1].sdk_calls == 0
    assert server is None or server.requests == []


@pytest.mark.parametrize("timeout_s", [0, -1, float("nan"), float("inf"), True])
def test_invalid_timeout_is_refused(timeout_s):
    response = make().generate(initial_request(), timeout_s=timeout_s)
    assert "timeout_s" in response.error.message


def test_wrong_request_types_raise_like_other_adapters():
    with pytest.raises(TypeError):
        make().generate(repair_request())
    with pytest.raises(TypeError):
        make().generate_repair(initial_request())


# --- request mapping through the real SDK (SDK + MOCK HTTP) --------------------------------------


EXPECTED_KEYS = {"model", "messages", "max_tokens", "output_config", "stream"}


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "generate_repair"])
def test_request_carries_exactly_the_fixed_profile(operation, monkeypatch):
    # Decoys the SDK would otherwise honour: neither may be used.
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "decoy-token")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://decoy.invalid")
    server = Server(sse_response())
    request = initial_request() if operation == "generate" else repair_request()
    getattr(make(server), operation)(request)
    assert len(server.requests) == 1
    sent = server.requests[0]
    assert str(sent.url) == "https://api.anthropic.com/v1/messages" and sent.method == "POST"
    assert sent.headers.get("authorization") == f"Bearer {FAKE_KEY}"
    assert "decoy-token" not in json.dumps(dict(sent.headers))
    body = server.bodies()[0]
    assert set(body) == EXPECTED_KEYS
    assert body == {"model": "claude-opus-5-5", "max_tokens": 8192, "output_config": {"effort": "high"},
                    "stream": True, "messages": [{"role": "user", "content": request.prompt_text}]}
    timeout = sent.extensions["timeout"]
    assert timeout["connect"] <= provider.CONNECT_TIMEOUT_S and timeout["read"] <= provider.READ_IDLE_TIMEOUT_S


@needs_sdk
def test_successful_response_is_normalized():
    server = Server(sse_response(texts=("part one ", "part two"), thinking=("hidden reasoning",)))
    p = make(server, clock=lambda: ex.T0)
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.OK and response.finish_reason is m.FinishReason.STOP
    assert response.raw_text == "part one part two"  # text blocks only; thinking is never response text
    assert response.usage == m.Usage(12, 34, simulated=False)
    assert (response.provider_kind, response.model_label, response.provider_request_id) == (
        m.ProviderKind.LIVE, L.LIVE_MODEL, "msg_01abc")
    assert m.check_response(response) == [] and L.check_live_response(response, ex.LIMITS) == []
    call = p.calls[-1]
    assert (call.outcome, call.sdk_calls, call.stop_reason, call.served_model) == ("ok", 1, "end_turn", L.LIVE_MODEL)
    assert call.streamed_delta_bytes == len("part one part twohidden reasoning".encode())
    assert call.transport_bytes == len(stream_events(texts=("part one ", "part two"), thinking=("hidden reasoning",)))


@needs_sdk
def test_repair_response_is_normalized():
    response = make(Server(sse_response())).generate_repair(repair_request())
    assert response.status is m.ResponseStatus.OK and response.request_id == "req-repair"
    assert L.check_live_response(response, ex.LIMITS) == []


@needs_sdk
def test_max_tokens_stop_is_a_truncated_response():
    for thinking_only in (False, True):
        server = Server(sse_response(stop="max_tokens", texts=() if thinking_only else ("module adder4(",)))
        response = make(server).generate(initial_request())
        assert response.status is m.ResponseStatus.OK and response.finish_reason is m.FinishReason.LENGTH
        assert m.classify_response(response, ex.LIMITS.max_response_bytes) is m.GenerationCategory.RESPONSE_TRUNCATED


@needs_sdk
@pytest.mark.parametrize("kw,kind", [
    (dict(stop="refusal", refusal_category="cyber", texts=("partial text that must be discarded",)), K.REFUSAL),
    (dict(stop="refusal", texts=()), K.REFUSAL),
    (dict(texts=()), K.NO_TEXT),
    (dict(texts=("",)), K.NO_TEXT),
    (dict(model="claude-opus-5"), K.MODEL_MISMATCH),
    (dict(stop="tool_use"), K.UNEXPECTED_STOP),
    (dict(stop="pause_turn"), K.UNEXPECTED_STOP),
    (dict(stop="stop_sequence"), K.UNEXPECTED_STOP),
])
def test_unusable_completions_are_errors_not_candidates(kw, kind):
    p = make(Server(sse_response(**kw)))
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.ERROR and response.raw_text is None
    assert response.error.code is m.ProviderErrorCode.INTERNAL_ERROR
    assert m.classify_response(response, ex.LIMITS.max_response_bytes) is m.GenerationCategory.PROVIDER_ERROR
    assert p.calls[-1].failure_kind is kind
    assert L.check_live_response(response, ex.LIMITS) == []
    if kind is K.REFUSAL and kw.get("refusal_category"):
        assert p.calls[-1].refusal_category == "cyber"
    if kind is K.MODEL_MISMATCH:
        assert p.calls[-1].served_model == "claude-opus-5"


@needs_sdk
def test_oversized_text_aborts_the_stream():
    limits = R(ex.LIMITS, max_response_bytes=1024 * 1024, max_candidate_bytes=1024 * 1024)
    big = "x" * (1024 * 1024 + 1)
    p = make(Server(sse_response(texts=(big,))), limits=limits)
    response = p.generate(initial_request())
    assert response.error.code is m.ProviderErrorCode.RESPONSE_TOO_LARGE
    assert m.classify_response(response, limits.max_response_bytes) is m.GenerationCategory.RESPONSE_TOO_LARGE
    assert p.calls[-1].failure_kind is K.RESPONSE_TOO_LARGE


@needs_sdk
def test_oversized_streamed_content_aborts_even_with_small_text():
    # R2: the raw-body bound (same 2 MiB value) now stops this before the SDK
    # decodes the oversized event, so the streamed-delta check is never reached.
    p = make(Server(sse_response(thinking=("t" * (2 * 1024 * 1024 + 1),))))
    response = p.generate(initial_request())
    assert response.error.code is m.ProviderErrorCode.RESPONSE_TOO_LARGE
    assert p.calls[-1].failure_kind is K.BODY_TOO_LARGE
    assert p.calls[-1].streamed_delta_bytes == 0
    assert p.calls[-1].transport_bytes <= ex.LIMITS.max_transport_bytes + 512  # at most one 512-byte chunk over


BODY_SENTINEL = "BODY-SENTINEL-must-not-be-kept sk-ant-api03-leakedlookingtoken"


def _error_body(error_type):
    return {"type": "error", "error": {"type": error_type, "message": BODY_SENTINEL}}


@needs_sdk
@pytest.mark.parametrize("status,error_type,kind,code", [
    (400, "invalid_request_error", K.BAD_REQUEST, "internal_error"),
    (401, "authentication_error", K.AUTHENTICATION, "internal_error"),
    (402, "billing_error", K.BILLING, "internal_error"),
    (403, "permission_error", K.PERMISSION, "internal_error"),
    (404, "not_found_error", K.NOT_FOUND, "internal_error"),
    (413, "request_too_large", K.BAD_REQUEST, "internal_error"),
    (429, "rate_limit_error", K.RATE_LIMITED, "service_unavailable"),
    (500, "api_error", K.SERVER_ERROR, "service_unavailable"),
    (503, "api_error", K.SERVER_ERROR, "service_unavailable"),
    (529, "overloaded_error", K.OVERLOADED, "service_unavailable"),
    (418, "unknown_error_type", K.API_ERROR, "internal_error"),
])
def test_http_errors_are_classified_once_without_retry_or_leakage(status, error_type, kind, code):
    server = Server(httpx2.Response(status, json=_error_body(error_type)))
    p = make(server)
    response = p.generate(initial_request())
    assert len(server.requests) == 1  # zero retries, including 429 and 5xx
    assert response.error.code.value == code and p.calls[-1].failure_kind is kind
    assert p.calls[-1].http_status == status
    recorded = json.dumps(m.to_jsonable(response)) + json.dumps(m.to_jsonable(p.calls))
    assert "BODY-SENTINEL" not in recorded and L.secret_like_problems(recorded) == []


@needs_sdk
def test_error_event_inside_an_open_stream_uses_its_error_type():
    body = _sse([_error_body("overloaded_error")])
    p = make(Server(sse_response(body)))
    response = p.generate(initial_request())
    assert p.calls[-1].failure_kind is K.OVERLOADED and response.error.code is m.ProviderErrorCode.SERVICE_UNAVAILABLE
    # HTTP 200 is not recorded as a failing status; the service's error type is.
    assert (p.calls[-1].http_status, p.calls[-1].service_error_type) == (None, "overloaded_error")
    assert "BODY-SENTINEL" not in response.error.message


@needs_sdk
@pytest.mark.parametrize("body", [b"event: message_start\ndata: {not json\n\n", b""], ids=["undecodable", "empty"])
def test_malformed_streams_are_normalized(body):
    p = make(Server(sse_response(body)))
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.ERROR and p.calls[-1].failure_kind is K.MALFORMED


@needs_sdk
@pytest.mark.parametrize("exc,kind", [(lambda r: httpx2.ConnectError("refused", request=r), K.CONNECTION),
                                      (lambda r: httpx2.ReadTimeout("slow", request=r), K.TIMEOUT)])
def test_transport_failures_are_transient_and_not_retried(exc, kind):
    def fail(request):
        raise exc(request)
    server = Server(fail)
    p = make(server)
    response = p.generate(initial_request())
    assert len(server.requests) == 1
    assert p.calls[-1].failure_kind is kind and response.error.code is m.ProviderErrorCode.SERVICE_UNAVAILABLE


class Clock:
    """A monotonic clock that advances on every read."""

    def __init__(self, step):
        self.now, self.step = 0.0, step

    def __call__(self):
        self.now += self.step
        return self.now


@needs_sdk
def test_overall_budget_is_checked_between_stream_events():
    # 20 text deltas, the clock advancing 10 s per read: the 90 s budget expires mid-stream.
    p = make(Server(sse_response(texts=tuple(f"chunk{i} " for i in range(20)))), monotonic=Clock(10.0))
    response = p.generate(initial_request())
    assert p.calls[-1].failure_kind is K.DEADLINE and response.error.code is m.ProviderErrorCode.SERVICE_UNAVAILABLE


@needs_sdk
def test_caller_timeout_lowers_the_budget_and_transport_timeouts():
    server = Server(sse_response())
    make(server, monotonic=Clock(0.0)).generate(initial_request(), timeout_s=5)  # a stopped clock: 5 s remain
    timeout = server.requests[0].extensions["timeout"]
    assert timeout["read"] == 5 and timeout["connect"] == 5
    p = make(Server(sse_response(texts=("a", "b", "c"))), monotonic=Clock(2.0))
    p.generate(initial_request(), timeout_s=5)
    assert p.calls[-1].failure_kind is K.DEADLINE
    assert make(Server(sse_response())).generate(initial_request(), timeout_s=500).status is m.ResponseStatus.OK


@needs_sdk
def test_cancellation_propagates_and_is_recorded():
    class Interrupting(httpx2.SyncByteStream):
        def __iter__(self):
            yield stream_events()[:200]
            raise KeyboardInterrupt

    server = Server(lambda r: httpx2.Response(200, headers={"content-type": "text/event-stream"},
                                              stream=Interrupting()))
    p = make(server)
    with pytest.raises(KeyboardInterrupt):
        p.generate(initial_request())
    assert len(server.requests) == 1 and p.calls[-1].outcome == "interrupted" and p.calls[-1].sdk_calls == 1


# --- input-token preflight (SDK + MOCK HTTP) -----------------------------------------------------


@needs_sdk
def test_count_tokens_uses_the_same_model_message_and_effort():
    server = Server(httpx2.Response(200, json={"input_tokens": 777}))
    p = make(server)
    request = initial_request()
    result = p.count_input_tokens(request)
    assert (result.input_tokens, result.failure_kind) == (777, None)
    assert str(server.requests[0].url) == "https://api.anthropic.com/v1/messages/count_tokens"
    assert server.bodies()[0] == {"model": "claude-opus-5-5", "output_config": {"effort": "high"},
                                  "messages": [{"role": "user", "content": request.prompt_text}]}
    assert server.requests[0].extensions["timeout"]["read"] <= ex.LIMITS.token_count_timeout_s
    assert p.calls[-1].operation == "count_tokens" and p.calls[-1].input_tokens == 777


@needs_sdk
@pytest.mark.parametrize("response,kind", [
    (lambda: httpx2.Response(429, json=_error_body("rate_limit_error")), K.RATE_LIMITED),
    (lambda: httpx2.Response(200, json={"input_tokens": -1}), K.MALFORMED),
    (lambda: httpx2.Response(200, json={"tokens": 5}), K.MALFORMED),
])
def test_count_failures_report_no_count(response, kind):
    server = Server(response())
    result = make(server).count_input_tokens(repair_request())
    assert (result.input_tokens, result.failure_kind) == (None, kind)
    assert len(server.requests) == 1 and "BODY-SENTINEL" not in result.message


# --- privacy and credentials (SDK + MOCK HTTP) ---------------------------------------------------


@needs_sdk
def test_requests_carry_only_public_material_and_records_no_credential():
    bundle = local_fixtures.get_bundle("adder4")
    private = [str(bundle.trusted_files[0].path), bundle.trusted_files[0].path.name, bundle.testbench_top,
               bundle.nonce_plusarg, str(REPO), FAKE_KEY]
    server = Server(sse_response(), httpx2.Response(200, json={"input_tokens": 5}))
    p = make(server)
    for request in (initial_request(), repair_request()):
        p.count_input_tokens(request)
        p.generate(request) if isinstance(request, m.GenerationRequest) else p.generate_repair(request)
    sent = "".join(r.content.decode() for r in server.requests)
    assert [term for term in private if term in sent] == []
    assert private[0] in json.dumps({"control": private[0]})  # positive control: the scan can match
    recorded = json.dumps(m.to_jsonable(p.calls))
    assert FAKE_KEY not in recorded and L.secret_like_problems(recorded) == []



# --- pre-review corrections: production wiring, trickle deadline, count robustness ---------------


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_production_path_is_wired_to_the_network_and_records_the_attempt(operation):
    """Key set, no test transport, valid request: the real transport is reached
    (stopped by the offline guard), and the interrupted call is recorded."""
    p = make(None)
    with pytest.raises(NetworkAttempted):
        p.generate(initial_request()) if operation == "generate" else p.count_input_tokens(initial_request())
    assert (p.calls[-1].outcome, p.calls[-1].sdk_calls) == ("interrupted", 1)


class Trickle(httpx2.SyncByteStream if sdk else object):
    """A response body delivered one byte per chunk."""

    def __init__(self, body):
        self.body, self.sent = body, 0

    def __iter__(self):
        for byte in self.body:
            self.sent += 1
            yield bytes([byte])


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_overall_deadline_holds_against_a_byte_trickle(operation):
    """A peer that trickles bytes inside one event never completes an event; the
    transport wrapper still ends the call once the budget passes."""
    body = Trickle(stream_events() if operation == "generate" else b'{"input_tokens": 5}' + b" " * 400)
    content_type = "text/event-stream" if operation == "generate" else "application/json"
    server = Server(lambda r: httpx2.Response(200, headers={"content-type": content_type}, stream=body))
    p = make(server, monotonic=Clock(1.0))  # one second per clock read
    if operation == "generate":
        response = p.generate(initial_request())
        assert response.error.code is m.ProviderErrorCode.SERVICE_UNAVAILABLE
    else:
        assert p.count_input_tokens(initial_request()).input_tokens is None
    assert p.calls[-1].failure_kind is K.DEADLINE
    assert body.sent < len(body.body)  # stopped mid-body, well before the end


@needs_sdk
@pytest.mark.parametrize("body", [b"not json at all", b""], ids=["non-json", "empty"])
def test_malformed_count_responses_are_normalized(body):
    server = Server(httpx2.Response(200, headers={"content-type": "application/json"}, content=body))
    p = make(server)
    result = p.count_input_tokens(initial_request())
    assert (result.input_tokens, result.failure_kind) == (None, K.MALFORMED)
    assert p.calls[-1].outcome == "malformed"


@needs_sdk
def test_api_key_header_form_for_a_real_shaped_key():
    """SDK 2.13.0 (``_client.Anthropic._api_key_auth``) sends any API key as a
    bearer Authorization header; no x-api-key header is sent."""
    key = "sk-ant-api03-" + "A" * 40 + "-test"
    server = Server(sse_response())
    make(server, environ={L.CREDENTIAL_ENV_VAR: key}).generate(initial_request())
    headers = server.requests[0].headers
    assert headers.get("authorization") == f"Bearer {key}" and "x-api-key" not in headers


@needs_sdk
def test_redirects_are_not_followed():
    server = Server(httpx2.Response(307, headers={"location": "https://elsewhere.invalid/v1/messages"}))
    p = make(server)
    response = p.generate(initial_request())
    assert len(server.requests) == 1 and response.status is m.ResponseStatus.ERROR
    assert p.calls[-1].http_status == 307


# --- R2 corrections (M3L2A_ADAPTER_REVIEW_R1 I1-I4) ----------------------------------------------

CAP = ex.LIMITS.max_transport_bytes


def _comment_padded(total):
    """A valid SSE response preceded by one comment line, sized to ``total`` bytes."""
    events = stream_events()
    pad = total - len(events) - 3  # b":" + padding + b"\n\n"
    return b":" + b"x" * pad + b"\n\n" + events


def _raw(body, content_type="text/event-stream", status=200, **headers):
    return lambda r: httpx2.Response(status, headers={"content-type": content_type, **headers}, stream=Chunks(body))


# I1: raw response bodies are bounded before the SDK parses them.

@needs_sdk
@pytest.mark.parametrize("case", ["sse-comment", "incomplete-event", "count-padding", "error-body"])
def test_raw_body_is_bounded_before_parsing(case):
    if case == "sse-comment":
        body, ctype, status = b":" + b"x" * (CAP + 10) + b"\n\n" + stream_events(), "text/event-stream", 200
    elif case == "incomplete-event":  # one data line that never ends
        body, ctype, status = b"event: content_block_delta\ndata: {\"x\": \"" + b"y" * CAP, "text/event-stream", 200
    elif case == "count-padding":
        body = json.dumps({"input_tokens": 5, "padding": "x" * CAP}).encode()
        ctype, status = "application/json", 200
    else:
        body = json.dumps({"type": "error", "error": {"type": "rate_limit_error", "message": "x" * CAP}}).encode()
        ctype, status = "application/json", 429
    server = Server(_raw(body, ctype, status))
    p = make(server)
    if case == "count-padding":
        result = p.count_input_tokens(initial_request())
        assert (result.input_tokens, result.failure_kind) == (None, K.BODY_TOO_LARGE)
    else:
        response = p.generate(initial_request())
        assert response.error.code is m.ProviderErrorCode.RESPONSE_TOO_LARGE
    call = p.calls[-1]
    assert call.failure_kind is K.BODY_TOO_LARGE and len(server.requests) == 1
    assert CAP < call.transport_bytes <= CAP + 512  # reading stopped at the first chunk past the bound
    assert call.streamed_delta_bytes == 0


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_raw_body_exactly_at_the_bound_is_accepted(operation):
    if operation == "generate":
        p = make(Server(_raw(_comment_padded(CAP))))
        assert p.generate(initial_request()).status is m.ResponseStatus.OK
    else:
        prefix = b'{"input_tokens": 5, "padding": "'
        body = prefix + b"x" * (CAP - len(prefix) - 2) + b'"}'
        p = make(Server(_raw(body, "application/json")))
        assert p.count_input_tokens(initial_request()).input_tokens == 5
    assert p.calls[-1].transport_bytes == CAP


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_compressed_bodies_are_never_requested_or_accepted(operation):
    """A small compressed body could decode far past the raw bound, so only
    uncompressed bodies are requested and anything else is refused unread."""
    import gzip
    decoded = (_comment_padded(4 * CAP) if operation == "generate"
               else json.dumps({"input_tokens": 5, "padding": "x" * 4 * CAP}).encode())
    ctype = "text/event-stream" if operation == "generate" else "application/json"
    server = Server(_raw(gzip.compress(decoded), ctype, **{"content-encoding": "gzip"}))
    p = make(server)
    if operation == "generate":
        assert p.generate(initial_request()).status is m.ResponseStatus.ERROR
    else:
        assert p.count_input_tokens(initial_request()).input_tokens is None
    assert p.calls[-1].failure_kind is K.MALFORMED and p.calls[-1].transport_bytes == 0
    assert server.requests[0].headers["accept-encoding"] == "identity"


# I2: one overall deadline, enforced on every network wait of the production transport.

class VirtualClock:
    """A monotonic clock that moves only when the fake network spends time."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class FakeNetwork(httpcore2.NetworkBackend if sdk else object):
    """A socket layer for the real httpx2/httpcore2 transport. Each operation
    wants a scripted time; like a real socket it waits at most the timeout it is
    given and then raises that phase's timeout."""

    def __init__(self, clock, response, *, connect=0.0, tls=0.0, write=0.0, pieces=None):
        self.clock, self.costs = clock, {"connect": connect, "tls": tls, "write": write}
        self.pieces = list(pieces) if pieces is not None else [(0.0, response)]
        self.hosts, self.tls_names, self.sent, self.waits, self.closed = [], [], b"", [], 0

    def spend(self, phase, want, timeout, error):
        self.waits.append((phase, timeout))
        if timeout is not None and want > timeout:
            self.clock.now += timeout
            raise error(f"{phase} timed out")
        self.clock.now += want

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        self.hosts.append((host, port))
        self.spend("connect", self.costs["connect"], timeout, httpcore2.ConnectTimeout)
        return FakeSocket(self)

    def sleep(self, seconds):
        raise AssertionError("no retries are configured")


class FakeSocket(httpcore2.NetworkStream if sdk else object):
    def __init__(self, net):
        self.net = net

    def read(self, max_bytes, timeout=None):
        if not self.net.pieces:
            return b""
        want, data = self.net.pieces[0]
        self.net.spend("read", want, timeout, httpcore2.ReadTimeout)
        self.net.pieces.pop(0)
        return data

    def write(self, buffer, timeout=None):
        self.net.spend("write", self.net.costs["write"], timeout, httpcore2.WriteTimeout)
        self.net.sent += buffer

    def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        self.net.tls_names.append(server_hostname)
        self.net.spend("tls", self.net.costs["tls"], timeout, httpcore2.ConnectTimeout)
        return self

    def close(self):
        self.net.closed += 1

    def get_extra_info(self, info):
        return None


def http_bytes(body, content_type="text/event-stream", status="200 OK"):
    return (f"HTTP/1.1 {status}\r\ncontent-type: {content_type}\r\nrequest-id: req_net\r\n"
            f"content-length: {len(body)}\r\n\r\n").encode() + body


class FakeResolver:
    """Stands in for the child-process lookup. Like the real one it waits at
    most the timeout it is given: ``cost`` seconds, or the whole timeout and
    then TimeoutError when ``cost`` exceeds it."""

    def __init__(self, clock, addresses=("192.0.2.1",), cost=0.0, error=None):
        self.clock, self.addresses, self.cost, self.error, self.calls = clock, list(addresses), cost, error, []

    def __call__(self, host, port, timeout_s):
        self.calls.append((host, port, timeout_s))
        if self.cost > timeout_s:
            self.clock.now += timeout_s
            raise TimeoutError("scripted lookup timeout")
        self.clock.now += self.cost
        if self.error is not None:
            raise self.error
        return list(self.addresses)


def via_network(net, clock, resolver=None, **kw):
    resolver = resolver if resolver is not None else FakeResolver(clock)
    return provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, network_backend=net, resolver=resolver,
                                      monotonic=clock, **kw)


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_production_transport_succeeds_over_the_capped_socket_layer(operation):
    clock = VirtualClock()
    body = stream_events() if operation == "generate" else b'{"input_tokens": 9}'
    net = FakeNetwork(clock, http_bytes(body, "text/event-stream" if operation == "generate"
                                        else "application/json"))
    p = via_network(net, clock)
    if operation == "generate":
        assert p.generate(initial_request()).status is m.ResponseStatus.OK
    else:
        assert p.count_input_tokens(initial_request()).input_tokens == 9
    # The inner socket layer gets the resolved numeric address; TLS still names the pinned host.
    assert net.hosts == [("192.0.2.1", 443)] and net.tls_names == ["api.anthropic.com"]
    assert b"accept-encoding: identity" in net.sent.lower()
    assert net.closed == 1  # the connection is released when the operation ends


@needs_sdk
@pytest.mark.parametrize("case", ["slow-phases", "header-trickle", "body-trickle", "silent-peer"])
def test_caller_budget_is_a_hard_bound_on_the_production_transport(case):
    """Each phase or piece wants 0.75 s (or 0.1 s per trickled piece); the
    caller allows 1 s. Every wait is capped by the time left, so the call ends
    by the deadline and is classified as the overall deadline."""
    clock, body = VirtualClock(), stream_events()
    response = http_bytes(body)
    if case == "slow-phases":
        net = FakeNetwork(clock, response, connect=0.75, tls=0.75, write=0.75, pieces=[(0.75, response)])
    elif case == "header-trickle":
        net = FakeNetwork(clock, response, pieces=[(0.1, bytes([b])) for b in response[:200]])
    elif case == "body-trickle":
        head = response[:len(response) - len(body)]
        net = FakeNetwork(clock, response, pieces=[(0.0, head)] + [(0.4, body[i:i + 50])
                                                                   for i in range(0, len(body), 50)])
    else:
        net = FakeNetwork(clock, response, pieces=[(1e9, response)])
    p = via_network(net, clock)
    result = p.generate(initial_request(), timeout_s=1.0)
    assert result.status is m.ResponseStatus.ERROR and p.calls[-1].failure_kind is K.DEADLINE
    assert result.latency_s <= 1.0 and clock.now <= 1.0
    assert all(timeout is not None and timeout <= 1.0 for _, timeout in net.waits)
    assert net.closed <= 1


@needs_sdk
def test_count_budget_is_a_hard_bound_on_the_production_transport():
    clock = VirtualClock()
    net = FakeNetwork(clock, b"", pieces=[(1e9, b"")])
    p = via_network(net, clock)
    result = p.count_input_tokens(initial_request())
    assert (result.input_tokens, result.failure_kind) == (None, K.DEADLINE)
    assert clock.now <= ex.LIMITS.token_count_timeout_s


@needs_sdk
def test_phase_timeouts_are_computed_from_the_time_left():
    """With an injected transport the phase timeouts are read when each phase
    starts, so phases that each use most of their allowance still fit."""
    clock = VirtualClock()

    def handler(request):
        for phase in ("connect", "write", "read"):
            clock.now += 0.75 * request.extensions["timeout"][phase]
        return sse_response()

    p = make(Server(handler), monotonic=clock)
    response = p.generate(initial_request(), timeout_s=1.0)
    assert response.status is m.ResponseStatus.OK and response.latency_s <= 1.0


# I2 (review R2): name resolution and every address attempt are inside the deadline.

BUDGETS = {"generate": 1.0, "count": ex.LIMITS.token_count_timeout_s}


def run_operation(p, operation, timeout_s=None):
    if operation == "generate":
        return p.generate(initial_request(), timeout_s=timeout_s or BUDGETS["generate"])
    return p.count_input_tokens(initial_request())


class AddressNetwork(FakeNetwork):
    """Per resolved address, a script ``(action, cost)``: spend ``cost`` seconds
    (or the whole timeout, then time out, when ``cost`` exceeds it), then
    ``refuse`` or connect (``ok``)."""

    def __init__(self, clock, response, plan):
        super().__init__(clock, response)
        self.plan = plan

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        self.hosts.append((host, port))
        action, cost = self.plan[host]
        self.spend("connect", cost, timeout, httpcore2.ConnectTimeout)
        if action == "refuse":
            raise httpcore2.ConnectError("scripted refusal")
        return FakeSocket(self)


THREE = ("192.0.2.1", "192.0.2.2", "192.0.2.3")


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_stalled_name_resolution_ends_at_the_deadline(operation):
    clock, budget = VirtualClock(), BUDGETS[operation]
    net, resolver = FakeNetwork(clock, b""), FakeResolver(clock, cost=1e9)
    p = via_network(net, clock, resolver)
    run_operation(p, operation)
    record = p.calls[-1]
    assert record.failure_kind is K.DEADLINE and record.duration_s <= budget and clock.now <= budget
    assert [call[:2] for call in resolver.calls] == [("api.anthropic.com", 443)]
    assert resolver.calls[0][2] <= budget and net.hosts == []


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_no_address_attempt_starts_after_resolution_used_the_whole_budget(operation):
    clock, budget = VirtualClock(), BUDGETS[operation]
    net = FakeNetwork(clock, b"")
    p = via_network(net, clock, FakeResolver(clock, addresses=THREE, cost=budget))
    run_operation(p, operation)
    assert p.calls[-1].failure_kind is K.DEADLINE and clock.now == budget and net.hosts == []


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_each_address_attempt_gets_only_the_time_left(operation):
    """Three addresses each refuse after 0.4 of the budget: the third attempt
    gets only the remaining 0.2 and the call ends exactly at the deadline."""
    clock, budget = VirtualClock(), BUDGETS[operation]
    net = AddressNetwork(clock, b"", {host: ("refuse", 0.4 * budget) for host in THREE})
    p = via_network(net, clock, FakeResolver(clock, addresses=THREE))
    run_operation(p, operation)
    assert p.calls[-1].failure_kind is K.DEADLINE and p.calls[-1].duration_s <= budget
    assert p.calls[-1].sdk_calls == 1  # trying addresses is not a retry of the request
    assert [host for host, _ in net.hosts] == list(THREE)
    assert [t for _, t in net.waits] == pytest.approx([budget, 0.6 * budget, 0.2 * budget])


@needs_sdk
def test_an_address_that_times_out_early_is_followed_by_the_next_within_the_deadline():
    """With a 25 s budget each attempt is limited by the 10 s connect timeout:
    two full attempts, then a third capped at the 5 s left, then no fourth."""
    clock = VirtualClock()
    hosts = THREE + ("192.0.2.4",)
    net = AddressNetwork(clock, b"", {host: ("ok", 1e9) for host in hosts})
    p = via_network(net, clock, FakeResolver(clock, addresses=hosts))
    p.generate(initial_request(), timeout_s=25.0)
    assert p.calls[-1].failure_kind is K.DEADLINE and clock.now == 25.0
    assert [t for _, t in net.waits] == pytest.approx([10.0, 10.0, 5.0]) and len(net.hosts) == 3


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_refused_addresses_fall_through_to_one_that_connects(operation):
    clock = VirtualClock()
    body = stream_events() if operation == "generate" else b'{"input_tokens": 9}'
    plan = {THREE[0]: ("refuse", 0.1), THREE[1]: ("refuse", 0.1), THREE[2]: ("ok", 0.1)}
    net = AddressNetwork(clock, http_bytes(body, "text/event-stream" if operation == "generate"
                                           else "application/json"), plan)
    p = via_network(net, clock, FakeResolver(clock, addresses=THREE))
    result = run_operation(p, operation)
    assert p.calls[-1].outcome == "ok" and [host for host, _ in net.hosts] == list(THREE)
    assert p.calls[-1].sdk_calls == 1 and net.sent.count(b"POST ") == 1  # one request, sent once
    assert net.tls_names == ["api.anthropic.com"] and net.closed == 1
    assert (result.status is m.ResponseStatus.OK) if operation == "generate" else result.input_tokens == 9


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_a_failed_name_resolution_is_a_connection_failure(operation):
    clock = VirtualClock()
    net = FakeNetwork(clock, b"")
    p = via_network(net, clock, FakeResolver(clock, error=OSError("scripted lookup failure")))
    run_operation(p, operation)
    assert p.calls[-1].failure_kind is K.CONNECTION and net.hosts == []


@needs_sdk
def test_socket_layer_connects_only_to_the_pinned_endpoint():
    clock = VirtualClock()
    net, resolver = FakeNetwork(clock, b""), FakeResolver(clock)
    layer = provider._deadline_network(httpcore2, net, 5.0, clock, provider._new_state(5.0), resolver)
    for host, port in (("example.com", 443), ("api.anthropic.com", 80)):
        with pytest.raises(httpcore2.ConnectError):
            layer.connect_tcp(host, port, timeout=1.0)
    assert resolver.calls == [] and net.hosts == []


def test_resolver_seam_cannot_be_combined_with_an_injected_transport():
    with pytest.raises(ValueError):
        provider.AnthropicProvider(environ=ENV, transport=object(), resolver=lambda *a: [])


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
@pytest.mark.parametrize("scenario", ["immediate-refusal", "each-times-out", "each-slow-refusal"])
def test_real_socket_backend_attempts_stay_within_the_deadline(monkeypatch, operation, scenario):
    """The production httpcore2 SyncBackend and Python's real
    ``socket.create_connection`` run unchanged; only socket objects are fake,
    and each honours exactly the timeout it is given. In-process ``getaddrinfo``
    accepts numeric addresses only, so no name lookup can happen."""
    import ipaddress
    clock, budget, sockets = VirtualClock(), BUDGETS[operation], []

    class FakeSock:
        def __init__(self, *args, **kwargs):
            self.timeout, self.closed = None, False
            sockets.append(self)

        def settimeout(self, timeout):
            self.timeout = timeout

        def connect(self, address):
            if scenario == "immediate-refusal":
                raise ConnectionRefusedError("scripted refusal")
            if scenario == "each-slow-refusal" and 0.4 * budget <= self.timeout:
                clock.now += 0.4 * budget
                raise ConnectionRefusedError("scripted slow refusal")
            clock.now += self.timeout
            raise socket.timeout("scripted connect timeout")

        def close(self):
            self.closed = True

    def numeric_only(host, port, *args, **kwargs):
        ipaddress.ip_address(host)  # a name here would be a real lookup
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (host, port))]

    monkeypatch.setattr(socket, "create_connection", REAL_CREATE_CONNECTION)
    monkeypatch.setattr(socket, "getaddrinfo", numeric_only)
    monkeypatch.setattr(socket, "socket", FakeSock)
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, resolver=FakeResolver(clock, addresses=THREE),
                                   monotonic=clock)
    run_operation(p, operation)
    record = p.calls[-1]
    assert sockets and all(s.closed for s in sockets) and record.sdk_calls == 1
    if scenario == "immediate-refusal":
        assert record.failure_kind is K.CONNECTION and len(sockets) == 3 and clock.now == 0.0
        return
    assert record.failure_kind is K.DEADLINE and record.duration_s <= budget and clock.now <= budget
    expected = [budget] if scenario == "each-times-out" else [budget, 0.6 * budget, 0.2 * budget]
    assert [s.timeout for s in sockets] == pytest.approx(expected)


# The child-process lookup itself, in real time. Its scripted children ignore
# the host argument; only ``localhost`` and a numeric address are really looked up.

CLEANUP_ALLOWANCE_S = 0.25  # the LD-P13 allowance; the handoff reports the measured overhead


def scripted_child(code):
    return [sys.executable, "-I", "-S", "-c", code]


def stalling_child(tmp_path):
    pid_file = tmp_path / "child.pid"
    code = f"import os, time\nopen({str(pid_file)!r}, 'w').write(str(os.getpid()))\ntime.sleep(60)"
    return scripted_child(code), pid_file


def assert_reaped(pid_file):
    pid = int(pid_file.read_text())
    with pytest.raises(ProcessLookupError):  # an unreaped (zombie) child would still accept signal 0
        os.kill(pid, 0)


def test_child_lookup_resolves_local_names():
    assert REAL_RESOLVE("127.0.0.1", 443, 5.0) == ["127.0.0.1"]
    assert set(REAL_RESOLVE("localhost", 443, 5.0)) & {"127.0.0.1", "::1"}


def test_a_stalled_child_lookup_is_killed_and_reaped_at_its_timeout(tmp_path):
    command, pid_file = stalling_child(tmp_path)
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        REAL_RESOLVE("api.anthropic.com", 443, 0.5, command=command)
    elapsed = time.monotonic() - started
    assert 0.5 <= elapsed <= 0.5 + CLEANUP_ALLOWANCE_S
    assert_reaped(pid_file)


@pytest.mark.parametrize("code", [
    "import sys; sys.exit(3)",
    "import sys; print('[\"192.0.2.1\"]'); sys.exit(3)",  # valid output, failed exit
    "print('not json')",
    "print('x' * 10000)",
    "import json; print(json.dumps(['192.0.2.1'] * 9))",
    "import json; print(json.dumps([]))",
    "import json; print(json.dumps(['api.example']))",
    "import json; print(json.dumps([1]))",
])
def test_child_lookup_failures_are_os_errors(code):
    with pytest.raises(OSError) as raised:
        REAL_RESOLVE("api.anthropic.com", 443, 5.0, command=scripted_child(code))
    assert not isinstance(raised.value, TimeoutError)


def test_child_lookup_spawn_failure_is_an_os_error(tmp_path):
    with pytest.raises(OSError):
        REAL_RESOLVE("api.anthropic.com", 443, 5.0, command=[str(tmp_path / "missing-python")])


def test_child_lookup_never_receives_the_credential(monkeypatch, tmp_path):
    monkeypatch.setenv(L.CREDENTIAL_ENV_VAR, FAKE_KEY)
    seen = tmp_path / "env.json"
    code = (f"import json, os\nopen({str(seen)!r}, 'w').write(json.dumps(dict(os.environ)))\n"
            "print(json.dumps(['192.0.2.1']))")
    assert REAL_RESOLVE("api.anthropic.com", 443, 5.0, command=scripted_child(code)) == ["192.0.2.1"]
    environment = json.loads(seen.read_text())
    assert not any(name.startswith("ANTHROPIC") for name in environment)
    assert FAKE_KEY not in seen.read_text()


def child_provider(operation, command, net, budget):
    limits = R(ex.LIMITS, token_count_timeout_s=budget) if operation == "count" else ex.LIMITS
    return provider.AnthropicProvider(limits=limits, environ=ENV, network_backend=net,
                                      resolver=functools.partial(REAL_RESOLVE, command=command))


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_operation_succeeds_through_the_child_lookup(operation):
    body = stream_events() if operation == "generate" else b'{"input_tokens": 9}'
    net = FakeNetwork(VirtualClock(), http_bytes(body, "text/event-stream" if operation == "generate"
                                                 else "application/json"))
    p = child_provider(operation, scripted_child("print('[\"192.0.2.7\"]')"), net, 5.0)
    run_operation(p, operation, timeout_s=5.0)
    assert p.calls[-1].outcome == "ok" and net.hosts == [("192.0.2.7", 443)]


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_a_stalled_child_lookup_ends_the_operation_at_its_deadline(operation, tmp_path):
    command, pid_file = stalling_child(tmp_path)
    net = FakeNetwork(VirtualClock(), b"")
    p = child_provider(operation, command, net, 0.5)
    run_operation(p, operation, timeout_s=0.5)
    record = p.calls[-1]
    assert record.failure_kind is K.DEADLINE and record.duration_s <= 0.5 + CLEANUP_ALLOWANCE_S
    assert net.hosts == []
    assert_reaped(pid_file)


@needs_sdk
@pytest.mark.parametrize("operation", ["generate", "count"])
def test_interrupting_a_child_lookup_reaps_the_child(operation, tmp_path):
    command, pid_file = stalling_child(tmp_path)
    net = FakeNetwork(VirtualClock(), b"")
    p = child_provider(operation, command, net, 5.0)

    def interrupt(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGALRM, interrupt)
    try:
        signal.setitimer(signal.ITIMER_REAL, 0.4)
        with pytest.raises(KeyboardInterrupt):
            run_operation(p, operation, timeout_s=5.0)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    assert p.calls[-1].outcome == "interrupted" and net.hosts == []
    assert_reaped(pid_file)


# I3: each operation's client and transport are closed on every path.

class TrackedTransport(httpx2.MockTransport if sdk else object):
    def __init__(self, handler):
        super().__init__(handler)
        self.close_calls = 0

    def close(self):
        self.close_calls += 1
        super().close()


def _interrupting(request):
    class Interrupting(httpx2.SyncByteStream):
        def __iter__(self):
            yield stream_events()[:200]
            raise KeyboardInterrupt
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, stream=Interrupting())


CLOSE_CASES = {
    "generate-ok": (lambda r: sse_response(), "generate", "ok"),
    "count-ok": (lambda r: httpx2.Response(200, json={"input_tokens": 5}), "count", "ok"),
    "http-429": (lambda r: httpx2.Response(429, json=_error_body("rate_limit_error")), "generate", "rate_limited"),
    "count-429": (lambda r: httpx2.Response(429, json=_error_body("rate_limit_error")), "count", "rate_limited"),
    "refusal": (lambda r: sse_response(stop="refusal", refusal_category="cyber"), "generate", "refusal"),
    "malformed": (lambda r: sse_response(body=b"event: message_start\ndata: {not json\n\n"), "generate",
                  "malformed"),
    "body-too-large": (_raw(_comment_padded(CAP + 1)) if sdk else None, "generate", "body_too_large"),
    "interrupted": (_interrupting, "generate", "interrupted"),
}


@needs_sdk
@pytest.mark.parametrize("case", list(CLOSE_CASES))
def test_owned_transport_is_closed_exactly_once(case):
    handler, operation, outcome = CLOSE_CASES[case]
    transport = TrackedTransport(handler)
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport)
    if outcome == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            p.generate(initial_request())
    elif operation == "count":
        p.count_input_tokens(initial_request())
    else:
        p.generate(initial_request())
    assert p.calls[-1].outcome == outcome and transport.close_calls == 1


@needs_sdk
def test_deadline_failure_closes_the_transport():
    body = Trickle(stream_events())
    transport = TrackedTransport(lambda r: httpx2.Response(200, headers={"content-type": "text/event-stream"},
                                                           stream=body))
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport, monotonic=Clock(1.0))
    p.generate(initial_request())
    assert p.calls[-1].failure_kind is K.DEADLINE and transport.close_calls == 1


@needs_sdk
def test_client_construction_failure_closes_what_was_built(monkeypatch):
    transport = TrackedTransport(lambda r: sse_response())

    def broken(*args, **kwargs):
        raise RuntimeError("construction failed")

    monkeypatch.setattr(sdk, "Anthropic", broken)
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport)
    with pytest.raises(RuntimeError):
        p.generate(initial_request())
    assert transport.close_calls == 1 and p.calls[-1].outcome == "interrupted"


@needs_sdk
def test_cleanup_failure_does_not_mask_the_result():
    class FailingClose(TrackedTransport):
        def close(self):
            super().close()
            raise OSError("close failed")

    transport = FailingClose(lambda r: sse_response())
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport)
    assert p.generate(initial_request()).status is m.ResponseStatus.OK and transport.close_calls == 1


# I4: malformed or out-of-order SDK streams are normalized, never interruptions.

def _mutated_events(mutate):
    packets = []
    for packet in stream_events().split(b"\n\n"):
        if packet:
            packets.append(json.loads(next(line[6:] for line in packet.split(b"\n") if line.startswith(b"data: "))))
    return _sse(mutate(packets))


MALFORMED_STREAMS = {
    "delta-index-999": lambda ps: [dict(p, index=999) if p["type"] == "content_block_delta" else p for p in ps],
    "delta-before-block-start": lambda ps: [p for p in ps if p["type"] != "content_block_start"],
    "stop-index-999": lambda ps: [dict(p, index=999) if p["type"] == "content_block_stop" else p for p in ps],
    "no-message-start": lambda ps: ps[1:],
    "message-start-without-message": lambda ps: [{"type": "message_start"}] + ps[1:],
    "string-index": lambda ps: [dict(p, index="a") if p["type"] == "content_block_delta" else p for p in ps],
    "null-delta": lambda ps: [dict(p, delta=None) if p["type"] == "content_block_delta" else p for p in ps],
}


@needs_sdk
@pytest.mark.parametrize("case", list(MALFORMED_STREAMS))
def test_malformed_sdk_streams_are_normalized(case):
    transport = TrackedTransport(Server(sse_response(body=_mutated_events(MALFORMED_STREAMS[case]))))
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport)
    response = p.generate(initial_request())
    call = p.calls[-1]
    assert response.status is m.ResponseStatus.ERROR and response.error.code is m.ProviderErrorCode.INTERNAL_ERROR
    assert (call.failure_kind, call.sdk_calls, transport.close_calls) == (K.MALFORMED, 1, 1)
    assert "999" not in response.error.message and "list index" not in response.error.message


@needs_sdk
def test_adapter_bugs_are_not_hidden_as_malformed_responses(monkeypatch):
    """The decoder boundary wraps SDK calls only: an exception from the adapter's
    own code still propagates (and is recorded as an interruption)."""
    def broken(self, request, *, with_max_tokens):
        raise TypeError("adapter bug")

    monkeypatch.setattr(provider.AnthropicProvider, "_payload", broken)
    transport = TrackedTransport(lambda r: sse_response())
    p = provider.AnthropicProvider(limits=ex.LIMITS, environ=ENV, transport=transport)
    with pytest.raises(TypeError):
        p.generate(initial_request())
    with pytest.raises(TypeError):
        p.count_input_tokens(initial_request())
    assert [c.outcome for c in p.calls] == ["interrupted", "interrupted"] and transport.close_calls == 2


@needs_sdk
@pytest.mark.parametrize("layout", ["other-pool", "no-backend-attribute"])
def test_unexpected_transport_layout_is_refused_before_any_network_access(layout, monkeypatch):
    """The deadline cap relies on httpx2 2.16.2's private pool layout; any other
    layout is refused as an unavailable SDK, before a socket is touched."""
    real = httpx2.HTTPTransport

    class Changed(real):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if layout == "other-pool":
                self._pool = object()
            else:
                del self._pool._network_backend

    monkeypatch.setattr(httpx2, "HTTPTransport", Changed)
    p = make(None)  # production path: a NetworkAttempted here would mean the refusal came too late
    response = p.generate(initial_request())
    assert response.status is m.ResponseStatus.ERROR
    assert (p.calls[-1].failure_kind, p.calls[-1].sdk_calls) == (K.SDK_UNAVAILABLE, 0)
    assert p.count_input_tokens(initial_request()).failure_kind is K.SDK_UNAVAILABLE

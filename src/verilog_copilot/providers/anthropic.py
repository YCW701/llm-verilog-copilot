"""Live Anthropic Claude Messages API adapter (live demo L2a).

Implements both provider operations for the selected live profile (DECISIONS
C16/C19; live contract in ``live_models``): ``generate`` for the initial M2
``GenerationRequest`` and ``generate_repair`` for an M3 ``RepairRequest``. Both
return a normalized M2 ``GenerationResponse`` and never raise for provider-side
problems, matching the other adapters. ``count_input_tokens`` is the separate
input-token preflight; this adapter does not enforce the token cap itself; the
caller counts first (L1 ``PreflightState``).

Boundaries and rules:

* The official ``anthropic`` SDK is an optional dependency (extra ``live``),
  imported only inside this module and only when a call is made. Offline
  mock/replay code never imports it.
* Credentials come only from the backend environment variable
  ``ANTHROPIC_API_KEY``. Without it no client is constructed, so the SDK's other
  credential sources (auth tokens, saved profiles, workload identity) are never
  consulted. The key is passed explicitly, the base URL is pinned, and no key,
  header or raw exception text is ever written into a response or call record.
* Zero SDK retries (``max_retries=0``): each operation is at most one HTTP
  request. Requests carry exactly the C19 profile: model ``claude-opus-5-5``,
  ``output_config.effort`` ``high`` and ``max_tokens`` from the request
  settings. No thinking configuration, sampling control, fallback, service tier,
  speed or tools are sent. A refusal is a recorded failure, never a fallback to
  another model (DECISIONS L2 block), and a response served by any other model
  is rejected.
* Size: every response body (stream, token count or error) passes a transport
  wrapper that stops reading once ``limits.max_transport_bytes`` raw bytes have
  arrived, before the SDK parses them. Bodies are requested and accepted only
  uncompressed, so the raw count is also the size the parser sees. The streamed
  content and the response text have their own, smaller checks.
* Time: one overall deadline per operation (the caller's ``timeout_s`` capped by
  the live limit; ``limits.token_count_timeout_s`` for a count). In production
  every network wait (connect, TLS, each write and each read) is capped by the
  time left and none starts after the deadline, so the operation ends within
  its budget plus processing time and a bounded cleanup allowance (DECISIONS
  LD-P13). That includes host-name resolution, which runs in a short-lived
  child process that is killed and reaped when its time is up or the caller
  is interrupted, and each attempt on a resolved address, which gets only the
  time left (none is started after the deadline). Phase timeouts are also
  computed from the time left when each phase starts, and the deadline is
  checked on every received chunk.
* Each operation owns a fresh client and transport and closes them on every
  path, including failures and interruption.
* Redirects are not followed. Only ``text`` blocks form the response text;
  thinking blocks are ignored. Usage is the provider's report, or None when
  unavailable.

Fine-grained failure kinds do not fit the adopted M2 ``ProviderErrorCode`` enum,
which this slice leaves unchanged. Each operation therefore also appends a typed
``LiveCallRecord`` to ``calls``, for the L2b generate-only path to persist.
"""

from __future__ import annotations

import ipaddress
import json
import math
import os
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Mapping

from verilog_copilot import live_models as L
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
    Usage,
    check_request,
    is_safe_id,
    new_id,
    sha256_bytes,
)
from verilog_copilot.providers.base import bounded_message, error_response
from verilog_copilot.repair_models import RepairRequest, check_repair_request

ADAPTER_ID = "anthropic-messages"
ADAPTER_VERSION = "1"
# The only endpoint the adapter talks to; ANTHROPIC_BASE_URL in the environment is ignored.
API_BASE_URL = "https://api.anthropic.com"
# The only (host, port) the production socket layer connects to.
_API_ENDPOINT = ("api.anthropic.com", 443)
# The SDK release this adapter was tested against (pyproject extra ``live``).
TESTED_SDK_VERSION = "2.13.0"
# Per-phase maxima. Each actual wait is the smaller of its phase maximum and the
# time left before the operation's overall deadline.
CONNECT_TIMEOUT_S = 10.0
READ_IDLE_TIMEOUT_S = 30.0
WRITE_TIMEOUT_S = 30.0
POOL_TIMEOUT_S = 10.0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LiveFailureKind(str, Enum):
    """Why a live operation did not produce a usable result."""

    MISSING_CREDENTIALS = "missing_credentials"
    SDK_UNAVAILABLE = "sdk_unavailable"
    INVALID_REQUEST = "invalid_request"
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    BILLING = "billing"
    NOT_FOUND = "not_found"
    BAD_REQUEST = "bad_request"
    RATE_LIMITED = "rate_limited"
    OVERLOADED = "overloaded"
    SERVER_ERROR = "server_error"
    API_ERROR = "api_error"
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    DEADLINE = "deadline"
    REFUSAL = "refusal"
    MODEL_MISMATCH = "model_mismatch"
    NO_TEXT = "no_text"
    RESPONSE_TOO_LARGE = "response_too_large"
    STREAM_TOO_LARGE = "stream_too_large"
    BODY_TOO_LARGE = "body_too_large"
    UNEXPECTED_STOP = "unexpected_stop"
    MALFORMED = "malformed"


# Service-side conditions that may clear on their own. They are still never
# retried here (zero retries); the kind only informs the caller and the record.
TRANSIENT_FAILURES = frozenset({
    LiveFailureKind.RATE_LIMITED, LiveFailureKind.OVERLOADED, LiveFailureKind.SERVER_ERROR,
    LiveFailureKind.CONNECTION, LiveFailureKind.TIMEOUT, LiveFailureKind.DEADLINE,
})
_HTTP_KINDS = {400: LiveFailureKind.BAD_REQUEST, 401: LiveFailureKind.AUTHENTICATION,
               402: LiveFailureKind.BILLING, 403: LiveFailureKind.PERMISSION, 404: LiveFailureKind.NOT_FOUND,
               413: LiveFailureKind.BAD_REQUEST, 422: LiveFailureKind.BAD_REQUEST,
               429: LiveFailureKind.RATE_LIMITED, 529: LiveFailureKind.OVERLOADED}
# The service's documented error-type tokens. A failure delivered inside an open
# stream arrives with HTTP 200, so its body type decides the kind.
_ERROR_TYPE_KINDS = {"invalid_request_error": LiveFailureKind.BAD_REQUEST,
                     "authentication_error": LiveFailureKind.AUTHENTICATION,
                     "billing_error": LiveFailureKind.BILLING, "permission_error": LiveFailureKind.PERMISSION,
                     "not_found_error": LiveFailureKind.NOT_FOUND, "request_too_large": LiveFailureKind.BAD_REQUEST,
                     "rate_limit_error": LiveFailureKind.RATE_LIMITED, "api_error": LiveFailureKind.SERVER_ERROR,
                     "overloaded_error": LiveFailureKind.OVERLOADED, "timeout_error": LiveFailureKind.TIMEOUT}


def error_code_for(kind: LiveFailureKind) -> ProviderErrorCode:
    """The adopted M2 error code that carries a failure kind."""
    if kind in TRANSIENT_FAILURES:
        return ProviderErrorCode.SERVICE_UNAVAILABLE
    if kind in (LiveFailureKind.RESPONSE_TOO_LARGE, LiveFailureKind.STREAM_TOO_LARGE,
                LiveFailureKind.BODY_TOO_LARGE):
        return ProviderErrorCode.RESPONSE_TOO_LARGE
    return ProviderErrorCode.INTERNAL_ERROR


def http_failure_kind(status: int) -> LiveFailureKind:
    if status in _HTTP_KINDS:
        return _HTTP_KINDS[status]
    if status >= 500:
        return LiveFailureKind.SERVER_ERROR
    return LiveFailureKind.API_ERROR


@dataclass(frozen=True)
class LiveCallRecord:
    """Private evidence of one adapter operation (never sent to the provider).

    ``sdk_calls`` is the number of SDK requests started (0 or 1); with
    ``max_retries=0`` each is exactly one HTTP request. ``streamed_delta_bytes``
    is the UTF-8 size of the streamed content deltas (text, thinking, signature)
    the adapter consumed; ``transport_bytes`` is the raw response bytes received
    through the transport. ``http_status`` is None for a failure delivered inside
    an open stream (HTTP 200); ``service_error_type`` then carries the service's
    error-type token."""

    operation: str
    request_id: str
    sdk_calls: int
    outcome: str
    failure_kind: LiveFailureKind | None
    http_status: int | None
    provider_message_id: str | None
    stop_reason: str | None
    refusal_category: str | None
    served_model: str | None
    streamed_delta_bytes: int
    transport_bytes: int
    service_error_type: str | None
    input_tokens: int | None
    output_tokens: int | None
    duration_s: float


@dataclass(frozen=True)
class TokenCountResult:
    """The input-token preflight of one request. ``input_tokens`` is None when
    the count failed (L1 ``PreflightState.COUNT_FAILED``)."""

    request_id: str
    input_tokens: int | None
    failure_kind: LiveFailureKind | None
    message: str


class _Failure(Exception):
    """A classified failure inside one operation (never escapes the adapter)."""

    def __init__(self, kind: LiveFailureKind, message: str, *, http_status: int | None = None,
                 refusal_category: str | None = None, served_model: str | None = None,
                 service_error_type: str | None = None) -> None:
        super().__init__(message)
        self.kind, self.message, self.http_status = kind, message, http_status
        self.refusal_category, self.served_model = refusal_category, served_model
        self.service_error_type = service_error_type


def _transport_errors() -> type[BaseException]:
    """httpx2's transport error base class (available whenever the SDK is)."""
    import httpx2
    return httpx2.TransportError


# Exceptions the SDK's stream and response decoding raise for malformed or
# out-of-order provider data (observed with 2.13.0: JSONDecodeError and other
# ValueErrors, AssertionError, IndexError, AttributeError, TypeError). They are
# caught only around SDK calls, never around the adapter's own code.
_DECODER_ERRORS = (ValueError, AssertionError, LookupError, AttributeError, TypeError)
# The smallest wait handed to a socket: a zero timeout would make it non-blocking.
_MIN_WAIT_S = 0.001


def _new_state(deadline: float) -> dict[str, Any]:
    """Per-operation evidence shared by the transport layers and the adapter.
    ``fault`` holds a failure a transport layer detected itself, which takes
    precedence over however the SDK reports the exception it raised."""
    return {"bytes": 0, "delta": 0, "expired": False, "fault": None, "deadline": deadline}


def _transport_failure(exc: BaseException, state: dict[str, Any], budget: float,
                       monotonic: Callable[[], float]) -> _Failure:
    import httpx2
    if state["fault"] is not None:
        return state["fault"]
    timed_out = isinstance(exc, httpx2.TimeoutException)
    if state["expired"] or (timed_out and monotonic() >= state["deadline"]):
        return _Failure(LiveFailureKind.DEADLINE, f"the call did not finish within {budget:g} s")
    if timed_out:
        return _Failure(LiveFailureKind.TIMEOUT, "the Messages API request timed out")
    return _Failure(LiveFailureKind.CONNECTION, "the connection to the Messages API failed")


def _quiet_close(close: Callable[[], Any]) -> None:
    """Release a resource without masking the primary outcome. Only ordinary
    exceptions are suppressed; cancellation still propagates."""
    try:
        close()
    except Exception:  # noqa: BLE001 - cleanup must not replace the result or the original error
        pass


# Host-name resolution. The operating system resolver has no timeout and cannot
# be interrupted inside this process, so it runs in a short-lived child process
# started through the package's bounded process runner (``tools.process``): the
# child gets only the host and port, a minimal environment built from scratch
# (never the credential), a wall-clock timeout and bounded output, and on every
# exit path (completion, timeout or an interruption such as KeyboardInterrupt)
# its process group is killed and the child reaped before control returns.
_RESOLVER_SCRIPT = """\
import json, socket, sys
try:
    found = socket.getaddrinfo(sys.argv[1], int(sys.argv[2]), 0, socket.SOCK_STREAM)
except (OSError, UnicodeError, ValueError):
    sys.exit(3)
addresses = []
for family, _type, _proto, _name, address in found:
    if family in (socket.AF_INET, socket.AF_INET6) and address[0] not in addresses:
        addresses.append(address[0])
sys.stdout.write(json.dumps(addresses[:8]))
"""
_MAX_ADDRESSES = 8
_RESOLVER_OUTPUT_BYTES = 4096


def _resolver_command() -> list[str]:
    """The child's command line; the host and port are appended as arguments.
    ``-I -S``: no user site, no ``site`` import and no ``PYTHON*`` variables."""
    return [sys.executable, "-I", "-S", "-c", _RESOLVER_SCRIPT]


def resolve_in_child(host: str, port: int, timeout_s: float, *, command: list[str] | None = None) -> list[str]:
    """Resolve ``host`` to at most eight numeric IP addresses within ``timeout_s``
    seconds of waiting. Raises ``TimeoutError`` when the child did not finish in
    time and ``OSError`` for any other failure (spawn error, unresolvable name,
    oversized or malformed output). ``command`` replaces the child's command
    line (tests only)."""
    from verilog_copilot.tools.process import minimal_env, run_process
    argv = list(command if command is not None else _resolver_command()) + [host, str(port)]
    with tempfile.TemporaryDirectory(prefix="vc-resolve-") as tmp:
        out, err = Path(tmp) / "out", Path(tmp) / "err"
        result = run_process(argv, cwd=Path(tmp), timeout_s=max(timeout_s, _MIN_WAIT_S), stdout_path=out,
                             stderr_path=err, max_log_bytes=_RESOLVER_OUTPUT_BYTES, env=minimal_env())
        if result.timed_out:
            raise TimeoutError("name resolution did not finish in time")
        if result.spawn_error or result.exit_code != 0 or result.stdout_truncated or result.capture_errors:
            raise OSError("name resolution failed")
        data = out.read_bytes()
    try:
        addresses = json.loads(data)
        if not isinstance(addresses, list) or not 0 < len(addresses) <= _MAX_ADDRESSES:
            raise ValueError
        for address in addresses:
            if not isinstance(address, str):
                raise ValueError
            ipaddress.ip_address(address)
    except ValueError:
        raise OSError("name resolution returned malformed output") from None
    return addresses


def _deadline_transport(httpx2: Any, inner: Any, deadline: float, monotonic: Callable[[], float],
                        state: dict[str, Any], max_body_bytes: int) -> Any:
    """Wrap an httpx2 transport (the last layer before the SDK parses anything).

    * Requests an uncompressed body and refuses any other content encoding, so
      the raw byte count is the size the SDK will decode.
    * Stops reading a body once more than ``max_body_bytes`` have arrived; the
      chunk that crosses the bound is never passed on.
    * Refuses to send after the deadline, computes each phase timeout from the
      time left when httpcore reads it, and checks the deadline on every chunk.
    A detected problem is stored in ``state["fault"]`` (or ``state["expired"]``)
    and raised as an httpx2 transport error, which the SDK may wrap."""

    class _Remaining(dict):
        """Phase timeouts that shrink to the time left when they are read."""

        def _cap(self, value: Any) -> float:
            left = max(deadline - monotonic(), _MIN_WAIT_S)
            return left if value is None else min(float(value), left)

        def get(self, key: Any, default: Any = None) -> Any:
            return self._cap(super().get(key, default)) if key in ("connect", "read", "write", "pool") \
                else super().get(key, default)

        def __getitem__(self, key: Any) -> Any:
            value = super().__getitem__(key)
            return self._cap(value) if key in ("connect", "read", "write", "pool") else value

    class _Stream(httpx2.SyncByteStream):
        def __init__(self, stream: Any) -> None:
            self._stream = stream

        def __iter__(self):
            for chunk in self._stream:
                state["bytes"] += len(chunk)
                if state["bytes"] > max_body_bytes:
                    state["fault"] = _Failure(LiveFailureKind.BODY_TOO_LARGE,
                                              f"the response body exceeded {max_body_bytes} bytes")
                    raise httpx2.ReadError("the response body exceeded the transport bound")
                if monotonic() > deadline:
                    state["expired"] = True
                    raise httpx2.ReadTimeout("the overall deadline passed while receiving")
                yield chunk

        def close(self) -> None:
            close = getattr(self._stream, "close", None)
            if close is not None:
                close()

    class _Transport(httpx2.BaseTransport):
        def handle_request(self, request: Any) -> Any:
            if monotonic() > deadline:
                state["expired"] = True
                raise httpx2.ConnectTimeout("the overall deadline passed before sending", request=request)
            request.headers["Accept-Encoding"] = "identity"
            request.extensions["timeout"] = _Remaining(request.extensions.get("timeout") or {})
            response = inner.handle_request(request)
            encoding = response.headers.get("content-encoding", "identity").strip().lower()
            if encoding not in ("", "identity"):
                _quiet_close(response.close)
                state["fault"] = _Failure(LiveFailureKind.MALFORMED,
                                          "the response used a content encoding that was not requested")
                raise httpx2.RemoteProtocolError("unrequested content encoding", request=request)
            response.stream = _Stream(response.stream)
            return response

        def close(self) -> None:
            inner.close()

    return _Transport()


def _deadline_network(httpcore2: Any, inner: Any, deadline: float, monotonic: Callable[[], float],
                      state: dict[str, Any], resolve: Callable[[str, int, float], list[str]]) -> Any:
    """Wrap an httpcore2 network backend so that every network wait is capped
    by the time left before the deadline and no wait starts after it. A wait
    that ends because of that cap marks the deadline as expired.

    Connecting is done here rather than by the inner backend's resolver and
    address loop: the pinned host is resolved by ``resolve`` within the time
    left, then each resolved address is tried in turn (as
    ``socket.create_connection`` would), each attempt with the time left when
    it starts. The inner backend only ever receives a numeric address, which
    needs no name lookup."""

    def wait(timeout: float | None, error: type[Exception]) -> tuple[float, bool]:
        left = deadline - monotonic()
        if left <= 0:
            state["expired"] = True
            raise error("the overall deadline passed")
        capped = timeout is None or left < timeout
        return (left if capped else timeout), capped

    def bounded(operation: Callable[[float], Any], timeout: float | None, error: type[Exception]) -> Any:
        allowed, capped = wait(timeout, error)
        try:
            return operation(allowed)
        except httpcore2.TimeoutException:
            if capped:
                state["expired"] = True
            raise

    class _NetStream(httpcore2.NetworkStream):
        def __init__(self, stream: Any) -> None:
            self._stream = stream

        def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
            return bounded(lambda t: self._stream.read(max_bytes, t), timeout, httpcore2.ReadTimeout)

        def write(self, buffer: bytes, timeout: float | None = None) -> None:
            bounded(lambda t: self._stream.write(buffer, t), timeout, httpcore2.WriteTimeout)

        def close(self) -> None:
            self._stream.close()

        def start_tls(self, ssl_context: Any, server_hostname: str | None = None,
                      timeout: float | None = None) -> Any:
            return _NetStream(bounded(lambda t: self._stream.start_tls(ssl_context, server_hostname, t), timeout,
                                      httpcore2.ConnectTimeout))

        def get_extra_info(self, info: str) -> Any:
            return self._stream.get_extra_info(info)

    class _Network(httpcore2.NetworkBackend):
        def connect_tcp(self, host: str, port: int, timeout: float | None = None, local_address: str | None = None,
                        socket_options: Any = None) -> Any:
            if (host, port) != _API_ENDPOINT:
                raise httpcore2.ConnectError("the live adapter connects only to the pinned Messages API endpoint")
            allowed, capped = wait(timeout, httpcore2.ConnectTimeout)
            try:
                addresses = resolve(host, port, allowed)
            except TimeoutError:
                if capped:
                    state["expired"] = True
                raise httpcore2.ConnectTimeout("name resolution timed out") from None
            except OSError:
                raise httpcore2.ConnectError("name resolution failed") from None
            failure: Exception = httpcore2.ConnectError("name resolution returned no address")
            for address in addresses:
                try:  # ``bounded`` refuses to start an attempt once the deadline has passed
                    return _NetStream(bounded(
                        lambda t: inner.connect_tcp(address, port, t, local_address, socket_options),
                        timeout, httpcore2.ConnectTimeout))
                except httpcore2.ConnectTimeout as exc:
                    if state["expired"]:
                        raise
                    failure = exc  # this address timed out within its own allowance: try the next
                except httpcore2.ConnectError as exc:
                    failure = exc  # refused or unreachable: try the next
            raise failure

        def connect_unix_socket(self, path: str, timeout: float | None = None, socket_options: Any = None) -> Any:
            raise httpcore2.ConnectError("unix sockets are not used by the live adapter")

        def sleep(self, seconds: float) -> None:
            inner.sleep(seconds)

    return _Network()


def _label(value: object) -> str | None:
    """A provider-supplied identifier kept only if it is a bounded safe token."""
    return value if isinstance(value, str) and is_safe_id(value) else None


class AnthropicProvider:
    """Implements ``RepairProvider`` (and so ``Provider``) for the live profile."""

    def __init__(self, *, limits: L.LiveLimits = L.PROPOSED_LIVE_LIMITS,
                 environ: Mapping[str, str] | None = None, transport: Any = None, network_backend: Any = None,
                 resolver: Callable[[str, int, float], list[str]] | None = None,
                 clock: Callable[[], str] = _utc_now, monotonic: Callable[[], float] = time.monotonic,
                 id_factory: Callable[[str], str] = new_id) -> None:
        problems = L.check_live_limits(limits)
        if problems:
            raise ValueError("invalid live limits: " + "; ".join(problems))
        if transport is not None and (network_backend is not None or resolver is not None):
            raise ValueError("pass either transport or network_backend/resolver, not both")
        self._limits = limits
        # Read at call time, so a key set or removed later is honoured; tests pass a dict.
        self._environ = os.environ if environ is None else environ
        # Offline test seams, both None in production. ``transport`` replaces the
        # whole httpx2 transport; ``network_backend`` keeps the production
        # transport and replaces only the socket layer beneath the deadline cap;
        # ``resolver`` replaces the child-process name lookup (``resolve_in_child``).
        # An injected transport is treated as owned by each operation and closed
        # when the operation ends (the production transport is built per call).
        self._transport, self._network_backend, self._resolver = transport, network_backend, resolver
        self._clock, self._monotonic, self._new_id = clock, monotonic, id_factory
        self._caps = ProviderCapabilities(ADAPTER_ID, ADAPTER_VERSION, ProviderKind.LIVE, L.LIVE_SETTING_NAMES,
                                          limits.max_response_bytes, ProvenancePolicy.MODEL_OUTPUT)
        self.calls: list[LiveCallRecord] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return self._caps

    # --- operations -------------------------------------------------------------------------------

    def generate(self, request: GenerationRequest, *, timeout_s: float | None = None) -> GenerationResponse:
        """Attempt 0, from the unchanged M2 request."""
        if not isinstance(request, GenerationRequest):
            raise TypeError(f"expected GenerationRequest, got {type(request).__name__}")
        return self._infer("generate", request, check_request(request), timeout_s)

    def generate_repair(self, request: RepairRequest, *, timeout_s: float | None = None) -> GenerationResponse:
        """Attempts 1 and later, from an M3 repair request."""
        if not isinstance(request, RepairRequest):
            raise TypeError(f"expected RepairRequest, got {type(request).__name__}")
        return self._infer("generate_repair", request, check_repair_request(request), timeout_s)

    def count_input_tokens(self, request: GenerationRequest | RepairRequest) -> TokenCountResult:
        """Count the request's input tokens with the same model, message and
        effort that inference would send. One SDK call, zero retries."""
        if isinstance(request, GenerationRequest):
            problems = check_request(request)
        elif isinstance(request, RepairRequest):
            problems = check_repair_request(request)
        else:
            raise TypeError(f"expected GenerationRequest or RepairRequest, got {type(request).__name__}")
        started, sdk_calls = self._monotonic(), 0
        budget = self._limits.token_count_timeout_s
        state = _new_state(started + budget)
        try:
            try:
                self._validate(request, problems)
                sdk, client = self._client(state)
                try:
                    payload, timeout = self._payload(request, with_max_tokens=False), self._timeout(sdk, budget)
                    sdk_calls = 1
                    result = self._sdk_step(sdk, state, budget, "the token count response",
                                            lambda: client.messages.count_tokens(**payload, timeout=timeout))
                finally:
                    _quiet_close(client.close)
                tokens = getattr(result, "input_tokens", None)
                if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens < 0:
                    raise _Failure(LiveFailureKind.MALFORMED, "token count response had no valid input_tokens")
            except _Failure as failure:
                self._record("count_tokens", request, sdk_calls, failure, started, state=state)
                return TokenCountResult(request.request_id, None, failure.kind, bounded_message(failure.message))
        except BaseException:
            self.calls.append(self._call_record("count_tokens", request, sdk_calls, "interrupted", None, started,
                                                state=state))
            raise
        self._record("count_tokens", request, sdk_calls, None, started, state=state, input_tokens=tokens)
        return TokenCountResult(request.request_id, tokens, None, "")

    # --- inference --------------------------------------------------------------------------------

    def _infer(self, operation: str, request: GenerationRequest | RepairRequest, problems: list[str],
               timeout_s: float | None) -> GenerationResponse:
        started, response_id = self._monotonic(), self._new_id("rsp")
        sdk_calls, state = 0, _new_state(started)
        try:
            try:
                self._validate(request, problems)
                budget = self._budget(timeout_s)
                state["deadline"] = started + budget
                sdk, client = self._client(state)
                try:
                    sdk_calls = 1
                    final, text = self._stream(sdk, client, request, budget, state)
                finally:
                    _quiet_close(client.close)
                response = self._response(request, response_id, final, text, started)
            except _Failure as failure:
                self._record(operation, request, sdk_calls, failure, started, state=state)
                return error_response(request, self._caps, ProviderError(error_code_for(failure.kind),
                                                                         bounded_message(failure.message)),
                                      response_id=response_id, latency_s=self._elapsed(started),
                                      created_at=self._clock())
        except BaseException:
            # Cancellation (KeyboardInterrupt, SystemExit) and programming errors are
            # not provider outcomes: record that the call ended, then let them propagate.
            self.calls.append(self._call_record(operation, request, sdk_calls, "interrupted", None, started,
                                                state=state))
            raise
        usage = response.usage
        self._record(operation, request, sdk_calls, None, started, state=state,
                     message_id=response.provider_request_id, stop_reason=final.stop_reason,
                     served_model=final.model, input_tokens=usage.input_tokens if usage else None,
                     output_tokens=usage.output_tokens if usage else None)
        return response

    def _sdk_step(self, sdk: Any, state: dict[str, Any], budget: float, what: str, call: Callable[[], Any]) -> Any:
        """Run one SDK call and classify what it raises. Only SDK calls run here,
        so a decoder exception means malformed provider data, never an adapter
        bug. The exception text is never kept."""
        try:
            return call()
        except sdk.AnthropicError as exc:
            raise self._sdk_failure(sdk, exc, state, budget) from None
        except _transport_errors() as exc:
            # The SDK does not wrap transport errors raised while a body is read.
            raise _transport_failure(exc, state, budget, self._monotonic) from None
        except _DECODER_ERRORS as exc:
            raise _Failure(LiveFailureKind.MALFORMED, f"{what} was malformed ({type(exc).__name__})") from None

    def _stream(self, sdk: Any, client: Any, request: GenerationRequest | RepairRequest, budget: float,
                observed: dict[str, Any]) -> tuple[Any, str]:
        """Consume one streamed response under the byte and time bounds."""
        what, end = "the response stream", object()
        payload, timeout = self._payload(request, with_max_tokens=True), self._timeout(sdk, budget)
        manager = self._sdk_step(sdk, observed, budget, what,
                                 lambda: client.messages.stream(**payload, timeout=timeout))
        stream = self._sdk_step(sdk, observed, budget, what, manager.__enter__)  # sends the request
        try:
            events = self._sdk_step(sdk, observed, budget, what, lambda: iter(stream))
            text_bytes = 0
            while (event := self._sdk_step(sdk, observed, budget, what, lambda: next(events, end))) is not end:
                if self._monotonic() > observed["deadline"]:
                    raise _Failure(LiveFailureKind.DEADLINE, f"the response did not finish within {budget:g} s")
                if getattr(event, "type", None) != "content_block_delta":
                    continue
                delta = event.delta
                size = sum(len(value.encode("utf-8")) for name in ("text", "thinking", "signature", "partial_json")
                           if isinstance(value := getattr(delta, name, None), str))
                observed["delta"] += size
                if getattr(delta, "type", None) == "text_delta" and isinstance(delta.text, str):
                    text_bytes += len(delta.text.encode("utf-8"))
                if text_bytes > request.max_response_bytes:
                    raise _Failure(LiveFailureKind.RESPONSE_TOO_LARGE,
                                   f"response text exceeded {request.max_response_bytes} bytes")
                if observed["delta"] > self._limits.max_transport_bytes:
                    raise _Failure(LiveFailureKind.STREAM_TOO_LARGE,
                                   f"streamed content exceeded {self._limits.max_transport_bytes} bytes")
            final = self._sdk_step(sdk, observed, budget, what, stream.get_final_message)
        finally:
            _quiet_close(lambda: manager.__exit__(None, None, None))  # closes the response
        text_blocks = [block.text for block in (getattr(final, "content", None) or [])
                       if getattr(block, "type", None) == "text" and isinstance(getattr(block, "text", None), str)]
        return final, "".join(text_blocks)

    def _response(self, request: GenerationRequest | RepairRequest, response_id: str, final: Any, text: str,
                  started: float) -> GenerationResponse:
        """Map a completed stream to a response, or raise a classified failure."""
        served = getattr(final, "model", None)
        stop = getattr(final, "stop_reason", None)
        if served != L.LIVE_MODEL:
            raise _Failure(LiveFailureKind.MODEL_MISMATCH,
                           f"the response was served by a different model, not {L.LIVE_MODEL}",
                           served_model=_label(served))
        if stop == "refusal":
            details = getattr(final, "stop_details", None)
            category = _label(getattr(details, "category", None))
            raise _Failure(LiveFailureKind.REFUSAL,
                           f"the model declined the request (refusal, category {category or 'none'})",
                           refusal_category=category)
        if stop == "max_tokens":
            finish = FinishReason.LENGTH  # truncated: recorded, never treated as complete
        elif stop == "end_turn":
            finish = FinishReason.STOP
            if not text:
                raise _Failure(LiveFailureKind.NO_TEXT, "the response contained no text content")
        else:
            raise _Failure(LiveFailureKind.UNEXPECTED_STOP,
                           f"unexpected stop reason {_label(stop) or 'none'} for a text-only request")
        encoded = text.encode("utf-8")
        if len(encoded) > request.max_response_bytes:
            raise _Failure(LiveFailureKind.RESPONSE_TOO_LARGE,
                           f"response text exceeded {request.max_response_bytes} bytes")
        response = GenerationResponse(
            response_id=response_id, request_id=request.request_id, adapter_id=ADAPTER_ID,
            adapter_version=ADAPTER_VERSION, provider_kind=ProviderKind.LIVE, model_label=L.LIVE_MODEL,
            status=ResponseStatus.OK, finish_reason=finish, raw_text=text, raw_sha256=sha256_bytes(encoded),
            raw_bytes=len(encoded), error=None, latency_s=self._elapsed(started),
            provider_request_id=_label(getattr(final, "id", None)), usage=self._usage(final), source=None,
            created_at=self._clock())
        problems = L.check_live_response(response, self._limits)
        if problems:
            raise _Failure(LiveFailureKind.MALFORMED, "the response failed live validation: " + "; ".join(problems))
        return response

    # --- helpers ----------------------------------------------------------------------------------

    def _validate(self, request: GenerationRequest | RepairRequest, problems: list[str]) -> None:
        problems = list(problems) + L.check_live_request_identity(
            request.model_label, request.settings, request.max_response_bytes, self._limits)
        if not problems and len(request.prompt_text.encode("utf-8")) > self._limits.max_prompt_bytes:
            problems.append("prompt_text exceeds limits.max_prompt_bytes")
        if problems:
            raise _Failure(LiveFailureKind.INVALID_REQUEST, "invalid live request: " + "; ".join(problems))

    def _budget(self, timeout_s: float | None) -> float:
        cap = self._limits.inference_timeout_s
        if timeout_s is None:
            return cap
        if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or not math.isfinite(timeout_s) \
                or timeout_s <= 0:
            raise _Failure(LiveFailureKind.INVALID_REQUEST, "timeout_s must be a positive finite number")
        return min(cap, float(timeout_s))

    def _client(self, state: dict[str, Any]) -> tuple[Any, Any]:
        """A fresh SDK client that owns its HTTP client and transport. The caller
        closes it; anything built before a construction failure is closed here."""
        key = self._environ.get(L.CREDENTIAL_ENV_VAR)
        if not isinstance(key, str) or not key:
            raise _Failure(LiveFailureKind.MISSING_CREDENTIALS,
                           f"{L.CREDENTIAL_ENV_VAR} is not set in the backend environment")
        try:
            import anthropic as sdk
        except ImportError:
            raise _Failure(LiveFailureKind.SDK_UNAVAILABLE,
                           "the optional Anthropic SDK is not installed (install the 'live' extra)") from None
        import httpx2
        inner = self._transport if self._transport is not None else self._network_transport(httpx2, state)
        owned = _deadline_transport(httpx2, inner, state["deadline"], self._monotonic, state,
                                    self._limits.max_transport_bytes)
        try:
            http_client = sdk.DefaultHttpxClient(transport=owned, follow_redirects=False)
            owned = http_client  # closing the HTTP client closes the transport chain
            client = sdk.Anthropic(api_key=key, base_url=API_BASE_URL, max_retries=0, open_telemetry=False,
                                   http_client=http_client)
        except BaseException:
            _quiet_close(owned.close)
            raise
        return sdk, client

    def _network_transport(self, httpx2: Any, state: dict[str, Any]) -> Any:
        """The production httpx2 transport with the deadline cap installed on its
        socket layer. httpx2 exposes no public hook for this, so the backend of
        its fresh, still unused connection pool is replaced; the tested httpx2
        release is pinned in the ``live`` extra and any other shape is refused."""
        import httpcore2
        transport = httpx2.HTTPTransport()
        pool = getattr(transport, "_pool", None)
        if type(pool) is not httpcore2.ConnectionPool or not hasattr(pool, "_network_backend"):
            _quiet_close(transport.close)
            raise _Failure(LiveFailureKind.SDK_UNAVAILABLE,
                           "the installed httpx2 release does not match the tested transport layout")
        base = self._network_backend if self._network_backend is not None else httpcore2.SyncBackend()
        resolve = self._resolver if self._resolver is not None else resolve_in_child
        pool._network_backend = _deadline_network(httpcore2, base, state["deadline"], self._monotonic, state, resolve)
        return transport

    @staticmethod
    def _timeout(sdk: Any, budget: float) -> Any:
        return sdk.Timeout(budget, connect=min(CONNECT_TIMEOUT_S, budget), read=min(READ_IDLE_TIMEOUT_S, budget),
                           write=min(WRITE_TIMEOUT_S, budget), pool=min(POOL_TIMEOUT_S, budget))

    def _payload(self, request: GenerationRequest | RepairRequest, *, with_max_tokens: bool) -> dict[str, Any]:
        """The complete request body, built only from the public provider view and
        the fixed profile. Nothing else (thinking, sampling, fallbacks, tools,
        service tier, speed, geography) is ever sent."""
        view = request.provider_view()
        settings = view["settings"]
        payload: dict[str, Any] = {
            "model": L.LIVE_MODEL,
            "messages": [{"role": "user", "content": view["prompt_text"]}],
            "output_config": {"effort": settings["effort"]},
        }
        if with_max_tokens:
            payload["max_tokens"] = settings["max_output_tokens"]
        return payload

    def _sdk_failure(self, sdk: Any, exc: BaseException, state: dict[str, Any], budget: float) -> _Failure:
        """Classify an SDK exception from its type and status only; the exception
        text (which may echo service or request content) is never kept. A fault
        the transport layer detected itself (size, encoding) comes first."""
        if state["fault"] is not None:
            return state["fault"]
        timed_out = isinstance(exc, sdk.APITimeoutError)
        if state["expired"] or (timed_out and self._monotonic() >= state["deadline"]):
            return _Failure(LiveFailureKind.DEADLINE, f"the call did not finish within {budget:g} s")
        if timed_out:
            return _Failure(LiveFailureKind.TIMEOUT, "the Messages API request timed out")
        if isinstance(exc, sdk.APIConnectionError):
            return _Failure(LiveFailureKind.CONNECTION, "could not connect to the Messages API")
        if isinstance(exc, sdk.APIStatusError):
            status = exc.status_code if isinstance(exc.status_code, int) else 0
            body = exc.body if isinstance(exc.body, dict) else {}
            error = body.get("error") if isinstance(body.get("error"), dict) else {}
            token = error.get("type") if isinstance(error.get("type"), str) else None
            kind = _ERROR_TYPE_KINDS.get(token) or http_failure_kind(status)
            token = token if token in _ERROR_TYPE_KINDS else None
            if status == 200:  # an error event inside an open stream
                return _Failure(kind, f"the Messages API stream reported an error ({kind.value})",
                                service_error_type=token)
            return _Failure(kind, f"the Messages API returned HTTP {status} ({kind.value})", http_status=status,
                            service_error_type=token)
        return _Failure(LiveFailureKind.MALFORMED, f"the SDK reported {type(exc).__name__}")

    @staticmethod
    def _usage(final: Any) -> Usage | None:
        usage = getattr(final, "usage", None)
        values = [getattr(usage, name, None) for name in ("input_tokens", "output_tokens")]
        if usage is None or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in values):
            return None
        return Usage(values[0], values[1], simulated=False)

    def _elapsed(self, started: float) -> float:
        return round(max(0.0, self._monotonic() - started), 6)

    def _call_record(self, operation: str, request: Any, sdk_calls: int, outcome: str,
                     failure: _Failure | None, started: float, *, state: dict[str, Any],
                     message_id: str | None = None, stop_reason: str | None = None, served_model: str | None = None,
                     input_tokens: int | None = None, output_tokens: int | None = None) -> LiveCallRecord:
        return LiveCallRecord(
            operation=operation, request_id=request.request_id, sdk_calls=sdk_calls, outcome=outcome,
            failure_kind=failure.kind if failure else None, http_status=failure.http_status if failure else None,
            provider_message_id=message_id, stop_reason=_label(stop_reason),
            refusal_category=failure.refusal_category if failure else None,
            served_model=failure.served_model if failure else _label(served_model),
            streamed_delta_bytes=state["delta"], transport_bytes=state["bytes"],
            service_error_type=failure.service_error_type if failure else None,
            input_tokens=input_tokens, output_tokens=output_tokens,
            duration_s=self._elapsed(started))

    def _record(self, operation: str, request: Any, sdk_calls: int, failure: _Failure | None, started: float,
                **details: Any) -> None:
        outcome = failure.kind.value if failure else "ok"
        self.calls.append(self._call_record(operation, request, sdk_calls, outcome, failure, started, **details))


__all__ = ["ADAPTER_ID", "ADAPTER_VERSION", "API_BASE_URL", "AnthropicProvider", "CONNECT_TIMEOUT_S",
           "LiveCallRecord", "LiveFailureKind", "READ_IDLE_TIMEOUT_S", "TESTED_SDK_VERSION", "TRANSIENT_FAILURES",
           "TokenCountResult", "error_code_for", "http_failure_kind"]

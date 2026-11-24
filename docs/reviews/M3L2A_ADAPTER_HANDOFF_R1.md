# M3 Live Demo L2a Implementation Handoff R1: Anthropic Messages API Adapter

**Date:** November 23, 2026
**Slice:** live demo L2a, the Anthropic adapter only ([plan](../milestones/M3_LIVE_DEMO_PLAN.md) L2, split by user decision LD-D3)
**Implementer:** Claude Code
**Builds on:** [M3L1_CONTRACTS_REVIEW_R3.md](M3L1_CONTRACTS_REVIEW_R3.md) (L1 APPROVED, pure contracts) and its next-task instruction
**Status:** implemented and handed off. Codex review is pending (rule 11). No paid API call was made; Q02, Q05 and G1 (AC13/AC14) remain open.

## 1. User decisions and scope

Before writing anything I asked three questions. The answers are recorded as LD-D1 to LD-D3 in [DECISIONS §10](../DECISIONS.md#10-live-software-demo-extension-proposed-november-23-2026).

| Decision | Choice |
| --- | --- |
| LD-D1 | Install the official SDK into `.venv` and pin it as an optional extra |
| LD-D2 | No refusal fallback; a refusal is a recorded failure, keeping C19's fixed model |
| LD-D3 | Split L2: this slice is the adapter only; L2b (generate-only service, configuration, CLI, storage) follows separately |

**Changed files:**

| File | Change | SHA-256 |
| --- | --- | --- |
| `src/verilog_copilot/providers/anthropic.py` | New adapter | `a32a4ce9ccc15d6154015860d313366926d8e65cd56d21e113114041c0e43bc5` |
| `tests/unit/test_anthropic_provider.py` | New, 63 tests | `4fbfed78098b9fc5d827b37c58a8823760d0b1795ab8418cc5c83f46a423ee70` |
| `pyproject.toml` | One optional extra: `live = ["anthropic==2.13.0"]` | `5762a840dcfbaa0db4bfb0325d77bb3736c44f1dd8a4cfec08fe3fbf186aa8cb` |
| `docs/DECISIONS.md` | One appended L2 block (LD-D1 to LD-D3) at the end of §10 | — |
| `docs/reviews/M3L2A_ADAPTER_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and handoff row; my claim rows (released) and one dated sentence | — |

**Environment change (user-authorized).** `pip install anthropic` into the existing `.venv` installed `anthropic==2.13.0` and its dependencies. The full post-install `pip freeze` is in the appendix. The full suite still passes with the SDK present (§4).

**Unchanged:**
- **Approved code:** every other file under `src/`, `tests/` and `docs/contracts/` is byte-identical to the L1 R3 state, checked by a SHA-256 inventory. That includes `live_models.py`, `models.py`, `config.py`, the CLI, the controllers and storage.

**Not done:** no paid API call, no execution of model-generated RTL, no CLI/service/storage work, and nothing was committed or pushed.

**Pre-review corrections.** Before handing off, an advisory self-check found five problems, all fixed in this version:
1. A peer trickling bytes inside one stream event could run a call past its stated time bound.
2. The offline test guard raised an exception the adapter could have absorbed.
3. The count path could let a decoder error escape.
4. A header claim was not yet verified against the SDK source.
5. The environment evidence existed only in scratch.

## 2. What the adapter does

`AnthropicProvider` implements `RepairProvider` (and so `Provider`):

| Operation | Purpose |
| --- | --- |
| `generate(GenerationRequest, *, timeout_s=None)` | Attempt 0 |
| `generate_repair(RepairRequest, *, timeout_s=None)` | Repairs |
| `count_input_tokens(request) -> TokenCountResult` | The separate input-token preflight |

The two generation operations return the M2 `GenerationResponse` and never raise for provider-side problems. Like the other adapters, they raise `TypeError` only for the wrong request type.

**Credentials and endpoint (LD-AC10).**
- Only `ANTHROPIC_API_KEY` from the backend environment is read. Without it the adapter returns `missing_credentials` **without constructing a client**, so the SDK's other credential sources are never consulted. Those are auth tokens, saved profiles and workload identity.
- The key is passed explicitly and `base_url` is pinned to `https://api.anthropic.com`.
- **Redirects are not followed.** The SDK's default HTTP client follows them; the adapter sets `follow_redirects=False`.
- OpenTelemetry spans are off (`open_telemetry=False`, documented in the skill's OpenTelemetry guide), and no default headers are set.

**Auth header form (verified in the source).** `anthropic/_client.py` (`Anthropic._api_key_auth`) in 2.13.0 sends any API key as `Authorization: Bearer <key>`, and an explicit key overrides an auth token. A test with a real-shaped fake key (`sk-ant-api03-…`) confirms a bearer header and no `x-api-key`. Another test sets decoy `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_BASE_URL` values and confirms both are ignored.

**Request mapping, which re-checks the L1 settings allowlist.** The body is built only from `provider_view()` and the fixed profile:

```json
{"model": "claude-opus-5-5", "max_tokens": 8192, "output_config": {"effort": "high"},
 "messages": [{"role": "user", "content": "<prompt_text>"}], "stream": true}
```

A test pins the exact key set and values, for both operations. No `thinking`, sampling parameter, `fallbacks`, `service_tier`, `speed`, `inference_geo`, tools or system prompt is sent. The sources for this mapping:
- **Opus 5.5 behaviour,** from the bundled Claude API skill (cached November 3, 2026):
  - thinking cannot be disabled, so `thinking` is omitted to get adaptive;
  - effort defaults to `medium`, so `high` is set explicitly;
  - sampling parameters return 400;
  - `max_tokens` covers thinking plus text.
- **Request keywords,** from the installed SDK's `messages.stream` and `messages.count_tokens` signatures.

The SDK sends `anthropic-version: 2026-10-21` (`anthropic._constants.ANTHROPIC_API_VERSION`). The repair prompt already contains the previous candidate and the fenced feedback, so both operations send the single `prompt_text` message.

**Validation before any network call.**
- The request passes the M2 `check_request` or M3 `check_repair_request`, plus L1 `check_live_request_identity` (model label, exact settings, `max_response_bytes`).
- The prompt is within `max_prompt_bytes`.
- `timeout_s`, if given, is a positive finite number.

Failures are `invalid_request` with zero SDK calls.

**Response mapping.** Each case is tested:

| Completion | Result |
| --- | --- |
| `end_turn` with text | `ok`, `stop`. The text blocks are joined; **thinking blocks are never response text**. |
| `max_tokens` | `ok`, `length`, even with only thinking. M2 then classifies it as `response_truncated` (unknown). |
| `refusal`, with or without partial text | Error `refusal`. Partial text is discarded and the category is recorded. No fallback (LD-D2). |
| `end_turn` with no text, or empty text | Error `no_text`. A thinking-only answer never becomes an `extraction_error` fail. |
| Served model other than `claude-opus-5-5` | Error `model_mismatch`. The served name is recorded if it is a safe token. |
| `tool_use`, `pause_turn`, `stop_sequence`, none | Error `unexpected_stop` |
| Text over `max_response_bytes` | The stream is aborted; `RESPONSE_TOO_LARGE` → `response_too_large` |
| Streamed deltas over `max_transport_bytes` | The stream is aborted; `RESPONSE_TOO_LARGE` → `stream_too_large` |
| Undecodable or empty stream or count body | Error `malformed`. In 2.13.0 the decoder raises `JSONDecodeError` or `AssertionError`; only these two are caught, and only around the SDK call. |

Every successful response also passes L1 `check_live_response`; anything else is `malformed`. Usage is the provider's report (`simulated=False`), or None when unavailable.

**Errors.** The adopted M2 `ProviderErrorCode` enum is unchanged:
- transient kinds (`rate_limited`, `overloaded`, `server_error`, `connection`, `timeout`, `deadline`) map to `service_unavailable`;
- the two size kinds map to `response_too_large`;
- everything else maps to `internal_error`.

Kinds are classified from the service's documented error-type token, then the HTTP status.
- **A failure inside an open stream** arrives with HTTP 200. It is recorded with `http_status=None` and `service_error_type`, for example `overloaded_error`.
- **Transport errors raised while a streamed body is read** are not wrapped by the SDK (observed with 2.13.0). The adapter classifies them itself as timeout, connection or deadline.
- **Messages come from the kind and status only; the exception text is never kept.** A test returns a body containing a sentinel and a key-like string for 11 status codes, and checks that neither appears in the response or the call records.

**Call records.** Each operation appends a `LiveCallRecord` to `provider.calls`. It holds:
- the operation and outcome, or the failure kind;
- `sdk_calls` (0 or 1);
- the HTTP status, service error type and stop reason;
- the refusal category and served model;
- the provider message ID;
- `streamed_delta_bytes` and `transport_bytes` (raw response bytes received);
- token usage and duration.

L2b can persist these without changing the adopted M2 records. A cancelled call (`KeyboardInterrupt` or any other `BaseException`) is recorded as `interrupted` and re-raised. This covers inference and counts alike, and the stream is closed by its context manager.

**Time bound.** Every call gets a transport wrapper. It checks the call's overall deadline **before sending and on every received chunk**, and raises a transport timeout once the deadline passes, which the adapter records as `deadline`. The SDK's per-phase timeouts are each capped by the budget: connect 10 s, write 30 s, pool 10 s, read-idle 30 s.

| Operation | Budget | Worst case |
| --- | --- | --- |
| Inference | `min(inference_timeout_s = 90, timeout_s)` | 90 + 30 = 120 s |
| Token count | `token_count_timeout_s` (10 s) | 10 + 10 = 20 s |

So a call ends within its budget plus at most one single transport wait. This holds even against a peer that trickles one byte at a time inside an event; a test shows the call stopping mid-body. The original check between stream events remains as an inner layer. Since the per-chunk check exists, removing it alone is not detected by the tests (§4).

**Size bound (named for what it measures).** `max_transport_bytes` (2 MiB) caps the **UTF-8 size of streamed content deltas** (text, thinking, signature, partial JSON). Raw HTTP bytes, including SSE framing, are counted and recorded as `transport_bytes` but not capped, because LiveLimits has no raw-byte limit. Adding one needs a reviewed limit value.

**Token count.** `count_input_tokens` sends the same model, message and effort to `/v1/messages/count_tokens`, with the 10 s budget and zero retries. Any failure gives `input_tokens=None` with a kind, which is L1 `PreflightState.COUNT_FAILED`. The adapter does **not** enforce `max_input_tokens`; L2b and L4 must count first and compare.

## 3. Facts that cannot be verified offline

These are unverified until a separately authorized Q02 smoke run:
- **Served model name:** whether the live API echoes `claude-opus-5-5` exactly in `message.model`. The adapter fails closed (`model_mismatch`) if it does not.
- **Wire formats:** the real stream, refusal, `stop_details` and usage formats. The fixtures are serialized from the SDK's own 2.13.0 event models, not captured from the service.
- **Pricing and usage:** actual token usage and cost. Nothing is invented; usage stays the provider's report or null.
- **Live latency and network behaviour:** proxies, TLS, and real chunking against the 90 s budget.

## 4. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv` with `anthropic` 2.13.0, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. The options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_anthropic_provider.py` | **63 passed** |
| Full suite | **1744 passed** in 109.72 s (1681 + 63). It needs process-table access for the existing signal tests, as before. |
| `PATH=/usr/bin:/bin` + full suite | **1653 passed, 91 skipped** in 43.63 s (1590 + 63). Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONPATH=<scratch shim whose anthropic/__init__.py raises ImportError>` + full suite | **1697 passed, 47 skipped** in 107.91 s. Every skip is "optional Anthropic SDK ('live' extra) not installed"; the 16 SDK-free adapter tests still run and pass. |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

**Evidence types.**
- **SDK with mock HTTP:** the real SDK runs against `httpx2.MockTransport`. Response bodies are served as **streams**, as a network transport serves them, so the adapter's transport wrapper is exercised. A Response built with `content=` is read eagerly and would bypass it. Stream fixtures are serialized from `anthropic.types` raw event models; error and refusal bodies use the documented shapes.
- **No-network guard:** an autouse fixture patches `socket.socket.connect`, `socket.create_connection` and `socket.getaddrinfo` to raise a **`BaseException` subclass**, so neither the SDK nor the adapter can turn an accidental network access into an ordinary error result. It also removes `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL` and `ANTHROPIC_PROFILE`.
- **Production wiring:** with a key set, no test transport and a valid request, both generation and counting reach the real transport. There they are stopped by that guard, and the call is recorded as `interrupted` with one SDK call.
- **Retries and boundaries:** zero retries are shown by exactly one recorded HTTP request on 429, 5xx, 529, connection and timeout failures. A 307 redirect is not followed. The import boundary is checked in a subprocess: the CLI, `live_models`, mock, repair mock and replay never load `anthropic`, and importing the adapter module does not load it either.
- **Privacy:** the captured request bodies contain none of the private testbench path or name, testbench top, nonce plusarg, repository root or key, and a positive control confirms the scan can match. The call records contain no key-like text.

**Sensitivity.** Each safeguard was reverted individually in a scratch copy of `src`, `tests` and `docs/contracts`, with Icarus off the path, and the adapter tests were run. The control passed 63.

| Safeguard reverted | Adapter tests |
| --- | --- |
| SDK retries left at the default | 7 failed |
| Base URL not pinned | 2 failed |
| Missing-key check removed | 2 failed |
| Refusal not mapped | 2 failed |
| Served-model check removed | 1 failed |
| Text byte bound removed | 1 failed |
| Streamed-content bound removed | 1 failed |
| Thinking text kept as response text | 15 failed |
| Exception text kept in messages | 12 failed |
| Live request identity not checked | 3 failed |
| Extra sampling parameter sent | 47 failed |
| **Per-chunk deadline removed** | 2 failed |
| Count malformed handling removed | 2 failed |
| Redirects followed | 1 failed |
| Stream-path transport-error classification removed | 2 failed (a raw `httpx2.ReadTimeout` escapes) |
| Event-level deadline check removed | **63 passed (survives).** The per-chunk transport check enforces the same deadline, so this is now a redundant inner layer. |
| Count-path transport-error classification removed | **63 passed (survives).** For non-streamed count requests the SDK itself maps the transport timeout to `APITimeoutError`, so the clause is redundant defence. |

The scripts are scratch only:
- `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2a/reverts.py`
- the single stream-path revert, run separately in `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2a/` (`stream-mut.*`)

## 5. Limitations and next step

- **Bounds.** The time bound is the budget plus one transport wait (§2). Raw transport bytes are recorded but not capped.
- **Not covered by tests:**
  - the real service (§3), a clean install from the `live` extra, Linux, and the async client;
  - an SDK decoder error other than `JSONDecodeError` or `AssertionError`;
  - real network cancellation timing, beyond a stream that raises `KeyboardInterrupt`.
- **Production transport.** It is a plain `httpx2.HTTPTransport()` inside the deadline wrapper, so the SDK's default keep-alive socket options and connection limits do not apply. Each call uses a fresh client for one request.
- **Nothing persists yet.** `LiveCallRecord` and `TokenCountResult` exist only in memory until L2b writes them.
- **Open questions.** Q02 (access, data use, spend) blocks the plan's text-only smoke run. Q05 blocks any execution of model output. G1 (AC13/AC14) is open.

**Next:** Codex reviews L2a and saves `M3L2A_ADAPTER_REVIEW_R1.md`. L2b (the generate-only service, configuration, CLI and storage under its own claim) follows approval. The paid smoke run still waits for Q02. My ROADMAP claims are released.

## Appendix: `.venv` packages after the SDK install

`.venv/bin/python -m pip freeze` immediately after `pip install anthropic`, on November 23, 2026:

```text
annotated-types==0.8.0
anthropic==2.13.0
anyio==4.16.0
docstring_parser==0.18.0
h11==0.16.0
httpcore2==2.16.2
httpx2==2.16.2
idna==3.20
iniconfig==2.3.1
jiter==0.19.0
opentelemetry-api==1.45.2
packaging==26.3
pluggy==1.7.0
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.0
pytest==9.2.0
sniffio==1.3.1
truststore==0.10.5
typing-inspection==0.4.5
typing_extensions==4.16.0
-e <this repository, editable install at HEAD 726ceaf>
```

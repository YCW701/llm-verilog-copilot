# M3 Live Demo L2a Implementation Handoff R2: Corrections for Adapter Review R1

**Date:** November 23, 2026
**Slice:** live demo L2a, Anthropic adapter ([plan](../milestones/M3_LIVE_DEMO_PLAN.md))
**Implementer:** Claude Code
**Addresses:** [M3L2A_ADAPTER_REVIEW_R1.md](M3L2A_ADAPTER_REVIEW_R1.md), CHANGES REQUIRED, Important findings I1–I4. Builds on [handoff R1](M3L2A_ADAPTER_HANDOFF_R1.md).
**Status:** I1–I4 are claimed fixed. This is implementer evidence; Codex re-review is pending (rule 11). Two contract changes are **proposals** (LD-P13 time, LD-P14 size in [DECISIONS](../DECISIONS.md)), not adopted decisions.

**Not done:** no paid or live API call and no real credential. No model-generated RTL was executed, nothing was installed, and nothing was committed or pushed. L2b (service, configuration, CLI, storage) has not started. Q02 account/data readiness, Q05 and G1 (AC13/AC14) remain open.

**Withdrawn:** handoff R1 claimed "budget plus one transport wait". That claim is withdrawn; LD-P13 replaces it.

## 1. Changed files

| File | Change | SHA-256 (R1 → R2) |
| --- | --- | --- |
| `src/verilog_copilot/providers/anthropic.py` | I1–I4 fixes (sections 2–5) | `a32a4ce9…` → `1299ad8d446290ec3eecf35c572e60173562c47e09a08f1a3318554d969a3ad7` |
| `tests/unit/test_anthropic_provider.py` | 37 appended regressions and 2 existing tests updated (section 6); 100 tests | `4fbfed78…` → `a7405cacc6c2875192cae35d8e8eedf30b856ef9d16c7ef4bce965531803c2c6` |
| `pyproject.toml` | The `live` extra gains `httpx2==2.16.2`, with a comment explaining why | `5762a840…` → `c1df0d1d58c93135f50c450eae353ffc7d700f80400265b84e38e7d5c7ebe57d` |
| `docs/DECISIONS.md` | One appended block: LD-P13 and LD-P14, proposed | — |
| `docs/reviews/M3L2A_ADAPTER_HANDOFF_R2.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | The L2a status line and one handoff row; my claim row (released) and one dated sentence | — |

**What else changed since the review:** I compared the reviewer's 201-file SHA inventory (`/private/tmp/capstone-m3l2a-review.fn0nqrky/after.json`) with the current tree. Six files differ:
- **My edits:** the four files I claimed (adapter, tests, `pyproject.toml`, DECISIONS) and ROADMAP.
- **Codex's later LD-D4 budget update:** `docs/milestones/M3_LIVE_DEMO_PLAN.md` and part of the ROADMAP and DECISIONS changes.

No L1 module, M1–M3 code, fixture or example file changed. No package was installed: the `httpx2` pin matches the release already in `.venv` (installed with the SDK as its dependency).

## 2. M3L2A-R1-I1: raw response input unbounded before parsing. **Fixed (claimed)**

**Fix (transport wrapper, `_deadline_transport`):**
- **Byte bound.** Every response body passes the wrapper before the SDK parses it: streams, token counts and HTTP error bodies.
  - Once more than `limits.max_transport_bytes` (2 MiB) raw bytes have arrived, the wrapper records a `body_too_large` fault and raises. The chunk that crosses the bound is never passed on.
  - The SDK's response close then releases the stream.
  - The fault takes precedence over however the SDK wraps the exception, on both the SDK path and the raw transport path. That covers the count and error-body paths, where the SDK wraps it as a connection error.
  - New kind `LiveFailureKind.BODY_TOO_LARGE` maps to the adopted `RESPONSE_TOO_LARGE` error code.
- **Compression (found while fixing).** Without this rule the byte count did not bound parser input. httpx2 decodes `content-encoding` after the transport, so an 8,645-byte gzip body decoded to 8,389,959 bytes and was accepted (scratch probe `probe_gzip.py`).
  - The wrapper now sends `Accept-Encoding: identity`.
  - It refuses any response with a different content encoding unread, as `malformed`.
- **Retained:** the streamed-delta check (2 MiB) and the response-text check (`max_response_bytes`). Raw bytes are never fewer than decoded delta bytes, so with equal values the delta check can no longer trip first. It is kept as a redundant layer, as the review asked.

**Bound value (LD-P14, proposed).** The same 2 MiB value is reused rather than adding a new limit.
- **Framing per event:** a compact `content_block_delta` frame measures 116 bytes (text) or 124 bytes (thinking) with empty content.
- **Pessimistic estimate:** assume one event per output token with 64 bytes of content. Then 8,192 × (124 + 64) ≈ 1.54 MB, under 2,097,152 bytes, which leaves about 25% headroom for the start and stop events, pings and signatures.
- **Unverified:** this is an estimate, not a live measurement.

**Regressions:**
- **Oversized bodies:** four cases are cut off at most one 512-byte chunk past the bound, with no streamed delta reaching the adapter and exactly one request:
  - an SSE comment larger than the bound;
  - an incomplete event that never ends;
  - padded count JSON;
  - an oversized 429 error body.
- **Boundary controls:** a stream and a count of exactly 2,097,152 bytes are accepted.
- **Compression:** a gzip body is refused for both operations without reading it, and the request carries `accept-encoding: identity`.

## 3. M3L2A-R1-I2: the overall deadline was a check after I/O. **Fixed (claimed), with a proposed contract (LD-P13)**

**Fix:**
- **Socket-level cap.** The production transport's socket layer is wrapped by `_deadline_network`.
  - Every network wait (TCP connect, TLS handshake, each write and each read) gets the smaller of its phase maximum and the time left.
  - A wait that would start after the deadline raises at once. A wait cut short by the cap marks the deadline as expired.
  - So a slow handshake, a header trickle, a body trickle or a silent peer all end by the deadline.
- **Phase timeouts.** These are also computed from the time left when httpcore reads them (`_Remaining`). The per-chunk and per-event checks remain.
- **Count path.** The same mechanism applies with `token_count_timeout_s`.
- **Unchanged:** zero retries, exception propagation (including interruption), and the failure kinds.

**How the cap is installed.** httpx2 has no public hook for this.
- The adapter builds a fresh `httpx2.HTTPTransport()` and replaces the network backend of its still-unused connection pool (private attribute `_pool._network_backend`).
- Any other layout is refused as `sdk_unavailable`.
- For that reason `httpx2==2.16.2` is pinned beside the SDK. This extends LD-D1's pin and is recorded in LD-P13.

**Not covered (LD-P13 exceptions):**
- Host-name resolution runs in the OS resolver without a deadline.
- If the name resolves to several addresses, each connection attempt may use up to the time left when connecting began.
- L4 must reserve a resolver and processing margin. This handoff does not implement bounded resolution.

**Regressions.** These run the real `HTTPTransport`/httpcore2/SDK stack over a fake socket layer (`FakeNetwork`), with a virtual clock. Like a real socket, the fake waits at most the timeout it is given.

| Test | Result |
| --- | --- |
| Success over the capped socket layer (generate and count) | Connects to `api.anthropic.com:443`, uses SNI `api.anthropic.com`, sends `accept-encoding: identity`, closes the connection once |
| Caller budget 1 s, four slow-peer cases: slow phases (0.75 s each for connect, TLS, write and read), a header trickle, a body trickle and a silent peer | Each is `deadline`, with latency and virtual time ≤ 1.0 s and every wait ≤ 1.0 s |
| Count against a silent peer | `deadline` within 10 s |
| Injected transport whose phases each use 75% of their allowance (the reviewer's "before-headers" model) | Succeeds within 1.0 s |
| Production path with a different pool type, or a pool without the backend attribute (generate and count) | Refused as `sdk_unavailable` with `sdk_calls=0`, before any socket is touched (the offline guard is not reached) |

## 4. M3L2A-R1-I3: owned clients and transports were not closed. **Fixed (claimed)**

**Fix:**
- Each operation closes its SDK client in a `finally`, which closes the HTTP client, the wrapper and the inner transport, once.
- A failure while building the client closes whatever was already built.
- Cleanup suppresses only ordinary exceptions, so it never replaces the result or the primary error. `KeyboardInterrupt` still propagates.
- The stream manager is also exited on every path. That close is redundant with the client close (section 7).

**Ownership:** an injected test transport is treated as owned and closed after every operation (documented in the constructor). The production transport is built per call.

**Regressions:**
- Exactly one `close()` on the injected transport for eight cases: generate success, count success, generate 429, count 429, refusal, malformed stream, body too large, and interruption (`KeyboardInterrupt` propagates).
- A deadline failure also closes it once.
- A construction failure closes what was built.
- A `close()` that raises leaves the successful result intact.

## 5. M3L2A-R1-I4: malformed SDK streams escaped as interruptions. **Fixed (claimed)**

**Fix:**
- Only SDK calls run inside the decoder boundary (`_sdk_step`):
  - creating the stream manager;
  - entering it, which sends the request;
  - `iter`, each `next` and `get_final_message`;
  - `count_tokens`.
- The adapter's own code (payload construction and per-event checks) runs outside it.
- `_DECODER_ERRORS` holds exactly the classes observed with SDK 2.13.0 for malformed or out-of-order events: ValueError, AssertionError, LookupError, AttributeError and TypeError (scratch probe `probe_order.py`).
- They become `malformed` with only the exception's type name in the message.
- One request is made, and the transport is closed.

**Regressions:** seven mutations of SDK-serialized fixtures are each normalized:
- delta index 999;
- a delta before its block start;
- a stop index of 999;
- no `message_start`;
- a `message_start` without a message;
- a string index;
- a null delta.

Against the reviewed R1 adapter, six of these escaped as IndexError, AttributeError or TypeError. "No `message_start`" was already normalized and fails there only on the close count.

**Control:** an exception raised from the adapter's own `_payload` still propagates as itself for both operations, recorded as `interrupted`. So the boundary does not hide adapter bugs.

## 6. Executed commands and results

**Environment:** macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv` (`anthropic` 2.13.0, `httpx2`/`httpcore2` 2.16.2), `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the scratch directory `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2ar2`. The options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_anthropic_provider.py` | **100 passed** (63 + 37) |
| Full suite, with Icarus (log/XML `$S/full.log`, `$S/full.xml`) | **1781 passed** in 110.34 s (1744 + 37). Needs process-table access for the existing signal tests, as before. |
| `PATH=/usr/bin:/bin` + full suite (`$S/noicarus.*`) | **1690 passed, 91 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONPATH=$S/sdk-hidden` + **full suite** (a shim package raises ImportError for `anthropic`; `$S/hidden.*`) | **1697 passed, 84 skipped**. Every skip is "optional Anthropic SDK ('live' extra) not installed". This is the whole suite, not only the adapter file. |
| Same shim, adapter file only | **16 passed, 84 skipped** |
| Reviewer cases `/private/tmp/capstone-m3l2a-review.fn0nqrky/test_adapter_probes.py` (SHA `eba3a4e7…`), unmodified (`$S/probes.*`) | **8 passed, 1 failed** (section 6.1) |
| The current test file against the **reviewed R1 adapter** (`a32a4ce9…`, saved as `$S/anthropic.R1.py`), in scratch tree `$S/r1tree` with `PYTHONPATH` checked to load that copy | **36 failed, 64 passed**. The failures are the 35 new tests that need the fixes and the updated oversized-stream test. The 64 passes are the 2 boundary controls plus 62 unchanged tests (including the updated caller-timeout test). |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

**How the R1 failures split:**
- **I1, I3 and I4 tests** fail on R1 for the behaviour each one checks.
- **Layout-refusal tests** fail on R1 because R1 has no refusal: it builds the client on the changed transport and reports a connection failure with `sdk_calls=1`.
- **Production-transport tests** fail on R1 because the `network_backend` seam does not exist there (TypeError at construction). That is not behavioural evidence. The behavioural evidence for I2 on R1 is the reviewer's original "before-headers" failure (2.25 s) and the injected-transport phase test.

### 6.1 Reviewer cases

| Case | R1 (review) | R2 |
| --- | --- | --- |
| `test_valid_control` | passed | passed |
| `test_raw_response_bytes_are_bounded[generate]`, `[count]` | failed | **passed** |
| `test_caller_wall_budget_is_honoured[before-headers]` | failed (2.25 s) | **passed** (about 0.98 s) |
| `test_caller_wall_budget_is_honoured[per-chunk]` | failed (1.5 s) | **failed (1.5 s), cannot pass by construction** |
| `test_owned_transport_is_closed[generate]`, `[count]`, `[error]` | failed | **passed** |
| `test_malformed_sdk_stream_is_normalized` | failed | **passed** |

**Why the per-chunk case cannot pass.** Its mock stream advances the virtual clock by 0.75 s inside its own iterator before each chunk and ignores any timeout. The adapter receives the second chunk only after the clock already reads 1.5. No adapter code runs between those two advances, so an honest implementation cannot report a latency below 1.5 without clamping `latency_s`, which I did not do. The adapter still classifies the case as `deadline`.

A real socket waits at most the timeout it is given. The equivalent regression, `test_caller_budget_is_a_hard_bound_on_the_production_transport[body-trickle]`, therefore uses a peer that respects timeouts, sending 50-byte pieces 0.4 s apart through the production stack. It ends at 1.0 s.

## 7. Single-safeguard reverts

Each row reverts one safeguard in a scratch copy (`$S/r2tree`, script `$S/reverts.py`) and runs the adapter file. **14 of 16 are caught.**

| Reverted safeguard | Adapter tests |
| --- | --- |
| Raw body bound | 6 failed |
| Refusal of a content encoding | 2 failed |
| `Accept-Encoding: identity` header | 4 failed |
| Phase timeouts from the time left | 1 failed |
| Socket-layer deadline cap | 3 failed (slow phases and both trickles; the silent peer and count are also covered by the phase timeouts) |
| Generate client close | 17 failed |
| Count client close | 4 failed |
| Close after a construction failure | 1 failed |
| Cleanup does not mask the result | 2 failed |
| Decoder error set reduced to R1's (ValueError, AssertionError) | 6 failed |
| Payload built outside the decoder boundary | 1 failed |
| Refusal of an unexpected transport layout | 2 failed |
| Fault precedence, SDK path | 3 failed |
| Fault precedence, transport path | 5 failed |
| A capped wait marks expiry | **0 failed: redundant.** The classifier also reports `deadline` when a timeout ends at or after the deadline. |
| Stream manager exit | **0 failed: redundant.** The client close releases the response too. |

The R1 handoff's own revert experiments were not rerun. Its two documented redundant layers, the event-level deadline check and the count-path transport handler, are still present.

## 8. Limitations and carried items

- **Resolution and multiple addresses (LD-P13).** Host-name resolution is not under the deadline, and connecting may try each resolved address for up to the remaining time. These are documented, not implemented.
- **Private attribute.** The deadline cap depends on httpx2's private `_pool._network_backend`. This is pinned and checked (refused if absent), but upgrading `httpx2` is a reviewed change.
- **Unverified live facts (still Q02):**
  - whether the service honours `Accept-Encoding: identity` (if not, every call fails visibly as malformed);
  - real SSE sizes against the 2 MiB estimate;
  - live latency and resolver behaviour;
  - the served-model echo and refusal/usage formats carried from R1.
- **Test seam.** `network_backend` is a test seam that replaces only the socket layer; production passes neither seam. The fake network does not exercise real TLS or kernel socket timeouts, and it charges one wait per `write` call.
- **Write path, measured on localhost only.** httpcore2's plain-socket `write` is a loop of `send` calls, each given the full timeout, so a peer that keeps draining slowly can stretch it. Production is HTTPS-only (the base URL is pinned), and there a single TLS `send` writes the whole buffer under one timeout.
  - **Measurement:** a throwaway local TLS peer (self-signed certificate) read 64 KiB every 0.2 s while httpcore2's real `SyncStream` over an `SSLSocket` wrote 8 MiB with a 1 s timeout. The write raised `WriteTimeout` after 1.00 s.
  - **Plain-TCP control:** the same peer over plain TCP let the write complete after 26.41 s despite the 1 s timeout.
  - **Source:** script `$S/tls_write_probe2.py`; no external network. This is one macOS measurement, not a CPython source citation.
- **Call counting.** `sdk_calls` counts a request as started just before the stream is created. An exception in the adapter's own payload construction would therefore record `sdk_calls=1` with no request sent; it is recorded as `interrupted`. The count path sets it after building the payload.
- **Carried:** LD-P7–LD-P14 are proposals. The L2b generate-only path, Q02 account and data readiness before any paid call, Q05 isolation and G1 (AC13/AC14) remain open.

## 9. Next step and ownership

Codex re-reviews I1–I4 and the LD-P13/LD-P14 proposals and saves `M3L2A_ADAPTER_REVIEW_R2.md`. L2b waits for L2a approval. My ROADMAP claim is released.

# M3 Live Demo L2a Independent Adapter Review R1

**Date:** November 23, 2026  
**Milestone / slice:** M3 live-demo extension, L2a Anthropic adapter  
**Round:** R1  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED** before L2a approval and dependent L2b integration.

Reviewed [Claude's handoff](M3L2A_ADAPTER_HANDOFF_R1.md), the [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), [approved L1 contracts](M3L1_CONTRACTS_REVIEW_R3.md), recorded LD-D1–LD-D3 choices, source, optional dependency and tests. The adapter is appropriately separate from the CLI/controller/storage, and its reported installed-SDK suite totals reproduce. Four Important findings remain in resource bounds, client cleanup and malformed-stream handling. Existing offline/L1 approvals and the model-generated RTL gate are preserved.

## 1. Independently executed evidence

Existing `.venv`, macOS, Icarus and installed `anthropic==2.13.0`; no dependencies installed during review. Scratch evidence: `/private/tmp/capstone-m3l2a-review.fn0nqrky/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l2a-review.fn0nqrky/full --junitxml /private/tmp/capstone-m3l2a-review.fn0nqrky/full.xml` | **1744 passed**, 96.57 s. Required process-table access was authorized for existing simulator signal-cleanup tests. Saved log/XML. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l2a-review.fn0nqrky/no-icarus --junitxml /private/tmp/capstone-m3l2a-review.fn0nqrky/no-icarus.xml` | **1653 passed, 91 skipped**, 39.93 s. All skips identify unavailable `iverilog` and/or `vvp`. Saved log/XML. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/capstone-m3l2a-review.fn0nqrky/sdk-hidden .venv/bin/python -m pytest -p no:cacheprovider -q -rs tests/unit/test_anthropic_provider.py --basetemp /private/tmp/capstone-m3l2a-review.fn0nqrky/hidden --junitxml /private/tmp/capstone-m3l2a-review.fn0nqrky/hidden.xml` | **16 passed, 47 skipped**, 0.29 s. The scratch import shim hides the optional SDK. This is the **adapter file only**, not a full hidden-SDK suite. All skips identify that missing optional dependency. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3l2a-review.fn0nqrky/test_adapter_probes.py --basetemp /private/tmp/capstone-m3l2a-review.fn0nqrky/probes-final --junitxml /private/tmp/capstone-m3l2a-review.fn0nqrky/probes-final.xml` | **8 failed, 1 passed**, 1.96 s. Expected-behavior reviewer probes reproduce I1–I4 below; the valid response control passes. |

Independent JUnit parsing confirms **all 63 adapter cases pass in both full runs**. These are subsets, not separately rerun focused-suite totals. The current probe file was first exercised with eight cases, then extended for the observed decoder concern; the table gives the final complete nine-case execution, not additive repeated totals.

The adapter tests use the real installed SDK with fake credentials and mock HTTP. Their network guard raises a `BaseException` on DNS/connect, and production-wiring tests verify that the guard is reached. Reviewer probes have their own equivalent guard. No real credential was read by the adapter tests, no paid call was made and no model-generated RTL was executed. Synthetic SDK events are not captured live-service traffic.

Claude's full hidden-SDK total and safeguard-revert experiments were read as implementer evidence, **not independently rerun**. Live model identity, refusal/usage formats and real network timing remain unverified.

## 2. Verified findings

All four findings are **Important / required before L2a approval**. No Critical credential leak or current RTL execution bypass was demonstrated.

### M3L2A-R1-I1 — Raw response input is counted but unbounded before SDK parsing

**References:** `src/verilog_copilot/providers/anthropic.py:232`–238, `:320`–321, `:389`–400; `src/verilog_copilot/live_models.py:264`; live-demo plan section 4.

The transport increments `state["bytes"]` but never enforces a byte ceiling there. The only stream cap counts content **deltas after the SDK has decoded them**. Token-count JSON has no response-body cap at all.

Independent mock-HTTP reproductions:

| Response | Observed outcome with 2,097,152-byte transport-content limit |
| --- | --- |
| SSE comment line larger than the limit, followed by an otherwise valid tiny response | Generation succeeds; **2,098,513 raw response bytes** consumed. The comment is outside counted deltas and the SDK must buffer/decode the input first. |
| Token-count JSON with `input_tokens: 5` and an oversized ignored padding field | Count succeeds with 5; **2,097,196 raw bytes** consumed. |

**Consequence:** the declared content cap does not bound the SDK's receive/parser memory. A malformed/incomplete event or padded count body can be accumulated before delta checks. The handoff correctly discloses this limitation, but there is no adopted exception to the plan's bounded-transport requirement. Merely measuring raw bytes does not enforce it.

**Fix:** impose a finite response-body bound before handing data to SDK SSE/JSON parsing, for generation, counting and error bodies. Keep the extracted-text/delta caps too. Use the current transport bound consistently, or propose an explicitly reviewed separate raw-body limit with a justified value; do not silently reinterpret the only transport bound as deltas-only. Stop reading/close the response and return a normalized size failure without retaining the oversized body. Add comment/incomplete-event/count-body and boundary-success regressions. Do not replace the SDK or introduce new infrastructure for a byte counter.

### M3L2A-R1-I2 — Overall deadline is a check after I/O, not the promised operation cap

**References:** `src/verilog_copilot/providers/anthropic.py:232`–252, `:375`–385, `:464`–472 and `:493`–495; handoff section 2 time-bound table.

The adapter checks a deadline before the transport call and after receiving chunks. Its fixed per-phase timeouts use the **original budget**, not the remaining overall budget. An in-progress wait is not cancelled at the overall deadline. The handoff acknowledges budget-plus-wait behavior, which is already weaker than the live limits, but even its stated one-wait bound does not hold for every caller-reduced timeout.

Two controlled-clock reproductions, with the real SDK and mock transport:

- With `timeout_s=1`, two received chunks each consume 0.75 virtual seconds. The response is classified as deadline failure only at **1.5 seconds**.
- Before returning headers, connect, write and read each consume 0.75 of their allowed one-second phase budget. The call ends at **2.25 seconds**. This exceeds both the caller's one second and the advertised budget-plus-one-wait upper bound of two seconds for that configuration.

These are deterministic simulated phase schedules, **not measurements against the live API**. They demonstrate the missing overall enforcement; the stored latency faithfully reports the overrun.

**Consequence:** a future controller cannot rely on `timeout_s` as its remaining trajectory budget. The count operation has the same transport structure and a fixed ten-second budget. A timeout result alone does not establish that work ended within the declared cap.

**Fix:** enforce a cancellable overall deadline across connection, headers and body consumption, with explicit cleanup behavior, and cap waits by remaining time. Preserve interruption propagation and zero retries. If the team instead wants a soft budget plus bounded grace, propose and adopt a precise contract with a demonstrable worst case and explicit controller reservation; do not claim the existing 90-second/caller caps are enforced or assume only one wait can occur. Test trickle, slow-header/multiple-phase and caller-reduced budgets, including token counts. Keep the implementation small and use the SDK's supported operation/cancellation mechanisms where appropriate.

### M3L2A-R1-I3 — Owned HTTP clients/transports are not deterministically closed

**References:** `src/verilog_copilot/providers/anthropic.py:317`–338, `:346`–373 and `:474`–490.

Every operation builds a fresh HTTP client and SDK client. Neither successful nor failed paths enter a client context or call `close()`. Closing the message stream closes that response, not the enclosing client/pool. This custom `DefaultHttpxClient` is not the SDK's automatically wrapped default client.

**Verified:** a tracking mock transport's `close()` count remains **0** after successful generation, successful count and a 429 failure. These are three distinct reviewer tests. The installed SDK/client source was inspected; no explicit close exists in the adapter. No live socket-leak count is claimed.

**Consequence:** repeated demo operations can leave pools/resources waiting for garbage collection rather than a bounded lifecycle. Cancellation and failure need the same deterministic release as success.

**Fix:** make ownership explicit and close each owned client/transport in a context manager or `finally`, including construction/response/parse failures and interruption. Do not mask a primary error or `KeyboardInterrupt` with cleanup. Add tracked-close tests for successful generation/count, refusal/HTTP error, malformed stream, size/deadline failure and cancellation. Clarify test-injected transport ownership if a shared external transport is intentionally borrowed.

### M3L2A-R1-I4 — A malformed SDK stream can escape as an interruption/programming error

**References:** `src/verilog_copilot/providers/anthropic.py:375`–411 and the outer `except BaseException` at `:362`; installed SDK `anthropic/lib/streaming/_messages.py:496`.

**Reproduction:** take the same valid SDK-serialized SSE fixtures used in the tests and change a `content_block_delta.index` to **999** before passing the body through mock HTTP. The real SDK indexes a nonexistent content block and raises **`IndexError: list index out of range`**. `_stream` normalizes SDK/transport errors and `ValueError`/`AssertionError`, but not this decoder/protocol failure. It escapes; the outer path records `interrupted` rather than a normalized malformed provider response.

**Consequence:** a provider-side malformed response can crash a future generation run or leave misleading interruption evidence. This violates the adapter's normalized-failure contract. It is not an intentional user cancellation or a bug in controller indexing.

**Fix:** normalize demonstrated foreign SDK decoder/protocol failures at the narrow stream-consumption boundary. Preserve `BaseException` cancellation semantics and avoid a blanket catch hiding internal application bugs. Return a sanitized `MALFORMED` response/call record, close the stream/client and keep exactly one inference invocation. Add invalid-index/event-order coverage and retain valid-stream/cancellation controls. No raw response or exception text containing secrets should be persisted.

## 3. Architecture and technical decisions

| Item | Assessment |
| --- | --- |
| Optional pinned official SDK | **Retain.** Installed version is 2.13.0 and the `live` extra is additive; offline modules and tests remain usable without it. Installation is recorded as user-authorized by Claude, not performed by this review. |
| Fixed Opus 5.5/high, no refusal fallback | **Retain recorded LD-D2/C19 policy.** Tests reject a served-model mismatch and normalize refusals without switching models. Live echo/format remains a smoke-test question. |
| L2a/L2b split | **Retain.** No service/config/CLI/storage implementation is falsely claimed; L2 remains incomplete. |
| Public-only payload and environment credentials | **Retain.** Request bodies use the public prompt and fixed settings; no fixture/checker path enters the adapter's payload. Endpoint is pinned, redirects disabled and SDK retries zero. Fake-transport regressions pass. |
| Resource semantics | **Modify before approval:** resolve I1/I2 rather than presenting disclosed relaxed bounds as compliance with the original live profile. |
| Client lifetime and malformed responses | **Modify:** I3/I4 need targeted fixes and regressions. |

All approved pre-L2a source/tests/examples are byte-identical to the prior review inventory. The additions are the adapter, its test file and handoff; packaging adds only the optional SDK extra. DECISIONS/index/roadmap changes match the submitted scope. This is the first formal L2a review; there are no prior L2a issue closures to credit to implementation claims.

Earlier L1 I1–I5/R2-I1 closures remain supported by unchanged source and passing tests. Q02 (access/data/spend), Q05 (actual isolation adoption/qualification) and G1 (physical FPGA AC13/AC14) remain open. Live-service behavior, clean installation, Linux, async operation and real network cancellation were not independently tested. No RTL execution gate was opened.

## 4. API-key setup for the user

Create an API key in the official [Claude Console API keys page](https://platform.claude.com/settings/keys). The installed adapter reads only the backend environment variable **`ANTHROPIC_API_KEY`**, consistent with the [official Python SDK example](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python).

For the current Mac/zsh setup, open a VS Code terminal in the project root and enter:

```zsh
read -rs "ANTHROPIC_API_KEY?Paste your Anthropic API key: "
export ANTHROPIC_API_KEY
printf '\n'
.venv/bin/python -c 'import os; print("Key configured" if os.getenv("ANTHROPIC_API_KEY") else "Key missing")'
```

The prompt hides the value and the check prints only presence. This configures that terminal and applications launched from it, without writing a key into the repository or shell command history. The instructions were dry-run with a placeholder only; no real key was requested, stored or tested. Do not paste a key into chat or source files.

The adapter does **not** load `.env` files. A future app/CLI must be launched from the configured terminal to inherit the key. There is currently no live `generate` CLI path to run: existing `generate` remains mock/replay until L2b. Key setup itself is not a paid test or confirmation of account quota/spend; Q02 must be settled before any real request. Do not publish a credential in configuration examples, logs or the review handoff.

## 5. Prioritized correction and re-review acceptance

Claude should claim exact adapter/test/document paths and address **I1–I4** before L2b relies on the adapter. Preserve L1/offline behavior, fixed model/effort, zero retries, endpoint pinning, refusal policy and no-network tests.

The next handoff should include:

1. Byte bounds enforced before parser accumulation, including count/error bodies; boundary tests and evidence that oversized input stops early.
2. A truthful, reviewed overall-time contract with slow headers/body/caller budgets and cleanup tested. Any changed contract requires explicit decision/proposal documentation, not only a handoff caveat.
3. Deterministic owned-client release on all terminal paths, demonstrated by spies while retaining cancellation and failure classification.
4. Normalized malformed-stream failure for the reproduced SDK index error, without raw-error leakage or extra requests.
5. Permanent regressions that fail against this reviewed version, independent re-execution of the **nine reviewer cases**, full with/without-Icarus results and optional-SDK absence checks. Save a unique `M3L2A_ADAPTER_HANDOFF_R2.md`, index it and release ownership for Codex re-review.

This review changes only this new report, the history index and required roadmap entries. No application/test/config files, historical reviews/handoffs, credentials or Git references are modified. No dependency installation, paid API call, commit or push.

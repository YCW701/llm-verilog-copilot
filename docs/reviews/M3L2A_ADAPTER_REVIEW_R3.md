# M3 Live Demo L2a Independent Adapter Review R3

**Date:** November 23, 2026  
**Milestone / round:** M3 live demo, L2a Anthropic adapter corrections, R3  
**Reviewer:** Codex; independent of the adapter implementation and its submitted tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — L2a adapter only.**

The remaining original finding **M3L2A-R1-I2 is independently verified fixed** for the reviewed macOS scope. The earlier I1/I3/I4 fixes are retained. No Critical or Important implementation finding remains in this slice. The platform timing qualification and team adoption follow-ups below do not prevent L2b implementation under its own exact-file claim. This is not approval of the unfinished live application, a paid test, execution isolation or full M3/FPGA acceptance.

Reviewed [handoff R3](M3L2A_ADAPTER_HANDOFF_R3.md) against [review R2](M3L2A_ADAPTER_REVIEW_R2.md), [review R1](M3L2A_ADAPTER_REVIEW_R1.md), the live-demo plan and shared project contracts. This task edited review documentation only. No application, test, fixture, configuration or historical report changed; no dependency was installed, credential configured, paid API request made, generated RTL executed, Git reference changed, commit created or push performed.

## 1. Reviewed snapshot and preservation

HEAD remains `726ceafc5b09e4ed8ba352a556ca60731f4b93bc`. The adapter is uncommitted working-tree code; the review applies to these bytes, not a claim that HEAD contains them:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/providers/anthropic.py` | `6b98255870219935364faface7c7c8547ab4eb5e4ce18e57ad365fbac5e4ffa4` |
| `tests/unit/test_anthropic_provider.py` | `d17e3edc722660e64d0d06bfec260e361cc672010a7827a584eea238cc89d57b` |
| `pyproject.toml`, unchanged from R2 | `c1df0d1d58c93135f50c450eae353ffc7d700f80400265b84e38e7d5c7ebe57d` |

Comparison with the R2 review's file inventory confirms only the submitted adapter/test changes, decision/index/roadmap updates and new handoff. No files were removed. Earlier application modules, `tools/process.py`, L1 contracts, fixtures, packaging and historical reports/handoffs are byte-identical to the R2 inventory. The source diff is limited to resolver/address handling, its constructor test seam, required imports/constants and documentation; the verified body-size/client/decoder logic is unchanged.

Local scratch evidence: **`/private/tmp/capstone-m3l2a-r3-review.ooafiisq`**, abbreviated `S`. It contains before/after file inventories, Git references, logs/XML, independent probes, a hash-verified R2 source copy and `adapter.diff`. Scratch evidence is local and is not committed.

## 2. Independently executed checks

Existing environment: macOS, Python 3.14.6, pytest 9.2.0, installed Anthropic SDK 2.13.0, httpx2/httpcore2 2.16.2 and available Icarus tools. No installation or clean-environment compatibility claim is made.

The suite/focused/probe commands used:

```sh
S=/private/tmp/capstone-m3l2a-r3-review.ooafiisq
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Each command's output was redirected to the corresponding `<name>.log`. The full suite used the process-table permission needed by the existing signal/process-cleanup tests. Table selections and environment changes identify the exact variants:

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite; no selection argument | **1818 passed**, 96.36 s | `full` |
| Entire suite with `PATH=/usr/bin:/bin` | **1727 passed, 91 skipped**, 39.66 s; all skips identify missing Icarus tools | `no-icarus` |
| `tests/unit/test_anthropic_provider.py` | **137 passed**, 6.06 s | `focused` |
| Same adapter file with `PYTHONPATH="$S/sdk-hidden"`, whose scratch `anthropic/__init__.py` raises `ImportError` | **29 passed, 108 skipped**, 1.46 s; all skips identify the absent optional SDK | `hidden` |
| `$S/test_review_probes.py` | **15 passed**, 3.97 s | `probes` |
| Original unchanged R1 reviewer file `/private/tmp/capstone-m3l2a-review.fn0nqrky/test_adapter_probes.py` | **8 passed, 1 known test-model failure**, 2.24 s; explanation below | `prior-probes` |

Additional source-sensitivity commands deliberately omitted `-W error::SyntaxWarning` but retained `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider -q -rs`, scratch basetemp and JUnit output:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs \
  --basetemp "$S/current-sensitivity-tmp" \
  --junitxml="$S/current-sensitivity.xml" "$S/test_source_sensitivity.py"

REVIEW_USE_R2=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs \
  --basetemp "$S/r2-sensitivity-tmp" \
  --junitxml="$S/r2-sensitivity.xml" "$S/test_source_sensitivity.py"
```

Results: **current source: 4 passed** in 1.44 s; **hash-verified R2 source: 2 control passes, 2 expected defect failures** in 1.58 s. The old adapter hash is `1299ad8d446290ec3eecf35c572e60173562c47e09a08f1a3318554d969a3ad7`. These failures are behavioral, not missing-constructor/test-seam errors; see section 3.

The old R1 artificial stream still advances its own virtual clock by 0.75 s before each chunk while providing no timeout hook. Its 1-second assertion necessarily sees 1.5 s. As explained in R2, this bypasses the production socket enforcement and is not an implementation blocker. The current socket-level header/body trickle regressions pass. Do not falsify latency or modify historical evidence to make that artificial stream pass.

The old R2 resolver probe was **not run unchanged**: its in-process-only DNS replacement no longer protects the new child resolver. Equivalent scenarios were exercised safely through the new resolver boundary and real numeric connection path. Claude's whole-suite SDK-hidden run, large mutation/revert matrix, shim-based old-source matrix and 30-run cleanup/lookup measurements were read but not independently rerun or added to the counts above. This review's SDK-hidden execution covers the adapter file only.

## 3. Original findings and independently verified closure

| Original issue | Status | Evidence |
| --- | --- | --- |
| **M3L2A-R1-I1**, raw bodies unbounded before parsing | **Fixed; retained** | `anthropic.py:332` retains the pre-parser byte/encoding wrapper; count/error bodies still pass through it. Tests at `test_anthropic_provider.py:614`, `:641` and `:655` cover oversize, exact boundary and compression refusal. The two original independent size probes pass. |
| **M3L2A-R1-I2**, overall/caller deadline | **Fixed for reviewed scope** | Child lookup at `anthropic.py:302` uses the unchanged runner with the remaining timeout; endpoint/address handling at `:456`–480 recalculates the allowance for each connect and prevents starts after expiry. Author regressions and independent real-child/numeric-socket probes below pass. |
| **M3L2A-R1-I3**, owned-client release | **Fixed; retained** | Both operations retain `finally` closure and construction-error cleanup. Existing tracked-close tests and all three original independent tracked-close probes pass. Resolver timeout/interruption also releases the child and leaves the provider outcome normalized or interrupted as appropriate. |
| **M3L2A-R1-I4**, malformed SDK events escape | **Fixed; retained** | `_sdk_step` remains the narrow decoder boundary (`anthropic.py:616`); malformed-event tests and the original independent index-999 probe pass. Application payload bugs still propagate, and user cancellation remains a BaseException rather than a model failure. |

**Resolver and credential boundary.** The fixed command is `sys.executable -I -S -c <script> host port` (`anthropic.py:296`). `resolve_in_child` reuses `tools/process.py::run_process`, with a temporary directory, 4 KiB capture limit and a freshly built minimal environment. It accepts only a successful, untruncated, capture-error-free child result containing 1–8 valid numeric IP strings. Failure text is normalized; neither captured raw output nor an OS exception string is placed in provider errors. The `command`/resolver injection mechanisms are internal test seams, not public model/browser inputs.

The parent recomputes the time left after lookup before each numeric-address attempt. The underlying SyncBackend receives numeric addresses, so its own address-resolution loop no longer repeats the full host-name timeout. TLS retains `api.anthropic.com` for SNI/certificate verification. The author success tests also assert exactly one POST after address fall-through and one SDK operation. Address fall-through occurs before TLS/request transmission; it is not an inference retry. TLS/write/read failure does not return to this loop.

**Independent probes (15 cases):**

- Eight cases use the real SDK, HTTPTransport, SyncBackend and Python `socket.create_connection`, replacing only OS socket objects and resolution answers. Both generation and count cover immediate refusal, resolution ending exactly at the deadline with **no connection attempt**, one timed-out address exhausting the budget, and slow refusals receiving shrinking allowances **1.0, 0.6, 0.2** of the budget. Every fake socket obeys its supplied timeout and is confirmed closed.
- Four cases exercise the **default production child-resolver wiring**, substituting only a fixed child script that records its PID and sleeps. Generation and count return a deadline within a 0.5-second budget plus the proposed 0.25-second cleanup allowance. Interruption at 0.4 seconds propagates `KeyboardInterrupt` with an `interrupted` call record. In all four cases `os.kill(pid, 0)` raises `ProcessLookupError` after return, confirming the child is gone and reaped. No OS connection is allowed by the guard.
- One scripted-child probe confirms the child environment contains neither provider variable names nor the fake key, even when the parent environment contains them.
- Two provider-level probes confirm valid numeric output with a nonzero child exit, and invalid hostname output, become a normalized connection failure without proceeding to a socket connection.

**Independent behavioral sensitivity:** `test_source_sensitivity.py` loads the exact old R2 module without altering its implementation. For current source it supplies the address list through the new resolver hook; for old source the same list enters through its original `socket.getaddrinfo` path. Both versions retain the actual SyncBackend and Python address loop, with identical timeout-respecting fake socket behavior. Immediate-refusal controls pass in both. With each address refusing after 0.4 of the operation budget, R2 takes **1.2 s against 1 s** for generation and **12 s against 10 s** for count; both fail the same elapsed-time assertion. R3 stops at the budget and both pass. This directly distinguishes the correction without relying on a missing interface or a shim reimplementing the defect.

The current author regressions also cover early per-address timeouts within a longer budget, successful address fall-through with correct TLS identity, pinned-endpoint refusal, malformed/oversized lookup output, missing executable, real child timeout/interruption and the extended offline guard. Their assertions exercise the relevant behavior rather than merely reproducing implementation internals.

## 4. Non-blocking follow-up and limits

### M3L2A-R3-N1 — Minor: cleanup allowance requires host qualification

**Status:** deferred to live host/controller qualification; not a reproduced code failure.

**References:** `docs/DECISIONS.md:452` (revised LD-P13), `src/verilog_copilot/tools/process.py:228`–238 (existing kill/reap/join cleanup), `tests/unit/test_anthropic_provider.py:1017` (0.25 s allowance), `:1102` (operation-level child timeout).

The 0.25-second reserve is measured and independently passes on this Mac; it is not a hard real-time guarantee under arbitrary scheduling or on another OS. The unchanged runner waits for a killed leader to be reaped and has up-to-five-second pump joins for an exceptional pipe-holder situation. The fixed lookup script launches no descendants, so an unrelated pipe holder is not part of normal resolver behavior. Process startup/local processing also consumes time; a hypothetical unkillable kernel wait is outside this measurement. No such failure was observed.

**Action:** L2b/L4 must retain actual elapsed durations and reserve cleanup/processing time; before live demonstration on its final host, repeat timeout/interruption and successful-lookup checks there. If that host exceeds the allowance, update the recorded operating bound and reservation before relying on it. Do not infer a cross-platform guarantee or clamp recorded durations. This does not justify more process infrastructure in L2a.

**Other explicit limitations:** all service behavior is offline SDK/fake-transport evidence. The review's child scripts make no DNS request; the author suite additionally exercises numeric and `localhost` resolution. Claude discloses an earlier development run that made real DNS queries before extending the guard; this review did not independently audit that prior event. The current guard blocks uninjected child resolution, and no real API request is part of these checks. Real served-model identity, usage/refusal shapes, compression behavior, SSE sizes, service latency and account quota remain smoke-test questions. No clean installation, Linux qualification or kernel TLS test was performed. The private httpx2 backend hook remains pinned and fail-closed as reviewed in R2.

## 5. Decisions and next bounded task

| Decision / boundary | Review recommendation |
| --- | --- |
| **Revised LD-P13** | Technically acceptable for this host scope: withdrawn resolver/address exceptions, shrinking allowances and explicit cleanup/processing reserve. Team adoption remains pending; qualify the allowance before use on another host. |
| **LD-P14**, raw-body/identity-encoding policy | Retain the R2 technical recommendation to accept. Live encoding/framing remains unmeasured; do not bypass rejection to conceal incompatibility. |
| **LD-P15**, child-process resolution | Technically acceptable. Reuses the approved process runner, avoids abandoning a blocked thread, preserves credential separation and adds no dependency/framework. Team adoption remains pending. |
| **LD-D4**, spending policy | Already adopted. Preserve US$25 aggregate, US$5/session within it, US$1 trajectory reservation. No enforcement or account billing configuration is claimed by adapter approval. |
| Execution / artifact boundaries | Preserved. No controller/service/CLI/storage implementation or RTL gate was added or relaxed. Provider SDK logic stays in the adapter and subprocess execution stays in the runner. |

**Next:** Claude can claim and implement **L2b — the generate-only service/configuration/CLI/storage path** described in the existing live-demo plan. It should read this report and the approved L1 contracts, persist normalized call/usage/failure evidence, preserve model-generated provenance and the RTL execution block, and add end-to-end offline tests before handoff. Implement the adopted spending policy through the planned persistent reservation controls; do not substitute an in-memory counter or assume that provider billing caps have been configured.

Record team adoption or changes to consequential timing/body/resolver proposals in DECISIONS before treating them as confirmed integration policy. This review does not adopt them on the team's behalf. Q02 actual account/quota/data-use readiness remains partially open; Q05 execution isolation remains closed; required physical FPGA evidence G1/AC13–AC14 remains outstanding. Approval here is not the end-to-end live baseline or completion of M3.

**Acceptance for subsequent integration review:** preserve all I1–I4 regressions; exercise generate-only success, missing key, normalized provider/count failures and cancellation with sanitized, bounded stored evidence; prove no HDL tool is invoked and no trusted origin is invented; enforce the adopted spend controls and timing reservations; rerun relevant regressions and save a unique implementation handoff. Any material adapter/transport/runner change reopens review of the affected bounds. No paid smoke run is authorized by this report alone.

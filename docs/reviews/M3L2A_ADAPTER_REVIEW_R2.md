# M3 Live Demo L2a Independent Adapter Review R2

**Date:** November 23, 2026  
**Milestone / round:** M3 live demo, L2a Anthropic adapter corrections, R2  
**Reviewer:** Codex; independent of this adapter implementation and its regression tests  
**Verdict: CHANGES REQUIRED** — one Important issue remains: **M3L2A-R1-I2**. I1, I3 and I4 are independently verified fixed. This verdict concerns L2a; it does not revoke the earlier offline M1–M3 or L1 approvals.

Reviewed [Claude's R2 handoff](M3L2A_ADAPTER_HANDOFF_R2.md) against [review R1](M3L2A_ADAPTER_REVIEW_R1.md), the live-demo plan, shared architecture and decisions. No application, test, configuration, fixture or historical report was edited. No installation, real credential, live/paid request, generated-RTL execution, commit, push or tag change occurred.

## 1. Snapshot and independently executed checks

The checkout is uncommitted work on HEAD `726ceafc5b09e4ed8ba352a556ca60731f4b93bc`; review the actual files, not an assumption that HEAD contains this slice. The submitted adapter/test/packaging hashes match the handoff:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/providers/anthropic.py` | `1299ad8d446290ec3eecf35c572e60173562c47e09a08f1a3318554d969a3ad7` |
| `tests/unit/test_anthropic_provider.py` | `a7405cacc6c2875192cae35d8e8eedf30b856ef9d16c7ef4bce965531803c2c6` |
| `pyproject.toml` | `c1df0d1d58c93135f50c450eae353ffc7d700f80400265b84e38e7d5c7ebe57d` |

Environment: existing macOS `.venv`, Python 3.14.6, pytest 9.2.0, installed Anthropic SDK 2.13.0, httpx2/httpcore2 2.16.2, and locally available Icarus. Nothing was installed. Scratch evidence is under **`/private/tmp/capstone-m3l2a-r2-review.u3sw0l9p`** (`S` below); logs and JUnit XML are retained there. Scratch files are local evidence, not committed artifacts.

All pytest commands used this common prefix/options, with the command-specific arguments in the table:

```sh
S=/private/tmp/capstone-m3l2a-r2-review.u3sw0l9p
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to the corresponding `<name>.log`. The full suite used the same process-table permission required by the existing signal tests.

| Selection / environment modification | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite; no selection argument | **1781 passed**, 91.16 s | `full` |
| Entire suite with `PATH=/usr/bin:/bin` | **1690 passed, 91 skipped**, 35.24 s; every skip identifies missing Icarus tools | `no-icarus` |
| `tests/unit/test_anthropic_provider.py` | **100 passed**, 2.80 s | `focused` |
| Same adapter file with `PYTHONPATH="$S/sdk-hidden"`; a scratch `anthropic/__init__.py` raises `ImportError` | **16 passed, 84 skipped**, 0.30 s; every skip identifies the absent optional SDK | `hidden` |
| Original, unchanged `/private/tmp/capstone-m3l2a-review.fn0nqrky/test_adapter_probes.py` | **8 passed, 1 failed**, 1.77 s; see section 3 for the test-model limitation | `prior-probes` |
| New `$S/test_resolver_deadline.py`, additionally using `-s`, final `--basetemp "$S/resolver-final-tmp"` | **2 control passes, 4 expected defect failures**, 1.45 s; see section 2 | `resolver` |

The first draft of the new scratch probe referenced `LiveCallRecord.latency_s`; the field is `duration_s`. That draft was corrected and rerun. Its six AttributeErrors are reviewer test mistakes, **not implementation defects** and not counted above. Draft logs are separately labeled `resolver-draft-invalid-attribute.*`.

Claude's full-suite SDK-hidden run, old-source test run, safeguard-revert experiments and localhost TLS measurement were read but **not independently rerun**. They are not added to this review's executed counts. No live-service compatibility, billing, DNS outage or kernel TLS behavior was measured.

## 2. Remaining Important finding

### M3L2A-R1-I2 — Unresolved: DNS and address iteration still escape the overall deadline

**Severity:** Important; must fix before L2b relies on this adapter. This is the remaining part of the original I2, not a new issue ID.

**Project references:**

- `src/verilog_copilot/providers/anthropic.py:348` computes one allowance before calling the wrapped operation.
- `src/verilog_copilot/providers/anthropic.py:379`–382 wraps the entire `inner.connect_tcp(...)` call with that one allowance.
- `src/verilog_copilot/providers/anthropic.py:661` selects the installed `httpcore2.SyncBackend()` in production.
- `tests/unit/test_anthropic_provider.py:690` replaces the complete `connect_tcp` operation with one scripted wait; `:755` exercises the outer stack over that replacement.
- `docs/milestones/M3_LIVE_DEMO_PLAN.md:94` requires bounding overall inference time, capped by remaining trajectory time, rather than only idle waits.
- `docs/DECISIONS.md:452` proposes LD-P13's resolver/address exceptions; it is explicitly **not adopted**.

**Installed dependency path, inspected locally:** `httpcore2/_backends/sync.py:205` delegates to Python's `socket.create_connection`. In the installed Python's `socket.py:850`, that function calls `getaddrinfo` without a deadline, then loops over every returned address. At `socket.py:856`, each new socket receives the **same original timeout**. The outer wrapper does not run between these attempts. The dependency paths were `/Users/ycw/Desktop/Capstone/.venv/lib/python3.14/site-packages/httpcore2/_backends/sync.py` and `/opt/homebrew/Cellar/python@3.14/3.14.6/Frameworks/Python.framework/Versions/3.14/lib/python3.14/socket.py`.

**Independent reproduction:** the six scratch probes use the actual SDK, HTTPTransport, SyncBackend and Python `create_connection` loop. Neither adapter transport seam is supplied. Only OS resolution and socket construction are replaced, so no real DNS, socket connection or credential is used. Each fake socket records its timeout, spends at most that timeout and raises `socket.timeout`; all created sockets are confirmed closed. The resolver has no timeout parameter, matching the real function.

| Scenario | Inference, caller budget 1 s | Token count, budget 10 s |
| --- | --- | --- |
| Immediate connection refusal control | 0 s, normalized connection error; **passes** | 0 s, normalized connection error; **passes** |
| Resolution consumes three budgets, then one timed-out connect | **4 s**, normalized deadline; exceeds cap | **40 s**, normalized deadline; exceeds cap |
| Three resolved addresses, each connect respects its full socket timeout | **3 s**, normalized deadline; exceeds cap | **30 s**, normalized deadline; exceeds cap |

These are **controlled virtual-clock elapsed times**, not live latency measurements. They demonstrate the actual dependency's allowance propagation. Unlike a mock stream that ignores its timeout, each connect here obeys the exact timeout received; the real address loop repeats that allowance. A blocked resolver can also wait without any application-defined upper bound.

To reproduce, run the scratch test command from section 1. Its essential setup is:

```python
# Keep real socket.create_connection and the real SDK/HTTPTransport/SyncBackend.
# Replace socket.getaddrinfo with three scripted addresses; replace socket.socket
# with a fake whose settimeout(t) stores t and whose connect advances a virtual
# clock by t before raising socket.timeout. Supply no adapter transport seam.
p = AnthropicProvider(environ=FAKE_ENV, monotonic=virtual_clock)
p.generate(public_request, timeout_s=1.0)
assert p.calls[-1].duration_s <= 1.0  # currently 3.0 with three addresses
```

**Consequence:** returning `deadline` after the fact is correct classification but does not stop an in-progress resolution or enforce the promised operation/trajectory duration. Live generation, cancellation and reservation of time for subsequent stages can remain blocked beyond their limits. The handoff discloses the exceptions accurately; it does not implement the required bounds.

**Recommendation:** bound resolution and the full connection attempt sequence, then retain the improved per-read/write/TLS caps. Recompute the remaining allowance before **each** address attempt and refuse any new attempt after expiry. Put resolver blocking work behind a reviewed, bounded mechanism whose cancellation/cleanup is demonstrated; do not merely abandon an unbounded background thread or wait for an executor to join it. A bounded per-operation worker is another acceptable design if it owns and cleans up the request and preserves sanitized evidence, zero retries and ambiguous-charge handling. Claim any new exact files first; avoid introducing unrelated infrastructure.

Add permanent tests below the current `FakeNetwork` seam, retaining the real address-loop behavior or an equivalent faithful test. Cover slow/stalled resolution, multiple individually compliant address attempts, expiry immediately after resolution, both inference and count, ordinary success, cancellation and resource release. A finite guessed “resolver margin” cannot bound an unbounded resolver and is not an adequate fix.

## 3. Previously identified issues and regression assessment

| Original finding | R2 status | Independently verified evidence |
| --- | --- | --- |
| **M3L2A-R1-I1**, parser input/body bounds | **Fixed** | `_deadline_transport` at `anthropic.py:262` caps raw bodies before SDK parsing, including count/error bodies; transport-detected faults retain precedence. Tests at `test_anthropic_provider.py:603` reject oversized comments, incomplete events, count JSON and HTTP error bodies after at most one 512-byte crossing chunk. Exact-limit controls at `:630` pass. Compression tests at `:644` confirm identity is requested and compressed bodies are refused unread. Original two independent size probes now pass. |
| **M3L2A-R1-I2**, overall/caller deadlines | **Unresolved, partially corrected** | Dynamic phase timeouts and the socket wrapper correctly cap TLS/read/write waits in the new faithful fake-socket tests, including header/body trickles and count. The original before-headers probe now passes. DNS/address-loop reproduction above still exceeds both operations' caps. |
| **M3L2A-R1-I3**, deterministic owned-client release | **Fixed** | `_infer`/`count_input_tokens` close owned clients in `finally` (`anthropic.py:452`, `:491`); `_client` cleans up constructor failure at `:644`; `_quiet_close` at `:253` preserves primary outcomes and BaseException cancellation. Eight terminal-path cases at test `:840`, plus deadline/construction/close-error controls, pass. All three original independent tracked-close probes now pass. |
| **M3L2A-R1-I4**, malformed SDK events escape | **Fixed** | `_sdk_step` at `anthropic.py:515` narrowly normalizes foreign SDK decoder failures; `_stream` uses it around SDK consumption. Seven event mutations at test `:913` pass, including invalid index/order and absent/null data. Adapter-payload bugs at `:924` still propagate. The original independent index-999 probe now passes. |

**The remaining original probe failure is not an additional implementation finding.** Its `Slow.__iter__` advances the clock 0.75 s before each chunk and has no timeout/cancellation hook. It forces the adapter to regain control only at 1.5 s and then asserts elapsed time is at most 1 s. It cannot validate the new socket-level enforcement because it bypasses that layer. The adapter correctly records a deadline. Claude's replacement `body-trickle` test uses the real HTTPTransport/httpcore2 path over a timeout-respecting socket layer and passes at 1 s. Do not clamp recorded latency or weaken production behavior to satisfy the old artificial stream. Preserve the old review; use the faithful regression for this part of I2 and add the resolver/address regressions above.

The added tests substantively exercise the claimed size, resource and decoder fixes. They do not establish a whole-operation deadline because their replacement `connect_tcp` hides the production resolver/address loop. Tests that fail an older implementation solely because its constructor lacks a newly added test seam are not behavioral regression evidence; the handoff correctly makes that distinction.

## 4. Decisions, boundaries and limitations

| Item | Reviewer recommendation |
| --- | --- |
| **LD-P13 time contract** | **Modify before adoption.** Keep the shrinking per-wait caps, but remove the proposed unbounded resolver/address exceptions as a substitute for the overall deadline. A controller margin can cover bounded processing/cleanup overhead; it cannot guarantee a bound for this resolver. Update implementation and proposal consistently. |
| **LD-P14 raw-body contract** | **Accept technically**, pending team adoption. A shared 2 MiB raw-body cap before parsing is conservative and tested; explicitly rejecting compression avoids decoder expansion bypasses. The event-framing estimate is an assumption, not live evidence. Confirm service behavior during a later authorized smoke test; any adjustment needs review. |
| **httpx2 pin/private backend hook** | **Accept for this bounded slice**, pending the documented team decision. The pin matches the installed release; its metadata also pins httpcore2 2.16.2 on this host. The layout check fails closed and tests pass. Keep upgrade validation; a matching private layout alone is not a proof of deadline correctness. No new framework is needed. |
| **Owned transport lifecycle and SDK decoder boundary** | **Accept.** They address reproduced failures, preserve cancellation and avoid blanket catches around application logic. Injected transports are explicitly per-call owned. |
| **LD-D4 spending policy** | **Already adopted; preserve.** US$25 aggregate, US$5/session within it, US$1/trajectory reservation. This review neither reopens that decision nor claims enforcement/account billing controls exist. |

Adapter source retains the fixed model/effort, pinned HTTPS endpoint, disabled redirects/retries, environment-only credential input, sanitized failure records and public-only request boundary. SDK objects remain within the provider adapter. No controller/service/CLI/storage or RTL-permission change was introduced by these corrections.

Compared with R1's file inventory, the only source/test/packaging changes are the submitted adapter, its tests and `pyproject.toml`. Documentation differences are the new handoff/index/roadmap/decision updates plus Codex's separately authorized budget update to the live plan. No files were removed; earlier application modules, L1, fixtures and historical reviews are preserved. The handoff's prose counts these differences imprecisely; the independently compared file list, rather than that count, supports preservation.

Remaining limitations: all API behavior is offline SDK/fake HTTP/socket evidence on one macOS environment; no paid response, live model echo/usage/refusal format, actual compression behavior, kernel timeout qualification, clean installation or Linux test was performed. The 2 MiB policy can reject legitimate responses if live framing differs; that must be measured, not silently bypassed. The optional SDK's absence was checked only for the adapter file in this review, in addition to the full with/without-Icarus suites.

L2b is not implemented. Q02 account/quota/data readiness remains partially unresolved despite adopted spending policy. Q05 execution isolation remains closed, and required physical FPGA evidence G1/AC13–AC14 is outstanding. This is not an end-to-end live-model baseline or full M3 completion.

## 5. Prioritized handoff and next re-review acceptance

1. **Fix original I2** under an exact-file claim: bound DNS resolution and the entire address sequence for inference and count, with deterministic cancellation/cleanup. Preserve the verified I1/I3/I4 fixes and record truthful duration rather than clamping it.
2. **Add faithful permanent regressions** for the scenarios in section 2, success/control paths and cancellation. Demonstrate these tests fail this reviewed snapshot for the intended behavioral reason. Keep the production-stack read/header/body deadline tests.
3. **Revise LD-P13 and hand off** in a new uniquely named report (suggested `M3L2A_ADAPTER_HANDOFF_R3.md`). Include exact changed files, issue-by-issue status, commands/results and any bounded cleanup allowance; update index and release ownership. Do not overwrite R1/R2 history or claim the proposal is team-adopted.

For technical approval, the next review must independently confirm I2's resolver/address paths honor the requested overall bound with explicitly bounded cleanup overhead; no sockets/resolver workers remain active after timeout/cancellation; failures remain normalized and secret-free; the body/client/decoder regressions and full with/without-Icarus checks still pass; optional-SDK absence remains usable. No real key or paid call is required to close this issue.

L2b should rely on the adapter after this correction is reviewed. Technical approval will not adopt architectural proposals for the team, open Q05, authorize an unrequested paid test or satisfy FPGA acceptance.

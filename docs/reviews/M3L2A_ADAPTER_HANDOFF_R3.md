# M3 Live Demo L2a Implementation Handoff R3: Corrections for Adapter Review R2

**Date:** November 23, 2026
**Slice:** live demo L2a, Anthropic adapter ([plan](../milestones/M3_LIVE_DEMO_PLAN.md))
**Implementer:** Claude Code
**Addresses:** [M3L2A_ADAPTER_REVIEW_R2.md](M3L2A_ADAPTER_REVIEW_R2.md), CHANGES REQUIRED, the remaining Important finding **M3L2A-R1-I2** (name resolution and the address sequence escaped the overall deadline). Builds on [handoff R2](M3L2A_ADAPTER_HANDOFF_R2.md).
**Status:** I2 is claimed fixed. I1, I3 and I4 were verified fixed in review R2 and are unchanged. This is implementer evidence; Codex re-review is pending (rule 11). The contract changes are **proposals**: LD-P13 is revised and LD-P15 is new in [DECISIONS](../DECISIONS.md). Neither is adopted.

**Not done:** no paid or live API call and no real credential. No model-generated RTL was executed, nothing was installed, and nothing was committed or pushed. L2b has not started. Q02 account/data readiness, Q05 and G1 (AC13/AC14) remain open.

**Real DNS lookups during development (disclosure).** One intermediate adapter-test run, before the test guard described in section 3, used the new child-process lookup for real. It sent ordinary DNS queries for `api.anthropic.com` from this machine. No connection to the service was opened: the fake socket layer handled every connection, and there was no credential or request. The current suite cannot do this (section 3).

## 1. Changed files

| File | Change | SHA-256 (R2 → R3) |
| --- | --- | --- |
| `src/verilog_copilot/providers/anthropic.py` | Bounded name lookup and an address loop that rechecks the time left (section 2) | `1299ad8d…` → `6b98255870219935364faface7c7c8547ab4eb5e4ce18e57ad365fbac5e4ffa4` |
| `tests/unit/test_anthropic_provider.py` | 37 new tests, 1 existing assertion updated, offline guard extended (section 3); 137 tests | `a7405cac…` → `d17e3edc722660e64d0d06bfec260e361cc672010a7827a584eea238cc89d57b` |
| `docs/DECISIONS.md` | L2a corrections block only: status line, LD-P13 revised, LD-P15 added | — |
| `docs/reviews/M3L2A_ADAPTER_HANDOFF_R3.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | The L2a status line and one handoff row; my claim row (released) and one dated sentence | — |

**Unchanged:**
- `pyproject.toml` (still `c1df0d1d…`) and `src/verilog_copilot/tools/process.py`, which is reused as it is.
- **Diff against Codex's 203-file R2 inventory** (`/private/tmp/capstone-m3l2a-r2-review.u3sw0l9p/after.json`): exactly four files differ, the adapter, its tests, DECISIONS and ROADMAP. This handoff and the index row were added afterwards. Nothing was removed.

## 2. M3L2A-R1-I2: name resolution and the address sequence. **Fixed (claimed)**

**Root cause (as reproduced in review R2).** R2 capped the whole `connect_tcp` with one allowance and handed it to httpcore2's `SyncBackend`. That backend calls `socket.create_connection`, which:
- runs `getaddrinfo` with no timeout;
- gives every resolved address the same original timeout.

**Fix, in the socket-layer wrapper `_deadline_network` (`_Network.connect_tcp`).** The wrapper now connects by itself instead of delegating the lookup and address loop:

1. **Pinned endpoint only.** Anything other than `("api.anthropic.com", 443)` is refused before any lookup.
2. **Bounded lookup.** The host is resolved by `resolve_in_child(host, port, allowed)`, where `allowed` is the time left (capped by the connect phase timeout). Starting the lookup after the deadline is refused.
   - A lookup timeout becomes httpcore2 `ConnectTimeout`. If that cap was the deadline, the call is marked expired.
   - Any other lookup failure becomes `ConnectError`.
3. **Address loop.** Each resolved address is tried in order, as `create_connection` would.
   - Each attempt goes through the existing `bounded()` helper, so it gets the time left when it starts, and no attempt starts once the deadline has passed.
   - A refused address, or one that timed out within its own phase allowance, moves on to the next. A timeout caused by the deadline stops the loop.
   - **This is not a retry of the request.** httpcore2 calls `connect_tcp` and only then `start_tls` (`connection.py:118–142`), so the loop finishes before TLS and before any request byte is written. A TLS, write or read failure never moves to another address. httpcore2's own connect retries stay at 0 (default `retries=0`; `FakeNetwork.sleep` fails any test that would back off). So one operation still sends its request at most once. The multi-address tests assert `sdk_calls == 1`, and the fall-through test asserts exactly one `POST`.
4. **Numeric addresses below the wrapper.** The inner backend (production `SyncBackend`) only ever receives a numeric address, so its own `getaddrinfo` does no name lookup and its loop has one entry.
   - TLS still uses the origin host name for SNI and certificate checks (httpcore2 passes `server_hostname` from the origin, `connection.py:138`). This is checked by the `tls_names == ["api.anthropic.com"]` assertions.
   - TCP_NODELAY, socket options, closing a failed socket and the exception mapping stay in the unchanged `SyncBackend`/`create_connection` code.

**The bounded lookup (`resolve_in_child`, proposal LD-P15).** It runs `getaddrinfo` in a short-lived Python child (`sys.executable -I -S -c <script> host port`) through the existing reviewed runner `tools/process.py::run_process`, so no new process code was written. That runner:
- starts the child in its own process group, with a minimal environment built from scratch (`minimal_env()`: PATH, LC_ALL and LANG only; never the credential);
- waits at most `timeout_s`;
- on every exit path (completion, timeout, or an exception such as KeyboardInterrupt), kills the group and reaps the child before returning.

The parent accepts the child's answer only when the child:
- did not time out (otherwise `TimeoutError`);
- started and exited with status 0;
- wrote output that was not truncated at 4 KiB, with no capture error;
- produced a JSON list of 1–8 strings, each a valid IP address.

Anything else is `OSError`. The child's temporary directory is removed.

**Why a child process.** The review rejects an abandoned thread, and the OS resolver cannot be interrupted in-process. A process group can be killed and reaped, so the cleanup can be shown.

**Cleanup allowance.** LD-P13 now states that an operation ends within its budget, plus local processing, plus a **0.25 s** allowance for killing and reaping a lookup child still running at its timeout. The measured overhead (`$S/measure.py`, 30 runs of a child that never answers, 0.3 s timeout) was:

| Measurement (n = 30, this macOS host) | Min | Median | Max |
| --- | --- | --- | --- |
| Overrun past the lookup timeout (kill, reap, pump join, temp-dir removal) | 10.5 ms | 16.4 ms | 29.7 ms |
| Successful `localhost` lookup (spawn, resolve, parse) | 43.4 ms | 75.4 ms | 120.4 ms |

`run_process` joins its output threads for up to 5 s only if a process outside the group still holds the pipe. The lookup script starts no processes, so this does not arise.

**Test seam.** The new constructor parameter `resolver` (default `resolve_in_child`) replaces only the lookup step. It cannot be combined with `transport=`. The address loop, the deadline wrapper and the production `SyncBackend` stay in place under test.

**What is still not bounded, by design:**
- The few milliseconds of `fork`/`exec` before the child's timer starts. They count toward the processing time.
- A hypothetical child that survives SIGKILL (for example, stuck in an uninterruptible kernel wait). `run_process` would then wait for it. This was not observed.

## 3. Regressions

**Offline guard (autouse `offline` fixture).** It now also replaces `provider.resolve_in_child` with a function that raises `NetworkAttempted`, which is a BaseException. So a test that reaches the production lookup without injecting one fails loudly instead of resolving for real. The fixture already blocked in-process `getaddrinfo`, `create_connection` and `socket.connect`.

**Only real lookups in the suite:** `localhost` and `127.0.0.1` (hosts file and numeric parsing; no DNS server is contacted).

**Every other lookup test** uses one of:
- **`FakeResolver`:** follows its timeout like the real lookup, advancing a virtual clock.
- **A scripted child:** a real process that ignores its host argument.

**New tests (37).** "×2" means generate and count. Times are virtual unless marked real.

| Test | What it shows |
| --- | --- |
| `test_stalled_name_resolution_ends_at_the_deadline` ×2 | A lookup that never answers ends at the deadline (1 s / 10 s) as `deadline`. The lookup is given at most the budget, and no connection is attempted. |
| `test_no_address_attempt_starts_after_resolution_used_the_whole_budget` ×2 | A lookup that returns three addresses exactly at the deadline leads to no attempt, ending as `deadline`. |
| `test_each_address_attempt_gets_only_the_time_left` ×2 | Three addresses each refuse after 0.4 of the budget. Their allowances are 1.0, 0.6 and 0.2 of the budget, and the call ends at exactly the deadline. |
| `test_an_address_that_times_out_early_is_followed_by_the_next_within_the_deadline` | With a 25 s budget, the connect timeouts are 10, 10 and then 5 (the time left), and there is no fourth attempt. |
| `test_refused_addresses_fall_through_to_one_that_connects` ×2 | Refused, refused, then connected succeeds over the third address. TLS names the pinned host, and the connection is closed once. |
| `test_a_failed_name_resolution_is_a_connection_failure` ×2 | A lookup `OSError` ends as `connection`, with no attempt. |
| `test_socket_layer_connects_only_to_the_pinned_endpoint` | A different host or port is refused before any lookup. |
| `test_resolver_seam_cannot_be_combined_with_an_injected_transport` | The constructor raises `ValueError`. |
| `test_real_socket_backend_attempts_stay_within_the_deadline` ×2 × 3 | Review R2's scenario with the **real** `SyncBackend` and the **real** `socket.create_connection`: only socket objects are fake, and each follows the timeout it receives. In-process `getaddrinfo` accepts numeric addresses only. Results below the table. |
| `test_child_lookup_resolves_local_names` (real) | Real child: `127.0.0.1` returns `["127.0.0.1"]`, and `localhost` includes `127.0.0.1` or `::1`. |
| `test_a_stalled_child_lookup_is_killed_and_reaped_at_its_timeout` (real) | A child that sleeps for 60 s gives `TimeoutError` within 0.5 s to 0.75 s (the timeout plus the 0.25 s LD-P13 allowance). Afterwards, `os.kill(pid, 0)` raises `ProcessLookupError`, so the child is gone and reaped (a zombie would still accept signal 0). |
| `test_child_lookup_failures_are_os_errors` ×8 (real) | `OSError`, not `TimeoutError`, for: exit 3; valid output with exit 3; non-JSON; output over 4 KiB; 9 addresses; an empty list; a host name; a non-string. |
| `test_child_lookup_spawn_failure_is_an_os_error` (real) | A missing executable gives `OSError`. |
| `test_child_lookup_never_receives_the_credential` (real) | With `ANTHROPIC_API_KEY` set in the parent, the child's whole environment contains no `ANTHROPIC*` name and not the key value. |
| `test_operation_succeeds_through_the_child_lookup` ×2 (real) | A real child answers `192.0.2.7`, and the operation succeeds over that address. |
| `test_a_stalled_child_lookup_ends_the_operation_at_its_deadline` ×2 (real) | With a real clock and a 0.5 s budget: `deadline`, `duration_s` ≤ 0.5 + 0.25 (the LD-P13 allowance, which the tests use as their bound), no connection attempt, and the child reaped. |
| `test_interrupting_a_child_lookup_reaps_the_child` ×2 (real) | SIGALRM raises `KeyboardInterrupt` 0.4 s into a stalled lookup. The interruption propagates, the call is recorded as `interrupted`, there is no attempt, and the child is reaped. |

**`test_real_socket_backend_attempts_stay_within_the_deadline` scenarios:**
- **Immediate refusal (control):** `connection`; 3 sockets; 0 s.
- **Every connect times out:** `deadline` at the budget; one socket with timeout equal to the budget.
- **Every connect refuses slowly:** `deadline` at the budget; socket timeouts 1.0, 0.6 and 0.2 of the budget.
- **In all three scenarios,** every socket is closed.

**Updated:** the success test over the capped socket layer now expects the inner layer to receive the resolved numeric address (`192.0.2.1`) and TLS to name `api.anthropic.com`. The `via_network` helper injects a `FakeResolver` by default.

**Kept unchanged:** the production-stack read, header, body and silent-peer deadline tests, and every I1/I3/I4 regression.

## 4. Executed commands and results

**Environment:**
- macOS; Python 3.14.6; pytest 9.2.0; Icarus 13.0.
- The existing `.venv`: `anthropic` 2.13.0 and `httpx2`/`httpcore2` 2.16.2. Nothing was installed.
- `PYTHONDONTWRITEBYTECODE=1`.
- Scratch directory: `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2ar3`. Logs and JUnit XML are kept there.

**Options:** `-p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$S/<name>-tmp"`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest $O --junitxml=$S/full.xml` (whole suite) | **1818 passed**, 114.5 s |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest $O --junitxml=$S/noicarus.xml` | **1727 passed, 91 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONPATH=$H .venv/bin/python -m pytest $O --junitxml=$S/hidden.xml`, where `$H` is the R2 scratch `sdk-hidden` directory whose `anthropic/__init__.py` raises `ImportError` | **1710 passed, 108 skipped**. Every skip is "optional Anthropic SDK ('live' extra) not installed". |
| Same, `tests/unit/test_anthropic_provider.py` only | **29 passed, 108 skipped**. The 13 lookup and seam tests that need no SDK still run. |
| `.venv/bin/python -m pytest $O tests/unit/test_anthropic_provider.py` | **137 passed**, 6.1 s |
| Codex's R1 probes, unchanged (`/private/tmp/capstone-m3l2a-review.fn0nqrky/test_adapter_probes.py`, SHA `eba3a4e7…`) | **8 passed, 1 failed**. Same as review R2: the artificial per-chunk stream that review R2 accepted as a test-model limitation. These probes use the injected-transport seam, so they make no lookup. |
| After the runs: `ps -axo pid,command` for a sleeping child, `getaddrinfo` or `vvp` | 0 processes left |

**Codex's R2 scratch probe was not run, deliberately.** `/private/tmp/capstone-m3l2a-r2-review.u3sw0l9p/test_resolver_deadline.py` replaces the in-process `socket.getaddrinfo`, which the production path no longer calls for the host name. Run unchanged against this adapter, it would start the real child lookup and make a **real DNS query** for `api.anthropic.com`. Its result would then depend on the network.

Its scenarios are ported faithfully as `test_real_socket_backend_attempts_stay_within_the_deadline`:
- the same real `SyncBackend`/`create_connection` path, three addresses and fake sockets that follow their timeouts;
- the address list comes from `FakeResolver` instead of a patched `getaddrinfo`;
- the "slow-dns" case maps to `test_stalled_name_resolution_ends_at_the_deadline` (virtual clock) and `test_a_stalled_child_lookup_ends_the_operation_at_its_deadline` (real child).

### 4.1 New tests against the reviewed R2 adapter

To show that the new tests fail on the reviewed snapshot for the behavioural reason, I ran them against R2's adapter (`1299ad8d…`, copy at `$S/r2snap/anthropic.R2.py`) in `$S/r2shimtree`, with the pytest plugin `$S/shim/r2shim.py`.

- **What the shim does:** it maps the new `resolver` parameter onto R2's real production connect path. It resolves with no timeout (R2's `getaddrinfo`), then tries every address with the same original timeout (R2's `create_connection` loop). For the real-socket test it routes name lookups into in-process `getaddrinfo`. It adds no new behaviour.
- **Command:** `cd $S/r2shimtree && PYTHONPATH=$S/shim:$S/r2shimtree/src .venv/bin/python -m pytest -p r2shim -p no:cacheprovider -q -rf tests/unit/test_anthropic_provider.py`
- **Result:** **30 failed, 106 passed** (log `$S/r2shim.log`).

The exit-status case was added after this run, so the R3 file has 137 tests. The `sdk_calls == 1`/single-`POST` assertions and the 0.25 s test allowance (previously 0.5 s) were also added after this run and after the revert runs in section 5. They tighten assertions without changing behaviour, so those two runs were not repeated; every suite in the table above was rerun afterwards.

| Failures under R2 | Count | Reason |
| --- | --- | --- |
| Behavioural (the review's defect) | 11 | Stalled lookup: duration 1e9 s against a 1 s / 10 s budget. Attempts after a lookup that used the whole budget. Per-address allowances: R2 gives each address the full budget and ends as `connection` at 1.2× the budget. Four addresses: 40 s against 25 s. Real `create_connection`: 3 s against 1 s and 30 s against 10 s, and slow refusals as `connection` at 1.2× the budget. |
| Structural | 2 | R2 has no endpoint check, and its `_deadline_network` signature differs. R2 has no `resolver` parameter. |
| Mechanism absent in R2 | 17 | The child-lookup tests (11 direct, 6 through the provider). |
| **Controls passing under R2** | 6 | Fall-through to a working address ×2, failed lookup ×2, immediate refusal ×2. |

## 5. Single-safeguard reverts

`$S/reverts3.py` removes one safeguard at a time in a copy of the tree (`$S/r3tree`) and runs the adapter tests. Results are in `$S/reverts3.txt`.

| Safeguard removed | Result |
| --- | --- |
| Lookup gets the time left (passed `inf` instead) | 4 failed |
| Each address attempt gets the time left (passed the first allowance to all) | 9 failed |
| A lookup timeout is a timeout (not caught as such) | 4 failed |
| Child timeout raises `TimeoutError` (raised `OSError`) | 3 failed |
| Pinned endpoint only | 1 failed |
| Numeric address handed to the inner backend (passed the host name) | 15 failed |
| Minimal child environment (passed `os.environ`) | 1 failed |
| IP-address validation of the child's output | 1 failed |
| At most 8 addresses | 1 failed |
| Child exit status checked | 1 failed (after adding the "valid output, exit 3" case; before it, uncaught) |
| `resolver`/`transport` exclusivity | 1 failed |
| Socket-layer cap installed at all (R2 safeguard, rechecked) | 28 failed |
| Stop the loop once expired | **Not caught** (redundant) |
| A capped lookup timeout marks expiry | **Not caught** (redundant) |
| Output-truncation flag checked | **Not caught** (redundant) |

**Caught: 12 of 15.** The three uncaught removals are redundant layers:
- **Stop the loop once expired:** `bounded()` refuses every attempt after the deadline anyway.
- **A capped lookup timeout marks expiry:** a timeout at or after the deadline is classified as `deadline` by time.
- **Output-truncation flag checked:** the runner keeps at most 4 KiB, so truncated output also fails JSON parsing.

## 6. Issue status

| Issue | Status | Evidence |
| --- | --- | --- |
| M3L2A-R1-I1 raw body bound | Fixed (verified in R2); unchanged | I1 regressions pass; R1 probes |
| M3L2A-R1-I2 overall deadline | **Fixed (claimed)** | Sections 2–5 |
| M3L2A-R1-I3 owned-client release | Fixed (verified in R2); unchanged | I3 regressions pass |
| M3L2A-R1-I4 malformed SDK streams | Fixed (verified in R2); unchanged | I4 regressions pass |

**Decisions:**
- **LD-P13:** revised as review R2 recommended. The resolver and address-loop exceptions are withdrawn, and the measured cleanup allowance is stated.
- **LD-P15:** new. It proposes the child-process lookup.
- **LD-P14:** unchanged.

All three are proposals pending Codex re-review and team adoption.

## 7. Limitations and carried items

- **Measured on one machine only.** All evidence is offline, on one macOS host. The cleanup allowance is a measurement there, not a guarantee on Linux or a loaded CI host; the 0.25 s value is about 8× the measured maximum.
- **Unmeasured until the first authorized Q02 smoke test:** real DNS latency through the child, the identity-encoding behaviour, live SSE sizes and model latency.
- **Cost of each operation:** a lookup now adds one child process to each operation, about 75 ms locally. L4 should count it in its timing.
- **IPv6 link-local addresses** with a scope suffix are passed through as the child reports them. Not relevant to the pinned public endpoint, and not tested.
- **The private httpx2 layout hook and the `httpx2==2.16.2` pin** (LD-P13) are unchanged.
- **Carried open items:** L2b is not started; Q02 account/data readiness, Q05 isolation and FPGA G1 (AC13/AC14) remain open. This is not an end-to-end live baseline.

## 8. Next step and ownership

The ROADMAP claim "M3 live demo L2a — R2 corrections (I2 resolver/address bound)" is **released**. Next is Codex's independent re-review, `M3L2A_ADAPTER_REVIEW_R3.md`. L2b waits for technical approval of the adapter.

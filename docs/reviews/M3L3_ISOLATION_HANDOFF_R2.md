# M3 Live Demo L3 Implementation Handoff R2: Corrections for Isolation Review R1

**Date:** November 30, 2026
**Slice:** live demo L3, isolated Icarus backend
**Implementer:** Claude Code
**Addresses:** [M3L3_ISOLATION_REVIEW_R1.md](M3L3_ISOLATION_REVIEW_R1.md), CHANGES REQUIRED: Critical **M3L3-R1-C1**, Important **I1**, **I2**, **I3** and Minor **N1**. Builds on [handoff R1](M3L3_ISOLATION_HANDOFF_R1.md).
**Status:** all five are claimed fixed. This is implementer evidence; Codex re-review is pending (rule 11). LD-P19 in [DECISIONS](../DECISIONS.md) is revised, with a new profile digest, and is still **not adopted**. The registries stay empty, so **model-generated RTL stays blocked**.

**Not done:**
- No model-generated RTL was executed.
- No paid call, no commit.
- `sandbox/Dockerfile`, `sandbox/worker.py` and the worker image are unchanged (image ID `bfe3fe13…`).
- No change to `live_models.py`, M1's gate or any other slice.
- No network use in this round: no build or pull.

## 1. Changed files

| File | Change | SHA-256 (reviewed R1 → R2) |
| --- | --- | --- |
| `src/verilog_copilot/tools/isolation.py` | I1 identity binding, C1 attach record, I2 independent cleanup, I3 strict envelope | `d894c450…` → `cdbc8e044aae4dc90c03f769cda2f706ebe509cf0278717bf4f1dbbe3758ad9d` |
| `src/verilog_copilot/tools/isolated_simulation.py` | C1 attach and started checks, I3 strict process facts, N1 output-directory precondition and exclusive log writes | `8fe5662e…` → `259e538c832929e78adb257c0d3ece8786abb890821bb159677299002e6b9f49` |
| `tests/unit/test_isolation.py` | 108 cases (69 → 108): the review's probes ported, plus controls | `d7e995ae…` → `1974ec3a011daef13182b11d5279cbb53a739a560d7f43f0061e17d052fbe1a1` |
| `tests/integration/test_isolated_icarus.py` | 28 cases (25 → 28): real-engine identity refusals, profile naming the daemon; the host-M1 comparison uses a separate output folder | `2cc6d4e2…` → `ea64ed5cfc574d7abe156144b561562086fa74321c4566ac5f209a1b2670cabe` |
| `docs/DECISIONS.md` | The LD-P19 row only | — |
| `docs/reviews/M3L3_ISOLATION_HANDOFF_R2.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | L3 status line and one handoff row; my claim row (released) and one dated sentence | — |

## 2. Issue by issue

### M3L3-R1-C1: failed attach or capture could still pass. **Fixed (claimed)**

**`launch`** now keeps the host's own `docker start --attach` process record (`LaunchResult.attach`). It also records whether `start` was invoked at all (`started`).

**`verify_isolated`** treats the run as `unknown` / `infrastructure_error`, with a receipt and cleanup still attempted, unless the attach record shows:
- no spawn error;
- no capture errors;
- no timeout;
- no signal;
- exit 0.

The container's own exit code, the OOM flag and the output bound are still checked as before.

**Never started:** a launch that never started (for example, the deadline passed during the identity check, `create` or `inspect`) is an infrastructure error **without** a receipt, and its message says the worker never ran.

**Tests:**
- **Attach faults:** capture error, CLI exit 125, CLI signal 9 and spawn error are each an infrastructure error (`test_a_failed_host_attach_or_capture_is_never_a_pass`), running the real launcher over a fake CLI.
- **Missing evidence:** no attach record, or not started, is never a pass.
- **Control:** the full-pipeline run still passes.

### M3L3-R1-I1: the actual runtime was not bound to the profile. **Fixed (claimed)**

**What the profile now names:**
- **`runtime`:** the daemon's installation ID, `docker-desktop daemon a891c321-e764-4601-9158-4ccb514bb081`.
- **`runtime_version`:** the engine, `docker 29.9.3 linux/arm64`.

**What each launch checks:** first, within the deadline, `docker info` (the ID) and `docker version` (engine, OS and architecture). It refuses **before creating anything** unless both equal the profile's values. An unavailable or malformed identity is refused too.

**Effect:** the profile digest now binds this one daemon on this one host.
- **New digest:** `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952`. It replaces `01d3127c…`, which named no daemon.
- **Requalification:** an engine upgrade, another host or a Docker Desktop reinstall changes the identity. That needs a new, separately qualified profile.
- **The binding is small:** no attestation service, just the daemon's own ID compared on every launch.

**Tests:**
- **Fake engine:** another platform, an upgraded engine, another daemon and a missing ID are each refused before `create`. A profile claiming `docker 0.0.0 linux/amd64` is refused.
- **Real Docker:** Codex's reproduction (a profile claiming `docker 0.0.0 linux/amd64`), and a profile naming another daemon, are both refused by the actual 29.9.3 engine with no receipt and no container (`test_a_profile_for_another_runtime_is_refused_by_the_actual_engine`).
- **The profile itself:** a further test checks that the proposed profile names this daemon and engine.

### M3L3-R1-I2: a cleanup exception skipped removal and could mask cancellation. **Fixed (claimed)**

Cleanup (`_cleanup`) attempts each of three steps regardless of the others' failures, each bounded by its 10 s allowance:
1. the exit-state read;
2. `docker rm --force`;
3. the confirming listing.

**Ordinary errors** are recorded in `cleanup_errors` and make `cleanup_ok` false, so the run is an infrastructure error. They never propagate.

**A cancellation during cleanup** is held until the remaining steps have been tried. It is re-raised only if nothing else is already propagating, so the original error or interruption always wins.

**Removal is bounded attempts, not a guarantee.** With an unreachable daemon, the host cannot ensure removal. It can only ensure bounded attempts and a fail-closed result; LD-P19 now says so.

**Tests:**
- **One step fails:** a `PermissionError` in the state read, the removal or the confirmation still leaves all three calls attempted, and fails closed.
- **Interruption plus a cleanup error:** a `KeyboardInterrupt` in `start` followed by a state-read error propagates the interruption, after `rm` and `ps`.
- **Interruption during cleanup:** an interruption raised during removal still lets the confirmation run, then propagates.
- **Two interruptions:** with two interruptions (one in `start`, one during cleanup), the **first** propagates.

### M3L3-R1-I3: malformed worker facts escaped or were accepted. **Fixed (claimed)**

**Envelope:** it is parsed with the project's strict JSON parser (`repair_storage.parse_strict_json`). That rejects duplicate keys, NaN and Infinity, and oversized integers. It must be exactly one line.

**Process facts** are fully checked before any record is built:
- `argv` names the stage's tool;
- `exit_code` and `signal` are real integers (never booleans), with a positive signal;
- a negative exit code is deliberately turned into a signal;
- the process ends in **exactly one** way: an exit, a signal, a timeout or a non-empty spawn error;
- the duration is a finite, non-negative number and not a boolean;
- for each log, the size, the truncation flag and the decoded length must agree;
- `compiled_output` is a boolean.

Anything else is a `ValueError` inside verification, so the run is `unknown` / `infrastructure_error`. A "host bug" (`IsolationError` from the final consistency check) is now reserved for genuine internal faults.

**Tests:** 13 mutations are each an infrastructure error. These are the review's five (NaN, boolean duration, missing exit, exit plus signal, duplicate key) and eight more (infinite or negative duration, timeout with an exit, zero signal, boolean exit, size mismatch, false truncation, empty spawn error). The normal pass control still passes.

### M3L3-R1-N1: output directory precondition. **Fixed (claimed)**

`verify_isolated` now raises `IsolationError` before doing anything unless `out_dir` is an existing, empty directory that is not a symlink. Logs are created with `O_CREAT | O_EXCL | O_NOFOLLOW`, so they never replace or follow anything; a failure is an infrastructure error.

**Tests:**
- **Bad folders:** a missing folder, a folder holding earlier evidence, a symlinked log file and a symlinked folder are each refused. The outside sentinel and the earlier evidence are unchanged.
- **The writer itself:** refuses an existing file and a symlink.

## 3. Codex's probe file, unchanged

`/private/tmp/capstone-m3l3-review.1lngisyw/test_review_probes.py` (SHA `ad35af21…`): **10 passed, 3 failed (explained below)**.

**Why three of them fail.** The file's fake Docker reports version `999.0.0 linux/amd64` to every probe, including its "valid control". With I1 fixed, that version no longer matches the profile, so:
- **The control** is refused before `create`.
- **The two cleanup probes** expect `rm` and `ps` calls, and an interruption from `start`. The launch now stops before any container exists, so there is nothing to remove and no `start` to interrupt.

This is the I1 refusal working, not a C1 or I2 regression. Each of the three is ported into the suite with a fake that reports the profile's own version and daemon (`PipelineDocker`), and passes there:
- `test_the_full_pipeline_control_passes`;
- `test_each_cleanup_step_is_attempted_despite_the_others_failing[state-io]`;
- `test_a_cleanup_failure_never_replaces_an_interruption`.

**The other 10 pass unchanged:** the three C1 faults, the I1 mismatch, the five I3 mutations and the N1 sentinel.

## 4. New tests against the reviewed R1 sources

**Setup:** `$S/r1tree` holds the exact reviewed `isolation.py` (`d894c450…`) and `isolated_simulation.py` (`8fe5662e…`) plus the corrected tests. The plugin `$S/shim/l3_r1_names.py` only adds names the tests reference: the `RUNTIME_PREFIX` constant, and two `LaunchResult` fields that the reviewed verifier never reads.

**Result** (`test_isolation.py` at 105 cases, before the last two additions): **32 failed, 73 passed.**

**The failures are behavioural.** By category, from the log's assertion lines (one test can produce two):
- **A pass where `infrastructure_error` was expected:** the attach faults, a missing attach record, identity mismatches and malformed facts (15 lines).
- **Malformed facts escaping** as "host bug" `IsolationError`s.
- **Raw `PermissionError` or `KeyboardInterrupt`** coming out of cleanup.
- **The output-directory precondition not enforced** (`DID NOT RAISE`, a missing folder).
- **A 93 s pre-cleanup budget against 63 s.**
- **Cleanup call sequences without `ps`,** and a compile timeout reported where an infrastructure error was expected.

**Structural:** the exact call-sequence test, which expects the new `info`/`version` calls, and the missing-folder case.

**Passing on R1 as controls:** negative duration, boolean exit and empty spawn error (the old code already rejected them), plus the earlier R1 tests.

## 5. Single-safeguard reverts

`$S/reverts2.txt` and the follow-up rows (unit tests, `$S/tree`):

| Removed | Failures |
| --- | --- |
| I1 identity compared | 4 |
| I1 daemon ID required | 4 |
| C1 attach evidence checked | 5 |
| C1 started required | 1 |
| I2 cleanup steps independent | 2 |
| I2 primary error preserved | 1 (after adding the two-interruption test) |
| I2 cleanup errors fail closed | 3 |
| I3 strict JSON | 2 |
| I3 exactly one ending | 3 |
| I3 finite non-bool duration | 1 |
| I3 size/truncation consistency | 2 |
| N1 output-directory precondition | 4 |
| N1 exclusive no-follow write | 2 (after adding the direct writer test) |
| Deadline spent before image inspection | 1 |
| I3 `compiled_output` type | **Not caught** (redundant) |

**Caught: 14 of 15.** The `compiled_output` type row is redundant: a non-`True` value already makes the compile stage a tool error, which is an infrastructure error.

**The R1 probe revert pairs** (network, read-only, capabilities, no-new-privileges, swap, processes, scratch) were not rerun. `create_argv` and `check_container` are unchanged in this round.

## 6. Executed commands and results

**Environment:** as handoff R1: macOS 27.2.1 arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0, Docker Desktop 29.9.3, the existing `.venv` and the existing worker image.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l3`, logs in `$S/r2runs`.
- **Options:** every command spells out `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Selection | Result |
| --- | --- |
| Whole suite, Docker and Icarus | **2057 passed (2015 at R1 + 42 new)** |
| Whole suite, `PATH=/usr/bin:/bin` | **1962 passed, 95 skipped. Every skip is "iverilog and/or vvp not found on PATH"; the Docker tests still ran** |
| Whole suite, SDK hidden | **1933 passed, 124 skipped. Every skip is the missing optional SDK** |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2029 passed, 28 skipped. Every skip is "isolation tests disabled (VC_ISOLATION_TESTS=off)": all 28 integration cases; the 108 unit cases run** |
| The two L3 files | **136 passed, 34.0 s** |
| After the runs | **0 labelled worker containers; no `.pytest_cache`; 0 host HDL processes** |

## 7. Limitations

All of handoff R1's limitations stand. Changes and additions:
- **The new profile digest needs requalification of record:** `f7a96dc7…` must be the one Codex verifies. The old `01d3127c…` is superseded.
- **The daemon ID changes on a reinstall or factory reset:** that blocks execution until a new profile is qualified, which is fail-closed and intended.
- **The identity is the daemon's own report:** it is compared on every launch, but the host cannot authenticate it beyond the local socket it talks to.
- **Cleanup can only be attempted:** with an unreachable daemon, removal can only be attempted, with bounded time and a fail-closed result.
- **Process facts are still self-reported:** they come from the trusted worker inside the same container as the candidate. The host now cross-checks its own attach record, the container state and the facts' internal consistency.

## 8. Next step and ownership

The ROADMAP claim "M3 live demo L3 — R1 corrections (C1, I1, I2, I3, N1)" is **released**. Next is Codex's re-review, `M3L3_ISOLATION_REVIEW_R2.md`.

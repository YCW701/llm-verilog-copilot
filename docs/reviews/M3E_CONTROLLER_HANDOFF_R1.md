# M3-E1 Implementation Handoff R1: Bounded Repair Controller

**Date:** November 23, 2026
**Milestone and slice:** M3, slice M3-E part 1, the repair controller. Part 2, the `repair` CLI, follows under a separate claim after this review.
**Implementer:** Claude Code
**Builds on:** the approved M3-A ([R2](M3A_CONTRACTS_REVIEW_R2.md)), M3-B ([R2](M3B_FEEDBACK_REVIEW_R2.md)), M3-C ([R1](M3C_SEQUENCES_REVIEW_R1.md)) and M3-D ([R3](M3D_STORAGE_REVIEW_R3.md)) slices.
**Status:** Implemented and tested. This is implementer evidence, not an independent review. The CLI (E2), the full M3 acceptance matrix (M3-F) and the FPGA track are not started.

**Why M3-E is split.** Every earlier slice needed at least one correction round. Reviewing the controller before the CLI keeps each round small, and `cli.py` is a shared, approved M2 file that needs its own claim.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_controller.py` | New. `run_repair`, the preflight, per-attempt trust, the resource checks before verification, and the injection points for tests. |
| `tests/unit/test_repair_controller.py` | New. 47 test cases, 14 of them with real Icarus. |
| `docs/DECISIONS.md` | One dated §9 note. It records the user's M3C-R1-N1 decision (adopted) and proposes M3-P9, the feedback-budget preflight. |
| `docs/reviews/M3E_CONTROLLER_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3 status line. |
| `docs/ROADMAP.md` | My claim row only, now released. |

**Unchanged.** These approved modules keep their hashes:

| File | SHA-256 prefix |
| --- | --- |
| `controller.py` (M2) | `83657781` |
| `cli.py` | `f2ccf45b` |
| `repair_storage.py` | `e73462ec` |
| `repair_models.py` | `32b7427e` |
| `feedback.py` | `8837d918` |
| `models.py` | `b3720363` |

`repair_prompts.py`, `repair_mock.py`, `repair_sequences.py`, the registry, the fixtures and the M1/M2 tests are also unchanged. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

**User decision (M3C-R1-N1).** The user adopted test-double coverage: "Use the recommended test-double approach. Test default-limit exhaustion at controller level and demonstrate real CLI exhaustion with the existing one-repair sequence. Document which evidence uses mocks versus real Icarus. No registry change is needed for this slice." It is recorded in DECISIONS §9.

## 2. Design (`repair_controller.run_repair`)

**Preflight.** These checks run before any provider call or run file, and failures raise `ConfigError`:
- `check_repair_config` and the task check;
- the sequence must be registered for this task;
- the sequence must run under its own repair count. That closes the M3-C obligation; other limits may still be lowered;
- **M3B-R2-N1**, proposed as M3-P9: `max_feedback_bytes` must be at least `feedback_budget_floor(limits)`. That is the minimal record with the largest omitted count the captured streams can produce: 107 bytes at the default limits. After this check a `FeedbackBudgetError` is an invariant violation that leaves the run incomplete; it is not a new stop reason, and the M3-A contract is unchanged;
- the verification context must belong to the task.

**Then:** the Git revision is collected (with M2's `collect_code_revision`) before `RepairRun.create`, and the manifest and public task are written.

**Each attempt runs these steps in order:**

1. **Request.** The initial M2 request, or the repair request built from the previous verified bytes with M3-B feedback and prompt.
2. **Stop before invoking.** A repair request that fails `prompt_budget_problems`, or that is reached after the deadline, is stored, closed as `NOT_INVOKED` and never sent (`prompt_budget_exceeded` or `deadline_exceeded`).
3. **Invocation.** Exactly one call. Provider exceptions and inconsistent envelopes become a normalized `internal_error` response, as in M2.
4. **Provider-stage outcome.** A provider failure is recorded and stops the trajectory.
5. **Extraction.** On failure, a record without bytes is stored and the trajectory stops.
6. **Repeat check.** The first repeated candidate hash halts immediately, before any interface check, trust decision or verification.
7. **Interface and admission.** These are M2's `validate_interface` and the M1 screen; a failure stops the trajectory.
8. **Trust, re-derived for this attempt** by `reviewed_trust`, which mirrors M2's reviewed-fixture rule:
   - the attempt's scripted case must exist for the task;
   - the response's raw sha256, byte count and finish reason must equal the registry pins;
   - `reviewed_evidence(case, extracted bytes)` must match.

   Anything else is `provenance_blocked` and never runs. Sequence expectations are never read at run time.
9. **Resource checks before verification:**
   - **Time:** `verify` starts only if the remaining trajectory time covers both version probes (2 × 10 s) plus the compile and simulation caps. Otherwise the attempt halts with `deadline_exceeded`.
   - **Space:** the remaining stage budget must cover `verification_estimate`, which is the candidate copy, four streams at `max_stream_bytes`, four version-probe logs, a 64 KiB record allowance and a 1 MiB `sim.vvp` allowance. Otherwise the attempt halts with `artifact_budget_exhausted`.

   This is an estimate, not a disk cap: M1 still writes `sim.vvp` without a bound, and storage refuses oversized evidence only after it is written.
10. **Verification.** M1 `verify` runs with `origin=team_authored` and `SimulationLimits` taken from the repair limits; the result is stored.
11. **Next step.** `decide_after_attempt` returns passed, a non-repairable or provider stop, `repair_budget_exhausted`, the deadline, the artifact budget, or "continue".

**Completion:** the sealed trajectory and the result are published with `RepairRun.finish`, after the M3-A/D joint validation.

**Test injection.** `provider`, `clock`, `verifier` and `trust` are keyword parameters of `run_repair`, for tests. The production defaults are fixed: the scripted reviewed provider, `time.monotonic`, M1 `verify`, and `reviewed_trust`. Nothing under `tests/` is imported by production code.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_controller.py` | **47 passed** |
| Same command with `PATH=/usr/bin:/bin` | **33 passed, 14 skipped**: lines 167 (×12), 293 and 385, all "iverilog and/or vvp not found on PATH" |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py tests/unit/test_repair_storage.py tests/unit/test_controller.py tests/unit/test_generation_models.py` | **611 passed** |
| Full suite, same options | **1398 passed** in 72.83 s (1351 before + 47 new) |
| `PATH=/usr/bin:/bin` + full suite | **1322 passed, 76 skipped** in 29.07 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/smoke.py <scratch dir>` (all 12 sequences, **default limits**, **real Icarus**, production defaults with no doubles) | **12 of 12.** Each run reproduces its reviewed stop and call count and inspects complete. |

### Which evidence is real and which uses mocks (user request)

| Evidence | Provider | Trust | Verifier | Covers |
| --- | --- | --- | --- | --- |
| **REAL** (14 tests, plus the smoke run) | Scripted reviewed `RepairMockProvider` | Registry (`reviewed_trust`) | **Real Icarus** M1 `verify` | All 12 sequences reach their reviewed outcome: pass at attempt 0; repaired mismatch; repaired compile error; repeat and cycle; one-repair exhaustion; provider failure, initial and on repair; timeout, policy, extraction and interface not repaired. Also: no private material in a repair view built from a real compile log (AC7), and no process launched for blocked bytes. |
| **OFFLINE** (12 + controller-logic tests) | Scripted reviewed provider | Registry | Synthetic M1-shaped record for the reviewed outcome | The same 12 sequences without tools; lineage; the stored previous bytes equal the request text; preflight; revision before the output directory; prompt budget; deadlines; artifact budget; provider exception; the feedback invariant; output collision. |
| **DOUBLE**, explicitly injected | Varies by test | Varies by test | Varies by test | **Default-limit exhaustion:** a double provider returns three distinct, compilable wrong designs, a double trust function grants them, and a double verifier returns `test_mismatch`. Result: `repair_budget_exhausted` after three calls under the default two repairs. **Provenance denial:** the double provider returns another registered case's bytes, or a changed byte; with registry trust both end `provenance_blocked` with no verifier call, and with real Icarus a `Popen` spy sees no process. **Clock control:** for the deadline paths. **A raising provider:** for normalized provider faults. |

**Mutation check.** In scratch copies, with `PYTHONPATH` pointing at each mutant, I disabled these 10 rules one at a time:

1. trust ignoring the response pins;
2. trust always granted;
3. no sequence-limit preflight;
4. no feedback-floor preflight;
5. no repeat halt;
6. no prompt-budget stop;
7. no deadline check before verification;
8. no artifact check before verification;
9. provider exceptions escaping;
10. the revision collected after the run directory is created.

All 10 are caught. Mutant 2 survived at first, because whole runs whose response matches the registry pins always extract the reviewed bytes. I added a direct `reviewed_trust` test that checks each gate on its own: pinned response with other candidate bytes, another case's pins, an unknown case, a wrong task, and a changed response.

## 4. Proposals and open items for review

1. **M3-P9, feedback-budget preflight** (resolves M3B-R2-N1 without a contract change). It is proposed in DECISIONS §9, pending this review.
2. **What the resource checks bound.** The time check bounds the start of verification. The artifact check is an estimate, including a 1 MiB `sim.vvp` allowance. Neither caps M1's own disk writes.
3. **Verification runs on the stored `candidate.v`** under the run root, so the M1 copy and the repair request's `previous_candidate_text` refer to the same bytes.
4. **Default-limit exhaustion** is evidenced by a labeled double, per the user's decision. Real-tool exhaustion uses the reviewed one-repair sequence.
5. **Deadline before invocation.** The `NOT_INVOKED` deadline path (a request prepared after the deadline) exists, but no test reaches it: making the clock pass the deadline between the decision after the previous attempt and the invocation needs a finer clock double. The between-attempt and before-verification deadline paths are tested.

## 5. Limitations

- **Interruption:** handling SIGINT and SIGTERM belongs to the CLI (E2). At controller level, a `KeyboardInterrupt` propagates and storage leaves an incomplete run, as the M3-D tests show.
- **Scope:** offline reviewed fixtures for `adder4` only. There are no live or replay repair providers, and model-generated RTL is never executed.
- **Carried items:** M3C-R1-N2 (deferred), the disclosed path race, and `M3_PLAN.md`'s stale M3-A status line, which is outside my claim.

## 6. Next step and ownership

Codex reviews M3-E1 and saves `M3E_CONTROLLER_REVIEW_R1.md`. After approval, E2 (the `repair` CLI, its integration and signal tests, and the README usage) is claimed separately. My ROADMAP claim is released.

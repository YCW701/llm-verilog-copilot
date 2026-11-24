# M3-C Implementation Handoff R1: Reviewed Fixture Sequences and Scripted Repair Mock

**Date:** November 23, 2026
**Milestone and slice:** M3, slice M3-C (reviewed fixture sequences), described in [M3_PLAN §4 and §7](../milestones/M3_PLAN.md).
**Implementer:** Claude Code
**Builds on:** [M3A_CONTRACTS_REVIEW_R2](M3A_CONTRACTS_REVIEW_R2.md) and [M3B_FEEDBACK_REVIEW_R2](M3B_FEEDBACK_REVIEW_R2.md), both approved with non-blocking issues. The M3-B review cleared M3-C to proceed.
**Status:** Implemented and tested. This is implementer evidence, not an independent review. M3-D and M3-E have not started, and the DECISIONS §9 proposals remain proposed.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/benchmarks/repair_sequences.py` | New. A closed registry of 12 reviewed sequences, with a policy predictor and consistency checks. |
| `src/verilog_copilot/providers/repair_mock.py` | New. `RepairMockProvider`, which implements `repair_models.RepairProvider`. |
| `tests/unit/test_repair_sequences.py` | New. 30 test cases. |
| `tests/unit/test_repair_mock.py` | New. 14 test cases. |
| `docs/reviews/M3C_SEQUENCES_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3 status line. |
| `docs/ROADMAP.md` | My claim row only, now released. |

The following hashes are unchanged:

| File | SHA-256 prefix |
| --- | --- |
| `benchmarks/generation_registry.py` (still the 10 reviewed cases) | `e9331c72` |
| `providers/mock.py` | `f11ea37e` |
| `repair_models.py` | `32b7427e` |
| `feedback.py` | `8837d918` |
| `repair_prompts.py` | `a22dea6a` |
| `models.py` | `b3720363` |

No fixture was added or changed. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Design

### Sequence registry (`repair_sequences.py`, ID `adder4-repair-sequences-v1`)

A sequence lists which existing closed-registry case answers attempt 0, 1, 2, and so on. It also records the `max_repairs` it is designed for, its expected stop and the number of cases consumed, and any guard cases.

**Expectations are derived, not asserted.** `predict(case_ids, max_repairs)` applies the M3-A policy to each case's reviewed `expected_outcome` and pinned `expected_candidate_sha256`:
- a pass stops;
- a provider-stage category is a provider failure;
- any other non-repairable outcome stops;
- the first repeated extracted hash halts;
- a repairable failure at `max_repairs` exhausts the budget.

`check_sequence` requires the declared stop and count to equal the prediction. It also requires the cases to exist and belong to the task, and the script to fit the declared limits. Every scripted case after the stop must be declared as a guard, and only those.

**Membership grants nothing.** The two new modules never reference `reviewed_evidence`, `CandidateOrigin` or `ReviewedFixtureEvidence`, which an AST test pins. M3-E must re-derive trust for every attempt with `generation_registry.reviewed_evidence(case_id, extracted_bytes)`.

| Sequence | Cases (attempt 0, 1, …) | max_repairs | Expected stop / calls | Plan criterion |
| --- | --- | --- | --- | --- |
| `pass-first` | raw-correct | 2 | passed / 1 | AC3 |
| `wrong-behavior-then-correct` | fenced-wrong-behavior, fenced-correct | 2 | passed / 2 | AC1, AC3 |
| `syntax-error-then-correct` | fenced-syntax-error, raw-correct | 2 | passed / 2 | AC2 |
| `repeat-wrong-behavior` | fenced-wrong-behavior ×2 | 2 | repeated_candidate / 2 | AC5 |
| `cycle-back` | wrong-behavior, syntax-error, wrong-behavior | 2 | repeated_candidate / 3 (repeats attempt 0) | AC5 |
| `exhausted-one-repair` | wrong-behavior, syntax-error | **1** | repair_budget_exhausted / 2 | AC5 |
| `provider-failure-on-repair` | wrong-behavior, provider-unavailable | 2 | provider_failure / 2 | AC3, AC4 |
| `provider-failure-initial` | provider-unavailable, *guard* fenced-correct | 2 | provider_failure / 1 | AC4 |
| `timeout-not-repaired` | fenced-silent-hang, *guard* fenced-correct | 2 | non_repairable_outcome / 1 | AC4 |
| `policy-violation-not-repaired` | fenced-policy-violation, *guard* | 2 | non_repairable_outcome / 1 | AC4 |
| `extraction-error-not-repaired` | empty, *guard* | 2 | non_repairable_outcome / 1 | AC4 |
| `interface-mismatch-not-repaired` | wrong-interface, *guard* | 2 | non_repairable_outcome / 1 | AC4 |

### Scripted provider (`repair_mock.py`)

- **Entry points:** `generate(GenerationRequest)` answers attempt 0. `generate_repair(RepairRequest)` answers the case scripted for the `attempt_index` in the request's `provider_view()`, so selection uses only provider-visible data.
- **Responses** are the registry's pinned bytes, loaded through `load_response_text`.
- **Validation:**
  - `check_repair_request` and the settings checks run first.
  - Invalid requests, unsupported settings, out-of-script attempts, a task mismatch, oversize responses and integrity failures each become a normalized error response; none raises.
  - Wrong request types raise `TypeError`, matching `MockProvider`.
- **Bookkeeping:** each call to either operation counts as one invocation in `calls`.
- **Capabilities:** `repair-mock`, `offline_mock`, `reviewed_fixture_registry`, with no settings.
- **No side effects:** no network, no subprocesses, and no usage or cost reported.
- **Import boundary:** it loads only the models, repair models, the two benchmark registries and `providers.base`. A subprocess test pins this.
- **Error helper:** it uses a local error constructor and does not rely on duck typing through `providers.base.error_response`.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py` | **44 passed** |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_generation_registry.py tests/unit/test_providers.py tests/unit/test_generation_models.py` | **575 passed** |
| Full suite, same options | **1243 passed** in 67.38 s (1199 before plus 44 new) |
| `PATH=/usr/bin:/bin` + full suite | **1185 passed, 58 skipped** in 21.49 s. Every skip is "iverilog and/or vvp not found on PATH"; the new tests need no tools. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -I <scratch>/chain.py <scratch dir>` (scratch, real Icarus) | **12 sequences, 0 mismatches.** Details below. |

**Hand-chained real-Icarus probe.** This scratch script is not a controller and is not committed. For every sequence it runs each attempt by hand:

1. Build the initial request through the M2 prompt builder, or the repair request through `build_feedback` and `build_repair_request` from the previous verified bytes.
2. Get the response from `RepairMockProvider`.
3. Check the response class.
4. Extract the RTL, then check the interface and run the M1 admission screen.
5. Check for a repeated hash. A repeat halts before any further step.
6. Re-derive trust with `reviewed_evidence` for that attempt's case.
7. Run `verify(..., origin=TEAM_AUTHORED)` with real Icarus 13.0.
8. Decide the next step with `decide_after_attempt`.

It then assembled each trajectory's `RepairAttempt` records and `RepairResult`. Checks for each sequence:

- Each attempt's real category equals the prediction.
- The provider call count equals `expected_cases_consumed`.
- The stop reason equals `expected_stop`.
- `check_repair_result` accepts the result.
- No repair request exceeded its prompt budget.

The final outcomes were:
- `pass/none` for the three passing sequences;
- `fail/test_mismatch` for the repeat;
- `fail/compile_error` for the cycle and the exhaustion;
- `unknown/provider_error` for both provider failures;
- the attempt-0 category for each guarded non-repairable sequence.

The guard repairs were never consumed.

**Mutation check.** In scratch copies, with `PYTHONPATH` pointing at each mutant, I disabled these 11 rules one at a time:

1. repeat detection;
2. exhaustion;
3. provider-failure classification;
4. the guard check;
5. the limit-versus-length check;
6. bool attempt-index rejection;
7. case selection by attempt (off by one);
8. repair-request validation;
9. the response limit;
10. the task match;
11. the settings check.

All 11 are caught. The task-match mutant survived at first, so I added a test that sends a request for a different task.

## 4. Choices and integration obligations for review

1. **Exhaustion at default limits is not shown.** `exhausted-one-repair` uses `max_repairs=1`, which M3-A's lowered-limit rule allows. Default-limit exhaustion needs a third, distinct, reviewed repairable case in the closed M2 registry. I did not add one: that registry is approved, hash-pinned M2 evidence with Role 3 as custodian. Adding the case is a team decision under its own claim and review.
2. **Declared limits, an M3-E obligation.** Run a sequence only under its own `max_repairs` (`sequence.limits`), and refuse any other limits before the run starts. Under the wrong limits a script can run out, and the resulting out-of-script `case_not_found` would look like a provider failure. `predict` reports that case as a misconfiguration.
3. **Provenance block, an M3-E obligation.** Reviewed mocks cannot produce a provenance block. M3-E needs a test double, such as tampered bytes, to cover that part of AC4.
4. **Carried items.**
   - **M3B-R2-N1:** the representation for a feedback-budget stop is still open for M3-E.
   - **M3A-R2-N1:** validating nested records before accepting persisted input is still open for M3-D.
5. **Wording.** A sequence's `expected_stop` is a test expectation, never a controller input. The controller must reach its stop from real outcomes.

## 5. Limitations

- The chain probe is evidence, not the repair controller. M3-D storage and the M3-E controller and CLI are not implemented.
- Sequences cover the `adder4` task only, using the existing reviewed cases. No live or recorded model output is involved.
- `M3_PLAN.md`'s M3-A status line is outside my claim and still says the review is pending.

## 6. Next step and ownership

Codex reviews M3-C and saves `M3C_SEQUENCES_REVIEW_R1.md`. M3-D (storage) can then be claimed, with M3A-R2-N1 as a required item. My ROADMAP claim is released.

# M3 Live Demo L1 Implementation Handoff R2: Corrections for Contracts Review R1

**Date:** November 23, 2026
**Slice:** live demo L1, live contracts and gate design ([plan](../milestones/M3_LIVE_DEMO_PLAN.md))
**Implementer:** Claude Code
**Addresses:** [M3L1_CONTRACTS_REVIEW_R1.md](M3L1_CONTRACTS_REVIEW_R1.md), CHANGES REQUIRED, findings M3L1-R1-I1 to I5 (all Important). It builds on [handoff R1](M3L1_CONTRACTS_HANDOFF_R1.md).
**Status:** I1–I5 are claimed fixed. This is implementer evidence; Codex re-review is pending (rule 11). Nothing is adopted by the team: Q02, Q05 and G1 (AC13/AC14) remain open.

## 1. Changed files

All changes stay inside the L1 files. The SHA-256 inventory of `src/`, `tests/`, `pyproject.toml` and `docs/contracts/generation_v1/` against the R1 snapshot shows exactly three files changed, the three L1 code files. Every approved module and earlier test is byte-identical.

| File | Change | SHA-256 (R1 → R2) |
| --- | --- | --- |
| `src/verilog_copilot/live_models.py` | The validator and contract corrections below | `448497f8…` → `12225fdf450bec3f2dfddd04dfc8a08e6eab85e7ff927a6413bd4c685b58df24` |
| `tests/unit/test_live_models.py` | 7 existing test functions updated (listed below); 57 new regression and control cases (234 tests in total) | `4cefabf0…` → `180d5cf4a9e429f32a92b8e1863ca286cfd170eafded5443280e26019bb29c68` |
| `tests/unit/live_examples.py` | One fix: the passing example's simulation process named `simulate.*.log`; it now names `simulation.*.log` | `d243726a…` → `128b4dbd31815a49298afc19221b57f09ebf0eab4e3721e6fdbe7d70156bf1b4` |
| `docs/contracts/live_demo_v1/*.json` | Regenerated. Compared with the R1 builder's output, only `isolated_verification.pass.json` and `live_result.repaired.json` (which embeds it) differ, and only in those two log paths. | — |
| `docs/contracts/live_demo_v1/README.md` | Status line plus the isolated-evidence, authority, preflight and identity rules | — |
| `docs/DECISIONS.md` | One dated amendment note inside the L1 sub-block of §10. The original LD-P7–LD-P12 table is kept as first proposed. | — |
| `docs/reviews/M3L1_CONTRACTS_HANDOFF_R2.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and handoff row; my claim row (released) and one dated sentence | — |

**Existing tests updated, by name:**
- `test_inconsistent_isolated_results_are_rejected`: two needles now match the new "contradicts its process record" wording.
- `test_infrastructure_outcomes_absorb_capture_and_cleanup_failures`: a capture failure now also sets the stage to `tool_error`, as M1 does. A failed-cleanup infrastructure case was added.
- `test_authority_needs_host_values_and_both_registries`: rewritten for the new required `expected_checks` and `profile` arguments.
- `test_live_repairability_needs_evidence_and_both_registries`: renamed `…_host_context_and_both_registries`, with host-context and wrong-profile cases.
- `test_not_invoked_and_halted_attempts`: its repeat now carries the earlier candidate's bytes. The R1 version used different bytes, which is the I5 defect.
- `test_altered_evidence_is_not_repairable` and `test_blocked_and_passing_attempts_are_not_repairable` now pass host context. **These two were not failing.** Under the new fail-closed `is_live_repairable`, their old registry-only calls would have returned false for every case. They would have passed vacuously, without showing that the altered evidence itself is rejected. With full host context and test registries, the unaltered attempt is repairable (asserted in the renamed test), so these negatives discriminate again.

**Not done:** no SDK, UI, installation, API call or execution of model-generated RTL, and nothing was committed or pushed. The trusted Verilog fixtures and the M1 `CheckerSummary` type are unchanged.

## 2. Issue status (claimed; Codex verification pending)

### M3L1-R1-I1: contradictory process or checker evidence. **Fixed (claimed)**

- **Stage status from process facts.** `process_stage_status` derives a stage's status from its process record in M1's own order (`tools/simulation._classify_process`):
  1. a spawn or capture failure gives `tool_error`;
  2. then a timeout gives `timeout`;
  3. then any other signal gives `tool_error`;
  4. then a non-zero exit gives `failed`;
  5. otherwise the stage is `ok`.

  A recorded status must equal the derived one. The one exception is M1's own case where the compiler exits 0 but produces no output, which is `tool_error`. A `tool_error` stage is only ever `infrastructure_error`, so `simulation_error` now requires `failed`.
- **Trusted verdict rule.** This mirrors `local_fixtures.judge_checker_output`.
  - A pass needs exactly one result marker (`result_lines == 1`), every expected check and zero errors.
  - A mismatch needs a marker and at least one error.
  - `expected_checks` must always be positive.
- **Externally bound count.** `isolated_authority_problems` now requires `expected_checks`, the trusted checker's count (256 for `adder4`), and binds the summary to it. A self-consistent record claiming 10 of 10 checks is accepted by the standalone validator but rejected by the authority helper.
- **Regressions.**
  - Nine negatives are rejected by both the standalone validator and the authority helper: compiler exit 7 with status `ok`; simulator exit 1 with `ok`; a timed-out "pass"; no marker; two markers; zero checks; a compile error with exit 0; a compile error from a signal; a mismatch with no marker.
  - Seven positive controls validate: compile error, mismatch, simulation timeout, compile timeout, inconclusive, simulation error, and a signal recorded as infrastructure.

### M3L1-R1-I2: receipt, profile and log binding. **Fixed (claimed)**

- **One log namespace.** The process for stage `compile` or `simulation` must run that stage's tool (`iverilog` or `vvp`) and name exactly `<stage>.stdout.log` and `<stage>.stderr.log`. The receipt must import exactly the logs of the stages that ran; absent, extra, mismatched or escaping paths are rejected.
- **Tool identity.** A stage that ran records the same tool version as the receipt. Only an infrastructure or missing-tool outcome may omit it.
- **Host profile binding.** `isolated_authority_problems` now takes the profile the host selected. The receipt must match it exactly:
  - profile ID and digest;
  - image digest;
  - both tool versions;
  - enforced CPU, memory, swap, process-count and scratch limits;
  - the policy version.

  The profile's digest must also be in the qualified registry.
- **Example fix.** The example contradiction the review found (`simulate.*.log` against imported `simulation.*.log`) is fixed in the builder, and a test pins the names.
- **Repairability.** `is_live_repairable` now uses the full authority check with host context. It **fails closed**: with no host context, or with the empty L1 registries, it returns false.
- **Regressions.** Nine negatives: image, tool, no logs, escaping log, wrong-stage log, wrong tool, profile ID, an enforced limit different from the profile, and a receipt for other bytes.

### M3L1-R1-I3: malformed nested values raised exceptions. **Fixed (claimed)**

- Process, checker, receipt, file-record and stage fields are type-checked before any dereference, set construction, comparison or hashing, and validation returns early after an invalid shape.
- Text must be valid UTF-8 (`_is_text`), so a lone surrogate in a profile is rejected by `check_execution_profile` and never hashed. `execution_gate` returns `profile_unqualified` instead of raising.
- `check_live_result` type-checks its counters and times, and reports a record that cannot be serialized as canonical UTF-8 JSON as a problem. One unchecked comparison of an untyped `counted_input_tokens` is now guarded.
- **Regressions.**
  - Eight malformed isolated records each return problems from both validators: receipt `{}`, process `{}`, a list as a path, a string checker count, a surrogate message, an argv string, `capture_errors=None` and a string status.
  - The surrogate profile is checked by the profile validator, the gate and the authority helper.
  - Malformed attempt and result values are covered.
  - A positive control accepts valid non-ASCII text (`runtime-é-ü`, `vérifié ✓`).

### M3L1-R1-I4: no valid zero-inference preflight stop. **Fixed (claimed)**

- **Attempt 0 may be prepared and never sent.** The preflight state is derived from the existing count fields, so the record shape is unchanged:

  | Count calls | Counted tokens | State |
  | --- | --- | --- |
  | 0 | — | not counted |
  | 1 | none | count failed |
  | 1 | above `max_input_tokens` | over limit |
  | 1 | within the limit | within limit |

  Only a within-limit request may be invoked.
- **Stop reasons follow the preflight state** (`NOT_INVOKED_STOPS`). A new stop reason, `token_count_failed`, records a failed count without inventing an inference or calling it a provider failure.
- **Accounting.** `repairs_invoked` counts invoked attempts with index 1 or more, which is zero when nothing was invoked. A zero-inference run has usage totals of 0 and an estimate of 0, which is truthful because nothing was invoked. Count operations are not priced, and the reservation is unchanged.
- **Regressions.**
  - Positive, at attempt 0: over-limit, count failure, a deadline before the count and a deadline after a within-limit count all validate with 0 inference calls.
  - Positive, at attempt 1: over-limit (existing `test_not_invoked_and_halted_attempts`), count failure, and a deadline before or after the count all validate with 1 inference call and 0 repairs invoked.
  - Negative: a stop reason that does not match the preflight state is rejected in five combinations, four at attempt 0 and one at attempt 1.

### M3L1-R1-I5: repeat and candidate-ID invariants. **Fixed (claimed)**

- **Unique IDs.** Request, response and candidate IDs are unique across a trajectory.
- **Repeat tracking.** Candidate hashes are tracked in order. Already-seen bytes may appear only as a halted `repeated_candidate` that names the earlier candidate with those bytes. That attempt has no verification and, being halted, is last. A repeat-named attempt whose bytes are new is rejected. Missing-hash extraction failures stay valid.
- **The R1 repeat test was itself wrong.** It used the repaired candidate's different bytes, and it now uses the earlier bytes.
- **Regressions.**
  - Negative: a false repeat (different bytes), a duplicate candidate ID, completed verification of repeated bytes, a repeat naming itself, a duplicate request ID, and a repeat naming the wrong earlier candidate in a three-attempt trajectory.
  - Positive: an immediate repeat and a longer cycle (attempt 2 repeats attempt 0 after a distinct attempt 1). No new RTL fixture was needed.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. The options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_live_models.py` | **234 passed** (177 earlier, with 7 functions updated, plus 57 new) |
| Full suite | **1669 passed** in 99.01 s (1435 + 234). It needs process-table access for the existing signal tests, as before. |
| `PATH=/usr/bin:/bin` + full suite | **1578 passed, 91 skipped** in 38.01 s (1344 + 234). Every skip is "iverilog and/or vvp not found on PATH"; there are no other skips. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/live_examples.py --write` | Regenerated; the golden test requires byte equality |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

**Reviewer probes.** The reviewer's `test_review_probes.py` was copied to scratch with exactly two call-site adaptations, shown by `diff`:
1. `marker_count=0` became `result_lines=0` (two places). The probe used a field that does not exist on M1's `CheckerSummary`; `result_lines` is that type's count of marker lines, and M1's type is not changed.
2. The `authority()` helper passes `expected_checks=256, profile=ex.PROFILE`. This is the justified interface change for I1 and I2.

| Probe file | Result |
| --- | --- |
| Adapted copy | **18 passed** (17 earlier failures plus the control) |
| Unmodified original | 14 passed, 4 failed. All four are `TypeError`: two from the absent `marker_count` field, two from the two new required authority arguments. None fails a validation rule. |

**Sensitivity.** Each fix was reverted individually in a scratch copy of `src`, `tests` and `docs/contracts`, with Icarus off the path, and the live tests were run. The control passed 234.

| Fix reverted | Live tests |
| --- | --- |
| I1: stage status no longer derived from the process | 7 failed |
| I1: pass allowed without exactly one marker | 2 failed |
| I1: checker count not bound to the trusted count | 2 failed |
| I2: process log names unchecked | 2 failed |
| I2: imported logs unchecked | 1 failed |
| I2: tool versions unbound | 1 failed |
| I2: receipt not bound to the host profile | 3 failed |
| I3: text accepts lone surrogates | 2 failed |
| I3: receipt type guard removed | **234 passed (survives).** `check_execution_receipt({})` still reports the wrong type, and the validator now returns before dereferencing; that early return is the actual fix for the reported `AttributeError`. The guard is redundant defence. |
| I3: process shape unchecked | 2 failed |
| I4: the initial request must be invoked again | 4 failed |
| I4: repairs counted as invoked − 1 | 4 failed |
| I4: not-invoked stops ignore the preflight state | 4 failed |
| I5: identity uniqueness unchecked | 2 failed |
| I5: repeat tracking removed | 4 failed |

Running the new test file directly against the R1 source is not informative: it stops at collection because the tests reference new names such as `TOKEN_COUNT_FAILED`. The per-fix reverts above are the sensitivity evidence instead.

These scratch scripts are not part of the repository; their full paths are:
- `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1r2/revert_fixes.py`
- `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1r2/test_review_probes_adapted.py`
- the saved R1 copies of the three code files in `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1r2/`

**Evidence type.** Every L1 test is still pure and offline. The isolated results are hand-built records, not executions. Granting registries and host context are explicit test values; the module's registries stay empty, and a test pins this.

## 4. Limitations and carried items

- **The interface changed** in four ways:
  - `isolated_authority_problems` requires `expected_checks` and `profile`;
  - `is_live_repairable` takes optional host context and fails closed without it;
  - `LiveStopReason` gains `token_count_failed`;
  - `PreflightState`, `NOT_INVOKED_STOPS`, `preflight_state`, `process_stage_status`, `stage_logs` and `STAGE_TOOLS` are new public names.
- **Evidence not checked against the filesystem.** The receipt and log relationships are record rules. Checking physical files, sizes and hashes of imported logs belongs to L3/L4.
- **The zero-inference usage convention.** Totals and the estimate are 0 rather than null when nothing was invoked, which matches the reviewer's probe. Usage is null only when an invoked call lacks it.
- **Open questions.** LD-P7–LD-P12 and the amendments are proposals. Q02, Q05 and the settings-allowlist check against the official documentation (L2) remain open.
- **Carried from R1:** the execution-profile targets are unproven (L3), and the writer, reader and cross-reader refusal tests are L4. Linux and a clean install have not been tested. From M3: M3-P9 is proposed, M3C-R1-N2 is deferred, and G1 (AC13/AC14) is open.

## 5. Next step and ownership

Codex re-reviews against R1 and saves `M3L1_CONTRACTS_REVIEW_R2.md`. L2 and L3 wait for that approval and, for paid calls or execution, for Q02 and Q05. My ROADMAP claim is released.

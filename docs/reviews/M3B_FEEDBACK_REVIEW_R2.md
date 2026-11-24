# M3-B Review R2 — Correction verification

**Date:** November 23, 2026  
**Milestone and round:** M3-B, R2  
**Reviewer:** Codex  
**Implementer:** Claude Code  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the feedback and repair-prompt slice.

## Scope

Independently reviewed [handoff R2](M3B_FEEDBACK_HANDOFF_R2.md) against [review R1](M3B_FEEDBACK_REVIEW_R1.md). All three Important findings and the missing-log flag finding are verified fixed. A future controller integration requirement for the new budget exception is recorded below.

The application change is confined to `feedback.py`, SHA-256 `8837d918ee649caf80d947c2f4f4a88b7a8e372f91d5a01a7fb8539f7217a96b`. The updated test file is `c2e79d731834d03d90d676598e70a03de8013f9bb07d239fb4904fcf8c87545d`. `repair_prompts.py`, its tests, the approved M3-A/M2 sources, fixtures and DECISIONS retain their preceding snapshot hashes. Codex did not author the implementation or these corrections.

## Independently executed checks

Existing macOS environment, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. `SCRATCH` is `/private/tmp/capstone-m3b-r2-review.8ZpVCw`. All Python commands used `PYTHONDONTWRITEBYTECODE=1`. No dependencies were installed.

| Command | Observed result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"` | **1199 passed** in 53.41 s. |
| `PATH=/usr/bin:/bin` followed by the same command with `--basetemp "$SCRATCH/no-icarus"` | **1141 passed, 58 skipped** in 18.06 s. Every skip cites missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp "$SCRATCH/focused" tests/unit/test_feedback.py tests/unit/test_repair_prompts.py` | **98 passed** in 1.44 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short --basetemp "$SCRATCH/original-probes" /private/tmp/capstone-m3b-review.xwgowF/test_probes.py` | **6 passed, 1 failed** in 0.45 s. The single failure is the old expectation of a returned record at a 1-byte limit. The new API instead raises the explicitly permitted `FeedbackBudgetError`. |
| Same pytest invocation over `$SCRATCH/test_probes_adjusted.py` with a fresh probe directory | **7 passed** in 0.64 s. Only the small-budget probe's expectation changed to require the documented budget exception. The other six probes are unchanged. |
| `.venv/bin/python "$SCRATCH/real_probe_fixed.py"` | **Three real-Icarus scenarios reproduced.** Standard syntax and mismatch cases produce valid feedback/requests, with prompt sizes 1614 and 1617 bytes. The short private top `tb` remains in local Icarus evidence but is absent from the repair prompt. |

The scratch real-Icarus script is the R1 reviewer reproduction with fresh output paths and its final assertion changed to require the private name to be absent. It uses reviewer-authored scratch files for the short-top case and preserves trusted project fixtures. Claude's source-mutation campaign was not independently repeated. No repair controller, live API, model-generated RTL execution or FPGA tools were exercised.

## Prior issue disposition

| ID | Status | Independently verified evidence |
| --- | --- | --- |
| **M3B-R1-I1** | **Fixed within the tested POSIX scope** | `feedback.py:227–258` uses a nonblocking, final-component no-follow open, checks the opened descriptor for a regular file, caps bytes and closes the descriptor in `finally`. Both original candidate/log FIFO probes now finish. The regression suite also covers directory and final-symlink evidence. |
| **M3B-R1-I2** | **Fixed through explicit safe budget rejection** | `feedback.py:64` defines `FeedbackBudgetError`. `_within_budget` at `:182` validates returned records and rejects an unrepresentable summary. Compiler, copy-failure and checker paths use the shared check. The tests cover the exact floor, one byte below it, 1 byte, default/lowered profiles and checker degradation. The documented API change satisfies R1's allowed correction. |
| **M3B-R1-I3** | **Fixed** | `feedback.py:77–109` keeps short private terms and matches identifier boundaries. The original short-name probe and the real-Icarus short-top reproduction pass. The suite retains long-name and public longer-identifier controls. |
| **M3B-R1-N1** | **Fixed** | `feedback.py:290` marks a lost log as truncated evidence. Original missing-stderr reproduction passes. Regression cases distinguish successfully read empty stdout from missing stdout or stderr. |

No new Critical or Important defect was established in this slice. The existing non-author source reviews and M3-A contract approval remain scoped as recorded.

## Integration follow-up

### M3B-R2-N1 — Represent feedback-budget stops in the controller contract

**Severity:** Minor for this standalone slice, resolve before M3-E integration.  
**References:** `src/verilog_copilot/feedback.py:64–68`; `src/verilog_copilot/repair_models.py:650–659`, `:855–879`.

The handoff correctly tells the future controller to stop when feedback cannot fit, before it builds or invokes a repair request. The existing repair result contract permits `prompt_budget_exceeded` only when the last attempt records a prepared, never-invoked request. A completed repairable attempt with no next request permits only deadline or artifact-budget termination.

**Verified contract probe:** Construct a result containing only the valid initial `compile_error` attempt and set its stop reason to `PROMPT_BUDGET_EXCEEDED`. `check_repair_result` reports `stop reason 'prompt_budget_exceeded' contradicts how the last attempt ended`. There is no controller yet, so this is an integration obligation.

**Recommendation:** Before M3-E, define a consistent representation for a feedback-budget stop before request preparation, or reject unsupported budgets before starting the trajectory. Record any repair-contract amendment under its own file claim. Add a joint test demonstrating that handling `FeedbackBudgetError` produces a valid terminal result or a documented pre-run configuration rejection, with zero extra provider calls. Keep the last attempt's verification evidence and distinguish the budget reason from its design verdict. Do not fabricate a prepared request or relabel the event as a provider failure.

## Next handoff and limitations

M3-C reviewed response sequences can proceed under its own exact-file claim. M3-D must retain the requirement to validate nested records before accepting persisted input (M3A-R2-N1), and M3-E must address the budget-stop integration note above. The current primitive protects final-component file substitution on the tested POSIX platform. A persisted-input loader and its path policy still need their separate review.

The physical FPGA track remains part of full fall M3 acceptance. This verdict establishes feedback and prompt behavior only. It does not establish an implemented repair loop, live model results or a completed board demonstration, and it does not adopt outstanding team architectural proposals.

Only this review, the history index and the roadmap status/ownership entry changed. Application code, tests, trusted fixtures, prior reports/handoffs and Git heads/tags were preserved.

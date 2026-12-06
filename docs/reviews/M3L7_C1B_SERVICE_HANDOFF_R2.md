# M3 Live Demo L7 — Slice C1b Correction (Closed Custom Artifact Layout) Handoff R2

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L7_C1B_SERVICE_REVIEW_R1.md](M3L7_C1B_SERVICE_REVIEW_R1.md): finding **M3L7-C1B-R1-I1** and §6 action items 1–4. Nothing else.
**Earlier handoff (unchanged):** [C1b handoff R1](M3L7_C1B_SERVICE_HANDOFF_R1.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline, with fake providers only. It awaits independent Codex re-review and is not an approval.

## 1. The fix

Before this change, the inspector checked that every file in a custom run was listed in `result.json` with the right hash, but never checked which paths were allowed. A run could therefore list a `feedback.json`, an attempt `001` or isolated evidence with correct hashes, and inspect **complete**. The reviewer showed four such cases.

The fix is a single new rule in `src/verilog_copilot/live_inspection.py`, applied to **custom runs only**.

| Where | Change |
| --- | --- |
| `_custom_layout_problems(result, refs)` (lines 360–384, new) | Builds the allowed paths: `manifest.json`, `public_task.json`, and the files in `L.live_attempt_dir(task_id, sample_id, 0)` named by `LIVE_ATTEMPT_FILES` for `request`, `response`, `candidate_record`, `candidate` and `calls`. Every path in `result.json`'s artifacts outside that set is refused with a fixed message: `a custom generate-only run cannot hold <path>: only attempt 000's request, response, candidate and call records are allowed (...)`. The rule looks at paths only and never opens a forbidden file. Each quoted path is cut to 200 characters, and at most 8 are quoted, followed by `N more artifacts are outside the custom layout`. |
| `_source_problems` (line 283, line 304) | Takes an optional `refs` argument. The custom branch returns `_custom_problems(...) + _custom_layout_problems(result, refs or {})`. The registry and legacy branches do not change. |
| `_record_problems` call site | Passes the `refs` it already builds (`_source_problems(manifest, result, task, initial, refs)`). |
| Module docstring (lines 42–45) | Records that a custom run's layout is closed. |

**What does not change:**

- `_custom_problems` keeps its signature and checks.
- The record schemas, `LIVE_ATTEMPT_FILES`, the writer and the service.
- Registry and legacy runs, including repaired `verify_isolated` runs with feedback, attempt 001 and isolated records and logs.

**Which files must be present** is still decided by the existing rules: the result references and the attempt's own records. This rule only closes the set of paths that may appear. Every clean custom ending already lists a subset of the allowed set; this is asserted per ending below.

## 2. Issue status

| ID | Claimed status | Evidence |
| --- | --- | --- |
| M3L7-C1B-R1-I1 | **Fixed (claimed; awaits independent verification)** | Each of the review's four cases is a real file written into a real custom run and listed in `result.json` with its correct SHA-256, so the inventory is consistent and only the new rule can refuse it. Each now inspects incomplete with `result=None` and names the path (`test_a_hash_listed_out_of_layout_file_makes_a_custom_run_incomplete`: `attempt-0-feedback`, `attempt-1-request`, `attempt-1-isolated-record`, `attempt-1-isolated-log`). Mutation control: with only the new call removed, those tests fail. |

## 3. Tests appended to `tests/unit/test_live_inspection.py` (lines 712 onward; 16 cases)

Existing tests are unmodified.

| Test | Cases | What it checks |
| --- | --- | --- |
| `test_a_hash_listed_out_of_layout_file_makes_a_custom_run_incomplete` | 7 | The four review cases, plus `isolated_verification.json`, `isolated/simulation.stdout.log` and an unknown `notes.txt` inside attempt 000. |
| `test_a_hash_listed_file_outside_the_attempt_tree_makes_a_custom_run_incomplete` | 3 | `extra.json` at the run root, `tasks/notes.txt` and a root-level `isolated/simulation.stdout.log`. |
| `test_out_of_layout_problems_are_bounded` | 1 | 12 extra files produce exactly 8 quoted problems plus `4 more artifacts are outside the custom layout`. |
| `test_every_clean_custom_ending_stays_inside_the_layout` | 4 | These are the valid custom controls the review asked for: generated (`COUNTER`), extraction-rejected (`TWO_FENCES`), provider error (`pre_send_error`) and not invoked (token count failed, `counted=None`). For each ending, the listed paths are a subset of the allowed set, the rule returns `[]`, and the public inspector reports complete. |
| `test_registry_runs_keep_feedback_repairs_and_isolated_evidence` | 1 | Legacy repaired-registry control: a repaired `verify_isolated` adder4 run that lists `feedback.json`, attempt `001` and isolated records and logs is complete both with its `task_source` and after it is removed (legacy manifest). |

The existing `test_custom_runs_inspect_complete` (5 endings, including the interface-mismatch `CORRECT` text) and `test_a_legacy_repaired_history_still_inspects` still pass unmodified.

## 4. Commands and results

`$S` is this session's scratch directory, `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c1b/r2`. The process ran with `ANTHROPIC_API_KEY` unset, and no network was used.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt1 --junitxml=$S/focused.xml tests/unit/test_live_inspection.py` | **133 passed** (117 before, plus 16), exit 0. |
| **Mutation control.** In a scratch copy of the repository layout (`$S/mut`: `src`, `tests`, `pyproject.toml` and `docs/contracts`), with only the `_custom_layout_problems(result, refs or {})` term removed from the custom branch, run the same `pytest` command on `tests/unit/test_live_inspection.py` with `--basetemp $S/bt-mut`. | **11 failed, 122 passed.** The failures are exactly the 10 out-of-layout cases and the bounded-message test; with the rule removed, each run inspected complete, which reproduces I1. The 5 control cases and all earlier tests still pass. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml` (the default full suite) | **2589 passed**, 0 failures, errors or skips, exit 0 (215.2 s), according to the junit file: R1's 2573 plus the 16 new cases. It includes the existing reviewed live and isolated integration cases (mocked providers), some of which execute Docker and Icarus on reviewed fixtures. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python $S/stored.py $S` (fresh copies of `runs/demo`) | All 4 stored runs still inspect complete. The custom rule does not apply to any of them, because they are registry or legacy runs: `live-20261204-232332-19a3df` is complete (unknown verdict); `live-20261204-233813-f68b8f` and `live-20261205-025342-8c61d7` are complete (pass); `mock-20261204-235021-a85ae1` is complete under the repair-family reader. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python $S/unlisted.py $S` (scratch probe: a clean custom run plus one **unlisted** file, `result.json` untouched) | All four review paths (`000/feedback.json`, `001/request.json`, `001/isolated_verification.json`, `001/isolated/simulation.stdout.log`) inspect incomplete with `result=None`, each with `file <path> is not referenced by result.json`. |
| `grep -rn "_source_problems" src tests` | One definition (line 282) and one call site (`_record_problems`, line 533), which always passes `refs`. The `refs or {}` default is therefore never reached by the public inspector. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full suite) | Printed nothing (exit 0): no worker container remains. |

## 5. Files changed in this round

| File | Change | SHA-256 after |
| --- | --- | --- |
| `src/verilog_copilot/live_inspection.py` | Custom layout rule and the `refs` pass-through | `a82556a964bc4d267395987bc50eceb8c39d53e3a664bfffd234aa66ffb40aae` |
| `tests/unit/test_live_inspection.py` | 5 appended tests, 16 cases | `baa5d8012985f7d9fcc76ff83b6e03d1d63bdb96775e99e5cb8f39133d42c6c1` |
| `docs/reviews/M3L7_C1B_SERVICE_HANDOFF_R2.md` | This handoff | (new) |
| `docs/reviews/README.md` | One status line and one handoff row | |
| `docs/ROADMAP.md` | The claim row and one dated sentence | |

The R1-reviewed versions of the two code files (SHA-256 prefixes `2ab9839457f40b3c` and `0f68b12956458581`, matching the R1 handoff) were saved to `$S` before editing. No other application, test, contract, demo, fixture, ledger or run file changed.

## 6. Limitations

- The rule judges `result.json`'s artifact list. A file on disk that is **not** listed is caught by the existing inventory check, which this round did not change. **Verified this round** on custom runs (§4, `unlisted.py`) for the unlisted versions of all four review cases.
- The allowed set uses only the canonical spelling of each path. A path that names an allowed file in another spelling is refused, which is conservative.
- Only fake providers were used. No custom run has been made with a real model; that needs C1c, C2 and separate authorization for paid calls.
- This is an implementation claim. Closure of I1 needs Codex's independent re-review.

## 7. Next bounded task and ownership

**Next:** Codex re-review of C1b (as review R2). After approval, C1c (CLI `--spec` and the `live-verify` refusal) gets its own claim, following the sequencing note in handoff R1.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

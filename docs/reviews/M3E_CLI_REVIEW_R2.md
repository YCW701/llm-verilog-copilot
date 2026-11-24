# M3-E2 Independent Re-review R2 — CLI Follow-ups Verified

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-E part 2 (CLI)  
**Round:** R2  
**Reviewer:** Codex; corrections authored by Claude Code.  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the offline reviewed-fixture repair CLI.

Reviewed [M3E_CLI_HANDOFF_R2.md](M3E_CLI_HANDOFF_R2.md) against [review R1](M3E_CLI_REVIEW_R1.md) and the governing shared contract/[M3 plan](../milestones/M3_PLAN.md). Both reported minor findings, M3E2-R1-N1 and N2, are independently verified fixed. No new blocking issue was verified in this correction. Remaining cross-slice limitations and acceptance work are recorded below; full M3 is not approved by this report.

## 1. Scope and preservation

| Changed file | Current SHA-256 |
| --- | --- |
| `src/verilog_copilot/cli.py` | `a85dcc97d82c3151a25767d2a4be76ab6bac676202b02391bd7c15009dc68602` |
| `tests/integration/test_repair_cli.py` | `f8d3cac4b11acdcb76a92a8e95eab6d0b55d5f9014668f58ae428d0f6cf5dff1` |
| `README.md` | `47e2169387c509644a6ad7b40601477594a6919165f868df35ca60f2834b5515` |

The first 195 test-file lines hash exactly to the complete R1-reviewed file (`3dabb9456c651477bbca74c3d4e869c68a5e62ee3077e602de50bb01f84931cc`). All 22 earlier cases are preserved, with five appended cases bringing the CLI suite to 27 tests.

Compared pre-existing source/test hashes with the R1 snapshot: only the CLI and its integration tests changed. Controller, storage, runner, M3-A/B/C/D, trusted fixtures and registry are unchanged. Previously read shared instructions, specification, architecture, decisions, team roles and M3 plan are unchanged.

Independently removing repair-specific additions **in memory** reproduces the approved pre-E2 CLI SHA-256 `f2ccf45b2065f126bcfd20cedc32a16032b7b9be165a0f6eaa27d2b2a390d628`. Existing M1/M2 command bodies and shared CLI code outside the repair additions are therefore preserved, in addition to retaining their regression coverage.

This is review-only: Codex edits only this report, the review index and the required roadmap status/ownership entry. Application/tests/README, trusted assets and historical reports/handoffs remain read-only. No dependency installation, live model call, commit, tag change or push was performed.

Documentation checks passed: `git diff --check`, all 189 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming the exact edit scope and unchanged Git heads/tags.

## 2. Independently executed checks

Environment: existing `.venv`, macOS, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. Local scratch evidence: `/private/tmp/capstone-m3e-cli-r2-review.zst5b3jj/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-cli-r2-review.zst5b3jj/full` | **1434 passed**, 88.09 s; `full.log`. Run with authorized process-table access required by the existing active-simulator signal tests. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-cli-r2-review.zst5b3jj/no-icarus` | **1343 passed, 91 skipped**, 31.31 s; `no-icarus.log`. Every skip identifies missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/test_repair_cli.py -k matches_saved_state --basetemp /private/tmp/capstone-m3e-cli-r2-review.zst5b3jj/boundary-tests` | **5 passed, 22 deselected**, 1.79 s; `boundary-tests.log`. All five new boundary cases execute; all 27 CLI cases also pass in the full suite. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3e-cli-review.mzlp6b8y/test_cli_probes.py --basetemp /private/tmp/capstone-m3e-cli-r2-review.zst5b3jj/original-probes` | **7 passed**, 2.62 s; `original-probes.log`. Original reviewer test file unmodified; previously five passed and the two post-commit message assertions failed. |

The original probes retain the four actual README-equivalent repair commands in fresh output paths with spaces/Unicode, unsupported live-provider option refusal, and controlled real SIGINT/SIGTERM immediately after a genuine completed controller run. The permanent full suite includes all 12 real CLI sequence outcomes, active-`vvp` interruption/child cleanup, and M1/M2 compatibility checks.

The new boundary tests wrap the real controller only to control signal timing. With Icarus they run actual verification; without it a completed `missing_tool` result is used, so publication/reporting behavior is still tested. Both environments were independently executed. No live model or generated untrusted RTL was used.

Claude's claim that all five new tests fail against the old source was not independently rerun as a separate old-source experiment. Current-source results and the original previously failing reviewer probes establish the closure evidence here.

## 3. Finding disposition

### M3E2-R1-N1 — Current README status: **fixed**

**References:** `README.md:11`, `:18`, `:46`, `:65`–71 and `:235`.

The README now identifies the implemented M1–M3 software slices, describes offline fixture-driven repair with actual Icarus feedback, separates planned live runtime integration, and links M2 acceptance/correction evidence and M3 component reviews. It explicitly retains pending M3-F acceptance, physical FPGA access/evidence and live-model/isolation/benchmark gates. The interruption row describes saved-state reporting.

This corrects the reported contradictions without promoting mock results to model performance or rewriting dated historical reports. The review does not infer faculty approval or a completed academic checkpoint.

### M3E2-R1-N2 — Inaccurate post-commit interruption message: **fixed for reported cases**

**References:** `src/verilog_copilot/cli.py:253`–272 and `:275`–304; appended regressions start after `tests/integration/test_repair_cli.py:195`.

The new `_report_repair_interruption` performs read-only inspection and distinguishes completed evidence, a present result that fails inspection, absence of a run directory, and partial evidence. `_cmd_repair` now protects tool discovery, controller execution and summary printing, so a signal during the first printed summary also uses this reporting path.

Independently verified:

| Signal boundary / saved state | Observed behavior |
| --- | --- |
| SIGINT after result commit | Exit 130; reports already completed; committed run still inspects complete. |
| SIGTERM after result commit | Exit 143; reports already completed; committed run still inspects complete. |
| SIGINT during first summary print | Exit 130; reports already completed; committed evidence preserved. |
| SIGTERM before run starts | Exit 143; reports no run directory; no output created. |
| SIGINT after commit with a deliberately altered scratch candidate | Exit 130; reports result present but not inspecting complete. |
| SIGINT/SIGTERM during actual hanging simulation | Existing tests still report no result, retain partial evidence and verify no surviving recorded child PID. |

Keeping 130/143 is appropriate: the process was interrupted, while the saved result's state is now described separately and accurately. There is no need to change those exit codes to close the finding. The helper preserves stored evidence.

The neutral second-signal fallback is present in source but was not independently exercised. Timing after the reporting message and Linux/SIGHUP behavior were not tested in this round. These limits are not new blockers for the reported correction.

## 4. Compatibility, remaining limits and prior items

No new critical or important defect was verified. The corrections are appropriately scoped to reporting and current documentation; they introduce no framework or runtime provider and preserve the approved controller, storage and execution gate.

| Earlier item | Disposition |
| --- | --- |
| M3E-R1-I1/I2/N1, controller corrections | **Fixed; prior E1 approval retained.** Approved controller unchanged and regressions pass. |
| M3C-R1-N1, default-limit exhaustion | **Accepted coverage remains complete across E1/E2.** Default-limit controller double plus real one-repair CLI exhaustion; no additional registry fixture required. |
| M3B-R2-N1, feedback budget | **Resolved by implemented preflight; retained.** M3-P9 is still labeled proposed in DECISIONS. Technical review does not invent team adoption. |
| M3C-R1-N2, static sequence field types | **Deferred**, minor for the closed registry. |
| M3-D findings | **Fixed; prior approval retained.** Approved storage and its tests unchanged. |

The 104-second verification reservation remains a conservative start-time reservation rather than a hard timer inside M1. The `sim.vvp` allowance remains an estimate, and the disclosed parent-path race remains unchanged. Passing fixture tests do not establish arbitrary generated-code isolation. Q02/Q05 retain their live-provider/execution gates.

Some README test-history/provenance text and the M3 plan's older M3-A status still need a broader current-documentation pass during M3-F. Preserve dated test counts as historical evidence while adding current evidence and clear scope. This does not reopen the specific N1 status corrections verified above.

## 5. Next bounded task and acceptance gate

**Proceed with M3-F's software acceptance handoff (AC1–AC12), with the required FPGA qualification/evidence track in parallel.** Claim exact files, map each criterion to executed commands/artifacts, distinguish real-tool results from test doubles and fixture responses, and record any remaining unexecuted criteria. Then obtain the independent milestone review.

AC13/AC14 require actual board/tool access and a source-linked physical FPGA demonstration under Q11. No hardware evidence or complete M3 acceptance is claimed by this CLI approval. An optional thin demo webpage remains a separate task after the software acceptance work, without replacing board qualification or broadening execution trust.

Future CLI changes should retain all 27 repair tests, the M1/M2 regressions, the seven reviewer controls, active-simulator cleanup and accurate completion-boundary reporting. Save a unique handoff/review for further corrections. No additional fix is required for the two reported CLI findings before starting M3-F work.

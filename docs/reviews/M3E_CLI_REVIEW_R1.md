# M3-E2 Independent Review R1 — Repair CLI and Signal Integration

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-E part 2 (CLI)  
**Round:** R1  
**Reviewer:** Codex; implementation authored by Claude Code.  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the offline reviewed-fixture repair CLI.

Reviewed [M3E_CLI_HANDOFF_R1.md](M3E_CLI_HANDOFF_R1.md), the shared contract and [M3 plan](../milestones/M3_PLAN.md), including the [approved E1 controller](M3E_CONTROLLER_REVIEW_R2.md). No critical or important application defect was verified. Two minor findings concern stale current-status documentation and an interruption message around the completion boundary. M3-F acceptance work may proceed; full M3 and its physical FPGA gate remain incomplete.

## 1. Scope and preservation

| File | SHA-256 at review |
| --- | --- |
| `src/verilog_copilot/cli.py` | `9356ad34ebef24967f99b1f3415cd01ff35c88b1eecd5e3a2ecf806b315ba88b` |
| `tests/integration/test_repair_cli.py` | `3dabb9456c651477bbca74c3d4e869c68a5e62ee3077e602de50bb01f84931cc` |

The CLI is the only pre-existing application/test file changed from the E1 review snapshot. The new integration tests and README repair section were inspected. All other application/tests, controller/storage, trusted fixtures and registry pins are preserved. Previously read shared instructions, specification, architecture, decisions, team roles and M3 plan are unchanged.

Independently removed the new repair parser/dispatch/function/imports and extended docstring **in memory**, reconstructing the approved pre-E2 CLI exactly: SHA-256 `f2ccf45b2065f126bcfd20cedc32a16032b7b9be165a0f6eaa27d2b2a390d628`. This verifies that existing `verify` and `generate` implementations were preserved, beyond merely passing their regression tests. No source file was changed for this comparison.

This review edits only this report, the review index and the required roadmap status/ownership entry. Application code, tests, README, trusted assets and historical reports/handoffs remain read-only. No installation, live model call, commit, tag change or push was performed.

Documentation verification passed: `git diff --check`, all 182 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming the exact edit scope and unchanged Git heads/tags.

## 2. Independently executed tests

Environment: macOS, existing `.venv`, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. Local evidence: `/private/tmp/capstone-m3e-cli-review.mzlp6b8y/`.

The existing signal tests inspect the process table with `ps`/`pgrep`. The default Codex sandbox denies that access. The first full run consequently had two environment-related signal-test failures. Process-table access was then authorized for a focused signal run and the complete suite; both passed. The initial failure is retained below rather than presented as a passing sandbox run.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/full` | Initial sandbox run: **1427 passed, 2 failed**, 85.18 s. Both failures are the signal tests whose `ps`-based `vvp_seen` guard cannot succeed without process-table access. `full.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/full-process-access` | With authorized process-table access: **1429 passed**, 86.29 s; `full-process-access.log`. Includes all new and existing tests. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/no-icarus` | **1338 passed, 91 skipped**, 29.98 s; `no-icarus.log`. All skips identify missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/test_repair_cli.py -k 'not interruption' --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/focused` | **20 passed, 2 deselected**, 16.49 s; `focused.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/test_repair_cli.py -k interruption --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/signals` | With authorized process-table access: **2 passed, 20 deselected**, 2.80 s; `signals.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3e-cli-review.mzlp6b8y/test_cli_probes.py --basetemp /private/tmp/capstone-m3e-cli-review.mzlp6b8y/probes` | **5 passed, 2 failed**, 2.78 s; `probes.log`. Five positive CLI controls; two failures establish Minor N2, not an active-simulation cleanup failure. |

The five independent positive probes run the four README repair examples with fresh scratch output paths containing spaces/Unicode, check their exits and inspection completeness, and verify that an unsupported live-provider switch is rejected before creating an output. Existing example directories under `runs/` were left untouched.

The two additional negative probes invoke the real controller and real Icarus, then deliver an actual SIGINT/SIGTERM at a controlled call-return boundary after `result.json` has committed. They concern message accuracy, as detailed below. No untrusted RTL was executed. Claude's reported cleanup/exit mutation experiments were not independently rerun as separate experiments.

## 3. Verified behavior and acceptance

- **Public CLI:** the additive `repair --task --sequence --output` interface validates registered choices and uses the reviewed sequence limits unchanged, the fixed offline model label and the approved controller defaults. It exposes no trust override, arbitrary RTL source or live provider selection.
- **All 12 reviewed sequences:** real CLI runs reproduce the reviewed stop reasons, categories, provider-call counts and final-verdict exit codes; every normal run inspects complete. Repaired mismatch and compile error reach a genuine checker pass. Initial success, repeats/cycles, exhaustion and terminal failure/unknown outcomes retain their meaning.
- **Exit policy:** verified pass → 0, definite final failure → 1, unknown → 3, usage/output errors → 2. A repeat or budget stop after a failed candidate retains exit 1. It is correct to map from the final verdict rather than assume every budget stop is unknown.
- **Lineage and oracle integrity:** the repaired-mismatch test checks parent links, initial nonzero errors, final 256 checks/zero errors and feedback counts. Existing checker/fixture integrity tests pass. No scoring asset or expectation changed.
- **Usage/collision/missing tools:** unknown tasks/sequences fail before output creation; existing output and unusable parents are refused; missing tools produce an inspectable unknown result. Fresh paths with spaces/Unicode work in the independent probes.
- **Active interruption:** the driver waits until `vvp` is observed among the CLI's descendants before signaling. It requires `vvp_seen=True`, exits 130/143, no `result.json`, retained partial evidence and no surviving recorded descendant PID. Both tests pass with the required process-table access. The PID check addresses the real simulator's relative `sim.vvp` argv; a path-only `pgrep` assertion would have been insufficient.
- **M1/M2 compatibility:** exact pre-E2 CLI reconstruction and passing full regressions preserve existing commands. Controller and storage hashes remain at their approved versions.

This establishes the E2 portions of M3-AC9/AC10/AC11 and public-CLI evidence for the existing repair scenarios. It is not a full M3 acceptance report. The new API/CLI work remains fixture-driven rather than live inference.

## 4. Non-blocking findings

### M3E2-R1-N1 — Minor: current README status contradicts the implemented offline repair path

**References:** `README.md:18`, `:46`, `:65` and `:70`; compare the new working repair section at `:210`–251.

**Verified evidence:** the overview says automated repair is planned, the status row says there is no repair loop, and the approval paragraph still describes only M2-A while saying no complete M2 pipeline exists. The same README now documents a functioning repair CLI, and independently executed tests verify that path.

**Consequence:** teammates cannot reliably distinguish implemented offline generation/repair from the still-planned live model integration. Some text predates this slice and was outside the implementer's narrow status-edit claim; it does not invalidate the application behavior.

**Recommendation:** in a bounded current-documentation update, split live runtime model integration (planned) from reviewed offline repair (implemented/tested), link the current M2/E1/E2 verdicts and retain the pending full M3/hardware status. Preserve dated historical reports. This can be done during M3-F documentation preparation before publication.

### M3E2-R1-N2 — Minor: a signal after result commit can produce an inaccurate interruption message

**Reference:** `src/verilog_copilot/cli.py:254`–266.

**Verified reproduction:** a scratch wrapper calls the actual `run_repair`, waits for it to finish, and sends SIGINT or SIGTERM to the CLI process immediately before returning to `_cmd_repair`. The registered handlers run normally. Both probes observe:

```text
exit: 130 or 143
result.json: exists
inspect_repair_run(...).complete: True
stderr: repair run incomplete, no result written
```

The two assertions against the inaccurate message fail. The candidate really passed and the committed result remains internally consistent. This does not demonstrate a false functional pass, a surviving child or an interruption during active verification that wrongly publishes a result. It is a narrow completion-boundary reporting issue.

**Consequence:** a user interrupted around completion may be told no result exists even though a valid completed run was saved.

**Recommendation:** make interruption wording reflect the actual publication state, or use neutral wording directing the user to inspect artifacts. Preserve a committed result and report it accurately. Add the post-commit signal cases alongside the existing active-`vvp` tests when this small follow-up is claimed. No schema or controller rewrite is needed.

## 5. Prior issues and coverage decisions

| Item | Disposition |
| --- | --- |
| M3E-R1-I1/I2/N1 | **Fixed; E1 approval retained.** The approved controller is unchanged and all regressions run in the full suite. Cleanup remains a conservative reservation rather than a hard timer inside M1. |
| M3C-R1-N1, default-limit exhaustion | **Accepted coverage completed across E1/E2.** The labeled controller double covers default two-repair exhaustion; the real CLI demonstrates the reviewed one-repair exhaustion sequence. The prior clarification does not require a third fixture or default-limit real-CLI exhaustion. |
| M3B-R2-N1, feedback-budget representation | **Resolved by implemented preflight; retained.** M3-P9 remains a proposal in DECISIONS; this review does not invent team adoption. |
| M3C-R1-N2, static sequence field types | **Deferred**, minor for the closed registry. |
| M3-D findings | **Fixed; prior scoped approval retained.** Approved source and trusted assets are unchanged. |

Provenance-denial evidence appropriately stays at controller level because the closed CLI fixture set cannot normally return unreviewed bytes. The independently executed test confirms there is no CLI live-provider switch. Neither this fact nor passing fixture tests establishes generated-RTL isolation. Q02/Q05 remain gates for live inference and processing model output.

The 104-second time reservation, executable-size estimate and disclosed parent-path race retain E1/D limitations. Tests were run on macOS; Linux signal portability and SIGHUP were not independently exercised. The process-table access requirement is an environment constraint for these tests, not a reason to weaken the `vvp_seen` cleanup guard.

## 6. Next work and acceptance gate

**Proceed to M3-F software acceptance evidence and the parallel FPGA qualification track under separate exact-file claims.** Prepare the complete matrix with explicit executed evidence, refresh current documentation (N1), and schedule N2 as a small follow-up. Both findings are non-blocking for this offline CLI verdict.

For any subsequent CLI correction, retain all 22 new tests, the M1/M2 regressions, real Icarus sequence outcomes, active-process signal cleanup and collision refusal. A fix for N2 should additionally make both post-commit signal messages accurate without losing completed evidence. Save a unique implementation handoff and obtain independent review.

Full fall M3 still requires the M3-F acceptance review and AC13/AC14 physical FPGA evidence. Board/tool access remains unresolved under Q11. An offline software approval must not be labeled as a live-model baseline, benchmark evaluation, faculty checkpoint completion or a finished FPGA demonstration. Technical review does not adopt pending team decisions.

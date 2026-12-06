# M3 Demo v1 — V1-D2 Independent Correction Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-D2 cancellation-target correction  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — corrected D2 scope**  
**Handoff:** [correction handoff R2](M3_DEMO_V1D2_PAGES_HANDOFF_R2.md)  
**Previous review:** [pages review R1](M3_DEMO_V1D2_PAGES_REVIEW_R1.md)  
**Contract:** [demo_v1 §8.2 and §8.5](../contracts/demo_v1/README.md)

## 1. Conclusion

**M3-V1D2-R1-I1 is independently verified fixed.** A stale, unused Cancel form for A no longer cancels its Mock or Describe successor B. The submitted target is checked against the tracked job while holding the same lock that starts/replaces jobs and sends the initial cancellation signal. Missing/malformed targets are refused; current-job cancellation, nonce replay protection, escalation, reaping and shutdown checks pass.

Independent results: **472 focused tests passed**, **all 17 original reviewer cases passed**, exact old-code control reproduced the **two expected stale-cancel failures**, and a scratch check-before-lock mutation caused the forced-interleaving regression to fail as expected. No new implementation defect was established.

**Claude may proceed to V1-E** under a fresh exact-file claim: native fake-provider browser walkthrough, documentation and closeout. D2 approval is scoped to the implemented/tested behavior; native Back/restoration, true phone width and interaction checks remain open. No real custom API result or full M3/FPGA completion is claimed.

## 2. Inspected correction

Read the shared rules, current ownership/contract, R1 acceptance and correction handoff. Claude released its claim. Verified the pre-edit source/test/demo/contract copies against the independent R1 inventory before using them for diffs.

- [Cancel form](../../demo/app.py:722) includes its job's escaped 16-hex id in a hidden `job` field.
- [HTTP handler](../../demo/app.py:1224) preserves earlier transport/origin/token/nonce checks, consumes the nonce, validates the target's format, and passes that target to the manager. Stale targets get a fixed notice; no handler snapshot selects a replacement job. There is no untargeted HTTP fallback.
- [JobManager.cancel](../../demo/jobs.py:252) reads the tracked job, compares its id and state, and begins cancellation within one lock. A different id raises `StaleJobError` without signaling. AST comparison finds **only `cancel` changed among existing JobManager methods**; shutdown, escalation, signaling, reaping and starts retain their code.
- Contract describes the additional field and refusals. Existing HTTP/direct-manager test call sites now supply the intended job, retaining assertions. New tests cover stale successors, invalid/missing targets, no signals, manager preconditions and a forced replacement before lock acquisition.
- All `src/`, views, CSS/JavaScript, fixtures, examples and other tests are unchanged. No provider, verifier, run schema or spending policy change.

**Design disposition:** binding the action through a target field plus an atomic manager precondition is appropriate for this local same-origin application. The goal is to prevent an old UI form from implicitly selecting a successor. This is not a per-job authorization model: a client already holding the valid page token/nonce may deliberately name the current job, as it could through that job's own Cancel form. An additional nonce-to-job store is not needed to close the reviewed correctness issue. R1's “tampered target” acceptance concerns malformed/stale identifiers and silent target substitution, not prohibiting an otherwise authorized explicit current-job request.

Reviewer edits are only this new report, index and required roadmap coordination/current-next-work text. Prior reports remain immutable. HEAD stays `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; original run evidence, ledger and refs are preserved.

## 3. Independently executed evidence

Existing environment; no installation. API key removed from commands. Tests use loopback and fake children/providers; two focused integration cases run real offline Icarus against reviewed fixtures. No paid request, image build/pull, original-run edit, ledger reset, FPGA action or publication.

```sh
S=/private/tmp/capstone-demo-v1d2-r2-review-wqh740ce
```

### Complete focused demo/cancellation suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_v1_cancel.py tests/unit/test_demo_v1_pages.py \
tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py \
tests/unit/test_custom_v2_runs.py tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py > "$S/focused.log" 2>&1
```

**472 passed, zero failures/errors/skips, exit 0, 232.71 seconds.** Includes all 13 new cancellation cases, existing form/budget/nonce/display behavior, real server-process cancellation/shutdown, and both real offline-Icarus demo integrations. Existing integrations received required localhost/process access.

The full **3,190-pass** backend/runtime suite is Claude's reported result, **not rerun here** for this localized correction. R1 independently ran 3,177 full tests; underlying backend/runtime bytes remain unchanged. No full no-Icarus matrix, native browser session or actual paid child was executed in this review.

### Original reviewer probes

The original R1 scratch file was copied with assertions retained. Its hidden-field reader was adapted to include `job` **when present in the form**; roots without that field remain unchanged. This exercises a genuine targeted form on the correction and the genuine untargeted form on the old code, rather than making the fix pass merely by omitting its new field.

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=.:tests/unit PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/original-probes-tmp" --junitxml="$S/original-probes.xml" \
"$S/test_reviewer_pages.py" > "$S/original-probes.log" 2>&1
```

**17 passed, zero skips, exit 0, 13.62 seconds.** Both stale-successor reproductions now leave B running with no cancellation steps, and the positive current-job/replay control still passes. The remaining 15 controls retain form/example isolation and 422 nonce behavior.

### Exact old-code behavior control

Scratch `old-code/demo` contains the current unaffected demo files with **only app.py/jobs.py replaced by the hash-verified R1 copies**. A pytest plugin asserts both imported modules actually come from that control directory, preventing an import-path false control. Production files are never replaced.

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH="$S:.:tests/unit" PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -p old_code_plugin \
-o "pythonpath=$S/old-code src . tests/unit" -q -rs \
--basetemp "$S/old-control-tmp" --junitxml="$S/old-control.xml" \
"$S/test_reviewer_pages.py" -k old_cancel > "$S/old-control.log" 2>&1
```

**2 expected failures / 15 deselected, exit 1, 5.71 seconds.** Both are behavioral assertions: A's old form again changes B to cancelling. Zero collection/setup errors; failures are not missing-field, missing-name or argument-shape errors. This independently distinguishes the corrected behavior from the exact reviewed implementation.

### Atomicity regression sensitivity control

Scratch `race-control/demo` starts from corrected code. Only the target comparison is moved before lock acquisition; the same API and error classes remain. The plugin again asserts the control import paths.

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH="$S:.:tests/unit" PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -p race_code_plugin \
-o "pythonpath=$S/race-control src . tests/unit" -q -rs \
--basetemp "$S/race-control-tmp" --junitxml="$S/race-control.xml" \
tests/unit/test_demo_v1_cancel.py -k job_replaced > "$S/race-control.log" 2>&1
```

**1 expected failure / 12 deselected, exit 1, 5.08 seconds.** The replacement hook fires; the mutant redirects to B's job rather than the required stale refusal. This is a behavioral failure with zero setup errors and verifies that the new interleaving test catches the lock-placement bug. The same test passes in the corrected focused suite. It is not a claim of exhaustive concurrency testing.

Claude's other mutation controls were not independently rerun. Expected old/mutated-code failures above are successful sensitivity evidence, not current implementation failures.

### Historical evidence and preservation

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
```

All **nine historical US$25 live runs independently inspect complete with zero problems**. Real ledger hash matches the pre-Claude baseline. Final preservation checks confirm all 362 original run files, Git refs, historical reports and reviewer-read source/tests unchanged by review; scoped whitespace and report file/line links pass. Fake-child fixtures clean up their processes. No Docker worker was needed or launched for this focused correction; no new full-runtime cleanup claim is inferred.

## 4. Acceptance and issue tracking

| R1 requirement / issue | Verified disposition |
| --- | --- |
| **M3-V1D2-R1-I1**, unused A form cancels successor B | **Fixed.** Original Mock and fake Describe cases pass; exact old-code controls reproduce both failures. |
| Target check atomic with replacement/start | **Fixed within reviewed design.** Comparison and signaling are inside the same manager lock; forced interleaving passes, check-before-lock mutation fails. |
| Missing/malformed/random/stale target affects no running process | **Pass.** New cases verify 400/stale refusals, no signals/steps and nonce consumption. |
| Valid current cancellation, duplicate nonce, escalation and shutdown | **Pass.** Focused unit/real-process integration tests retain termination/reaping and expected redirects; shutdown code is unchanged. |
| **M3-V1A-R1-N2**, wording/server replay versus native Back | **Wording and server replay portions fixed; native portion deferred to E.** The added cancel 400/refusal behavior is accurately documented. No claim that every POST redirects or that HTTP tests establish browser restoration behavior. |
| **M3-V1D1-R1-I1/original N1**, long names and seconds | **Fixed; retained.** CSS/views unchanged and display tests pass; same-second visible ties remain the declared limitation. |
| **M3-V1C2-R1-N1**, guard/doc correction | **Fixed; retained.** Focused modules preserve their guard and negative tests. |
| **M3-V1A-R1-N1**, interface binding | **Fixed; retained.** No backend change; archive checks remain complete. |
| Native focus/clipboard/download/true phone width; closeout R1 N1/N2 wording | **Deferred / open for E.** Not performed here. |

No new Critical, Important or Minor implementation issue was established. D2's previous blocking finding is closed. This approves the corrected demo pages/job workflow within the tested scope, not an authenticated multi-user job service, live-model efficacy, full M3 or required hardware delivery.

## 5. Next task: V1-E

Use a fresh exact-file claim to complete the native fake-provider walkthrough and documentation closeout. Include browser Back/restoration and stale tabs, current/stale cancellation, focus, long labels/true phone width, Copy/Download, read-only History, no-repeat behavior, budget/consent and server restart. Retain the generated-not-verified custom scope and optional pre-fill disposition.

Update README/runbook/contract status and the earlier closeout wording, save a unique handoff and release ownership for independent review. A fake rehearsal is not a real API result. No paid API request, image build/pull, FPGA work or publication is authorized by this review.

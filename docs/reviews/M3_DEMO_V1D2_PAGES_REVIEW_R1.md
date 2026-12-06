# M3 Demo v1 — V1-D2 Independent Pages Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-D2 tabs, Describe form, job view and navigation  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED**  
**Handoff:** [V1-D2 handoff R1](M3_DEMO_V1D2_PAGES_HANDOFF_R1.md)  
**Previous review:** [V1-D1 correction R2](M3_DEMO_V1D1_DISPLAY_REVIEW_R2.md)  
**Contract:** [demo_v1 §7–§8](../contracts/demo_v1/README.md)

## 1. Conclusion

The requested three-tab and simplified-input structure is implemented. The submitted **3,177 tests independently pass**. However, an unused Cancel form from an old job can cancel a newer job, even after the old job URL correctly returns 404. **Important I1 must be fixed before D2 approval and final native rehearsal.**

This is a job-targeting correctness problem, not a demonstrated API-key leak, custom verification bypass or duplicate-generation flaw. It needs a small form/handler/manager correction and regression coverage, not a redesign. Both reproductions use fake child commands and make no paid call.

**Next:** Claude fixes I1 under an exact-file claim, saves a correction handoff and releases ownership for independent re-review. V1-E remains the later native browser/documentation closeout; no live spend or publication is authorized here.

## 2. Actual changes and positive findings

Read the shared project rules/architecture, current ownership, demo-v1 contract, D1 R2 review and D2 handoff. Claude released ownership. Compared source/test/demo/contract pre-edit copies to the independent D1 R2 inventory before diffing; coordination documents legitimately include the intervening review records.

- Exactly Describe, Mock and History tabs, with documented legacy GET aliases and no GET-triggered start.
- Name and Description are required; Advanced fields are optional and folded until used/erroring. Strict v2 server validation remains the boundary; unsafe fields are cleared and escaped, consent is unticked after errors, and field errors return 422 with fresh nonces.
- Verified adder example is a separate sibling form and fixed server-side task. Non-empty Describe fields are refused in both `example` and `live` aliases. Custom requests remain generation-only, including a description that resembles the fixed adder.
- Accepted starts redirect to a read-only job-specific URL. Ordinary complete endings redirect to results; refusal/no-run/incomplete/impossible endings retain attention messages. Untracked job IDs return 404. Labels stay out of the status JSON and are escaped in job headings.
- JavaScript polls only the active job view and reloads that view's path; workspace drafts are no longer cleared by status polling. The changed script still writes text with `textContent`, not HTML.
- Both paid forms use the same budget state; the updated test helper checks all four paid controls. Consent, budgets and no-repeat guards remain independently enforced by the existing backend.
- Existing tests were changed as declared to follow moved captions/links and v2 form semantics. No old test function was removed. History timestamps with seconds and long-name wrapping remain; `#job-h` joins the wrapping rule.

Changes are confined to the declared demo app/jobs/JS/CSS, tests and contract/status documentation. `demo/views.py`, all `src/`, fixtures and example JSON records are unchanged from the approved baseline. Generic `JobManager.cancel()` is also unchanged; I1 is exposed by the new job-specific page workflow using that untargeted operation.

Reviewer edits are only this report, the index and required roadmap coordination/current-next-work text. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. Historical reports and original evidence are preserved.

## 3. Independently executed checks

Existing environment; no dependencies installed. Validation commands remove the API key. Test fixtures use a sentinel key, fake providers/child commands, and loopback. Full regression additionally runs the existing real host-Icarus and approved real Docker-worker tests on reviewed fixture bytes. No paid API request, image build/pull, original-run edit, ledger reset, FPGA action, commit/push or tag change.

```sh
S=/private/tmp/capstone-demo-v1d2-review-umncmu2a
```

### Full regression

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests > "$S/full.log" 2>&1
```

**3,177 passed, zero failures/errors/skips, exit 0, 463.66 seconds.** Matches the reported total; includes all **78 new page cases**, 28 real isolated-Icarus cases and five real live-verify-worker cases, unskipped. Existing integrations received required localhost/process/runtime access.

Claude's 457-pass/two-skip focused matrix, 17 mutation controls and eight-page headless layout captures were inspected as handoff claims, not independently rerun. The full suite and additional HTTP probes below are this review's executed evidence. No native browser/Back/restoration/clipboard/true-phone-width walkthrough or actual Describe API call was performed.

### Reviewer HTTP probes

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=.:tests/unit PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
"$S/test_reviewer_pages.py" > "$S/probes.log" 2>&1
```

Initial probe version: **1 failed / 15 passed, exit 1, 12.47 seconds.** The failure is I1 with a newer Mock job. Passing controls cover normal current-job cancellation/replay refusal, exactly three tabs, distinct paid-form nonces, Name + Description producing a portless v2 generate-only command, all six Describe fields rejected by each example alias, and 422 nonce consumption/fresh-nonce recovery.

Then parameterized the stale-form case to add a fake Describe successor and ran only that new case:

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=.:tests/unit PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/stale-described-tmp" --junitxml="$S/stale-described.xml" \
"$S/test_reviewer_pages.py" -k 'old_cancel and describe' \
> "$S/stale-described.log" 2>&1
```

**1 failed / 16 deselected, exit 1, 3.99 seconds.** Same I1, now cancelling a fake `custom`/Describe job. The final scratch file contains 17 cases; these two invocations establish **two failing target cases and 15 passing controls**, rather than a claimed single 17-case run. The Describe child is a harmless sleeping Python substitute for the CLI: it never contacts a provider, opens the real spend ledger or executes RTL.

### Saved evidence and cleanup

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
/Users/ycw/.docker/bin/docker ps --all \
--filter label=verilog-copilot.isolated-worker --format '{{.ID}}'
```

All **nine historical US$25 live runs independently inspect complete with zero problems**. The real ledger hash matches its baseline; original 362 run files and Git refs are unchanged. Labeled worker query is empty, exit 0. Fake-child fixtures clean up both reproduction processes. Final scoped whitespace/report file-line checks pass; no application/test file was edited by the reviewer.

## 4. Finding

### M3-V1D2-R1-I1 — Stale Cancel form cancels the successor job (Important; blocks approval)

**Relevant code:**

- [running_panel](../../demo/app.py:715) emits a Cancel form with only the generic page token and nonce; its intended job ID is not submitted or bound to that nonce.
- [POST /cancel](../../demo/app.py:1214) consumes the nonce, then calls `jobs.cancel()` without an expected target.
- [JobManager.cancel](../../demo/jobs.py:248) locks and cancels whichever job is currently running. The lock protects that operation, but there is no target-ID precondition.

**Verified reproduction:**

1. Start fake job **A** and GET `/jobs/A` while it runs. Save its still-unused Cancel form token/nonce.
2. Allow A to finish naturally. Start a newer job **B**, leaving B running.
3. Confirm GET `/jobs/A` now returns **404**: A is no longer tracked.
4. POST A's saved, unused form to `/cancel`.
5. The server returns **303 to `/jobs/B`**; B changes from `running` to `cancelling` and acquires SIGINT cancellation steps.

Reproduced with B as both Mock and fake Describe. Ordinary cancellation of the current job passes the positive control. The stale body was **never submitted before**, so one-time nonce replay protection is working as designed and cannot solve this targeting problem by itself.

**Consequence:** an old tab/history-restored page can stop another run rather than the job shown to the user. For a real paid child, interruption could also leave an open reservation under the existing cancellation policy; that cost/reservation consequence is an inference from the shared handler and policy, not an executed paid experiment. Background polling/automatic 404 reload cannot guarantee protection against a click before the next poll or a suspended tab.

**Recommended fix:** bind the Cancel form (or its nonce context) to the intended job ID. Require an exact match against the tracked running job **inside the manager's cancellation lock**, then signal only that job. Reject missing, malformed, untracked or replaced targets without touching the successor. A handler snapshot check followed by an unrestricted `cancel()` call would retain a check/use race. Keep server shutdown able to cancel its current process and preserve escalation/reaping; never accept a browser-selected PID or command.

Update the small cancellation contract/form expectations as needed under the claimed files. No storage migration, framework or change to generation/provider policy is required.

**Required regressions / re-review acceptance:**

- A's unused Cancel form after B starts leaves B running, with no signal/cancel-step change; test Mock and fake Describe successors.
- A stale form after the tracked ID is replaced is refused, even though its nonce was valid and unused.
- Target validation and cancellation are atomic with respect to job replacement/start; cover a forced interleaving or equivalent manager-level precondition test.
- Current-job cancellation still redirects to its own job view and terminates/reaps correctly. Repeated/used nonces still have no additional effect.
- Missing/tampered target identifiers do not select another job. Preserve normal server-shutdown cleanup and all no-paid-call tests.

### Coverage gap

The submitted tests separately cover GET of a replaced ID and replaying a **used** Cancel nonce. They omit the combination of an **unused** Cancel nonce from A with a running successor B. Consequently the 78-case page suite and described mutation controls do not establish target-safe cancellation across job changes. Add this case rather than weakening the existing replay or untracked-GET checks.

## 5. Acceptance and carried issues

| Area / previous item | Disposition |
| --- | --- |
| Three tabs, Name + Description/Advanced, examples isolated from custom text | **Implemented and tested.** Full suite and independent positive probes pass; optional pre-fill is explicitly deferred. |
| Job-view states, 303 result redirects, refusal/partial warnings, read-only GETs | **Implemented within tested HTTP scope.** Cancellation target integrity fails I1; D2 approval withheld. |
| Body limits, strict decoding, maximum Describe form | **Submitted tests independently pass** in the full run. No transport-boundary defect established. |
| M3-V1A-R1-N2 wording/server replay checks | **Unresolved overall; wording and already-submitted-body checks fixed.** 422 is accurately distinguished from redirects, replay tests pass, native Back/form restoration remains for E. New I1 is a separate unused-stale-form targeting flaw. |
| M3-V1D1-R1-I1 and original N1 | **Fixed; retained.** Views/time code unchanged; wrapping rule only adds `#job-h`; display regression passes. Same-second visible collisions remain the declared limitation. |
| M3-V1C2-R1-N1 guard/doc correction | **Fixed; retained.** New pages module uses the strengthened display guard; no backend execution in reviewer probes. |
| M3-V1A-R1-N1 interface binding | **Fixed; retained.** All `src/` unchanged; archive checks remain complete. |
| Native focus/clipboard/download/true-phone checks and closeout R1 N1/N2 wording | **Deferred / open for E.** Do not infer browser behavior from HTTP tests or the handoff's headless snapshots. |

No Critical issue, new false-PASS path or new custom RTL execution authority was established. Earlier backend and D1 display approvals remain intact. The blocking issue is confined to cancellation of the wrong tracked process.

## 6. Next handoff

Claude should claim the precise app/jobs/contract/test files required for I1, implement the bounded target check, retain the passing form/budget/nonce boundaries and add the stale-successor/atomicity regressions. Save a uniquely named correction handoff with executed results and released ownership; Codex independently re-reviews before D2 approval.

V1-E follows that approval: native fake-provider walkthrough, long labels/phone width/focus, browser Back and no-repeat behavior, clipboard/downloads, READMEs/runbook/contract status, closeout wording and restart rehearsal. No paid API call, image build/pull, FPGA work or Git publication is authorized by this review.

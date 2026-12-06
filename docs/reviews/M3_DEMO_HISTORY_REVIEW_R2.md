# Demo UI History Correction — Independent Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo presentation follow-up, History correction R2  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested History UI correction scope**  
**Handoff:** [correction R2](M3_DEMO_HISTORY_HANDOFF_R2.md)  
**Previous review:** [review R1](M3_DEMO_HISTORY_REVIEW_R1.md)  
**Work order:** [History plan](../milestones/M3_DEMO_HISTORY_PLAN.md)

## 1. Conclusion

**M3-HISTORY-R1-I1 and M3-HISTORY-R1-N1 are independently verified fixed.** Incomplete result evidence now triggers a visible warning and opens History's command details, even after an ordinary exit. Normal completion is a small status/link row, with no Last job card or technical exit caption above the form. Details remain in History and the result page.

Independently reproduced **260 passing demo tests, no skips**, and **all six unchanged reviewer probes pass**, including the three previously failing warning cases. Targeted tests distinguish the correction from the exact previous app behavior. No new blocking or non-blocking code finding was established.

Approval remains scoped: the new History/result-link native keyboard walkthrough has not been completed, and earlier closeout wording issues remain deferred. This is not evidence of an actual custom-model run, actual live repair, FPGA acceptance or complete M3.

## 2. Inspected correction and preservation

Read the correction handoff, R1 findings/acceptance, work order and current shared-contract/ownership records. Claude released its claim. Compared actual current files against the previous independent R1 inventory; hash-verified the supplied old app/unit/integration copies before diffing or executing controls.

- Changed application functions are **exactly `attention_text` and `finished_notice`**; AST comparison finds no other changed/new function or class.
- The warning check tests `not view.complete`, preserving refusal, no-run and cancellation priority. Existing result links and conditional paid-ledger guidance remain. The normal row is selected only when no attention condition exists.
- History details use the existing shared attention helper, so incomplete cases open automatically. No new route, schema, provider, job or storage behavior.
- Unit changes are confined to `job_notice` and the two declared History-presentation tests, plus two appended test functions/four cases. Exit/inspection assertions moved to History rather than being removed.
- The integration test changes only the workspace completion sentence; its result verdict, attempt, checker and download assertions remain.
- Reconstructed the R1 demo README from its preserved prior diff, verified its hash against R1, then confirmed the current README differs only in the after-job layout bullet (including its new attention sublist).

Reviewed app SHA-256: `9be9961a65d02529486e995395d1db0dbba849a1bd17615d927617884e077f1e`. Previous app: `ca290e14a9ac1169ce46fa86ca6fe236978db1efabc7e188cde4c50b49795428`.

`jobs.py`, `views.py`, CSS/JS, all `src/`, contract records, trusted assets and historical reports retain their previous hashes. Original root run evidence and Git refs are preserved. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this is a working-tree review.

## 3. Independently executed validation

Existing project virtual environment, no installation. Real API key removed; fake children/providers and controlled offline fixture RTL only. Scratch:

```sh
S=/private/tmp/capstone-demo-history-r2-review-lntuwrsa
```

### Complete bounded demo regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py > "$S/focused.log" 2>&1
```

**260 passed, zero failures/errors/skips, 141.79 s.** Matches Claude's count. Both host-Icarus controlled mock cases ran. Includes real localhost/server-process, cancellation/refusal, custom-result, safe-download and field-error cases. The four new cases verify incomplete evidence for live/custom/mock job kinds and cancellation-message priority.

### Unchanged original reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
/private/tmp/capstone-demo-history-review-dq6ce_gm/test_review_probes.py \
> "$S/probes.log" 2>&1
```

**6 passed, no skips, 5.69 s.** The probe source is unchanged. It imports the current test helper, whose inspected change correctly slices either the small row or warning card between navigation and the form. Thus the formerly failing incomplete-warning assertions still cover the displayed completion area. The three successful result-link/no-embedded-code controls remain passing.

### Exact R1-source discrimination

Copied current source, tests, demo, contracts and pyproject into `$S/control`; replaced only its app with the hash-verified R1 file. From that scratch working directory:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest \
-p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/control-tmp" --junitxml="$S/control.xml" \
tests/unit/test_demo_app.py tests/integration/test_demo_mock_icarus.py \
-k 'incomplete_evidence_after_an_ordinary_exit or more_specific_cancel or finished_custom_job_links or finished_job_leaves or offline_mock_job_runs_the_reviewed_cli' \
> "$S/control.log" 2>&1
```

**7 expected failures / 1 pass / 246 deselected, no skips, 8.27 s.** Three cases fail because R1 omits the incomplete-evidence warning; four fail on the old success card/completion wording (two unit and two real-Icarus integration cases). Cancellation priority passes on both versions. These are behavioral assertion failures, with no AttributeError or other missing-interface failure. All eight cases pass on the actual current app in the full demo suite above.

### Visual/documentation checks and unexecuted work

Viewed the implementer's existing `history2/walk/generated/shots/workspace-after.png`: normal completion is now a short row immediately above the form, rather than the former roughly 220-pixel card. No Last job heading or exit/inspection paragraph is present there. This supports N1 closure; the image is explicitly **implementer-produced headless evidence**, not a new native capture or an independent pixel measurement. The slight text/button alignment difference does not justify another correction batch.

Verified **11 local relative paths** across demo README and the handoff, and scoped `git diff --check`. Source/inventory/ref preservation was checked before finishing.

**Not performed this round:** native browser/keyboard rehearsal, full repository suite, alternate SDK/tool matrices, actual API request, fresh worker/profile qualification, model RTL execution, synthesis or FPGA work. Earlier native blank-content/capture errors remain an unresolved qualification limit; this review neither declares them fixed nor attributes them to application code. No rehearsal server or browser was started by this round.

## 4. Issue tracking and acceptance

| Finding / obligation | Disposition and evidence |
| --- | --- |
| **M3-HISTORY-R1-I1 — Important**, missing ordinary-exit incomplete-evidence warning | **Fixed.** `app.py:652` checks incomplete inspection; workspace warning, result link, paid-only ledger guidance and open History details are covered by the new cases. All three original negative probes pass. Exact R1 control reproduces the defect. |
| **M3-HISTORY-R1-N1 — Minor**, oversized Last job success card | **Fixed.** `app.py:686` returns a small status/link row for ordinary completion; original card remains only for attention cases. Presentation assertions, integration cases and inspected capture support closure. Exit status/duration/inspection context are retained in History. |
| R1 D1/D2, attention disclosure/messages | **Accepted behavior retained.** Refusal and cancellation retain priority; incomplete evidence adds a specific warning without inferring a reservation or correctness from exit status. |
| Native new-link/focus/uninterrupted walkthrough | **Unresolved / non-blocking verification follow-up.** Not rerun; earlier observations remain dated. Complete manually on the demo host before presenting. |
| **M3-CLOSEOUT-R1-N1/N2**, runbook mode scope and refusal-evidence attribution | **Deferred**, explicitly outside the correction claim; locations unchanged. |
| Actual custom C3, actual live repair, full M3/FPGA | **Separate / not demonstrated here.** No new paid or hardware evidence. |

Work-order functional acceptance 1–5 is met in the executed automated scope. Acceptance 6's regression checks pass; its native portion remains explicitly pending. Existing security controls, active progress/Cancel, read-only History/result navigation and custom generation-only meanings remain intact.

## 5. Next bounded action

No further application correction is requested for this batch. Restart the demo server before viewing the new Python rendering; browser refresh alone cannot reload an already-running server's functions. A restart must not itself start a paid run.

Finish the fake-child manual/native walkthrough when usable tooling is available: form → running → compact completion → History → result, plus an incomplete/refused case and keyboard focus on the new links. Record a concrete reproduction if blank rendering recurs; do not change backend policy or invent live evidence to work around it. The small deferred documentation clarifications can be folded into a later exact-file documentation update.

**Review-only edits:** this new report, review index and required roadmap current-status/ownership entries. Application/tests, original run evidence, historical reports and Git refs preserved. No installation, actual API request, FPGA work, commit, push or tag change. Ownership released on completion.

# Demo UI History Separation — Independent Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo presentation follow-up, History separation R1  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED — one Important presentation regression**  
**Handoff:** [M3_DEMO_HISTORY_HANDOFF_R1.md](M3_DEMO_HISTORY_HANDOFF_R1.md)  
**Work order:** [M3_DEMO_HISTORY_PLAN.md](../milestones/M3_DEMO_HISTORY_PLAN.md)  
**Previous software closeout:** [review R1](M3_SOFTWARE_CLOSEOUT_REVIEW_R1.md)

## 1. Conclusion

The main separation works: full completed results move off the workspace, History preserves its existing URLs, and detail pages retain inspected results/code/downloads. Running progress and Cancel remain available. **All 256 submitted demo tests independently pass, with no skips.** Existing verification, storage, security and provider boundaries are unchanged.

However, the new warning selection treats an existing **incomplete** result as routine completion if the command exits with a normal code such as 3. The workspace no longer immediately shows NO VERDICT, and History keeps the command message collapsed. **M3-HISTORY-R1-I1 must be fixed before approving this UI change.** Three independent probes reproduce it; the same assertions pass against the hash-verified previous app.

The inspector/result page still correctly refuses a verdict. This is not a false-pass or execution-gate failure, and prior backend/software closeout approvals remain scoped and valid. A smaller success notice is also recommended to match the user's requested simplicity. Native rendering remains partly unverified due the earlier blank-content/tool limitation.

## 2. Changes inspected

Compared actual files with the previous closeout snapshot; accounted separately for the subsequent Codex planning document. Claude changed only `demo/app.py`, `demo/README.md`, affected demo unit/integration presentation tests, index/roadmap and its new handoff. No removed files. Pre-change app, unit tests, integration test and demo README copies were independently hash-verified before diffing.

- Previous app SHA-256: `193fbb3e94877eb046c2862ba6d8299f94509c7d315ada1333dc30fa443bd093`.
- Reviewed app SHA-256: `ca290e14a9ac1169ce46fa86ca6fe236978db1efabc7e188cde4c50b49795428`.
- AST comparison: changed existing functions are exactly `recorded_html`, `job_panel`, `index_page`, `run_page`; seven small presentation helpers are added. Existing handlers, HTTP protections, result rendering and other functions/classes are unchanged.
- `jobs.py`, `views.py`, CSS/JS, all `src/`, contract records, trusted assets and historical reports retain their prior hashes. Original root run evidence and Git refs preserved.
- Existing refusal/exit-label tests retain their safety assertions, moving command-output checks to History. The integration verdict assertion appropriately moves to the linked result page; attempt/checker/download assertions remain. No trusted expectations are weakened.

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review covers working-tree bytes. Review documentation only; no application/test correction, installation, actual API request, FPGA work or publication.

## 3. Independently executed verification

Scratch `S=/private/tmp/capstone-demo-history-review-dq6ce_gm`. Existing virtual environment; real API key removed, fake child/provider or controlled offline fixtures only.

### Submitted demo suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py > "$S/focused.log" 2>&1
```

**256 passed, zero failures/errors/skips, 139.04 s**, independently matching Claude. Includes real localhost/server-process tests and both host-Icarus controlled-fixture integration cases. No actual model result is generated or executed by these tests.

### Independent current-source probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
"$S/test_review_probes.py" > "$S/probes.log" 2>&1
```

**3 passed / 3 failed, no skips, 6.69 s.** Three positive cases verify compact result links and no embedded code across Live/custom/mock workspaces, with no extra child start. Three failed cases exercise incomplete stored evidence on those same tabs (I1).

### Exact previous-source control

Copied current `src`, `tests`, `demo`, contracts and pyproject into `$S/control`; replaced only the scratch app with the verified old file. From that scratch working directory, used the repository virtual-environment executable, the same `PYTHONPATH`/pytest flags and probe file, with `control-tmp` / `control.xml` / `control.log`.

**3 passed / 3 expected failures, no skips, 7.05 s.** Crucially, all three **incomplete-evidence warning assertions pass on the old app**; the three compact-result assertions fail because the old app embedded the full result. No missing-name/structural failures occur. This confirms both the intended improvement and the introduced regression.

An additional local-HTTP facts script records: `inspection_complete=false`, exit 3, workspace warning=false, workspace incomplete/NO VERDICT text=false, History command details open=false, linked result page NO VERDICT=true. Evidence: `$S/incomplete-facts.json`. Its first invocation accidentally used system Python, which lacked pytest and stopped at import; rerunning with the existing project `.venv` succeeded. No installation or product fix was involved.

### Visual/native evidence and limits

- Inspected the implementer's existing `history/walk/generated/shots/workspace-after.png`. It confirms removal of the full result, but still shows a separate roughly 220-pixel-high Last job card above the form (N1). This is an **implementer headless capture**, not a fresh independent screenshot.
- Attempted native Chrome Guest rehearsal against a fresh fake-child server. Inspected the wrapper/child first: dummy key only; `counter4` uses the existing fake provider, and `refuse` is a fixed local exit-2 branch. Native form entry/submission reached POST 303 and created a fake generated run. Paste/multiline input was unreliable; native accessibility value-setting was needed for ports.
- After submission and on reopening the workspace, native content/capture became blank. Local HTTP still returned **200 and 13,545 bytes** of valid workspace HTML, including the compact exit-3 notice and both links. **No native completed flow, new-link focus, History/result click-through or refusal walkthrough is claimed.** The blank-content cause remains unverified; do not equate it with a proven application defect.
- Rehearsal server stopped via Ctrl-C, **exit 0 / `stopped.`**. Guest-window closure was attempted, but CUA timed out; final window cleanup could not be confirmed. Personal profiles were not selected or modified.

No full-suite, SDK-hidden/no-Icarus matrix, paid call, real model inference, worker requalification or FPGA check was performed. Broader unchanged backend campaigns are unnecessary for this bounded renderer change. Source diffs, JUnit/logs, facts and original inventories are in `$S`.

## 4. Findings

### M3-HISTORY-R1-I1 — Important: incomplete evidence loses its visible warning

**Verified references:** [app.py:635](../../demo/app.py#L635), `attention_text`; [app.py:676](../../demo/app.py#L676), `finished_notice`; [app.py:695](../../demo/app.py#L695), `latest_command_html`.

**Reproduction:** finish a fake-provider job with exit 3 and an existing run; remove its scratch `result.json` to model interrupted/failed publication or subsequently lost evidence. `V.load_view` correctly returns an existing view with `complete == False`. Fetch each workspace, History and the result page.

**Actual:** `attention_text` tests whether a view exists, cancellation steps and exit-code class, but never its `complete` flag. It returns `None`. Thus the workspace has no alert or incomplete/NO VERDICT message, and History leaves command output collapsed. Only opening View result reveals NO VERDICT. The same condition showed NO VERDICT immediately in the previous layout. The submitted tests cover partial cancelled runs (exit 130) but not incomplete evidence with ordinary exit codes.

**Consequence:** a storage/evidence failure is presented like an ordinary finished generation, obscuring the very condition that needs inspection before retrying a paid run. No functional pass is established, but work-order acceptance 4's incomplete-evidence/attention obligation regresses.

**Required fix:** handle `view is not None and not view.complete` as attention-worthy. Show a short incomplete-evidence warning, keep a valid result link for its inspection problems, open the History command details, and retain conditional paid-ledger guidance without asserting a reservation exists. Preserve the more specific refusal/cancel messages. Add live/custom ordinary-exit incomplete cases; do not change the inspector, schema, verdicts or backend.

### M3-HISTORY-R1-N1 — Minor: completion notice still dominates the workspace

**Verified reference:** [app.py:683](../../demo/app.py#L683), `section.card.job` with a Last job heading and the full technical caption. The inspected 1280-wide implementer capture places that card above the input form, roughly y=296–517. The description input begins much farther down the page.

The full RTL/result has successfully moved, so functional history separation is achieved. However, the user's main request was to put previous jobs elsewhere and simplify the workspace. A separate Last job card with several lines of exit-code/inspection explanation still gives old activity substantial prominence.

**Recommendation:** make ordinary completion a small single-line status/link row, such as “Run finished · View result,” without a Last job heading. Keep exit code, duration and inspection explanation in History/detail pages; preserve visible concise warnings for attention cases. This is a small presentation refinement, not a reason for a new framework or dashboard. It is non-blocking by itself and can accompany I1.

### Native follow-up — Non-blocking validation limit

New-link keyboard/focus and uninterrupted native form → running → completion → History → result/refusal flow remain **unverified**. Fake-child HTTP/source tests pass, but native blank rendering/capture prevented completion. Retry on usable tooling or manually on the demo host; record any reproducible browser-only failure before assigning code changes.

## 5. Acceptance and decision review

| Work-order item | Status |
| --- | --- |
| 1 — workspace without full previous result | **Met functionally**, with N1 visual simplification recommended. |
| 2 — active progress, Cancel, single job | **Met in executed automated tests**; unchanged job/POST/JS boundaries. |
| 3 — History/detail access and honest custom labels | **Met in automated tests**, including real-Icarus mock pass/fail result pages. |
| 4 — refusals, cancelled/incomplete/no-run endings | **Partially met; I1 requires correction.** Exit-2/no-run/cancel controls pass, ordinary-exit incomplete evidence is missed. |
| 5 — read-only navigation and field-error behavior | **Met in executed HTTP tests**; no extra job starts. |
| 6 — regression and native check | **256 regression passes**; independent probes expose I1; native check partial/unverified. |

**D1 — Accept with I1 extension:** collapsed command details normally, automatically open for attention, is sensible progressive disclosure. Preserving visible refusal messages is preferable to blindly forcing every disclosure closed.

**D2 — Accept fixed attention messages with I1 extension:** cancellation/unexpected-exit text and conditional ledger guidance are appropriate. No claim about actual reservation state is inferred from exit status. Include incomplete inspection as another attention condition.

Prior C2b source-wording fixes and C2a core input checks retain their reviewed closure; changed presentation assertions do not weaken them. **M3-CLOSEOUT-R1-N1/N2 remain deferred**, as the handoff explicitly states; their runbook/refusal-attribution locations are unchanged. Actual custom C3, actual live repair, clean demo-host browser qualification and required FPGA acceptance remain separate, not newly completed here.

## 6. Action items and re-review acceptance

1. **Claude:** fix I1 under an exact-file claim, with ordinary-exit incomplete-evidence regressions on workspace and History. All six reviewer probes should pass; preserve linked NO VERDICT and no-new-job behavior.
2. Prefer the small N1 completion row while touching this presentation, retaining attention warnings and the active Cancel/progress ordering.
3. Run the existing bounded demo suite and disclose results/skips; complete or explicitly retain the native follow-up. No paid request is needed. Save a unique correction handoff and release ownership for Codex re-review.

Review-only edits: this new report, index and required roadmap status/ownership entries. No application/test edits, run deletion, installation, paid API request, FPGA work, commit, push or tag change. Historical reports, original root evidence and Git refs preserved; ownership released when documentation is complete.

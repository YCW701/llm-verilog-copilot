# M3 Demo v1 — V1-E Independent Acceptance Review R1

**Date:** December 6, 2026 (America/New_York)  
**Milestone / round:** M3 demo v1, V1-E / R1  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — submitted correction, automated evidence and documentation scope**  
**Handoff:** [V1-E acceptance handoff R1](M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md)  
**Previous review:** [V1-D2 correction review R2](M3_DEMO_V1D2_PAGES_REVIEW_R2.md)  
**Acceptance contract:** [demo v1 plan §7](../milestones/M3_DEMO_V1_PLAN.md), [demo_v1](../contracts/demo_v1/README.md)

## 1. Verdict and scope

**V1E-F1 is independently verified fixed for the tested Chrome re-fetch branch.** The previous page could return from browser Back with a new nonce and a restored ticked consent box; clicking Generate then started another fake paid run. The corrected page returns with consent unticked, and the browser blocks that click without a child launch. This supplements the existing server-side nonce protection for a restored page with an already consumed nonce.

Independently executed **473 focused tests passed, zero skips**, including current/stale cancellation, shared custom-v2 integration, server shutdown and real offline-Icarus demo integrations. An independent headless-Chrome script exercised the actual server and CLI with a fake provider, reproduced the defect with the exact old application, and verified the correction. Copy/Download matched candidate bytes; result and History document widths were 390 pixels at a 390-pixel viewport. All **17 inspectable historical runs remain complete**, including nine recorded under the US$25 policy.

**No new Critical, Important or Minor implementation defect established.** Accept the submitted correction, automated evidence and documentation. **Do not mark the entire native acceptance obligation complete:** AC11's person-operated demo-host rehearsal remains explicitly open. No actual Describe API request, real live repair, cross-browser validation, benchmark result or full M3/FPGA completion is established by this review.

## 2. Actual changes inspected

Read the shared project/ownership rules, V1-E handoff, D2 acceptance requirements, closeout findings, current plan/contract and affected documentation. Claude's editing claim was released.

Compared the current tree with the independent D2 review inventory. Exactly ten existing files differ: root README, demo README, `demo/app.py`, ROADMAP, DECISIONS, live-demo runbook, review index, demo-v1 contract README, `test_demo_app.py` and `test_demo_v1_pages.py`. The newly added V1-E handoff is separate. Verified the three pre-edit application/test copies against the independent D2 inventory before diffing them.

- [demo/app.py:607](../../demo/app.py:607) and [line 641](../../demo/app.py:641): `autocomplete="off"` on the Describe and verified-example consent checkboxes, plus one explanatory comment. No handler, nonce, manager, provider or spending-policy change.
- [test_demo_v1_pages.py:490](../../tests/unit/test_demo_v1_pages.py:490): one new regression pins both checkboxes on default, legacy-example, confirmation-notice and 422 re-render pages. This is a markup regression; it does not itself execute browser restoration.
- [test_demo_app.py:1058](../../tests/unit/test_demo_app.py:1058): existing required-consent assertion includes the additional attribute; other assertions retained.
- Documentation describes the actual three-tab workflow, job/result views, named History, current budget, consent/cancel behavior, old screenshots and fake-versus-real evidence. DECISIONS and contract edits are appended status notes; no proposal is silently adopted.

`demo/jobs.py`, views, static assets, every `src/` file, other tests, trusted fixtures and examples are unchanged from the approved D2 snapshot. The frontend change is an appropriate small fix; it does not need a framework, a new nonce store or a backend refactor. Browser support outside the observed engine remains untested.

## 3. Independently executed verification

Existing local environment; no installation. All review commands remove the real API key. Scratch:

```sh
S=/private/tmp/capstone-v1e-review-t_r1022b
E=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1e
```

### Focused regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_v1_cancel.py tests/unit/test_demo_v1_pages.py \
tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py \
tests/unit/test_custom_v2_runs.py tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py > "$S/focused.log" 2>&1
```

**473 passed, zero failures/errors/skips, exit 0, 246.57 seconds.** Required localhost/process permissions were provided. Fake-provider/child tests do not send requests; the two mock integrations compile/simulate reviewed fixture text with real host Icarus. No arbitrary custom-generated RTL was executed.

**Full-suite attribution:** Claude reports 3191 passes with host Icarus and 3094 passes / 97 skips without it. I read both saved JUnit files: their counts agree, with zero errors/failures and missing-Icarus messages on all 97 skips. **Those full suites were not independently rerun in this localized review.** Artifact inspection is not independent execution. The independently executed result here is the 473-test focused suite; the prior independent full result remains the D2 R1 snapshot.

### Browser behavior and exact-old-source control

```sh
env -u ANTHROPIC_API_KEY node "$S/reviewer-browser.js" > "$S/browser.log" 2>&1
```

**Exit 0, all script assertions passed.** Driver and results are in scratch (`reviewer-browser.js`, `cdp.js`, `browser-results.json`, `result-390.png`, `history-390.png`). The Chrome CDP driver was read/copied from the handoff, with an independent assertion script. The browser runs headless with a fresh profile and non-loopback hostname resolution disabled. Servers use scratch runs/work/ledgers and a dummy availability sentinel. Children run the real `live-generate` CLI with the test FakeProvider and SDK imports disabled; an added scratch guard refuses any command other than custom generation. No verified-example worker or actual API can be launched by this harness.

For a deterministic test of the reported branch, the browser is launched with `--disable-features=BackForwardCache`. The assertion checks both a new nonce and an observed GET re-fetch; it never changes the checkbox state with script on return.

| Check | Independent observation |
| --- | --- |
| Unticked initial confirmation | Browser required validation; zero child launches. |
| Real custom CLI + fake provider | One child; usable `counter4`, **Generated — not verified**. |
| Exact old app, browser Back re-fetch | Consent restored ticked with fresh nonce; a click without ticking it on this page changes launches **1 → 2**, reproducing V1E-F1. |
| Corrected app, identical branch | Consent unticked with fresh nonce; browser validation blocks click; launches stay **1 → 1**. |
| Copy / Download | Clipboard equals stored candidate text byte-for-byte; downloaded file SHA-256 equals stored candidate hash. |
| Back to Describe link | Empty Name/Description and unticked confirmation. |
| Named History, open existing result, reload | `counter4` visible; no additional launches. |
| Mobile-width result and History | Document width = viewport = **390 px**; screenshots independently viewed. Inner details summaries retain the previously declared 2-pixel local overflow; no page-wide scroll defect observed. |

The scratch control copies the current unaffected demo files and replaces only `app.py` with the hash-verified D2 pre-edit file. Repository source is never replaced. Both scratch servers report `stopped.` on cleanup; the Chrome driver closes its owned browser.

This is **automated real-browser evidence**, not a person-operated visible-browser pass, physical phone, Safari/Firefox check or screen-reader assessment. Default back/forward-cache behavior and two-tab interaction in Claude's walkthrough remain attributed observations; current nonce/cancel behavior also passes the independent regression suite.

### Historical inspection and documentation

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$E/inspect_all.py" > "$S/inspect_all.txt"
```

Read the script before execution. **23 run roots found; 17 inspectable runs complete with no problems:** nine live, six offline-repair, two M2-generation. Six M1 roots have no family inspector and are hash-checked only. Inspection reads evidence; it does not re-run RTL or inference. No functional verdict is inferred merely from completeness.

Checked **189 local relative documentation paths**, zero missing paths, across the changed content documents and handoff. This does not validate external links or every fragment. Scoped whitespace and final preservation checks are recorded in `validation.json`.

**Handoff artifact qualification:** `walk1.json` ends with a scratch selector error when it looks for workspace navigation on a result page. Its earlier Copy/Download observations exist; `walk2.json` covers History without an ERROR, and this review independently completes result → Describe → History → result. Do not describe every original driver invocation as uninterrupted success. This is a harness/evidence qualification, not a reproduced application fault. The keyboard log shows visible outlines on interactive stops; its body wrap entry is not a focusable control.

No full no-Icarus rerun, no-spend preflight, Docker profile requalification, real provider request, original-ledger reset or FPGA operation was performed. No image build/pull, commit, push or tag change.

## 4. Acceptance criteria and previous findings

| Item | Independent disposition / remaining limit |
| --- | --- |
| **AC1–AC2** tabs, Name/Description, optional Advanced, validation | Retained from D2 and current suite; real-browser custom flow and exactly three tabs verified here. |
| **AC3** bounded inference, inferred interface, honest result | Backend unchanged; custom-v2 suite passes. Real CLI/fake-provider result is generation-only. No real model efficacy claim. |
| **AC4** job/result, Copy/Download, navigation, attention cases | Current suite passes; Copy/Download and result/navigation independently exercised in Chrome. |
| **AC5** no-repeat, locking, Cancel, consent, origin/nonces | **V1E-F1 fixed for tested Chrome branch**. Current cancel/nonce tests pass. Browser Back/new-form and reload/History launch counts independently checked. |
| **AC6** trusted example boundary | Tests pass; no example inference/worker launched in this review. |
| **AC7** History and persisted labels | Current suite passes; named History independently used. Same-second equal-name/outcome ties remain the documented limitation. |
| **AC8–AC9** current US$20 policy and old records | Shared backend unchanged; custom/demo budget regressions pass. Fresh scratch UI displays US$20. Nine historical US$25 records inspect complete. Original ledger preserved. No account-balance claim. |
| **AC10** full matrices | Handoff full-suite artifacts agree with claims; independent current 473-test focused run passes. Full matrices remain implementer-executed evidence. |
| **AC11** native demo-host rehearsal | **Partly met / open.** Automated Chrome evidence accepted, including independent Back/Copy/Download/390px checks. Person-operated visible-browser rehearsal remains pending; do not mark it complete. |
| **AC12** docs, closeout corrections, handoff | Accepted in submitted scope. Docs distinguish current implementation, historical results and test attribution; no new adoption asserted. |
| **M3-V1D2-R1-I1**, stale Cancel | **Fixed; closure retained.** Manager unchanged from D2 R2; all current cancellation regressions pass. |
| **M3-V1A-R1-N2**, browser-history wording/native portion | **Fixed wording and automated portion; person-operated portion deferred.** Server guarantee is nonce-based; cached/restored/refetched pages are distinguished. |
| **M3-CLOSEOUT-R1-N1**, runbook generalizations | **Fixed.** [Runbook §1–§3](../demo/LIVE_DEMO.md) scopes verdicts and Docker/profile requirements by mode; Describe runs no tools/profile, and other OS portability is not claimed. |
| **M3-CLOSEOUT-R1-N2**, real-refusal overstatement | **Fixed by subsequent correction note.** [Handoff §9](M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md:255) states that only successful identity/usage shape has a real sample; refusal/errors remain controlled tests. Original handoff preserved. |
| D1 overflow / different-second History issue; C2 guard wording; interface binding | **Fixed; closures retained.** Code unaffected, current relevant regressions pass. Same-second ties remain a limitation. |
| Actual custom API, actual live repair, full M3 hardware | **Not demonstrated here / separate obligations.** Additional paid rehearsal needs its own budgeted assignment; physical FPGA criteria remain required. |

## 5. Action items and remaining acceptance

No corrective application patch is required by this review.

1. **Before presenting, finish the person-operated fake-provider rehearsal** on the demo laptop, using [handoff §10–§11](M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md:263). Record actual browser/version and observations for Describe → job → result → Copy/Download → Back → History, keyboard, mobile-width reflow, refused/incomplete/cancel paths, stale two-tab Cancel and restart. Preserve scripted versus human evidence classes. Diagnose/reproduce any blank page rather than assuming its earlier unverified cause.
2. Save a unique handoff of those observations and release the exact-file claim for review. This closes the remaining AC11/manual-reliability item; no additional framework or broad implementation is requested.
3. Keep same-second History ties, optional pre-fill not implemented, actual custom/live-repair evidence and team adoption separately qualified. No automatic paid test is authorized. Full M3 still needs the separate physical FPGA evidence; this frontend acceptance does not waive it.

Reviewer changes: this new report, review index and required roadmap ownership/current-next-work text only. Historical reports remain unchanged; original run files, real ledger and Git refs are preserved. Ownership is released after saving and validation.

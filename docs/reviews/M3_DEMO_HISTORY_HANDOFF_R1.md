# M3 Demo UI — History Separated from the Workspace, Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [docs/milestones/M3_DEMO_HISTORY_PLAN.md](../milestones/M3_DEMO_HISTORY_PLAN.md). This is a presentation follow-up, not a new engineering milestone.
**Read first:** [M3_SOFTWARE_CLOSEOUT_REVIEW_R1](M3_SOFTWARE_CLOSEOUT_REVIEW_R1.md). Its two Minor findings, M3-CLOSEOUT-R1-N1 and N2, concern runbook and evidence wording. They are deferred to a later documentation update and are not touched here.
**Authorization:** the user's December 5, 2026 request: "Implement docs/milestones/M3_DEMO_HISTORY_PLAN.md, test it, and save a handoff for Codex review." **No paid call, FPGA work, commit, push, run deletion or real API request.**
**Status:** implemented and tested offline with fake children and fake providers only. It awaits independent Codex review and is not an approval.

## 1. What changed on the page

| Situation | Before | After |
| --- | --- | --- |
| Idle | Mode switch, then the mode's form | Unchanged |
| Job running or cancelling | "Current job" panel above the form on every tab, with progress, Cancel, Refresh and folded output | **Unchanged.** It is the same markup, moved into `running_panel`, and it still appears on every tab, including History. |
| Job finished, workspace tabs (Live Claude, Describe a circuit, Offline mock) | A full "Last job" panel: caption, cancel steps, output, and the **whole result** (verdict, description, RTL, attempts) above the form | A **compact "Last job" notice**, followed by the form:<ul><li>the exit-status caption, unchanged in wording;</li><li>**View result**, which links to `/runs/<run>`, only when that run directory exists and the exit status is not 2;</li><li>**History**, which links to `/?mode=recorded#latest-command`.</li></ul> |
| Finished job that needs attention | The refusal message was shown unfolded in the panel | A visible `notice blocked` (role `status`) with the attention sentence and any cancel steps, plus a **Command details in History** link. Details in §2. |
| History tab (was "Recorded") | Stored-run list, plus the same full "Last job" panel | Tab, heading and breadcrumb are renamed **History**; the URLs `?mode=recorded` and `/runs/<name>` are unchanged. The run list is unchanged and newest first. Above the list is a **Latest command details** disclosure, `id="latest-command"`, holding the caption, run name and start time, the attention sentence, cancel steps, the command's message and a View result link. It is collapsed normally and open when attention is needed (§5, decision D1). It holds only the server's current job and stores nothing. |
| Run page | Breadcrumb "Recorded runs", "Back to recorded runs" | "History" and "Back to History". The result card is unchanged. |

**Attention rules (`attention_text`).** Every text is fixed. A case gets a warning in this order:

1. **Exit 2:** the previous refusal text, kept word for word.
   - Paid: "The command refused the run (exit status 2). Exit 2 alone does not show whether a spend reservation was written: read its message, and check the ledger's open reservations before retrying."
   - Mock: "The command refused the run (exit status 2)."

   An exit-2 refusal **never gets a View result link**. Its output path may belong to another command (reviews M3L6-R1-N1 and R2-N1); this is the same reason the old panel never showed its run.
2. **No run directory:** "The command ended without creating a run directory." This is the previous text.
3. **Cancelled:** "The job was cancelled; its partial evidence is kept."
4. **Unexpected exit, or exit 0 for a custom run:** "The command did not end normally; read its message."

For a paid run (live or custom), cases 2–4 add: "Check the ledger's open reservations before retrying." This matches the running panel's existing note that cancelling leaves the reservation open, and the `jobs.py` docstring. The mock never mentions a ledger. Exit statuses 0, 1 and 3 with an existing run get no warning. That is not a verdict claim: the caption still says the verdict comes from the result's inspected evidence, not the exit status.

**Not changed:**
- routes;
- the POST handlers, token, nonce and origin checks;
- `jobs.py`, including one-job locking, cancel and exit meanings;
- the ledger and budget reads;
- `views.py`, inspection and downloads;
- custom generation-only semantics;
- `app.js`, since polling still reloads the selected mode when a job ends;
- `app.css`, which was not needed and not claimed.

The `jobs.py`, `views.py`, `app.css` and `app.js` hashes are listed in §6.

## 2. Plan acceptance, item by item

| # | Plan acceptance | Evidence (all offline) |
| --- | --- | --- |
| 1 | Idle or finished workspace shows the form without an embedded previous result; at most a compact notice | `test_a_finished_job_leaves_only_a_compact_notice_and_links_to_its_result` checks all three workspace tabs: no `<pre`, "Latest candidate", `model_generated`, "attempt", "Command output" or verdict word in the notice, and no polling marker. `test_a_finished_custom_job_links_its_result_instead_of_repeating_it` does the same with no description, RTL or headline. The existing idle test still passes. Walkthrough §4: `notice_has_result_content: false`. |
| 2 | A running or cancelling job stays understandable; Cancel usable; no second job | `test_a_running_job_keeps_progress_and_cancel_on_every_tab` checks:<ul><li>progress and Cancel come before the mode card on all four tabs;</li><li>a second POST gives `busy`;</li><li>Cancel posted from History reaches the job's own tab.</li></ul>The existing order, cancel and busy tests are unchanged and pass. |
| 3 | Completed mock, live and custom jobs reachable through History and detail links; meanings kept; custom runs get no verdict badge | Live: the compact-notice test follows View result to the run page (UNKNOWN, Latest candidate), and both downloads return 200. Custom: the generated headline appears on the linked page, with no verdict badge in the notice. Mock with **real host Icarus**: `test_demo_mock_icarus` follows View result to PASS and FAIL. The existing C2b custom-row tests are unchanged and pass. |
| 4 | Exit-2 refusals, cancellations and no-run failures keep messages, reservation guidance and valid links; nothing inferred from the exit status | Updated refusal tests (§3) put the message in History's open details, keep every reservation and no-claim assertion on both pages, and show no View result for exit 2. `test_a_cancelled_job_keeps_a_visible_warning_and_valid_links` covers live and mock, each with and without a run directory (4 cases): a visible warning with cancel steps, the ledger sentence only for live, a View result link only when the directory exists (it then shows NO VERDICT), and History open. `test_an_impossible_custom_exit_needs_attention_but_still_links_its_run` covers a custom exit 0. |
| 5 | Navigation, refresh, polling and downloads start no jobs; input errors keep field behaviour | The compact-notice test fetches the run page, History anchor, `/api/status`, both downloads and a tab, then asserts one Popen call and the same finished job. The existing GET and refresh tests pass. `test_a_field_error_after_a_finished_job_keeps_the_form_behaviour_and_shows_no_old_result` gives a 422 with the field message, a re-shown value, the compact notice and no old result. |
| 6 | Update tests without dropping safety assertions; run the plan command; browser check with fake children | §3 and §4. The native-browser part is **not done by the implementer** (§4). |

## 3. Tests

**Changed existing cases (declared).** Each case's safety assertions are kept. Only where the text is looked for moved:

| Test | Change |
| --- | --- |
| `test_a_refused_live_run_shows_the_commands_reason` | The command's message is checked in History's `open` details instead of on the workspace. Added checks for the "Command details in History" link and for no View result. "Not folded away" is still asserted, in the form of the `open` attribute. |
| `test_a_live_refusal_with_a_retained_reservation_does_not_claim_none` | The message is checked in History. The no-"reserved" and "Exit 2 alone…" assertions now run on **both** pages, and no View result is added. |
| `test_a_mock_refusal_names_no_ledger` | The message is checked in History. The no-reservation assertions run on both pages, and "ledger" is now also forbidden there. |
| `test_the_exit_2_status_label_makes_no_timing_claim` (2 cases) | Only the "artifact already exists" message check moved to History. The caption regex and every other assertion are unchanged. |
| `test_a_finished_custom_job_shows_its_result_in_the_job_panel` | **Replaced** by `test_a_finished_custom_job_links_its_result_instead_of_repeating_it`. The plan reverses the old expectation, so the result, escaping and no-verdict checks moved to the linked run page. |
| `tests/integration/test_demo_mock_icarus.py`, one assertion | The verdict check moved from the workspace to the run page. The workspace now asserts "Offline mock command finished" and the View result link. The claim was widened before this edit, and the ledger records it. |

**Appended cases:** 7 tests, 10 cases, in a new section at the end of `tests/unit/test_demo_app.py`. They are listed in §2. Demo unit cases go from 238 to 248.

**Commands.** `$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/history`. `ANTHROPIC_API_KEY` was unset for every command, and no network request was made.

| Command | Result |
| --- | --- |
| The plan's command, verbatim, plus `--basetemp $S/bt-plan3 --junitxml=$S/plan3.xml`:<br>`env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **256 passed in 140.13 s, exit 0.** junit: 256 tests, 0 failures, 0 errors, **0 skipped**. Host Icarus 13.0 was present, so the 2 real-Icarus mock cases **ran**. The file hashes at run time equal §6. This is the final run. An identical run before a one-line docstring correction in `app.py` (`e37c06ac…`, `$S/plan2.log`) also gave 256 passed. |
| The same command before the integration-test edit (`$S/plan.log`) | 254 passed, **2 failed**: the integration test's workspace verdict assertion, which is the expected effect of the plan. That led to the claim widening and the assertion move above. |
| **Control:** a scratch copy (`shutil.copytree` of `src tests demo docs/contracts` and `pyproject.toml`) with **only `demo/app.py` replaced by the pre-change file** (`193fbb3e…`). It runs the 18 changed, replaced and new cases plus the integration cases. | **12 failed, 6 passed**:<ul><li>**10 failures are behavioral:** no compact notice or attention warning, no View result link, no History rename, and the integration View-result check.</li><li>**2 are `AttributeError` only:** `LATEST_COMMAND` is missing. They are not a sensitivity measurement.</li><li>**6 pass on the old app as well, and that is expected:**<ul><li>three refusal tests and the two exit-2 label cases, because the old app also rendered its job panel on the Recorded tab, so the messages were there;</li><li>`newest_first`;</li><li>`every_tab`: the running behaviour is meant to be unchanged.</li></ul></li></ul> |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | Empty, exit 0. |
| `git diff --check` on the changed files | Clean. |

The full suite was **not** run. Only these three test files import `demo` (checked with `grep -rlnE "from demo\|import demo\|test_demo_app" tests src`), and `src/` is unchanged. The plan says to broaden testing only if the changes justify it.

## 4. Browser check: headless and fake-child only

This session has **no tool for driving a native browser**, so the plan's native keyboard and focus walkthrough was **not executed** by the implementer. What did run:

- **Real server process, real HTTP, real CLI child, fake provider.** `$S/walk/walk.py` started the actual `demo.app` server in-process with `JobManager(python=…)`, pointing at a fake child.
  - **`counter`:** the existing C2b `fakechild.py`, which runs the real CLI with `FakeProvider(text=COUNTER)`.
  - **`refuse`:** a new 4-line child that prints the gate-closed refusal and exits 2.
- **The script's steps:**
  1. GET the custom form.
  2. POST it with the page's token and nonce.
  3. Observe the running panel.
  4. Wait for the job to finish.
  5. GET the workspace, History, every notice link and the run page.
  6. Take headless Chrome screenshots, with no live session key: `ANTHROPIC_API_KEY` was set to a dummy value only so the tab is offered.

**Results** (`$S/walk/generated.json`, `$S/walk/refused.json`):

| Path | Observed |
| --- | --- |
| Generated (`counter4`) | POST 303, running panel seen, then exit 3. The notice has links View result (`/runs/custom-…`, 200) and History (200); no warning; no result content. The form follows the notice. History details are collapsed, and the list has the run. The run page shows GENERATED — NOT VERIFIED and the History breadcrumb. One job only. |
| Refusal (exit 2, no run) | POST 303, running panel seen, then exit 2. The notice has a warning and only "Command details in History"; no View result. History details are **open** and show the message. The list is empty. One job only. |

**Screenshots I viewed**, each in `$S/walk/<path>/shots/`:
- generated: `workspace-after.png`, `history.png`, `result.png`;
- refused: `workspace-after.png`, `history.png`.

The `mock-tab-after.png` screenshots were saved but **not viewed**. Headless screenshots are implementer evidence, not native rendering.

**Still needed:** a native-browser pass by Codex or the user.
- **Flow:** form → running → compact completion → History → result, plus a refusal or no-run case.
- **Keyboard:** Tab order through notice, links and form, and visible focus on the new links.

The C2b fake-child launcher can be used. It needs no key and costs nothing:
```sh
env -u ANTHROPIC_API_KEY .venv/bin/python /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal/serve.py /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal 8799
```
**Restart the server first:** an already-running server holds the old Python code.

## 5. Decisions for review and limitations

- **D1: open versus collapsed command details.**
  - The plan says the History disclosure is *collapsed*.
  - It is collapsed for normal endings, but rendered `open` when the job needs attention.
  - Reason: an existing test, `test_a_refused_live_run_shows_the_commands_reason`, asserts that a refusal's own message is "shown, not folded away". That is a test comment; no review report states the rule. The workspace warning links straight to the message.
  - If Codex prefers it always collapsed, it is a one-attribute change, and the refusal test's `open` assertion would change with it.
- **D2: new attention texts.** Two new texts are added: "The job was cancelled; its partial evidence is kept." and "The command did not end normally; read its message." These cover cases where the old panel showed the steps and the run below them; the compact notice now needs a reason to look. The paid ledger sentence is guidance, not a claim that a reservation exists.
- **The run page and its result card are unchanged.** The result, code, copy and downloads keep their reviewed meaning.
- **Not edited:** `demo/README.md` still names "the Recorded tab" in its Limitations bullet. That bullet records what Codex reviewed on December 5 under the old name, and it is outside this claim. Line 12's comment "offline mock and recorded runs only" also still uses the old name.
- **Transient state:** "Latest command details" is only the current server's last job, as the plan asks. It is lost on restart, and stored runs remain in the History list.

## 6. Files changed

| File | Change | SHA-256 after |
| --- | --- | --- |
| `demo/app.py` | Job-panel region (`job_panel(app, mode)`, `running_panel`, `finished_view`, `attention_text`, `finished_caption`, `cancel_steps_html`, `finished_notice`, `latest_command_html`), History tab, heading and breadcrumb text, and the `index_page` call | `ca290e14a9ac1169ce46fa86ca6fe236978db1efabc7e188cde4c50b49795428` |
| `tests/unit/test_demo_app.py` | 4 tests (5 cases) updated in place and 1 replaced, as declared in §3; 7 tests (10 cases) appended | `06aac929c29b91642aefd4147f79fb95aafbf5ce9c631935a04740ecb96b75e8` |
| `tests/integration/test_demo_mock_icarus.py` | One assertion moved to the run page | `6562bff03547e532150c57a526620f0e8847dac6e859c7ef4006e5ee59717cde` |
| `demo/README.md` | The mode-table History row and the Layout bullet | `575c95ea5818b605a440cf8d83cd9b76417fc5406d9ad06a6c5daa29484938de` |
| `docs/reviews/M3_DEMO_HISTORY_HANDOFF_R1.md` | This handoff (new) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | Index status line and row; the claim row and one dated sentence | — |

**Unchanged, with hashes:**

| File | SHA-256 prefix |
| --- | --- |
| `demo/views.py` | `ef638497…` |
| `demo/jobs.py` | `cf32fe8a…` |
| `demo/static/app.css` | `f92e2c5c…` |
| `demo/static/app.js` | `a20d27ec…` |

The pre-change copies are `$S/app.py.before` (`193fbb3e…`), `$S/test_demo_app.py.before` (`52aaf099…`) and `$S/demo-README.md.before`.

**Next:** Codex's independent review, including the native-browser and keyboard check (§4) and decisions D1 and D2.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

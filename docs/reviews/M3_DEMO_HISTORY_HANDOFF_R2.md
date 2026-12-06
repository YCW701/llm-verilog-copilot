# M3 Demo UI History — Correction Handoff R2

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3_DEMO_HISTORY_REVIEW_R1.md](M3_DEMO_HISTORY_REVIEW_R1.md) (CHANGES REQUIRED):
- **M3-HISTORY-R1-I1** (Important);
- **M3-HISTORY-R1-N1** (Minor, recommended);
- §6 items 1–3.

**Earlier handoff (unchanged):** [R1](M3_DEMO_HISTORY_HANDOFF_R1.md)
**Authorization:** the user's "codex reviewed continue" after review R1. **No paid call, FPGA work, commit, push or run deletion.**
**Status:** implemented and tested offline with fake children and fake providers only. It awaits independent Codex re-review and is not an approval.

## 1. Changes (`demo/app.py`: `attention_text` and `finished_notice` only)

**I1: incomplete evidence is an attention case.**
- `attention_text` now checks `view.complete`. A run that exists but is incomplete gets:
  > "The run's stored evidence is incomplete or inconsistent, so it shows NO VERDICT; open the result to see what is missing."
- For paid runs (live and custom), it adds the existing conditional sentence: "Check the ledger's open reservations before retrying." That sentence is guidance, not a claim that a reservation exists.
- **Order of checks:** exit 2, then no run directory, then **cancelled**, then **incomplete**, then unexpected exit. The more specific refusal and cancel texts keep priority, as the review asks.
- **Effects:** the workspace shows the warning card, View result stays linked (the run page shows its inspection problems and NO VERDICT), and History's command details open, because `latest_command_html` uses the same `attention_text`.
- The inspector, schema, verdicts and backend are unchanged.

**N1: an ordinary ending is one small row.**
- An ending with no attention text now renders as:
  ```html
  <div class="actions job-done"><p id="job-status" data-active="false" class="small">… run finished.</p>
  <a class="button-link small" …>View result</a><a class="button-link small" …>History</a></div>
  ```
  It has no card, no "Last job" heading and no exit-code caption.
- The exit status, duration and inspection note remain in History's Latest command details, whose text is unchanged.
- Attention cases keep the R1 card: caption, visible warning, View result when the run exists, and "Command details in History".
- No CSS change: the row uses the existing `.actions`, `.small` and `.button-link.small`.
- The headless capture puts the row in about 44 px above the form (§3); R1's card was about 220 px.
- In that capture, the sentence sits a few pixels above the buttons' centre line. This is cosmetic, and I did not adjust it (`app.css` is not claimed).

**Unchanged:**
- the running panel, Cancel, polling and one-job checks;
- routes, POSTs, token, nonce and origin checks;
- `jobs.py`, `views.py`, `app.css` and `app.js` (hashes in §4);
- the R1 D1 and D2 behaviour that Codex accepted.

## 2. Issue status

| ID | Claimed status | Evidence |
| --- | --- | --- |
| **M3-HISTORY-R1-I1** | **Fixed (claimed; awaits re-review)** | `test_incomplete_evidence_after_an_ordinary_exit_keeps_a_visible_warning` covers live, custom and mock, 3 cases, using Codex's reproduction: exit 3, then a run is written by the real service with the fake provider, then `result.json` is removed, and `load_view` gives `complete == False`. Each case asserts:<ul><li>a visible `notice blocked` with the incomplete text and no small row;</li><li>the ledger sentence exactly for live and custom;</li><li>a valid View result link, whose page shows NO VERDICT;</li><li>"Command details in History", with History details open;</li><li>no verdict badge and no "verified pass";</li><li>one Popen call.</li></ul>`test_the_more_specific_cancel_message_wins_over_incomplete_evidence` (1 case) shows a cancelled partial run keeps the cancel text. |
| **M3-HISTORY-R1-N1** | **Fixed (claimed)** | The R1 cases for an ordinary ending now assert the small row on all workspace tabs: no "Last job", no `<section`, no "exit status". The caption and inspection sentence moved to History. Walkthrough and screenshot in §3. |
| Native keyboard and browser follow-up | **Still open (not executed)** | This session still has no tool for driving a native browser. See §3. |
| R1 D1 and D2 | Accepted by Codex; unchanged | — |
| M3-CLOSEOUT-R1-N1 and N2 | **Deferred**, as before | Out of this claim. |

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/history2`. `ANTHROPIC_API_KEY` was unset for every command, and no network request was made.

| Command | Result |
| --- | --- |
| The plan's demo suite with `-W error::SyntaxWarning --basetemp $S/bt-plan --junitxml=$S/plan.xml`, on `tests/unit/test_demo_app.py`, `tests/integration/test_demo_server_exit.py` and `tests/integration/test_demo_mock_icarus.py` | **260 passed in 141.95 s, exit 0.** junit: 260 tests, 0 failures, 0 errors, **0 skipped**. That is 256 plus 4 new cases. Host Icarus 13.0 was present, so both real-Icarus mock cases ran. The file hashes before the run equal §4; checked afterwards with `shasum … \| diff`. |
| **Control:** a scratch copy (`shutil.copytree` of `src tests demo docs/contracts` and `pyproject.toml`) with **only `demo/app.py` replaced by the R1-reviewed file** (`ca290e14…`) | Of the 8 I1 and N1 cases: **7 failed, 1 passed, and no `AttributeError`**.<ul><li>The **3 incomplete-evidence cases fail** at the missing `notice blocked`, which is exactly I1.</li><li>The **4 N1 cases fail** on the old card: the custom and live small-row checks, plus the 2 integration cases.</li><li>The **cancel-priority case passes** on both apps, as expected: it is a regression guard.</li></ul> |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | Empty, exit 0. |
| `git diff --check` on the changed files | Clean. |

**Changed tests, declared.** Only R1's own History-plan cases and the integration assertion changed. No pre-plan test changed.

| Test | Change |
| --- | --- |
| `test_a_finished_custom_job_links_its_result_instead_of_repeating_it` | Asserts the small row: "Custom · Live Claude run finished.", no "Last job" and no "exit status". The exit-3 caption is now checked in History. |
| `job_notice` helper | Now slices from the mode switch's `</nav>` to the mode card, so it covers both the row and the card. |
| `test_a_finished_job_leaves_only_a_compact_notice_and_links_to_its_result` | Asserts the small row and `button-link small` links on every tab. The caption and inspection sentence are now asserted in History. |
| `tests/integration/test_demo_mock_icarus.py` | "Offline mock command finished" becomes "Offline mock run finished.". The View result link and the run-page verdict, attempt, checker and download assertions are unchanged. |

The 4 appended cases are in a new section at the end of `tests/unit/test_demo_app.py`.

**Fake-child walkthrough.** This used the real server, real HTTP and the real CLI, with the fake provider or the fixed exit-2 child: R1's script, with its notice slice updated, in `$S/walk/`.

| Path | Result |
| --- | --- |
| Generated (`counter4`) | Exit 3. `notice_is_small_row: true`. Links: View result (200) and History (200). No warning or result content. History details collapsed. One job only. |
| Refusal (exit 2) | Exit 2. Warning card with only "Command details in History" and no View result. History details open. One job only. |

**Screenshots viewed:** `$S/walk/generated/shots/workspace-after.png` and `mock-tab-after.png`. Both show the single row between the mode switch and the form.

**Not executed by the implementer:**
- a walkthrough or screenshot of the incomplete-evidence case, which is covered by the 3 HTTP-level tests;
- a native browser and keyboard check;
- the full suite: only these three files import `demo`, and `src/` is unchanged.

The native follow-up is retained for Codex or the user. The fake-child launcher is in [R1 §4](M3_DEMO_HISTORY_HANDOFF_R1.md#4-browser-check-headless-and-fake-child-only). Restart any running demo server first.

## 4. Files changed

| File | Change | SHA-256 after |
| --- | --- | --- |
| `demo/app.py` | `attention_text` (incomplete check) and `finished_notice` (small row for ordinary endings) | `9be9961a65d02529486e995395d1db0dbba849a1bd17615d927617884e077f1e` |
| `tests/unit/test_demo_app.py` | R1 History cases updated (declared, §3); 2 tests (4 cases) appended | `e04ba31fc785e6f2605fcbca693b4441c9b28475dcfba30f19a2ee8f1793db4f` |
| `tests/integration/test_demo_mock_icarus.py` | One workspace-notice assertion | `3ea017d701dd5ec9baa422b449cf95abf68d43289efd10317d58eab6bc60e5bf` |
| `demo/README.md` | The Layout bullet's after-a-job-ends line | `f6822079c8262657ee1d6c6bf1718d1e3e94a34da1d2bc065c07a5442c50dab8` |
| `docs/reviews/M3_DEMO_HISTORY_HANDOFF_R2.md` | This handoff (new) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | Index status line and row; the claim row and one dated sentence | — |

**Unchanged, with hashes:**

| File | SHA-256 prefix |
| --- | --- |
| `demo/views.py` | `ef638497…` |
| `demo/jobs.py` | `cf32fe8a…` |
| `demo/static/app.css` | `f92e2c5c…` |
| `demo/static/app.js` | `a20d27ec…` |

The R1-reviewed copies are `$S/app.py.R1`, `$S/test_demo_app.py.R1` and `$S/icarus.R1`.

**Next:** Codex re-review of I1 and N1, and the native follow-up if tooling allows.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

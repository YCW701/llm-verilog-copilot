# M3 Live Demo L6 — Webpage Redesign Handoff R2

**Date:** December 4, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L6_UI_REDESIGN_REVIEW_R1.md](M3L6_UI_REDESIGN_REVIEW_R1.md) (CHANGES REQUIRED: I1, I2, N1)
**Previous handoff:** [M3L6_UI_REDESIGN_HANDOFF_R1.md](M3L6_UI_REDESIGN_HANDOFF_R1.md) (unchanged)
**Status:** implementation complete; awaiting independent Codex review. This handoff is not a review or an approval.

## 1. Summary

- **I1 (slow highlighting):** removed the keyword highlighter. Candidate code is now plain escaped text, one `<span class="line">` per line. Rendering time grows only linearly with the bounded 64 KiB preview.
- **I2 (dense page):** replaced the dashboard with a simple, light, task-first page in one column, with a dark theme when the system asks for it.
  - **Order:** a short heading and sentence, the mode switch, the running or last job (if any), then one card holding the chosen mode's single primary action.
  - **Folded away:** workflow and legend, settings, full budget, ports, attempts, run details and command output.
  - **Still visible:** the evidence label, the remaining budget and the paid-run confirmation.
- **N1 (focus order):** removed the CSS `order` rule. The running or last job is now rendered before the form in the DOM, so visual order and keyboard order are the same at every width.
- **Custom prompts:** not implemented. The page says plainly that it runs one fixed example task (`adder4`) and that custom circuit descriptions are not supported yet. No decorative textbox was added. Review §5 describes the separate contract-first slice.
- **Not changed:**
  - handlers, routes, security headers, tokens, nonces, confirmation, one-job dispatch, cancellation, spend accounting and downloads;
  - `demo/jobs.py`, `demo/views.py`, `src/`, fixtures, gates and stored run evidence.
- **No API call, no paid request, no install, no commit or push.**

## 2. Issue status

| ID | Claimed status | Evidence (implementer-run; not independent verification) |
| --- | --- | --- |
| M3L6-UI-R1-I1 | **Fixed (claimed)** | See "I1 evidence" below. |
| M3L6-UI-R1-I2 | **Fixed (claimed)** | See "I2 evidence" below. |
| M3L6-UI-R1-N1 | **Fixed (claimed)** | See "N1 evidence" below. |
| Custom-prompt input (review §5) | **Deferred: separate slice** | Needs its own reviewed contract. `jobs.py` pins `adder4`, and the live POST takes no specification. The page states the fixed task and offers no textbox. |
| Real live repair, full L6 closeout, FPGA G1/AC13–AC14, full M3 | **Unresolved; not in scope** | No new evidence in this slice. |

### I1 evidence

- `verilog_html` ([demo/app.py:514](../../demo/app.py#L514)) escapes each line. The highlighter regex, `VERILOG_KEYWORDS` and `import re` were removed.
- **Control timing** (scratch script `ui2/control.py`), on the 65,536-byte truncated preview of a valid long-comment candidate:

  | Code | Time |
  | --- | --- |
  | R1 `verilog_html` | **4.3309 s** |
  | R2 `verilog_html` | **0.0001 s** |

- **New regressions:**
  - `test_code_rendering_stays_fast_and_exact_on_long_or_malformed_previews`, four cases, each under 0.5 s and round-tripping the exact text:
    - the truncated preview;
    - an unterminated string full of escapes;
    - 32,000 unclosed comment openers;
    - 300 long numeric lines.
  - `test_a_truncated_long_comment_preview_renders_quickly_on_the_result_page`, through `run_body`, using `V.MAX_SHOWN_CANDIDATE_BYTES` and the candidate note.
- Escaping and exact-text behaviour are kept (see §4).

### I2 evidence

- **First viewport:** idle, the primary button is fully inside the first viewport. Measured bottoms from the harness:

  | Mode | 1440×900 | 390×844 |
  | --- | --- | --- |
  | Live | 604 px | 688 px |
  | Mock | 571 px | 609 px |

- **Page length:** the idle live page is 955 px tall at 1440 px and 1069 px at 390 px. R1's was about 2.4× longer.
- **New tests:**
  - `test_the_idle_page_puts_the_primary_action_first_and_folds_the_explanations`;
  - `test_the_latest_candidate_is_shown_first_with_its_own_verdict`.
- Screenshots: `01`–`04`, `07` and `13`.

### N1 evidence

- **Running live job (fake child) at 390×844:**
  - Tab order is: skip link, brand, the three mode tabs, **Cancel job**, Refresh status, Command output, Settings.
  - The disabled form controls are not focusable.
  - Cancel is fully in view on load (top 387 px, bottom 431 px).
- **Keyboard cancel** worked: SIGINT was sent and the job finished.
- **New test:** `test_a_running_job_and_its_cancel_come_before_the_disabled_form`. It also asserts that the stylesheet has no `order` property and no `#job-status` rule.

## 3. Changes

### `demo/app.py`: rendering helpers only

- **Removed:** `import re`, `VERILOG_KEYWORDS` and `_VERILOG_TOKEN`.
- **Rewritten:** `page`, `workflow_html`, `task_html`, `mode_panel`, `recorded_html`, `job_panel`, `run_body`, `verilog_html`, `attempt_html`, `index_page` and `run_page`.
- **Added:** `task_head`, `modes_nav` and `code_block`.
- **What the pieces now do:**
  - `workflow_html` now sits inside a collapsed `<details>`, with the same text and legend.
  - `job_panel` renders nothing when idle.
  - `run_body` shows the latest stored candidate first, labelled with **that attempt's own verdict** ("Latest candidate: attempt N"). It is not necessarily a passing candidate.
  - The repair sentence logic is unchanged from R1: only repair requests actually made are counted, and `not_invoked` attempts are excluded.
  - The mock sequence picker is one native `<select>` with "Featured" and "More reviewed sequences" groups. Each option shows the sequence's summary. It replaces R1's radio cards.
  - The live card shows the remaining budget from the unchanged `budget_facts()`. The full facts are in "Settings, budget and safeguards".
  - The run page no longer repeats the help legend. The original tamper test requires no "UNKNOWN" text on a NO VERDICT page, and the legend would put it there.
- **Byte checks against the R1 copy:**
  - From `# --- HTTP ---` to the end: **byte-identical**.
  - The application-state block (`DemoApp`, including `budget_facts`): **byte-identical**.
  - The header (constants, `NOTICES`, CSP, `ICONS`, `badge`, `verdict_badge`, `SOURCES`): identical apart from the removed `import re`.
  - Against the pre-redesign copy, the HTTP and state blocks are still byte-identical.

### Other files

- **`demo/static/app.css`:** rewritten.
  - Light-first tokens, with dark tokens under `prefers-color-scheme: dark`.
  - One 760 px column with a segmented mode control and collapsible sections.
  - Line numbers for code come from a CSS counter, so they are not copied.
  - No `order` property and no `:has(#job-status…)` rule. Reduced motion is respected.
- **`demo/static/app.js`:** unchanged since R1 (same hash).
- **`tests/unit/test_demo_app.py`:** see §4.
- **`demo/README.md`:** the layout bullet in "What the page shows" was rewritten for R2.

## 4. Test changes

- **The tests before R1's section:** byte-identical. These are the 73 pre-redesign unit tests; with the 8 integration tests they are R1's "81 existing". Everything before the R1 section marker matches the pre-edit copy.
- **Two R1 presentation tests changed**, as review R1 §6 allows. No security or trust assertion was weakened.
  1. `test_highlighted_verilog_is_escaped_and_keeps_the_exact_text`, renamed `test_candidate_verilog_is_escaped_and_keeps_the_exact_text`:
     - **Replaced:** the assertions that `module` and `4'b1010` get `kw` and `nu` classes. The highlighter no longer exists.
     - **Kept and tightened:** class names must now be exactly `{"line"}` (was a subset of six), with exactly one line span per line.
     - **Kept unchanged:** the hostile-markup checks, the span-only tag set and the exact round trip.
  2. `test_the_mock_form_offers_every_reviewed_sequence_once` now reads `<option value=…>` and `selected` instead of radio `checked`. It still checks that every reviewed sequence appears exactly once and that the default is `syntax-error-then-correct`.
- **Eight new test cases** were appended under a "UI redesign R2" marker:
  - the four parametrized rendering-speed cases;
  - the `run_body` truncated-preview case;
  - latest-candidate order;
  - the idle page's order and folded sections;
  - the running job before the form, and no CSS reordering.
- The test that every mode labels its evidence and has no inline style, script or event handler passes unchanged.

## 5. Validation (executed by the implementer)

All commands ran from the repository root with `ANTHROPIC_API_KEY` removed from the environment. No real key was used and no API request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py -q -p no:cacheprovider -rs` | **108 passed**, no skips, 55.14 s: 100 in `test_demo_app.py` (92 before this slice plus 8 new) and 8 integration tests. |
| `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest -q -p no:cacheprovider -rs` (full suite) | **2337 passed**, no skips, 205.50 s, exit 0 (R1's 2329 plus the 8 new cases). |
| `docker ps --all --filter label=verilog-copilot.isolated-worker` after the full suite | 0 containers |
| `ui2/control.py` (R1 vs R2 `verilog_html` on the truncated 64 KiB preview) | 4.3309 s vs 0.0001 s |
| WCAG contrast over the light and dark tokens (text and tone pairs) | All pairs ≥ 4.5:1. Lowest: 4.66 light (code line numbers), 5.42 dark. |
| Browser harness `ui2/harness.py` (headless Chrome, scratch servers on 8793–8795) | Exit 0; 34 screenshots; no horizontal overflow in any capture. |

The `ui2/…` paths are under the session scratchpad, which is not in the repository.

### What the harness exercised

- **Setup:**
  - It never touched the user's server on 8765, the real ledger or `runs/demo`.
  - It used read-only copies of the four stored runs, including the newer `live-20261205-025342-8c61d7`.
  - It used a scratch ledger with one settled 3,076 µUSD entry.
  - A placeholder key string (not a key) existed only in the harness process, so the live form would render.
  - Every `live-verify` launch was swapped for a fake Python child with no SDK and no network. Mock jobs ran the real reviewed CLI with host Icarus.
- **Results:**
  - **Navigation:** loading and switching all modes launched nothing (`[]`).
  - **Idle Tab order (live, 390 px):** skip link, brand, the three mode tabs, the confirmation checkbox, Start live run, then the three disclosures. Every focus showed a 3 px solid outline.
  - **Help disclosure:** opened with Enter.
  - **Mock by keyboard:** Tab reached the select; ArrowDown chose `wrong-behavior-then-correct`; Tab reached the button; Enter submitted. The run passed.
  - **Mock by mouse:** `syntax-error-then-correct` passed, and the page said "1 repair request was made after the initial generation".
  - **Live (fake child), by keyboard:** Space ticked the confirmation and Enter started the run. At 390 px the Tab order and Cancel position were as in "N1 evidence". Enter on Cancel sent SIGINT.
  - **Refusal and busy cases:** the fake child exiting with status 2 showed the refusal notice with its message. A stale second-tab submit was refused with `notice=busy`, and no extra job started.
  - **Stored runs:** the live PASS, live UNKNOWN (401), newest live, mock FAIL and empty-list pages all rendered. The tampered copy showed **NO VERDICT** with 0 downloads.
  - **Run page:** 2 Copy buttons were created. Tab order: skip link, brand, breadcrumb, Copy code, Download candidate.v, the code block, then the two disclosures.
  - **Script:** `app.js` has no `.innerHTML` and no `eval(`.
- **Launches:** `mock:wrong-behavior-then-correct`, `mock:syntax-error-then-correct`, then three `fake-live`.

## 6. Screenshots

All 34 PNGs (3.4 MB) are in [docs/demo/screenshots/ui-r2/](../demo/screenshots/ui-r2/).
- Light theme unless a name ends in `-dark`.
- Viewport-sized (1440×900 or 390×844) unless the name ends in `-full` or the row says "full page".
- The R1 screenshots in `ui-r1/` are untouched.

| Files | What they show |
| --- | --- |
| `01-live-idle-{desktop,narrow}`, `01-live-idle-narrow-full`, `01-live-idle-desktop-dark` | Idle live mode: the first view at each width, the full narrow page and dark theme |
| `02-mock-idle-*`, `03-recorded-list-*`, `04-live-unavailable-narrow` | Mock with the sequence select, the recorded list with source and verdict, live unavailable |
| `05-help-open-desktop` | "How a run works and how to read a result" opened (full page) |
| `06-mock-finished-wrong-behavior-then-correct-*`, `07-mock-finished-syntax-error-then-correct-*` (full page) | Last-job result above the form: verdict, repair sentence, timeline, latest candidate |
| `08-run-repair-attempts-open-desktop` | Stored repair run with every disclosure opened: attempts, stages, feedback, run details |
| `09-live-running-*` | Fake live child running: Current job with Cancel before the disabled form |
| `10-live-cancelled-*`, `11-live-refused-exit2-*`, `12-notice-busy-narrow` | Fake child cancelled and refused; the real busy refusal |
| `13-run-live-pass-*` (also dark), `14-run-live-unknown-401-*`, `15-run-live-latest-*`, `16-run-mock-fail-*` | Stored-run pages from read-only copies |
| `17-run-tampered-no-verdict-*`, `18-recorded-empty-narrow` | A tampered copy (NO VERDICT, no downloads); the empty recorded list |

**The fake child in `09`–`12` never made an API call. These captures are not evidence of a live run.**

## 7. Real ledger and runs (read-only check)

- `~/.verilog-copilot/live/spend_ledger.json` now holds **5 settled entries**, all in session `demo-2026-12-03`.
  - Charges in µUSD: 0, 0, 0, 3076 and 3076, so 6,152 µUSD committed.
  - mtime `2026-12-04T21:53:49-0500`, 2,364 bytes, sha256 prefix `5d74780c3b4ec568`.
- **The fifth entry and its run:**
  - The fifth entry was created at `2026-12-05T02:53:45Z`. It corresponds to `runs/demo/live-20261205-025342-8c61d7`.
  - Both are newer than the R1 handoff (written at 19:45 local time), so R1's four-entry statement is out of date.
  - That run was not started by this slice and is not reviewed here.
- This slice only read the ledger's metadata and status fields. It did not open the ledger lock or write anything. `runs/demo` still holds the same four run directories; the harness worked only on copies.

## 8. Limitations

- **Implementer evidence only.** Rendering and keyboard checks used headless Chrome on macOS. No Safari, Firefox or screen reader was used.
- **Copy button.** Never clicked: headless Chrome had no clipboard permission.
- **Native select.** Its popup looks different in each browser. Keyboard choice was checked only in headless Chrome, where ArrowDown on the closed select changed the value.
- **No syntax colouring.** This was a deliberate trade for bounded, linear rendering.
- **Fixed task only.** A functional custom-input feature needs the separately reviewed contract described in review §5.
- **Long finished result.** After a run, the result appears above the form, so on a narrow screen the Start button moves below the first viewport until the result is scrolled past. This is deliberate: the result is what the viewer wants to see then.
- **Server restart needed.** The user's running server on 8765 still holds the old CSS and JS in memory, because `DemoApp` reads static files at startup. It must be restarted to show this page.

## 9. Ownership

- **Claimed and edited:**
  - `demo/app.py`, `demo/static/app.css`, `tests/unit/test_demo_app.py` and `demo/README.md` (layout bullet only);
  - `docs/demo/screenshots/ui-r2/` (new) and this handoff (new);
  - `docs/reviews/README.md` (one status line and one handoff row);
  - `docs/ROADMAP.md`: the claim row, one dated sentence, and a table-cell fix in the R1 row, which had a duplicated "Completed: [M3L6" fragment.
- **Claimed but not edited:** `demo/static/app.js`.
- **Ownership is released.** No active editing claim remains.

**Next bounded task:** Codex independent re-review of I1, I2 and N1. After that, the team or user decides whether to assign the custom-specification, generation-only contract slice (review §5) as its own contract-first task.

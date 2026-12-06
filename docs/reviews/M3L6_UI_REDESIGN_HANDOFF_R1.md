# M3 Live Demo L6 UI Redesign Handoff R1

**Date:** December 4, 2026

**Request:** the user asked for a redesign of the whole local demo webpage with the ui-ux-pro-max skill. The goal is a polished engineering dashboard for a Rutgers capstone demonstration. The backend, its contracts and every protection stay as they are.

**Builds on:** [M3L6_LIVE_RUN_REVIEW_R3](M3L6_LIVE_RUN_REVIEW_R3.md) (APPROVED). No review finding is addressed here; this is a new, user-assigned slice.

**Implementer:** Claude Code
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid call or API request. The real key was never used.
- No new dependency, install, build or pull. No commit or push, and no FPGA work.
- No route, handler, security-header, nonce, job, ledger, download or inspection change.
- No change to `src/`, `demo/jobs.py`, `demo/views.py`, fixtures, contracts, gates, stored runs or the real ledger.

## 1. Design direction (ui-ux-pro-max)

- **Style.** The skill's "Developer Tool / IDE" result: dark mode with Swiss minimalism, a "real-time monitor + terminal" dashboard, dark syntax with a blue focus accent, low motion (2/10) and medium density.
- **Fonts.** The skill suggested JetBrains Mono and IBM Plex Sans. They are named first in the font stacks, but only system fallbacks load, because the CSP forbids external fonts.
- **Rejected.** The skill's "FAQ/Documentation landing" pattern was off-topic.
- **Rules applied from the skill's UX and pre-delivery checklist:**
  - SVG icons, no emoji;
  - colour is never the only cue: each status has a word and an icon shape;
  - contrast of at least 4.5:1;
  - a visible focus ring;
  - `prefers-reduced-motion`;
  - 44 px touch targets for primary controls;
  - an empty state with a message and an action;
  - confirmation before the irreversible paid action;
  - one atomic live status region;
  - no horizontal scroll from 390 to 1440 px.
- A light theme follows `prefers-color-scheme`.

## 2. What changed

### `demo/app.py`: rendering helpers only

**Unchanged.**
- The `# --- application state` block (`DemoApp`, including `budget_facts`) is byte-identical to the pre-edit copy.
- So is everything from `# --- HTTP` to the end of the file: handler, routes, headers, nonces, server, `main`.
- So is everything above `ICONS` apart from one added `import re`.
- `esc`, `icon`, `badge` and `verdict_badge` are unchanged.

These were checked by a scripted block comparison against the saved pre-edit file. Added or rewritten:
- **Icons and labels.**
  - New icons: mock, recorded, chip, generate, verify, feedback, repair, download, play, stop, info, alert, empty, lock, arrow. The existing paths are kept.
  - `SOURCES` holds the evidence labels: Live Claude and Offline mock.
- **App shell (`page`).** Brand header ("Verilog Copilot", "An LLM copilot for Verilog design · Rutgers ECE Capstone, Group 62 · local demo") with fact chips. The footer text is unchanged.
- **`workflow_html` (new, index page only).** Four steps: Generate → Verify → Feedback → Repair. The text is general:
  - feedback happens "only if verification fails with a repairable error";
  - "A candidate that passes first time is never repaired; each run below shows its own attempts".

  A verdict legend explains PASS, FAIL, UNKNOWN and NO VERDICT. It writes `<strong>PASS:</strong>`, so it never forms the `>PASS<` pattern that the mock integration test looks for. NO VERDICT covers both of its existing meanings: "For a run: its stored evidence is incomplete or inconsistent. For one attempt: it reached no verification result." The per-attempt badge shows NO VERDICT, unchanged, for an attempt without a verdict, such as the 401 run's `not_invoked` attempt.
- **`mode_panel`.**
  - Icon tabs. The links keep the exact `<a href="/?mode=x" aria-current=page>` form.
  - Each mode has an evidence label: "Live evidence.", "Offline evidence." or "Recorded evidence.".
  - Live: a task card, a run-configuration card, the budget card (same `budget_facts` pairs in the same `<dt>/<dd>` form) and a "Paid-run confirmation" box.
    - The checkbox text is unchanged.
    - The box lists the gate, the 3-call/no-retry/600 s limits and the key staying server-side.
    - The unavailable notice keeps its reason and text.
  - Mock: the `<select>` became a radio group (`name="sequence"`, default `syntax-error-then-correct`) showing each sequence's reviewed `summary`. Four sequences are featured and the other eight sit in a `<details>`.
- **`recorded_html` (new).**
  - The run list shows a source badge and the inspected verdict for the newest 25 runs (`MAX_RECORDED_INSPECTED`). Older runs say "open to inspect".
  - The empty state links to the offline mock.
  - Listing remains a GET with no side effects.
- **`job_panel`.**
  - Idle: an empty state. The idle text is unchanged.
  - Running: kind badge, pulse, the same `role=status` and `aria-atomic` region and IDs, a numbered progress list, terminal-style output, Cancel (styled as danger) and Refresh.
  - Finished: the caption is unchanged. The exit-2 and no-run texts are unchanged; they are now inside a notice with an icon.
- **`run_body`.**
  - A result banner: big verdict badge, source badge and the existing one-line meaning.
  - A source sentence, then a repair line computed from the stored attempts. It counts only repair attempts whose request was made (index ≥ 1 and outcome not `not_invoked`), because a repair attempt can be prepared and then stopped before its call by a deadline or prompt budget (`live_service.py:466-494`).
    - With none it says "No repair request was made in this run."
    - Otherwise: "N repair request(s) was/were made after the initial generation; each attempt below shows its own stages and result."
    - A prepared-but-unsent repair adds "N further repair attempt(s) was/were prepared but not sent (outcome not_invoked)."
    - It makes no claim that anything was verified, since a repair can halt before compiling or fail at the provider.
  - An attempt timeline, a collapsible "Run details" (same facts) and the summary download.
  - The incomplete case still shows NO VERDICT and the problems.
- **`verilog_html` (new).** Line-numbered Verilog with light keyword, comment, string, number and system-task colouring.
  - Each token is escaped on its own, and only `<span>` with fixed classes is emitted.
  - A test confirms that stripping the spans and unescaping gives back the exact input.
  - Line numbers come from a CSS counter, so they are not copied with the code.
- **`attempt_html` and `stage_html`.**
  - A code header with the download link. Stage chips carry an icon and text.
  - The feedback block's title is unchanged: "Sanitized feedback sent with this repair request".
- **`run_page`.** A breadcrumb and the recorded-evidence label. "No new inference" is kept.

### Other files

- **`demo/static/app.css`.** Rewritten with design tokens (dark default, light scheme), responsive grids (1 / 2 / 4 columns; a two-column workspace from 1100 px), status tones, reduced motion and print rules. Long unbroken text in lists wraps (`overflow-wrap: anywhere`).
  - Below 1100 px a running job's panel moves above the form (`:has(#job-status[data-active="true"])`), so its status is seen first.
  - No inline styles anywhere.
- **`demo/static/app.js`.**
  - The status polling is unchanged.
  - Added: a "Copy code" button for each candidate code block, built with `createElement`. It writes `pre.textContent` to the clipboard and reports through a `role=status` span.
  - Still no `innerHTML` or `eval`, and no non-GET request.
  - Without JS (or the clipboard API) nothing is lost: the code can be selected and downloaded.
- **`demo/README.md`.** One bullet appended to "What the page shows".
- **`docs/demo/screenshots/ui-r1/`.** New: 40 PNG screenshots, about 9.5 MB.

## 3. Validation (executed December 4, 2026, repository root unless stated)

| Check | Command | Result |
|---|---|---|
| Existing tests on the new markup, before any new test or CSS | `.venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py -q -p no:cacheprovider` | **81 passed**. No existing assertion was changed. |
| Focused demo, final files | same command | **100 passed**: 81 + 19 new |
| Old-code control | A scratch copy of `demo/` with the pre-edit `app.py`/`app.css`/`app.js` restored (`…/scratchpad/ui/ctrl/`). The imported package was confirmed as `…/ctrl/demo/__init__.py`. Run with `PYTHONPATH=<ctrl>:src:tests/unit` and `--rootdir=<ctrl>` | **15 failed, 77 passed**: 13 new-behaviour tests fail as expected. The 6 `verdict_badge` cases pass on both versions, since that helper is unchanged. Two existing tests also fail: rerun with `--tb=line`, both raise `FileNotFoundError` for `<scratch>/ui/docs/contracts/live_demo_v1/live_config.verify_isolated.json` and `<scratch>/ui/demo/static/app.js`. The copied test file resolves `REPO` from its scratch location. Both pass in the real tree (rows above). |
| Full suite, final code | `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest -q -p no:cacheprovider -rs` | **2329 passed**, 0 skipped, in 230.53 s (2310 + 19); exit 0. Docker Desktop was running. Afterwards `docker ps -a --filter label=verilog-copilot.isolated-worker -q` lists 0. The files hashed below are the ones it ran against. An earlier full run, before the repair-line correction, gave 2326 passed. Log: `…/scratchpad/ui/full2.log` |
| JS syntax | `node -e "require('vm').createScript(…app.js…)"` | ok |
| Contrast | scratch WCAG calculation over the token pairs | Every text pair is at least 4.5:1 in dark and light; the lowest is the light-theme fail-on-fail-bg pair at 5.30. Code line numbers were 4.11 and were raised to `#8391a7` (6.12). |
| Unchanged files | `shasum -a 256 demo/views.py demo/jobs.py` | `ff1a5ef3…` and `0bd485cc…`, identical to [handoff R3](M3L6_LIVE_RUN_HANDOFF_R3.md) and earlier |
| Real data untouched | `ls runs/demo`; `stat` and a read-only JSON count of `~/.verilog-copilot/live/spend_ledger.json` | `runs/demo` still holds the same 3 runs. The ledger's mtime is 2026-12-04T18:38:18-0500 (23:38:18Z), the settlement of the live PASS run, which started 23:38:13Z. It is 1894 bytes, sha256 `9e489a17…`, with 4 entries, all `settled` in session `demo-2026-12-03`: three charged 0 and one charged 3076 µUSD. Nothing in this slice wrote to it. |
| All 12 mock sequences, repair line | `…/scratchpad/ui/seq12/check.py`: runs the real offline `repair` CLI for every reviewed sequence into a scratch directory, then renders `run_body` from `load_view` (log `…/seq12/check.log`) | All 12 inspect complete. For every sequence the repair line agrees with the stored "Provider calls N (repairs M)" fact: "No repair request" for the six with 0 repairs; 1 for `exhausted-one-repair`, `provider-failure-on-repair`, `repeat-wrong-behavior` (repair halted before compiling), `syntax-error-then-correct` and `wrong-behavior-then-correct`; 2 for `cycle-back`. |

**New tests** (appended to `tests/unit/test_demo_app.py`):
- `test_each_verdict_keeps_its_own_text_label_and_icon` (6 cases);
- `test_the_workflow_explanation_claims_no_repair_and_its_legend_names_no_verdict`;
- `test_a_single_attempt_run_says_no_repair_was_recorded`;
- `test_highlighted_verilog_is_escaped_and_keeps_the_exact_text`;
- `test_the_recorded_list_shows_source_and_inspected_verdict_without_starting_anything`;
- `test_the_recorded_list_inspects_only_the_newest_runs`;
- `test_an_empty_recorded_list_explains_itself_and_links_to_the_offline_mock`;
- `test_the_mock_form_offers_every_reviewed_sequence_once`;
- `test_every_mode_labels_its_evidence_and_has_no_inline_style_or_script` (3 cases);
- `test_the_repair_line_counts_only_repair_requests_that_were_made` (3 cases). A prepared-but-unsent repair (`not_invoked`) is not a repair; a provider-failed repair counts as made, without any "verified" wording; two made repairs are counted.

### Rendered-interface rehearsal (scratch harness, headless Chrome via CDP)

The harness is `…/scratchpad/ui/harness.py`, with its log at `…/scratchpad/ui/harness.log`.

**Setup.**
- It never touches the user's server on 8765. It runs its own in-process servers on 127.0.0.1:8790 (live enabled), 8791 (live unavailable) and 8792 (empty runs directory).
- Runs: a scratch copy of the three stored runs.
- Ledger: a scratch ledger with one settled 3076 µUSD entry.
- Key: a placeholder string (not a key) is set in the harness process only, so the live form renders.
- Live child: every `live-verify` command was swapped for a **fake child**: `python -I -c` that neither imports the SDK nor opens a socket. The first fake sleeps (running state); the second exits 2 with a fixed message. **No live run took place and no request was sent.**
- Mock jobs ran the real reviewed CLI with host Icarus.

**Observed:**
- **Refresh and navigation start nothing.** All eight page loads across the three modes on both servers launched nothing (`jobs launched after navigation only: []`). The final launch list is exactly two mock jobs and three fake-live jobs. Each came from an explicit submit, apart from the third, which the harness started server-side for the busy flow below.
- **Keyboard order on the mock tab:** skip link → brand → Live / Offline mock / Recorded tabs → the sequence radio group → "More reviewed sequences" → "Start offline mock run". Every stop had a visible 3 px solid outline.
- **Skip link.** Enter moves to `#main`.
- **Offline mock by keyboard.** ArrowDown selected `wrong-behavior-then-correct`, and Enter submitted it. The run verified pass, exit 0, after 1 repair.
- **Offline mock by mouse.** `syntax-error-then-correct` verified pass, exit 0, after 1 repair.
- **Live (fake) by keyboard.** Space ticked the confirmation, Tab reached "Start live run" and Enter submitted. The page showed the running state; the job had started (state `running`).
- **Cancel by keyboard.** Enter on the focused "Cancel job" button sent SIGINT and returned to `/?mode=live`. The fake child died with -2, shown as "unexpected exit status", plus the "SIGINT sent to the command" step and "ended without creating a run directory".
- **Live refusal (fake).** Exit 2, with the neutral exit-2 notice and the command's message.
- **Real busy refusal.**
  - A mock page loaded while idle, so its form was enabled and its nonce fresh.
  - Before its submission, a (fake) live job was started server-side through `JobManager.start_live()`.
  - Clicking the stale page's submit redirected to `/?mode=mock&notice=busy`, and nothing new launched.
  - The sleeping fake was then cancelled.
- **Tampered copy.** A scratch copy of the PASS run, `live-tampered-copy`, had its `candidate.v` appended to. Its page shows NO VERDICT, the inspection problems and 0 download links. `runs/demo` was never modified.
- **Run page keyboard order:** skip → brand → breadcrumb → timeline link → "Run details" → summary download → "Copy code" → "Download candidate.v". One copy button per candidate. Clicking it was not exercised: headless clipboard permission was not set up.
- **Layout.** No horizontal page overflow on any of the 40 final captures (scrollWidth ≤ clientWidth). An earlier pass found the tampered page overflowing at 390 px (a long artifact path in the problem list). The list-wrapping CSS rule fixed it, and the captures were retaken.
- **Script.** `app.js` contains no `.innerHTML` and no `eval(` (re-checked by the harness).

**Screenshots:** [docs/demo/screenshots/ui-r1/](../demo/screenshots/ui-r1/). Desktop captures are 1440 px wide and narrow ones 390 px; all are dark unless they say "light".

| Screenshot | Shows |
|---|---|
| `01-live-idle-{desktop,narrow,desktop-light}` | Live tab with the budget (sub-cent values `US$0.003076` / `US$4.996924`) and the paid-run confirmation |
| `02-mock-idle-*` | Fixture-sequence picker |
| `03-recorded-list-*` | The three copied runs with Live/Offline and PASS/FAIL/UNKNOWN badges |
| `04-live-unavailable-*` | Unavailable reason, no form |
| `05-keyboard-skip-link` | Skip link focused |
| `06-keyboard-mock-option-focus` | A focused radio option |
| `07-mock-finished-wrong-behavior-then-correct-*` | Finished mock job (PASS after 1 repair) |
| `08-mock-finished-syntax-error-then-correct-*` | Finished mock job with feedback and two highlighted candidates |
| `09-live-running-*` | **Fake** live child running with Cancel; on narrow, the job panel comes first |
| `10-live-cancelled-*` | After cancel |
| `11-live-refused-exit2-*` | **Fake** exit-2 refusal |
| `12-notice-duplicate-*` | Duplicate-form notice (reached by a `?notice=duplicate` GET, not a real double submit; the double submit is covered by the existing HTTP tests) |
| `12b-notice-busy-real-{desktop,narrow}` | **Real** busy refusal from the stale-page flow, with the running fake job beside it |
| `13-notice-confirm-desktop` | Missing-confirmation notice (reached by a `?notice=confirm` GET) |
| `14-run-live-pass-{desktop,narrow,desktop-light}` | The real live PASS run (copy) |
| `15-run-live-unknown-401-*` | The real 401 run (copy): UNKNOWN |
| `16-run-mock-fail-*` | Stored mock FAIL run (copy) |
| `17-run-mock-pass-after-repair-*` | The harness's syntax-error-then-correct run |
| `18-recorded-list-after-jobs-desktop` | List after the harness jobs, newest first |
| `19-recorded-empty-*` | Empty state |
| `20-run-tampered-no-verdict-*` | NO VERDICT on a tampered scratch copy, with inspection problems and no downloads |

The running, cancelled and refused captures show a scripted fake child; they are not evidence of a live run. The captures with a `-desktop` or `-narrow` suffix are full-page images.

## 4. Preserved protections (unchanged code paths)

Same-origin, Host, token and one-time nonce checks; the single-job lock; the live confirmation checkbox (`required`, and checked on the server); spending limits and the ledger; cancellation; the CSP and security headers; restricted downloads; escaping of all stored, model and command text; and GET-only status. The verdict still comes only from a complete inspection, and the exit status is shown separately.

## 5. Limitations

1. **Not seen in a real browser session by a person.** Rendering, keyboard order and focus were exercised in headless Chrome only. No screen reader was used, and Safari and Firefox were not tried.
2. **Copy button.** The click was not exercised (no clipboard permission in headless mode). Its fallback is selection or the download link.
3. **Highlighter is lexical only.** A `/* … */` comment that spans lines is coloured only where it opens and closes on the same line. Text is never altered (tested round-trip).
4. **Recorded list cost.** The newest 25 runs are each inspected on every Recorded-tab load (about 20 ms per run, measured earlier). Older runs are links only.
5. **Screenshots** add about 9.5 MB of PNGs to the working tree. They are not committed (no commit was authorized).
6. **Narrow-screen order.** Below 1100 px a running job's panel is moved above the form with CSS `order`. Keyboard Tab order still follows the DOM (form first, then job panel), so the visual and Tab orders differ on narrow screens while a job runs.
7. **The running server on 8765 still serves the old page** until it is restarted.
8. Real live repair, full L6 closeout, full M3 and physical FPGA acceptance are unchanged and still open.

## 6. Changed files

- `demo/app.py` (rendering helpers and one `import re`)
- `demo/static/app.css` (rewrite)
- `demo/static/app.js` (copy button added; polling unchanged)
- `tests/unit/test_demo_app.py` (19 appended test cases)
- `demo/README.md` (one bullet in "What the page shows")
- `docs/demo/screenshots/ui-r1/` (new, 40 PNG)
- `docs/reviews/M3L6_UI_REDESIGN_HANDOFF_R1.md` (new; this file)
- `docs/reviews/README.md` (one status line and one handoff row)
- `docs/ROADMAP.md` (the claim row, now released, and one dated sentence)

**Final hashes (sha256):**
- `demo/app.py` `f0afab9e89414605335f6873942783b6371e0cacb333f86436bf4a7d6e208bde`
- `demo/static/app.css` `ff59cc9e1d1584529813bd5cd3f7c796a92d1e902a868f0e26c83f96d1dba10f`
- `demo/static/app.js` `a20d27eca1a04b0d958f08b74cce8cb4fe80c73ba3801f7527ea2d4a11f347fe`
- `tests/unit/test_demo_app.py` `b922784716c89ec48b70dd95e53b3b0b94d30b4f4bf7f084b4588fed9a02cc98`
- `demo/README.md` `bd5491213834b68a4832d639269e0e816560488e8fc7900bf5ec8f28112b1227`

## 7. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:**
1. Codex independently reviews this redesign (rule 11). Suggested focus:
   - escaping in `verilog_html`;
   - that no existing assertion was weakened;
   - that no claim of a repair appears where no repair request was made (including `not_invoked` repair attempts);
   - keyboard and contrast;
   - that the handler and job code are byte-identical.
2. Restart the demo server to load the new page, then rehearse it in a real browser.

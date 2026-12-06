# M3 Demo v1 — Slice V1-D2 Pages Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [contract demo_v1](../contracts/demo_v1/README.md) §7 and §8.1–§8.4, the §8.5 link text, and [V1-D1 review R2](M3_DEMO_V1D1_DISPLAY_REVIEW_R2.md) §5: three tabs, the Describe form, the verified example inside Describe, the job view, routes and legacy URLs, the form-size re-pin, and review **M3-V1A-R1-N2** (wording and HTTP tests).
**Builds on:** [V1-D1 handoff R2](M3_DEMO_V1D1_DISPLAY_HANDOFF_R2.md), approved with non-blocking issues by [review R2](M3_DEMO_V1D1_DISPLAY_REVIEW_R2.md).
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, image build or pull, FPGA work, commit or push.**
**Status:** implemented and tested offline. Awaits Codex review; this is not an approval. V1-E (native walkthrough, documentation, closeout N1/N2) has not started.

## 1. What changed for a user

| Area | Before (V1-D1) | Now |
| --- | --- | --- |
| Tabs | Live Claude, Describe a circuit, Offline mock, History; default Live Claude | Exactly **Describe** (default), **Mock**, **History** (§8.1) |
| Describe | v1 form: description, module name, ports (all three required), clock, reset | **Name** and **Description** required. **Advanced options (optional)**, a collapsed `<details>`, holds module name, ports, clock and reset; none is `required`. Posts `mode=describe` and builds a custom spec version "2" with `from_describe_form`. Always generate-only. |
| Verified adder example | Its own top-level tab | A folded "Try the verified adder example" section **after** the Describe form, with its **own sibling form**. Its fields are exactly token, nonce, `mode=example` and confirm. It runs the unchanged `live-verify` command (§7). |
| After Generate / Start | 303 to `/?mode=…&notice=started`; the progress card was shown on every tab | 303 to **`/jobs/<job_id>`**, a read-only job view (§8.4) |
| Workspace while a job runs | A full progress card with Cancel; the page polled and reloaded | One line: "**A job is running** — View progress", linking the job view. Every start button is disabled. Describe never polls or reloads, so a typed draft is never thrown away. |
| Workspace after a job | Ordinary ending: one small row. Attention: a "Last job" card. | Ordinary ending: the same small row. Attention: **one visible warning** with its text, linking "View job"; no Last job card. History's "Latest command details" is unchanged. |
| Result page links | Back to History, Back to workspace | **Back to Describe** (`/`) and Back to History |

### 1.1 Routes (§8.1–§8.3)

| Request | Response |
| --- | --- |
| `GET /`, `?mode=describe`, `?mode=custom`, any unknown or empty `mode` | Describe |
| `GET /?mode=live` | Describe, with the verified example **open** (`#verified-example`) |
| `GET /?mode=mock` | Mock |
| `GET /?mode=recorded`, `?mode=history` | History |
| `GET /jobs/<job_id>` | Running: 200 progress view. Finished, no attention: **303 to `/runs/<run>`**. Finished with attention: 200 attention view. Anything else (malformed, replaced, never existed, server restarted, idle): **404** page with the §8.4 sentence and links to Describe and History. |
| `POST /jobs` `mode=describe` | Accepted: 303 to the job view. Field errors: **422**, the form again with a fresh nonce and the box unticked. Advanced opens when any of its fields has a value or an error. Unavailable: `/?mode=describe&notice=unavailable`. Busy: `/?mode=describe&notice=busy`. |
| `POST /jobs` `mode=example` (and the alias `live`) | Any non-empty Describe field: `/?notice=invalid`. Unavailable or unconfirmed: `/?mode=live&notice=…` (the example opens). Accepted: 303 to the job view. |
| `POST /jobs` `mode=mock` | Accepted: 303 to the job view; otherwise as before |
| `POST /jobs` `mode=custom` (the old five-field form) or any other mode | `/?notice=invalid`. v1 records stay accepted from the CLI `--spec`. |
| `POST /cancel` | 303 to the cancelled job's view |

The 4 KiB body exception now applies to `mode=describe` only; the 32 KiB cap is unchanged. Redirect targets come from a fixed table (`POST_TABS`), never from the request's text. `JOBS_FIELDS` is now the Describe names plus token, nonce, mode, sequence and confirm.

### 1.2 Small decisions to review

- **`mode=live` is kept as an alias of `mode=example`**, which §8.3 permits. Both get the same Describe-field refusal.
- **The job's label is carried on `Job`, outside `snapshot()`.** `JobManager.label(job_id)` reads it, so the `/api/status` JSON keeps its exact key set (tested).
- **A job's title** is its validated label, else a fixed name by kind: "4-bit adder (verified example)", "4-bit adder · offline mock" or "Described circuit".
- **The attention view keeps the command's own message open.** It shows View result only when the existing rule finds a run; exit 2 never links one.
- **Fixed texts changed:**
  - The "started" and "cancelling" notices are removed, because redirects now go to the job view; their old URLs show no notice.
  - "unavailable" now says "Paid runs".
  - "confirm" now names the verified example.
- **Consent text.** Describe's box now says that the description, the module name and any declared ports are sent to the API. It also says that everything entered is stored. This matches contract §4: the label is not in the prompt, but a module name derived from it is.
- **A refused example returns to its own section.** The example's "unavailable" and "confirm" redirects end in `#verified-example`, so the browser lands on the open example rather than at the top of Describe. These were added after a pre-review self-check; see §4.2.
- **`#job-h` is added to D1's wrapping rule**, so a long label wraps in the job view heading.
- **The optional pre-fill (V1A-P11, "Edit and generate again") is not implemented.** It is optional, and the contract now says so.

## 2. Review M3-V1A-R1-N2

| Part | Done |
| --- | --- |
| Wording | Contract §8.5 is rewritten. Accepted starts, cancels and refusals redirect; a Describe field error is a 422. The guarantee rests on the one-time nonce, consumed after the transport, origin and token checks and before any field is validated or anything is started or cancelled. Browser Back and history are explicitly left to the native rehearsal. The `demo/app.py` module docstring makes the same narrowed claim. |
| HTTP tests | The same body re-sent: after an accepted Describe start (twice); after a 422, even with the field "fixed"; after an accepted cancel. Each gives the duplicate redirect with zero extra child commands, and the cancel steps are unchanged. Back to Describe after a result gives a fresh nonce, no ticked control, an empty Name and Description, and a collapsed Advanced. Following the result, History and job links and back again starts nothing. |
| Native browser | **Not executed** (V1-E). |

## 3. Layout evidence (scratch, not tests)

`$S/prepare_pages.py` renders pages from in-process demo servers. It uses fake children and the tests' sentinel key value, which no child reads. It renders:
- Describe, idle;
- Describe with the example open;
- Describe after a 422, with an 81-character name and Advanced errors;
- Describe while busy;
- Describe after an attention ending;
- the running job view;
- the attention job view;
- the 404 page.

`$S/measure.sh` loads each in installed headless Chrome at 500 and 1,100 px.

**Results:**
- Every page's document width equals its viewport.
- The only element wider than its box is the existing 2-pixel `details > summary`, already reported in V1-D1 R2, plus its containing forms.
- Screenshots were inspected:
  - Describe at 1,100 px;
  - the 422 page at 500 px, with Advanced open, the error beside its field and the box unticked;
  - the running job view at 500 px, with the long label wrapped;
  - the attention view at 1,100 px.

These are headless snapshots. They are not keyboard, focus or true-390-px evidence.

## 4. Tests

### 4.1 New: `tests/unit/test_demo_v1_pages.py` (29 functions, 78 cases)

It reuses `test_demo_v1_display`'s autouse guard: loopback only, no name lookup, no Icarus or Docker process. It covers:
- the three tabs, the default and every §8.1 URL, including the example opening;
- GET and HEAD on every route start nothing;
- only Name and Description are `required`;
- Advanced is folded, and no form is nested inside another;
- the name's `maxlength` (160) admits the widest legal name (138 UTF-16 units), and that name starts a job;
- Name and Description alone start exactly one `live-generate` job with a model-selected, derived-name v2 spec, with no hidden adder defaults; absent Advanced fields count as empty;
- declared Advanced fields reach the spec;
- 11 field errors, each answered with 422, the right field message, Advanced open exactly when the error is there, no ticked control and a fresh nonce;
- unsafe names are cleared and never reflected (a credential, a bidirectional control, BEL);
- `example` and `live` posts carrying any of the six Describe fields are refused;
- the example runs `live-verify` on adder4;
- an unconfirmed example returns to the open example;
- a described copy of adder4 stays custom and generate-only;
- `custom`, unknown and empty modes are refused;
- the largest legal Describe body (exactly 29,259 bytes) starts one job through the real server;
- only `describe` may pass 4 KiB, and nothing passes 32 KiB;
- the job view's four §8.4 states:
  - running: escaped label, Cancel, the "keeps running" sentence, both links, and `/api/status` keys unchanged with no label in them;
  - an ordinary ending redirects twice to the result;
  - refused, no-run, incomplete and impossible-exit endings stay on the view, with View result only where a run exists;
  - malformed, untracked, replaced and restarted ids give 404;
- while a job runs, Describe links the job and both start buttons are disabled;
- the N2 tests listed in §2.

**Controls.** 17 mutations of `demo/app.py` and `demo/jobs.py` were run in a scratch copy (`$S/mutation`), one at a time. Mutations 1–16 ran against this file through `$S/mutate.py`; mutation 17 ran against `test_demo_app.py -k "budget or us19"`, with an unmutated control run (13 passed). Each made at least one targeted test fail:
- every field `required`;
- `maxlength` 80;
- the example accepting Describe fields;
- `custom` accepted;
- the 4 KiB exception keyed to `custom`;
- any id showing the current job;
- no 303 on a complete ending;
- attention redirected;
- the label in `/api/status`;
- the job heading unescaped;
- Advanced never opened;
- consent pre-ticked;
- a 422 giving its nonce back;
- Generate enabled while busy;
- `live` not opening the example;
- cancel redirecting to a tab;
- the example form ignoring an exhausted budget (6 cases of `test_an_exhausted_budget_disables_the_paid_start` fail).

### 4.2 Declared changes to existing tests

No existing test function was removed. `test_demo_app.py` has 108 functions before and after.

**`tests/unit/test_demo_app.py`:**
- **New helper `job_url(demo)`.**
- **Helper `paid_controls(page)`** now returns the confirmation box and submit button of **both** paid forms on Describe: the Describe form and the verified example's form. Before, it returned the first match on the page, so the budget test's `live` cases were checking the Describe form twice. `test_an_exhausted_budget_disables_the_paid_start` now asserts four controls, all disabled. This was found by a pre-review self-check after the first draft of this handoff; mutation 17 (§4.1) shows that it now catches an example form that ignores the budget.
- **Example refusal `Location`** gains `#verified-example` in the unavailable-live assertion (line 246) and the unconfirmed-live assertion (line 252) (§1.2). The new file `test_demo_v1_pages.py` was updated the same way in its unconfirmed-example test.
- **C2a helper `custom_fields`** now posts the Describe form: `mode=describe`, the name "Counter" and the same five vector fields. Every C2a field, transport, percent-escape and protection test therefore runs against the Describe form. `DESCRIBE_SPEC` (version "2") replaces `VECTOR_SPEC` where the spec file is compared.
- **Accepted start/cancel `Location`** changes from `/?mode=…&notice=started|cancelling` to the job URL in:
  - `test_a_submitted_form_starts_one_job_and_redirects`;
  - `test_cancel_sends_sigint_…`;
  - `test_a_confirmed_live_run_…`;
  - `test_the_referrer_policy_…`;
  - `test_a_valid_custom_form_…`;
  - `test_the_largest_legal_form_…`;
  - `test_a_malformed_percent_escape_…`;
  - `test_correctly_encoded_percent_…`;
  - `test_a_mixed_unicode_boundary_…`;
  - `test_cancelling_a_custom_job_…`.
- **Busy `Location`:** `/?mode=custom&notice=busy` changes to `/?mode=describe&notice=busy` in `test_a_custom_form_cannot_start_a_second_job`.
- **Wording:**
  - "Live/Custom runs are unavailable" → "Paid runs are unavailable";
  - "Start live run" → "Run the verified example";
  - "Generate with Claude" → "Generate";
  - the consent text is compared through `A.CUSTOM_CONFIRM`;
  - the fixed-task help sentence is new.
- **Content that moved to the job view.** These read their assertion from the job view instead of the workspace:
  - `test_the_exit_2_status_label_makes_no_timing_claim`: the caption;
  - `test_a_finished_custom_job_uses_the_custom_exit_meanings`: the caption;
  - `test_cancelling_a_custom_job_…`: the progress and reservation note;
  - `test_a_refused_live_run_…`: the message, open; the workspace link is now "View job" instead of "Command details in History";
  - `test_an_impossible_custom_exit_…`: the caption and View result;
  - `test_incomplete_evidence_…`: View result;
  - `test_a_cancelled_job_keeps_…`: the steps and View result. The workspace keeps the warning, its text and the ledger sentence.
- **Tabs and order:**
  - `test_every_mode_labels_its_evidence_…`: the `live` row becomes `describe`/"Generation only.".
  - `test_the_idle_page_…` is rewritten for Describe's order and folded sections.
  - `test_a_running_job_and_its_cancel_come_before_the_disabled_form` and `test_a_running_job_keeps_progress_and_cancel_on_every_tab` now expect the View progress link on every tab, with Cancel and polling on the job view. In the second, the cancel nonce comes from the job view's form, because History renders no form while a job runs.
  - `test_a_second_tab_cannot_start_a_job_while_one_runs`: `data-active="true"` is asserted on the job view.
- **`test_cancel_returns_to_the_cancelled_jobs_own_tab`** now expects the cancelled job's view, still chosen from the job manager and not the request. It shows the no-run warning and the SIGINT step there.
- **`test_the_custom_form_has_labelled_fields_…`:** the six Describe fields; `required` only on Name and Description; the `<h1>` check runs on Mock and History only.
- **`test_the_key_never_appears_on_the_custom_pages`** also checks the job view (strengthened).

**Other test files:**
- **`tests/unit/test_demo_v1_display.py`:** three assertions change from "Back to workspace" to "Back to Describe" (contract §8.5).
- **`tests/unit/test_custom_v2_runs.py`, `test_the_largest_describe_form_body_fits_the_jobs_limit`:** `mode` changes from custom to describe, and `BODY_BYTES` from 29,257 to **29,259** (the fixed part from 155 to 157 bytes). The docstring now points to the new end-to-end test.
- **`tests/integration/test_demo_server_exit.py`:** the `start_job` and `cancel` helpers expect a `/jobs/<16 hex>` location, and cancel returns to the same URL.
- **`tests/integration/test_demo_mock_icarus.py`:** claimed, **unchanged**. It still passes with host Icarus: the workspace row is unchanged.

## 5. Validation

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1d2`.

**Evidence classes:**
- **Children and providers:** fake child commands (`FakePopen`) and fake providers.
- **Integration:** the demo server on loopback; a real offline `repair` child with real host Icarus in `test_demo_mock_icarus.py`; and the existing real host-Icarus and isolated-worker fixture tests in the full suite.
- **Excluded:** no paid call, no image build or pull, no native browser.

All runs used `env -u ANTHROPIC_API_KEY`. The tests' `make` fixture sets its own sentinel value.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml tests`, rerun after the §4.2 `paid_controls` and anchor changes | **3177 passed, 0 failed, 0 errors, 0 skipped** (498.4 s; junit agrees). 3177 = 3099 (V1-D1 R2) + 78 new cases. The first run, before those changes, gave the same totals (`$S/full.xml`, 504.5 s). |
| `PATH=/usr/bin:/bin … pytest … --junitxml=$S/focused2.xml`, also rerun after the fix, on `tests/unit/test_demo_v1_pages.py tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py tests/unit/test_custom_v2_runs.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **457 passed, 2 skipped**: the two `test_demo_mock_icarus` cases, labelled "iverilog and/or vvp not found on PATH". Those two passed in the full run with host Icarus. |
| `$S/mutate.py $S/mutation` (mutations 1–16) and a single-mutation run of `test_demo_app.py -k "budget or us19"` (mutation 17); all in `$S/mutations.txt` | Each mutation caught; the unmutated control for 17 passed 13 (§4.1) |
| `$S/prepare_pages.py` and `$S/measure.sh` at 500 and 1,100 px | Every document is as wide as its viewport (§3) |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json`, before and after | Unchanged (`5d74780c…`) |
| `shasum -a 256` of all 362 files under `runs/`, before and after | Unchanged |
| Hash inventory of 135 source, test, demo and contract files | Only the claimed files changed, plus the new test file |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | Empty |
| `git diff --check` and a trailing-whitespace scan of the changed untracked files | Clean |

## 6. Files changed

Line counts are against the pre-edit copies in `$S/base/`.

| File | Change | +/− | SHA-256 prefix |
| --- | --- | --- | --- |
| `demo/app.py` | Tabs, aliases, Describe and Advanced, example section (refusals anchored to it), POST handling, job view and 404, workspace job line, result links, docstring (N2) | +276/−165 | `62f162c506d1` |
| `demo/jobs.py` | `Job.label`, `JobManager.label(job_id)`; `start_custom` passes a v2 label | +14/−3 | `f263c847ae6e` |
| `demo/static/app.js` | Reloads the job view's own path when the job ends; comment | +7/−7 | `3486af33e168` |
| `demo/static/app.css` | `#job-h` added to the wrapping rule | +1/−1 | `622060edafa4` |
| `tests/unit/test_demo_v1_pages.py` | New, 486 lines | new | `dca738ec8b18` |
| `tests/unit/test_demo_app.py` | §4.2 | +126/−70 | `3d51314f3bbc` |
| `tests/unit/test_demo_v1_display.py` | 3 link assertions | +3/−3 | — |
| `tests/unit/test_custom_v2_runs.py` | Form-size re-pin | +4/−3 | — |
| `tests/integration/test_demo_server_exit.py` | Job-URL redirects | +4/−2 | — |
| `docs/contracts/demo_v1/README.md` | V1-D2 status line; §8.5 resubmission wording (N2); pre-fill marked not implemented | +5/−2 | — |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | Handoff; status line and row; claim row released and one dated sentence | — | — |

**Unchanged:** `demo/views.py`, every `src/` file, `tests/integration/test_demo_mock_icarus.py`, trusted fixtures and example files.

## 7. Limitations

- **No native browser evidence.** Keyboard focus, browser Back and form restoration, `required` and `maxlength` enforcement, clipboard and downloads remain V1-E. The HTTP tests pin what the server does, not what a browser shows.
- **The job view exists only for the job this server process tracks.** After a restart or a newer job, the old job URL is a 404 that points to History, by design (§8.4).
- **Fields while busy.** The workspace does not poll. A user who waits on Describe while a job runs must reload to re-enable Generate, and disabled fields cannot be edited meanwhile.
- **No pre-fill.**
- **No paid run.** The Describe → model-selected path has not met the real API. That needs a separately authorized and budgeted task.
- **Next:**
  1. Codex review of V1-D2.
  2. V1-E: native fake-provider walkthrough, including long names, focus and phone width; READMEs, runbook and contract status; closeout N1/N2; restart rehearsal.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

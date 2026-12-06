# M3 Demo v1 — Slice V1-D2 Correction Handoff R2

**Date:** December 5, 2026
**Author:** Claude Code (implementation handoff; not an independent review or approval)
**Addresses:** [V1-D2 review R1](M3_DEMO_V1D2_PAGES_REVIEW_R1.md), finding **M3-V1D2-R1-I1** (Important)
**Earlier handoff:** [V1-D2 handoff R1](M3_DEMO_V1D2_PAGES_HANDOFF_R1.md)
**Contract:** [demo_v1 §8.2, §8.5](../contracts/demo_v1/README.md)
**Status:** I1 claimed fixed; Codex re-review pending. No paid call, no commit, no push.

## 1. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| **M3-V1D2-R1-I1** — an unused Cancel form from finished job A cancels newer job B | **Fixed (claimed)** | §2 design; §3 regressions; §4 controls, including the R1 code redirecting A's form to B's job view for Mock and Describe successors |
| Review R1 §4 coverage gap (unused stale nonce plus running successor) | **Fixed (claimed)** | `test_an_unused_cancel_form_from_a_finished_job_never_cancels_its_successor[mock, describe]` |
| M3-V1A-R1-N2 | Unchanged from R1: wording and HTTP replay checks done; native Back and form restoration **deferred to V1-E** | The used-nonce cancel replay test still passes; the §8.5 paragraph gains only the cancel 400 and the `nojob`/`stale` refusals |
| M3-V1D1-R1-I1, original N1, M3-V1C2-R1-N1, M3-V1A-R1-N1 | Unchanged (retained, per review R1 §5) | Views, CSS, JS and `src/` untouched in this correction |
| Native focus, clipboard, downloads, true phone width; closeout N1/N2 wording | **Deferred to V1-E** | Not attempted |

## 2. What changed

**The Cancel form names its job.** The job view's Cancel form (`running_panel`) now carries `<input type="hidden" name="job" value="<16-hex id>">`, the id of the job that page shows. It is the only Cancel form; the tabs only link to the job view.

**The job manager cancels only the named job, checked under its lock.** `JobManager.cancel(job_id)` now requires the id. Inside the lock that also starts and replaces jobs, it:
- raises `JobError` ("no running job to cancel") when no job was ever tracked;
- raises the new `StaleJobError` (a `JobError` subclass) when `job_id` is not the tracked job, and signals nothing;
- raises `JobError` when it is the tracked job but that job is no longer running;
- otherwise cancels that job exactly as before: SIGINT, then the existing escalation thread.

There is no moment between the check and the signal at which another job can become current. No untargeted cancel remains. `shutdown()` is unchanged: it still stops the server's current job through `_begin_cancel`, with the same escalation and reaping.

**The `/cancel` handler** keeps every earlier check in the same order: transport, origin, token, then the one-time nonce is consumed. After that:
- `job` must match `[0-9a-f]{16}` (the existing `JOB_ID` pattern); a missing or malformed value is a **400** "The form could not be read." and cancels nothing;
- `StaleJobError` → 303 to `/?notice=stale`: "That job is no longer running, so nothing was cancelled. A newer job, if any, keeps running.";
- other `JobError` → the existing `/?notice=nojob`;
- success → 303 to the cancelled job's `/jobs/<job_id>`, as in R1.

The handler never reads a snapshot to decide what to cancel, and never accepts a process id or command from the browser.

**Design choice for review.** The target is bound through a form field checked atomically by the manager, not by binding the nonce to a job id. Changing the field to another job's id needs that job's 64-bit id and a valid page token. Only a same-origin page of this server has both, and it could equally press that job's own Cancel button. Binding the nonce as well would add a second store for no gain in the reproduced cases; it remains possible if Codex prefers it.

**Contract** ([demo_v1](../contracts/demo_v1/README.md)): one status line; the §8.2 `/cancel` row describes the `job` field, the 400, the lock-held comparison and the `stale` and `nojob` notices; the §8.5 resubmission paragraph lists the cancel 400 among non-redirect answers and `nojob`/`stale` among refusals. The `demo/app.py` module docstring gains one bullet saying the same.

## 3. Tests

### 3.1 New: `tests/unit/test_demo_v1_cancel.py` (5 test functions, 13 cases)

It reuses `test_demo_v1_display`'s autouse guard: loopback only, no name lookup, no Icarus or Docker process. Child commands are fake (`FakePopen` scripts). Job A waits on a gate file until its view and unused Cancel form have been read, then exits 0 on its own, so the test never races A's ending. A `kills` fixture records every `os.kill` the manager sends, while still delivering it.

| Test | What it pins (review R1 acceptance item) |
| --- | --- |
| `test_an_unused_cancel_form_from_a_finished_job_never_cancels_its_successor[mock, describe]` | The reviewer's reproduction. A's form names A. A finishes, B starts (Mock, or a Describe job through the real Describe form), and `GET /jobs/A` is 404. Posting A's unused form → 303 `/?notice=stale`; B stays `running` with no cancel steps; no signal sent; no new child. The notice page shows the fixed text and links B's progress. B's own form then cancels B alone: 303 to `/jobs/B`, one SIGINT to B's pid, SIGINT step recorded. |
| `test_an_unused_cancel_form_of_the_finished_tracked_job_cancels_nothing` | A finished and still tracked, no successor: its unused form → `/?notice=nojob`; no signal, no steps. |
| `test_a_cancel_naming_no_valid_tracked_job_cancels_nothing` (8 cases) | Missing, empty, a word, upper-case hex, 17 digits, 15 digits and a leading space each give **400**. A well-formed random id gives the `stale` notice. In every case the running job is untouched and no signal is sent. The same body sent again is a `duplicate`, so the nonce was consumed before the target was read. |
| `test_the_manager_cancels_only_the_job_it_is_named` | The manager-level precondition: with nothing tracked, a plain `JobError` (not stale); with B running, A's id, `""` and a random id each raise `StaleJobError` with B untouched; `cancel(B)` cancels B. |
| `test_a_job_replaced_between_the_request_and_the_cancel_is_not_cancelled` | A forced interleaving. The manager's lock is wrapped so that, just before `cancel` takes it, a newer job B is started (taking and releasing the real lock itself). A's form is then posted: the hook fires, B starts, and the answer is still `stale` with B untouched. This is the window a handler-side check followed by an unrestricted cancel would leave (control C3, §4). |

Current-job cancellation, redirects, termination, escalation, reaping, shutdown cleanup and used-nonce replay are covered by the existing tests that still pass in the full run (§5): the cancel and escalation tests in `test_demo_app.py`, the shutdown tests, `test_demo_server_exit.py` (real server process) and `test_resubmitting_a_cancel_cancels_nothing_more_and_starts_nothing`.

### 3.2 Declared changes to existing tests

No existing test function was removed or weakened. `test_demo_app.py` still has 108 test functions. Every change is needed because a cancel must now name its job.

**`tests/unit/test_demo_app.py`:**
- **New helper `cancel_fields(demo, page=None)`.** It reads the job view's Cancel form as a browser has it (token, a fresh nonce and the `job` id) and returns its hidden fields.
- **HTTP cancels** that posted `demo.form()` (token and nonce from a tab) now post `cancel_fields(demo)`:
  - `test_cancel_sends_sigint_to_the_command_and_keeps_its_partial_state`;
  - `test_cancel_returns_to_the_cancelled_jobs_own_tab` (it still adds the opposite `mode` field, which is still ignored);
  - `test_cancelling_a_custom_job_stays_on_its_tab_and_keeps_the_reservation_note`;
  - `test_a_cancelled_job_keeps_a_visible_warning_and_valid_links`;
  - `test_the_more_specific_cancel_message_wins_over_incomplete_evidence`.
- **`test_a_running_job_keeps_progress_and_cancel_on_every_tab`:** it scraped only the nonce from the job view; it now posts that view's whole form through `cancel_fields(demo, job)`.
- **Direct manager calls** `demo.jobs.cancel()` become `demo.jobs.cancel(demo.jobs.job.job_id)` in `test_cancel_escalates_when_the_command_does_not_stop`, `test_the_signal_goes_to_the_command_pid_only` and `test_shutdown_waits_for_a_job_that_is_already_being_cancelled`.

**`tests/unit/test_demo_v1_pages.py`:** `test_resubmitting_a_cancel_cancels_nothing_more_and_starts_nothing` builds its cancel body with `cancel_fields(demo)` instead of the token and a scraped nonce; the import line adds `cancel_fields`. Its assertions are unchanged.

**`tests/integration/test_demo_server_exit.py`:** the `Server.cancel` helper now GETs its job's view, posts that view's own Cancel form, and asserts the form names that job. Its existing 303 assertion is unchanged.

## 4. Controls

`$R` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1d2r2`. `$R/mutate.py $R/mutation` applies one change at a time to a scratch copy of the tree and runs `tests/unit/test_demo_v1_cancel.py`. Results are in `$R/mutations.txt`.

| Control | Result |
| --- | --- |
| Unmutated copy | 13 passed |
| R0: `demo/app.py` and `demo/jobs.py` as reviewed in R1 | 13 failed. Several fail early because the R1 form has no `job` field. |
| R0b: R1 code, with the scratch test tolerating a missing `job` field, `-k successor` | 2 failed: A's unused form is answered with **303 to `/jobs/<B>`**, for both Mock and Describe successors. This is the reviewer's reproduction. |
| C1: the manager ignores the named job | 5 failed: both successor cases, the random-id case, the manager precondition and the interleaving |
| C2: the handler names the tracked job instead of the form's | 3 failed: both successor cases and the random-id case |
| C3: the target is checked **before** the lock (check/use race) | 1 failed: the forced interleaving only |
| C4: the Cancel form omits `job` | 5 failed |
| C5: the target's format is not validated | 5 failed: the malformed cases |
| C6: a bad target hands its nonce back | 7 failed: the 400 cases' duplicate check |

## 5. Validation

**Evidence classes:**
- **Children and providers:** fake child commands (`FakePopen`) and fake providers.
- **Integration:** the demo server on loopback, and the real server process in `test_demo_server_exit.py`. The full suite also includes the existing real host-Icarus and isolated-worker fixture tests.
- **Excluded:** no paid call, no image build or pull, no native browser.

All runs used `env -u ANTHROPIC_API_KEY`; the tests' `make` fixture sets its own sentinel value.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $R/bt-new tests/unit/test_demo_v1_cancel.py` | 13 passed |
| `PATH=/usr/bin:/bin … pytest … --junitxml=$R/focused.xml tests/unit/test_demo_v1_cancel.py tests/unit/test_demo_v1_pages.py tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py tests/unit/test_custom_v2_runs.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **470 passed, 2 skipped** (457 from R1 + 13 new). The skips are the two `test_demo_mock_icarus` cases, labelled "iverilog and/or vvp not found on PATH"; they run in the full suite with host Icarus. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $R/bt-full --junitxml=$R/full.xml tests` | **3190 passed, 0 failed, 0 errors, 0 skipped** (484.6 s; junit agrees). 3190 = 3177 (R1) + 13 new cases. |
| `$R/mutate.py $R/mutation`, plus R0b and the unmutated control | Each control caught (§4) |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json`, before and after | Unchanged (`5d74780c…`) |
| `shasum -a 256` of all 362 files under `runs/`, before and after | Unchanged |
| Hash inventory of 145 source, test, demo, example and contract files | Only the claimed files changed, plus the new test file |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | Empty |
| `git diff --check` and a trailing-whitespace scan of the new files | Clean |

## 6. Files changed

Line counts are against the pre-edit copies in `$R/base/`.

| File | Change | +/− | SHA-256 prefix |
| --- | --- | --- | --- |
| `demo/app.py` | Cancel form carries `job`; `/cancel` validates it and passes it to the manager; `stale` notice; one docstring bullet | +14/−1 | `37397c2174cf` |
| `demo/jobs.py` | `StaleJobError`; `cancel(job_id)` compares the target under the lock | +17/−2 | `5574c685e66f` |
| `tests/unit/test_demo_v1_cancel.py` | New, 198 lines | new | `26942c9a2515` |
| `tests/unit/test_demo_app.py` | §3.2 | +17/−10 | `21c44427eccf` |
| `tests/unit/test_demo_v1_pages.py` | §3.2 | +2/−4 | `0d45b6329988` |
| `tests/integration/test_demo_server_exit.py` | §3.2 | +6/−1 | `58f966d1e4a9` |
| `docs/contracts/demo_v1/README.md` | Status line; §8.2 `/cancel` row; §8.5 refusal list | +3/−2 | — |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | Handoff; status line and row; claim row released and one dated sentence | — | — |

**Unchanged:** `demo/views.py`, `demo/static/app.js`, `demo/static/app.css`, every `src/` file, `tests/integration/test_demo_mock_icarus.py`, trusted fixtures and example files.

## 7. Limitations

- **No native browser evidence.** A real browser's Back and form restoration of an old job view, and a suspended tab, are not observed. The HTTP tests pin what the server does with whatever body such a page sends. V1-E.
- **The target is a form field, not part of the nonce** (§2, design choice). A same-origin page holding the page token can name the current job's id; that is the same as pressing its Cancel button.
- **A stale form gets a notice, not the old job's page.** `/?notice=stale` is on Describe, which links the running job if there is one. The finished job's own result stays reachable from History.
- **The forced interleaving wraps the manager's private lock** in a test. It shows the check is inside the lock against one adversarial ordering; it is not a general proof against all schedules.
- **No paid run.** A stale form against a real paid job was not exercised; the reservation consequence in review R1 remains an inference there and here.
- **Next:**
  1. Codex re-review of V1-D2 (this correction).
  2. V1-E only after that approval.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

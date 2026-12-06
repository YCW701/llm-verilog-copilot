# M3 Demo v1 — Slice V1-E Acceptance Handoff R1

**Date:** December 5, 2026 (America/New_York; scratch runs are stamped December 6 UTC)
**Author:** Claude Code (implementation handoff; not an independent review or approval)
**Addresses:** [V1-D2 review R2](M3_DEMO_V1D2_PAGES_REVIEW_R2.md) §5 (the V1-E task); [M3_DEMO_V1_PLAN](../milestones/M3_DEMO_V1_PLAN.md) §7 acceptance criteria AC1–AC12; [software closeout review R1](M3_SOFTWARE_CLOSEOUT_REVIEW_R1.md) N1 and N2
**Contract:** [demo_v1](../contracts/demo_v1/README.md)
**Status:** acceptance evidence, documentation, and one small fix found by the walkthrough. Codex review pending. No paid call, no commit, no push.

## 1. Summary

- **Browser rehearsal.** The installed Google Chrome 158 (headless) was driven over the DevTools protocol (CDP) against the real demo server, whose child was the real CLI with the test suite's fake provider. It covered:
  - the Describe flow: job page, result, Copy and Download;
  - Back to Describe, browser Back and Forward, and reload;
  - History, opened by name;
  - a rejected result and an 80-character name;
  - a true 390-pixel viewport and the keyboard order;
  - the example's consent;
  - Mock;
  - Cancel of the current job, and a stale Cancel across two tabs;
  - a refused job;
  - the budget figures;
  - a server restart.

  This is **not** a person using a browser (§4.1).
- **One defect found and fixed (V1E-F1, §5).** After a run, browser Back sometimes re-fetched Describe with a fresh nonce, and Chrome then restored the **ticked paid-consent box** into it. Typing a name and pressing Generate started a second (fake) paid run without the box being ticked on that page.
  - **Fix:** `autocomplete="off"` on the two consent boxes.
  - **Evidence:** reproduced before the fix and absent after it, with the same script; one added regression test and one declared assertion change.
- **Old runs (AC9).** All 17 inspectable stored runs under `runs/` inspect complete, including the nine runs recorded under the US$25 policy (§6).
- **Regressions (AC10):**
  - full suite with host Icarus: **3191 passed, 0 skipped**;
  - full suite without host Icarus (`PATH=/usr/bin:/bin`): **3094 passed, 97 skipped**; every skip names missing `iverilog`/`vvp`. Docker remained reachable through its fixed Docker Desktop path, so the worker tests ran (§7).
- **Documentation:**
  - `README.md`, `demo/README.md` and the runbook now describe the three-tab page;
  - **closeout N1** is applied in the runbook;
  - the **closeout N2** correction is §9 of this handoff;
  - the contract and DECISIONS LD-D7 each gain one appended status line.

## 2. Acceptance and issue tracking

Evidence classes:

- **H:** HTTP tests with fake children;
- **C:** headless Chrome over CDP with the real server, a real CLI child and a fake provider;
- **F:** full regression;
- **I:** read-only inspection;
- **D:** documentation.

None is a real API call.

| Item | Claimed status | Evidence |
| --- | --- | --- |
| **AC1** three tabs; legacy URLs; no GET starts | Met | C: tabs `Describe*`, `Mock`, `History`; `?mode=live` opens the example; GETs and reloads never launched a child (launch log). H: the D2 suite. |
| **AC2** Name + Description starts a valid request; Advanced optional and folded; constraints validated | Met (fake provider) | C §4.2 steps 3–4; H. Advanced empty → model-selected ports, module `counter4` from the Name. |
| **AC3** one count and one generation; inferred interface labelled; nothing presented as verified | Met for the page (fake provider) | C: "GENERATED — NOT VERIFIED", "Ports chosen by the model (read from the generated code; not a user-approved interface …)"; a mismatching name gives "NO USABLE CANDIDATE". Call counts are V1-C2's tested service behaviour, not re-measured here. |
| **AC4** progress and result pages; Copy/Download; Back; useful no-run, refused, interrupted and incomplete pages | Met | C §4.2–§4.3: Copy (clipboard identical to the stored `candidate.v`), Download (SHA-256 identical), refused (exit 2) and cancelled job pages, View result only where a run exists. |
| **AC5** Back/refresh/double submit/history start nothing; locking, Cancel, consent, nonces | Met after V1E-F1's fix | C §4.4: every Back, Forward, reload and resubmission counted (§4.1); one consent defect found and fixed (§5); stale Cancel across two tabs refused (§4.3). |
| **AC6** verified example reachable without a fourth tab; no edited example | Met | C: example inside Describe, unticked submit blocked by the browser. H: Describe fields refused on `example`/`live`. The example was **not run** (it would launch the Docker worker). |
| **AC7** readable History names, repeats, legacy and incomplete records; IDs secondary; names survive restart | Met | C: 20 rows by name (§4.3); identical before and after restart. Legacy fallbacks from copies of the real runs. No custom-v1 run was available to copy; its fallback is covered by H only. |
| **AC8** US$20 budget, boundaries, refusals with zero provider calls | Met (V1-B, unchanged) | H/F: V1-B's tests pass in the full suite. C: a fresh scratch ledger shows US$20.00 total and US$5.00 per session; after the fake runs, exact sub-cent figures (US$19.994904). Exhaustion was not rebuilt by hand. |
| **AC9** US$25-policy records still inspect; cannot authorize new spending | Met (inspection) | I §6: all nine US$25-policy live runs complete. Enforcement: V1-B's tests (F). |
| **AC10** full suites with and without host Icarus | Met | F §7. |
| **AC11** fake-provider **native** browser flow, focus, feedback, mobile reflow | **Partly met: scripted headless Chrome, not person-operated** | C §4. A person-operated pass remains open (§10). |
| **AC12** README/demo/runbook/contract status; two closeout clarifications; handoff; restart | Met (D) | §8; N1 in the runbook; N2 in §9; restart rehearsed (§4.3). |
| **M3-V1D2 R2 §5** native Back/restoration, stale tabs, cancel, focus, long labels, phone width, Copy/Download, History, no-repeat, budget/consent, restart | Observed in class C; **not closed by this handoff** | §4. Codex decides whether class C closes any of them. |
| **M3-V1A-R1-N2** native portion (browser Back) | Observed in class C | §4.4: what Chrome did on Back and Forward, with request counts. |
| **M3-CLOSEOUT-R1-N1** runbook generalizations | **Fixed (claimed)** | [LIVE_DEMO.md](../demo/LIVE_DEMO.md) §1 (outcome rule by kind), §2 (single-Mac Docker/image rule scoped to the verified example; Describe measures no profile; no other OS tested), §3 and §5. |
| **M3-CLOSEOUT-R1-N2** AC2 wording | **Correction note (claimed)** | §9. The historical handoff is unchanged. |
| V1A-P11 optional pre-fill | Not implemented (unchanged) | demo README Limitations. |

## 3. Walkthrough setup

`$E` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1e`. Everything below ran in scratch; nothing was written under `runs/` or to the real ledger.

- **Server.** `$E/rehearsal/serve.py` starts the real `demo.app` (`DemoApp`, `JobManager`, `make_server`, `stop_server`) on port 8791, with:
  - scratch runs, work and ledger folders;
  - `live_session="rehearsal-v1e"`;
  - a dummy `ANTHROPIC_API_KEY` value set inside that process only, so that paid runs are offered.
- **Fake child.** `python=` points at `$E/rehearsal/fake-python`, which runs `$E/rehearsal/fakechild.py`. That script:
  - runs the real CLI (`verilog_copilot.cli.main`) with `cli._live_provider` replaced by the suite's `FakeProvider(text=COUNTER)`, a `counter4` module;
  - blocks any import of the real SDK (`sys.modules["anthropic"] = None`);
  - logs every launch to `launches.log`;
  - with a `refuse-next` flag, prints a closed-gate refusal and exits 2;
  - with a `slow-next` flag, sleeps first, so that running pages can be observed.

  Both scripts are reproduced in §11.
- **Legacy runs.** History started with **copies** (`cp -Rp`) of:
  - the five `runs/demo` runs (three real US$25 live runs and two mocks);
  - `runs/live/demo-2026-12-03-run-1` and `-run-2`;
  - `runs/m3-repair-cycle`.
- **Chrome.** `$E/cdp.js` launches `/Applications/Google Chrome.app` with:
  - `--headless=new` and a scratch `--user-data-dir`;
  - no extensions, background networking, component updates or sync;
  - `--host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"`, so that no other host resolves.

  It drives the browser with Node 24's built-in WebSocket. Clicks are real mouse events at element centres; keys are real key events. Back and Forward are the browser's own history navigation (`Page.navigateToHistoryEntry`). Phone width is `Emulation.setDeviceMetricsOverride` at 390×844, mobile.
- **Scripts:** `$E/walk1.js`, `$E/walk2.js` and `$E/walk3a.js`. Observations are in `$E/walk1.json`, `$E/walk2.json`, `$E/walk3a-unpatched.json`, `$E/walk3a-scratch-patched.json` and `$E/walk3a-repo-fixed.json`; screenshots are in `$E/shots/`.
- **No-repeat counting.** After each step, the scripts record four counts:
  - **launches:** child launches, from `launches.log`;
  - **runs:** run folders;
  - **ledger:** scratch ledger entries;
  - **posts:** the server's own `POST` log lines (it logs method, path and status, never bodies).

  They also record Chrome's document requests, `pageshow.persisted` (a back/forward-cache restore), and Chrome's reasons for not using that cache.
- **Commands:**

  ```sh
  cd $E/rehearsal && env -u ANTHROPIC_API_KEY .venv/bin/python -u serve.py $E/rehearsal 8791   # (repository .venv)
  cd $E && env -u ANTHROPIC_API_KEY node walk1.js; env -u ANTHROPIC_API_KEY node walk2.js; env -u ANTHROPIC_API_KEY node walk3a.js
  ```

## 4. Walkthrough observations

### 4.1 What this evidence is and is not

**Class C is the real Chrome engine.** It shows real form validation, back/forward cache, form-state restoration, clipboard, downloads and focus styles, driven by a script.

**It is not:**

- a person using a visible browser;
- screen-reader output;
- a physical phone;
- the Safari or Firefox engine.

All "model" output came from the fake provider. Because that fake was injected into the real `live-generate` command, the scratch results say "Real Claude Messages API reply for a described circuit". **These scratch runs must never be presented as real**; they stay in scratch.

### 4.2 Describe flow (walk1)

| Step | Observed |
| --- | --- |
| 1. Default page | Tabs `Describe*`, `Mock`, `History`; title "Describe · Verilog Copilot demo"; "Remaining budget: US$5.00 this session, US$20.00 in total." (fresh scratch ledger). Launches 0. |
| 2. Keyboard (Tab ×16 from the top) | Skip link → logo → Describe → Mock → History → Name → Description → "Advanced options (optional)" → consent box → Generate → "Settings, budget and what is stored" → "Try the verified adder example" → "How a run works …" → (body) → wraps. Every stop: `:focus-visible` true, a 3 px solid outline. |
| 3a. Generate, box unticked | Chrome's own required check: "Please check this box if you want to proceed."; **no request** sent. |
| 3b. Ticked, clock `clk` with no ports | `POST /jobs` → **422**; the notice "The form has problems …"; the clock error beside its field; Name and Description kept; **box unticked**; Advanced open; fresh nonce. Launches 0. |
| 3c. Browser Back from the 422 | Restored from the back/forward cache (no request): the filled form, **box ticked**, holding the **already consumed** nonce. |
| 3d. Forward to the 422 entry | Chrome's "Confirm Form Resubmission" page (`ERR_CACHE_MISS`); the server's POST count is unchanged. |
| 4. Name `counter4`, Description, tick, Generate | `POST /jobs` → 303 `/jobs/<id>` (title "Job: counter4", "Custom · Live Claude Running, 0 s") → the page's poller reloads → 303 → `/runs/custom-…` "GENERATED — NOT VERIFIED". Launches 1, runs +1, ledger +1. |
| 5. Copy code; Download | "Copied"; the clipboard text is **byte-identical** to the stored `candidate.v`. Download `custom-…-attempt0-candidate.v`: **SHA-256 identical** to the stored file. |
| 6. Back to Describe (link) | `GET /`: empty Name and Description, **box unticked**, a **new** nonce, Advanced closed. |
| 7. Browser Back ×3 | (1) the result, restored from the cache, no request. (2) The submitted Describe page, restored from the cache: filled, **ticked**, consumed nonce. (3) The POST entry: "Confirm Form Resubmission"; POST count unchanged. A reload of the result: GET only. Launches still 1. |

### 4.3 Other paths (walk2)

| Step | Observed |
| --- | --- |
| A. Resubmitting a cache-restored page | 1st attempt: Chrome **re-fetched** `/` (reasons `MainResourceHasCacheControlNoStore`, …) and restored the Description and a **ticked** box into it: **V1E-F1**, §5. 2nd attempt: restored from the cache (filled, ticked, consumed nonce); Generate → `/?notice=duplicate` "That form was already submitted or has expired, so nothing new was started. …". Launches unchanged; posts +1. |
| B. History | 12 rows by name, newest first, each with UTC time to the second, kind and outcome; repeated "counter4" rows differ by time. The first row opens its result. **390 px:** document width 390 = viewport. |
| C. Name "Traffic light" (derived module ≠ the fake reply's `counter4`) | "NO USABLE CANDIDATE … The generated code does not declare the required module, or declares a port twice." |
| D. 80-character name, module `counter4` under Advanced, held 8 s | Job page titled with the full name; the Cancel form names its job; "The job keeps running; return here from Describe."; **390 px:** the document is 390 wide and the name wraps (screenshot viewed). Result at 390 px: 390, name wraps (screenshot viewed); the ports table scrolls sideways inside its own scroll container. Describe at 390 px: 390. |
| E. `?mode=live`; example submitted unticked | The example section opens; Chrome's required check blocks the submit; no request. |
| F. Mock, `syntax-error-then-correct` | Job page → result "PASS · Offline mock · Verified pass by the trusted adder4 checker." (host Icarus). |
| G. Mock `timeout-not-repaired`, **Cancel job** on its page | `POST /cancel` → 303 to the same job page; exit 130 "interrupted by SIGINT"; then "The job was cancelled; its partial evidence is kept. SIGINT sent to the command" and **View result** → `/runs/mock-…`. 390 px: 390. |
| H. **Stale Cancel across two tabs** | Tab 1 holds job A's page (with its Cancel form) and is **frozen** (`Page.setWebLifecycleState`, so its poller cannot reload it). A ends; tab 2 starts Mock job B. Tab 1 is unfrozen and its Cancel pressed at once: `/?notice=stale` "That job is no longer running, so nothing was cancelled. A newer job, if any, keeps running."; **B still `running` with no cancel steps**; launches unchanged. B's own form then cancels B (exit 130). |
| I. Refused paid job (`refuse-next`) | Job page: "The command refused the run (exit status 2). Exit 2 alone does not show whether a spend reservation was written: …", the command's message, **no View result**. Describe then shows "The last job needs attention. … View job". |
| J. Budget after the fake runs | "Remaining budget: US$4.994904 this session, US$19.994904 in total."; Committed US$0.005096; Open reservations 0 (scratch ledger, fake usage). |
| Restart | `kill -INT` → the server printed "stopped."; restarted on the same scratch folders, now running the fixed `app.py`. The old job page `/jobs/8c5b0cf5365b93ff` → **404** "This job is not tracked by this server (it may have been replaced, or the server restarted). Saved runs are in History."; the 20 History names are **identical** before and after; the budget line is identical (US$4.993448 this session, US$19.993448 in total; it changed from J because of later fake runs); `/api/status` `{"job": null}`. |

The 390-pixel measurements list only the 2-pixel `details > summary` overflow already reported in V1-D1 R2, plus its containing forms.

### 4.4 Back, Forward and restoration: what Chrome did

All responses are `no-store`. Chrome 158 nevertheless used its back/forward cache for some of these pages and not for others:

- **Restored from the cache** (no request): the page comes back exactly as left, including a ticked box and the consumed nonce. Pressing its button is refused as a duplicate (step A), so nothing starts. This is safe, but it shows a ticked box.
- **Re-fetched** (`GET`, fresh nonce): Chrome then applies its saved form state. Before the fix, that re-ticked the consent box (V1E-F1). The Name field, which already had `autocomplete="off"`, and hidden fields were not restored.
- **POST entries** (Back or Forward onto a submitted form): Chrome's "Confirm Form Resubmission" page. Nothing was re-sent in any of these.

Which of the first two happens is Chrome's choice and varied between identical runs.

## 5. Finding V1E-F1 and its fix

**Defect.** Plan §2 requires a return to Describe "with a fresh nonce and unchecked paid confirmation". When browser Back re-fetches the submitted Describe page, Chrome restores the ticked consent box into the freshly served form. One click on Generate then starts a new paid run without consent being given on that page.

**Reproduction** (`walk3a.js`): Generate (Name, Description, tick) → result → browser Back. If the page was re-fetched, type a name only and press Generate.

| Server | After Back | One click on Generate |
| --- | --- | --- |
| Scratch copy of the **pre-fix** `app.py` (port 8792) | box **ticked**, fresh nonce, Description restored, Name empty | **a second job started**: launches 3→4, ledger 3→4 (`walk3a-unpatched.json`) |
| Scratch copy with the fix | box unticked | blocked by Chrome: "Please check this box …"; no request (`walk3a-scratch-patched.json`) |
| **Repository code after the fix** (port 8791, after restart) | box unticked | blocked; launches 14→14, posts unchanged (`walk3a-repo-fixed.json`) |

The same reproduction was first seen in walk2 step A, before the fix.

**Fix** (`demo/app.py`, +4/−2):

- `autocomplete="off"` on the Describe consent box and on the verified example's consent box;
- one comment above them.

The Description's restoration was left as it is: it is the user's own text, it is re-validated on submit, and it grants nothing.

**Tests:**

- **Added** `test_every_paid_consent_box_opts_out_of_browser_form_restoration` (`tests/unit/test_demo_v1_pages.py`). It covers Describe, `?mode=live`, the confirm-notice page and a 422 re-render: each has exactly two consent boxes, both with `autocomplete="off"`.
  - **Control:** with the attribute removed from the example box only, in a scratch copy, it fails (1 failed); restored, it passes.
  - The browser behaviour itself is class C evidence only.
- **Declared change:** in `tests/unit/test_demo_app.py`, `test_the_custom_form_has_labelled_fields_and_the_paid_confirmation` pinned the exact substring `name="confirm" value="yes" required`. It now pins the same substring with `autocomplete="off"` before `required`. Nothing else in that test changed.

**Scope.** The ROADMAP claim was extended for exactly these three edits before they were made.

## 6. Old-run inspection (AC9)

`$E/inspect_all.py` ran the reviewed inspectors **read-only** over every run root under `runs/`:

- `inspect_live_run` for `runs/demo/live-*`, `runs/live/*` and `runs/preflight/*`;
- `inspect_repair_run` for `runs/demo/mock-*` and `runs/m3-repair-*`;
- `inspect_run` for `runs/m2-*`.

Output is in `$E/inspect_all.txt`.

| Family | Runs | Complete |
| --- | --- | --- |
| Live, recorded under the US$25 policy (3 demo, 2 `live/`, 4 preflight) | 9 | 9 |
| Offline repair (2 demo mocks, 4 M3) | 6 | 6 |
| M2 generation | 2 | 2 |
| M1 verification (`adder4-correct*`) | 6 | not inspected: no inspector exists for this family; hash-checked only |

All 17 inspected runs are complete, with no problems. Verdict values were not extracted (the script's attribute read returned nothing), so none is claimed here. The 362 files under `runs/` are byte-identical before and after this slice (§7).

## 7. Validation

All runs used `env -u ANTHROPIC_API_KEY`; the tests' fixtures set their own sentinel value.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $E/bt-full --junitxml=$E/full.xml tests` (host Icarus and Docker available) | **3191 passed, 0 failed, 0 errors, 0 skipped** (536.6 s; junit agrees). 3191 = 3190 (V1-D2 R2 handoff) + 1 added test. |
| The same with `PATH=/usr/bin:/bin` (no host Icarus on `PATH`) and `--junitxml=$E/noicarus.xml` | **3094 passed, 97 skipped, 0 failed, 0 errors** (426.1 s; junit 3191 tests, 97 skipped). All 97 skips: "iverilog and/or vvp not found on PATH". Docker was **not** absent: the isolation code also tries the fixed Docker Desktop CLI path ([isolation.py:105](../../src/verilog_copilot/tools/isolation.py#L105)), so the worker tests ran; a run with no Docker at all was not performed. |
| The demo test command exactly as documented in [LIVE_DEMO.md](../demo/LIVE_DEMO.md) §3 and [demo/README.md](../../demo/README.md) Tests (six files; host Icarus present) | **397 passed**, 0 skipped (230.0 s) |
| `pytest … tests/unit/test_demo_v1_pages.py -k consent_box` in a scratch copy with the example box's attribute removed, then restored | 1 failed, then 1 passed |
| `$E/inspect_all.py` | 17 of 17 inspected runs complete (§6) |
| Walkthrough scripts (§3) | §4–§5 |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json`, before and after | `OK`: unchanged |
| `shasum -a 256` of all 362 files under `runs/`, before and after | identical: 362 files |
| Hash inventory of 405 source, test, demo, docs and example files | only the 10 claimed existing files differ (`README.md`, `demo/README.md`, `demo/app.py`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/contracts/demo_v1/README.md`, `docs/demo/LIVE_DEMO.md`, `docs/reviews/README.md`, `tests/unit/test_demo_app.py`, `tests/unit/test_demo_v1_pages.py`), plus this new handoff. New files were checked separately with `find . -newer $E/before.sha` (excluding `.git` and `.venv`): only those files, this handoff, and regenerated git-ignored bytecode in the pre-existing `demo/__pycache__/` (`app`, `jobs`). `HEAD` still `5d02350`. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet`; leftover servers on ports 8791–8793 and CDP Chrome processes | no isolated-worker containers; ports 8791–8793 free; no CDP Chrome. An idle scratch `demo.app` on 8793 (empty scratch runs and ledger folders, one `GET /` in its log) was found still running; it did not stop on SIGINT within 10 s and stopped on SIGTERM. |
| `git diff --check`; `git diff --no-index --check /dev/null` on this new handoff | no whitespace errors reported |

## 8. Documentation changes

- **[docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md)** (runbook):
  - status;
  - §1, mode table and outcome rule **by kind** (N1);
  - §2, the single-Mac Docker/image rule scoped to the verified example; Describe is generate-only, measures no profile and is untested on other systems (N1);
  - §3, checks marked "verified example only" or "paid runs only"; the demo test command; the no-spend check unchanged and marked as not re-run;
  - §4, the offline rehearsal for the three tabs, with job pages, Back/Forward behaviour, stale Cancel and restart;
  - §5, paid steps for both paid kinds;
  - §8, troubleshooting for the new notices.
- **[demo/README.md](../../demo/README.md)**:
  - three tabs, the Describe form and its limits, the job and result pages, named History, and budget display;
  - new safety properties: one-time code, consent restoration, Cancel naming its job;
  - test command;
  - limitations: no real Describe run; class C browser evidence; no pre-fill; History names to the second; the screenshots show the pre-v1 page.
- **[README.md](../../README.md):** the demo row, the demo section and the suite line.
- **[contract demo_v1](../contracts/demo_v1/README.md):** one appended V1-E status line.
- **[DECISIONS LD-D7](../DECISIONS.md#ld-d7--demo-v1-workflow-and-us20-local-development-ceiling-december-5-2026):** one appended dated status bullet. No proposal is adopted.

## 9. Correction note for closeout review R1 N2

[Software closeout handoff R1](M3_SOFTWARE_CLOSEOUT_HANDOFF_R1.md), LD-AC2 row (line 62), "Remaining limits", says: "Real model identity, refusal and usage formats are seen only in the single real run (AC11)." That overstates the real evidence. Read it as:

> **Real model identity and one successful usage/response shape have one sample** (the December 4, 2026 run, which ended normally with `end_turn`, a verified pass and zero repairs; [live-run review R2](M3L6_LIVE_RUN_REVIEW_R2.md)). **Refusal and error handling remain controlled-test evidence** (the adapter's mocked-transport tests). An earlier authentication failure is not a model refusal.

The historical handoff is not edited. No money was spent, or will be, to provoke a refusal.

## 10. Still open: a person-operated pass

For Codex or the user, on the demo machine, with no API key and no cost. Save §11's two scripts and the `fake-python` wrapper into a new empty folder `F`, then:

```sh
cd /Users/ycw/Desktop/Capstone
env -u ANTHROPIC_API_KEY .venv/bin/python F/serve.py F 8791
```

Open <http://127.0.0.1:8791/>. A Name of `counter4`, or the Advanced module name `counter4`, gives a generated result; other names give "No usable candidate". `touch F/refuse-next` makes the next paid job a refusal; `echo 8 > F/slow-next` holds the next job for 8 seconds.

**Checklist:**

1. With a visible browser (Chrome and Safari): Describe → Generate → result → Copy code (paste it somewhere) → Download → Back to Describe (empty, unticked) → browser Back twice. Note whether the box comes back ticked. If it is ticked, press Generate: it must say "already submitted".
2. Keyboard only: Tab through Describe, open Advanced with Enter or Space, tick with Space, Generate.
3. A real phone (or the browser's device mode at 390 px): Describe, a long name's job page and result, History.
4. Two tabs: leave a job page open, let it finish, start another job in a second tab, press Cancel in the first: expect "That job is no longer running …".
5. Ctrl-C the server, start it again: History keeps the names; an old job page gives the "not tracked" page.

## 11. Rehearsal scripts (scratch; reproduced for durability)

`fake-python` (make it executable; replace `F`):

```sh
#!/bin/sh
exec /Users/ycw/Desktop/Capstone/.venv/bin/python F/fakechild.py "$@"
```

`fakechild.py`:

```python
"""Scratch (V1-E rehearsal): stands in for `python -m verilog_copilot ...` in the demo's child.
Runs the real CLI with the provider replaced by the test suite's FakeProvider (no SDK, no network).
Every launch is appended to launches.log. If the file `refuse-next` exists, it is removed and this
launch instead prints the closed-gate refusal and exits 2 (a refused paid run, nothing reserved).
If the file slow-next exists, it is removed and this launch first sleeps for the seconds it holds."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/Users/ycw/Desktop/Capstone"
sys.modules["anthropic"] = None  # any accidental import of the real SDK fails here instead of sending anything
assert sys.argv[1:3] == ["-m", "verilog_copilot"], sys.argv
with open(os.path.join(HERE, "launches.log"), "a") as log:
    log.write(f"{time.strftime('%H:%M:%S')} {sys.argv[3]}\n")
flag = os.path.join(HERE, "refuse-next")
if os.path.exists(flag):
    os.remove(flag)
    print("error: the isolated execution gate is closed on this host (rehearsal refusal)", file=sys.stderr)
    sys.exit(2)
slow = os.path.join(HERE, "slow-next")
if os.path.exists(slow):  # rehearsal only: hold this launch for the given seconds so its running view can be seen
    seconds = float(open(slow).read().strip() or "8")
    os.remove(slow)
    time.sleep(seconds)
sys.path[:0] = [f"{REPO}/src", f"{REPO}/tests/unit"]
from verilog_copilot import cli
from test_live_service import COUNTER, FakeProvider
cli._live_provider = lambda limits: FakeProvider(text=COUNTER)
sys.exit(cli.main(sys.argv[3:]))
```

`serve.py`:

```python
"""Scratch (V1-E): serve the real demo with the FAKE child for a browser walkthrough (no paid call, no network).
Usage: env -u ANTHROPIC_API_KEY /Users/ycw/Desktop/Capstone/.venv/bin/python serve.py <scratch-dir> [port]
Ctrl-C (or SIGINT) stops it through the demo's own stop_server."""
import os, sys
from pathlib import Path
R = Path(sys.argv[1]); PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8791
REPO = Path("/Users/ycw/Desktop/Capstone")
sys.path[:0] = [str(REPO), str(REPO / "src")]
os.environ["ANTHROPIC_API_KEY"] = "dummy-rehearsal-value"  # only so live_unavailable() passes; the fake child never sends it
from demo import app as A, jobs as J
for d in ("browser-runs", "browser-work", "browser-ledger"):
    (R / d).mkdir(exist_ok=True)
jobs = J.JobManager(R / "browser-runs", R / "browser-work", repo_root=REPO, ledger_dir=R / "browser-ledger",
                    live_session="rehearsal-v1e", python=str(R / "fake-python"))
app = A.DemoApp(R / "browser-runs", jobs, PORT, R / "browser-ledger")
server = A.make_server(app)
print(f"FAKE-CHILD demo (no API call): http://127.0.0.1:{app.port}/", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
raise SystemExit(A.stop_server(server, jobs))
```

The dummy key value exists only inside that server process and its fake child. It is not a credential, and the fake child blocks the SDK.

## 12. Files changed

Line counts are against the pre-edit copies in `$E/base/`.

| File | Change | +/− | SHA-256 prefix |
| --- | --- | --- | --- |
| `demo/app.py` | `autocomplete="off"` on the two consent boxes; one comment (V1E-F1) | +4/−2 | `8d1f028b4224` |
| `tests/unit/test_demo_v1_pages.py` | One added test (§5) | +18/−0 | `96fc740b3a7d` |
| `tests/unit/test_demo_app.py` | One declared assertion change (§5) | +2/−1 | `a7d5fdd0a665` |
| `docs/demo/LIVE_DEMO.md` | §8 | +77/−61 | — |
| `demo/README.md` | §8 | +60/−64 | — |
| `README.md` | Demo row, demo section, suite line | +3/−3 | — |
| `docs/contracts/demo_v1/README.md` | One status line | +1/−0 | — |
| `docs/DECISIONS.md` | One LD-D7 bullet | +1/−0 | — |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | Handoff; status line and row; claim row (extended once, §5) released, and one dated sentence | — | — |

**Unchanged:** `demo/jobs.py`, `demo/views.py`, `demo/static/*`, every `src/` file, every other test, trusted fixtures and example files.

## 13. Limitations

- **No person-operated browser, Safari or Firefox, screen reader or physical phone.** Class C is scripted Chrome (§4.1); §10 lists what remains.
- **No real API call.** Every Describe result here came from the fake provider; the scratch runs claim to be real Claude replies and must never be shown as such.
- **The verified example was not run** (it would start the Docker worker). Its consent and refusal paths were checked.
- **The no-spend check (runbook §3) was not re-run.**
- **The class C driver and observations exist only in session scratch** (`cdp.js`, `common.js`, `walk*.js`, the `walk*.json` files, `inspect_all.*`, screenshots). Only the launch scripts are reproduced in §11; a reviewer wanting to re-run class C must copy the scratch folder before it is cleared.
- **AC8's lowered-cap exhaustion** is covered by V1-B's tests only, not rebuilt in a browser.
- **Minor observations, not changed:**
  - the Mock and History tabs keep the older heading "Generate and verify Verilog", accurate for Mock and generic for History;
  - after Back, Chrome may restore the Description text into a fresh Describe form; it grants nothing and is re-validated.
- **Next:**
  1. Codex review of V1-E.
  2. A person-operated pass (§10).
  3. Any paid rehearsal only under a separate, budgeted assignment.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

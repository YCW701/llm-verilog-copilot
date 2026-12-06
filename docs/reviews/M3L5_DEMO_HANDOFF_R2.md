# M3 Live Demo L5 Handoff R2: Corrections for Reviews R1 and R2

**Date:** December 2, 2026
**Addresses:**
- [M3L5_DEMO_REVIEW_R1](M3L5_DEMO_REVIEW_R1.md) (CHANGES REQUIRED): Important M3L5-R1-I1 and M3L5-R1-I2, and Minor M3L5-R1-N1.
- [M3L5_DEMO_REVIEW_R2](M3L5_DEMO_REVIEW_R2.md) (CHANGES REQUIRED), which found all three unresolved after the evidence-only addendum.

**Earlier handoffs:** [R1](M3L5_DEMO_HANDOFF_R1.md) and the Docker-evidence addendum [R1B](M3L5_DEMO_HANDOFF_R1B.md). R1B called the R1 review "pending". That was stale when Codex read it, because R1 had already been issued (review R2 §3). Both handoffs are unchanged.

**Implementer:** Claude Code
**Status:** corrections implemented and tested by Claude Code. Codex re-review (`M3L5_DEMO_REVIEW_R3.md`) is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call, no real model output and no live run through the page.
- No install, build, image pull, commit or push.
- No change to `src/`, `pyproject.toml`, `demo/views.py`, the static assets, fixtures, contracts, the plan, or any reviewed module or other test.
- L6 not started.

## 1. Corrections

### M3L5-R1-I1 — browser form submission refused

**Cause.** The page sent `Referrer-Policy: no-referrer`. Under that policy, browsers send `Origin: null` with a page's own form POSTs (Fetch standard, "append a request Origin header"). The server rightly refuses `Origin: null`. All 46 earlier tests passed because the test helper always sent a literal accepted origin.

**Reproduced in a real browser before the fix.** Headless Google Chrome 158.0.8127.89 was driven through the DevTools protocol against the actual `python -m demo.app` server, run from the repository before any edit in this round (the R1 code). The **Start offline mock run** click sent:
- `Origin: null`
- `Sec-Fetch-Site: same-origin`
- no `Referer`

The server answered 403 "Cross-origin requests are refused." and no run was created. This matches Codex's Safari capture (log `$S/r2/before/walk.log`).

**Fix** ([demo/app.py:79](../../demo/app.py#L79)). Every response now carries `Referrer-Policy: same-origin`, so the browser sends the page's real origin on the server's own requests and nothing to other sites.
- **Unchanged:** the origin check, `Sec-Fetch-Site`, page token, one-time nonce and Host checks. `Origin: null` is still refused, and the module docstring now says so and explains why `no-referrer` must not return.

### M3L5-R1-I2 — server exit skipped a job that was already being cancelled

**Cause.** `shutdown()` called `cancel()`, which raises for any job not in `running`, so a job already `cancelling` was abandoned. The escalation and reaper threads are daemon threads, so they died with the server.

**Fix** ([demo/jobs.py:233](../../demo/jobs.py#L233), [demo/app.py:610](../../demo/app.py#L610)).
- **Shared cancellation.** `cancel()` and `shutdown()` share one sequence, `_begin_cancel` (SIGINT now, then SIGTERM and SIGKILL after grace periods, PID only).
- **What `shutdown()` does:**
  1. Marks the manager closing, so no new job can start. This covers a request still in flight when the server stops.
  2. Returns at once if there is no job or it has finished.
  3. Cancels a running job; a job already cancelling keeps its existing escalation, with no second SIGINT.
  4. Waits for the command for at most two grace periods plus `SHUTDOWN_MARGIN_S` (5 s). If the command is somehow still alive (for example the escalation thread was lost), it sends SIGKILL itself and waits one more margin.
  5. Returns `True` only when the command has exited.
- **New `stop_server()`** runs when Ctrl-C, SIGTERM or SIGHUP stops `serve_forever` (SIGHUP is newly handled).
  - It says what it is waiting for and for how long.
  - It ignores further interrupts during the wait, printing "still stopping", because cutting the wait short would abandon the command and its cleanup.
  - If the command cannot be confirmed stopped, it names the pid, points at labelled worker containers and exits with status 1.
- **Unchanged:** PID-only signalling, the 45 s grace, the CLI's own cleanup and the ledger.

### M3L5-R1-N1 — cleanup wording

**Fix.** [demo/README.md](../../demo/README.md) (the *Cancel* section) no longer says only SIGKILL can leave a worker. It now says:
- The CLI's interrupt handling *tries* to remove its worker within a bounded allowance. That cleanup can fail if Docker is unavailable or stops responding, and SIGKILL skips it.
- After a cancelled, failed or forced live run, check before the next run with `docker ps --all --filter label=verilog-copilot.isolated-worker`. That is the same label query the isolated backend uses (`tools/isolation.py`, `leftover_containers`). Remove only the containers it lists, and only after the job has stopped.
- An interrupted live reservation stays open and counts in full until it is resolved (DECISIONS LD-D4). No resolution command is invented.

The README also now documents server exit and the referrer policy. Handoff R1 §6 repeated the old "only SIGKILL" claim; that handoff is immutable, and this section supersedes it.

## 2. Changed files

| File | Change | Lines | SHA-256 (R1 → R2) |
| --- | --- | --- | --- |
| `demo/app.py` | Referrer policy; docstring; SIGHUP; `stop_server()` | 637 | `a2a73ce2…` → `d7f48b02e833ccc2642dd7fc2ed7c96e3a3339d95400995f62fb285467c02c76` |
| `demo/jobs.py` | `_begin_cancel`; closing flag; bounded `shutdown() -> bool`; `SHUTDOWN_MARGIN_S` | 298 | `c8cef2cf…` → `ac3236f883d9703f736bf38360e79437283d2022a07ed69a36cff87574f44a04` |
| `demo/README.md` | N1 wording; stopping the server; referrer policy | 92 | `e95c82fd…` → `ab86d2d106618c504bef371f351158f20c67cca2157e47e9a50ab2f70c9a2cbd` |
| `tests/unit/test_demo_app.py` | 9 tests appended (below); the existing tests are unchanged | 638 | `3860bf1d…` → `72a46cf5944b2be173ae99b22ac6ad01932fbe649fc4f00a89d4bd68fbf93f9d` |
| `tests/integration/test_demo_server_exit.py` | New: the real server process (below) | 202 | new: `b7d113d07a867f8a9fc09baccdd13847479de7d7a4edd948cf5336746ce0d463` |
| `docs/DECISIONS.md` | One dated LD-P26 revision note at the end of the L5 sub-block | — | — |
| `docs/reviews/M3L5_DEMO_HANDOFF_R2.md` | New (this file) | — | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — | — |

**Unchanged from R1, by hash:**
- `demo/views.py` `57805319…`
- `demo/static/app.css` `fc5d8e27…`
- `demo/static/app.js` `56d7268e…`
- `demo/__init__.py` `40957fdd…`
- `tests/integration/test_demo_mock_icarus.py` `1e72d24a…`

Nothing under `src/` changed.

**New unit tests** (`test_demo_app.py`, 9 cases). The lifecycle children install their signal handlers and only then write a ready marker, so no signal can arrive early.

| Test | Covers |
| --- | --- |
| `test_the_referrer_policy_keeps_the_real_origin_on_the_pages_own_form_posts` | I1: the policy on every response type; a browser-shaped POST (real Origin, `Sec-Fetch-Site`, `Referer`) gives 303 and one job |
| `test_the_null_origin_a_no_referrer_page_produced_is_still_refused` | I1 negative: the exact header pair captured in R1 gives 403 and no job |
| `test_shutdown_with_no_job_returns_and_no_job_can_start_afterwards` | idle; a POST still in flight after shutdown starts nothing |
| `test_shutdown_stops_a_running_job_and_waits_for_its_command` [obeys-sigint, needs-sigkill] | running; full escalation; bounded time |
| `test_shutdown_waits_for_a_job_that_is_already_being_cancelled` | I2: Codex's interleaving; exactly one SIGINT |
| `test_shutdown_after_the_job_finished_sends_nothing` | finished; no signal |
| `test_shutdown_kills_the_command_itself_if_the_escalation_was_lost` | the fallback SIGKILL |
| `test_shutdown_reports_a_command_it_could_not_confirm_stopped` | returns `False` and the child is still alive; the test kills it |

**New process tests** (`tests/integration/test_demo_server_exit.py`, 6 cases).
- **Setup.** The real `demo.app.main` runs in its own process, through a wrapper that changes only the grace period (0.5 s) and the command started (a Python script that writes its pid and a ready marker, then sleeps). Requests, Cancel, the signal handlers and `stop_server` are the shipped code. The server is started with the same `demo/` that the pytest run imports.
- **Cases:**
  - Cancel, then stop the server with SIGTERM, Ctrl-C (SIGINT) or SIGHUP before the grace expires; the command ignores SIGINT and SIGTERM.
  - Stop the server while a job runs.
  - A second Ctrl-C during the wait.
  - An idle server.
- **Checks.** Each case checks that the server exits 0 within the bound and that the child pid is gone afterwards. A child left behind would have been re-parented and still alive. Cleanup in a `finally` block SIGKILLs any surviving child and server.
- **No Icarus marker.** It needs no Icarus, Docker or key, so it has no `integration` marker.

## 3. Evidence

**Environment:**
- macOS (Darwin 27.2.0), the repository `.venv` (Python 3.14.6).
- Host `iverilog`/`vvp` on `PATH`.
- Docker Desktop running (server 29.9.3, worker image `bfe3fe1360fa` already present).
- Google Chrome 158.0.8127.89 (headless) for the browser checks.
- Nothing was installed.

**Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l5`. Browser scripts and logs are in `$S/r2/`, suite logs in `$S/runs-r2/`.

**Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp <scratch>`, one configuration after another.

### 3.1 Test results

| Selection | Result |
| --- | --- |
| `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py` | **59 passed** (53 unit, 6 process) |
| Whole suite (Docker, host Icarus, SDK) | **2290 passed, no skips** (2275 at R1B + 15 new). Includes all 33 real-worker tests and the real-adapter + real-worker regression (mocked HTTP). |
| `PATH=/usr/bin:/bin` (no host Icarus) | **2193 passed, 97 skipped**, all "iverilog and/or vvp not found on PATH". The new tests need no Icarus. |
| SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2159 passed, 131 skipped**, all "optional Anthropic SDK ('live' extra) not installed" (as at R1B) |
| `VC_ISOLATION_TESTS=off` | **2257 passed, 33 skipped**, all "isolation tests disabled" |
| After the runs | **0** containers labelled `verilog-copilot.isolated-worker` (`docker ps -a --filter … -q`, exit 0, empty); no leftover server, wrapper or child process (`pgrep`); no new `.pytest_cache` |

### 3.2 The new tests against the reviewed R1 code

**Setup.**
- `$S/r2/rebuild_r1.py` reverses this handoff's edits in a copy of `demo/`. The rebuilt `app.py` and `jobs.py` hash to exactly `a2a73ce2…` and `c8cef2cf…`, the R1 hashes reviewed by Codex.
- `src`, `tests`, `sandbox`, `docs` and `pyproject.toml` are symlinked in, and both demo test files run from that root.

**Result: 13 failed, 46 passed** (log `$S/r2/old-reviewed-final.log`). The 46 passes are the 44 earlier unit tests and 2 new tests that the R1 code already satisfies: the null-origin refusal and the idle-server exit. So 13 of the 15 new tests fail on the R1 code.

| Kind | Failing tests |
| --- | --- |
| **Behavioural (8)** | the referrer policy (I1); a POST in flight after shutdown starts a job; shutdown returns while the cancelling child is alive (I2); shutdown returns while the child is alive when escalation is lost; the real server exits and leaves its command running (SIGTERM, Ctrl-C, SIGHUP); a second Ctrl-C crashes the server mid-wait (exit −2, traceback) |
| **Reporting (1)** | the R1 code never reports a command it could not stop (returns `None`) |
| **New return value or message only (4)** | running obeys-SIGINT and needs-SIGKILL, finished, and the server-running case. The R1 code stopped those children correctly; it lacks only the `True`/`False` result or the new stderr wording. |

The assertions check process state before the return value, so that each behavioural failure is reported as such.

### 3.3 Single-change mutants

`$S/r2/mutants2.py` changes one line of a copy of `demo/` (the original 15 mutants plus 8 new ones). It runs both demo test files from that copy (log `$S/r2/mutants2.log`). **All 23 are caught:**

| Mutant | Result |
| --- | --- |
| Original 15: no-host-check, no-token-check, no-nonce, no-origin-check, get-starts-job, no-escape, no-download-rehash, mock-child-gets-key, signal-group, no-symlink-refusal, no-confirm, no-busy-guard, refusal-folded, ledger-created, no-redaction | 5, 2, 1, 3, 1, 1, 1, 1, 1 (+1 error), 1, 1, 1, 2, 1, 1 failed |
| `referrer-no-referrer` | 1 failed |
| `accept-null-origin` (let `Origin: null` through) | 2 failed |
| `shutdown-skips-cancelling` (the R1 behaviour) | 4 failed |
| `no-closing-flag` | 1 failed |
| `shutdown-no-wait` | 9 failed |
| `no-fallback-kill` | 1 failed |
| `no-hold` (a second interrupt cuts the wait short) | 1 failed |
| `no-sighup` | 1 failed |

### 3.4 Real-browser walkthroughs (implementer only)

**Setup.**
- Headless Google Chrome was driven through the DevTools protocol (`$S/cdp.py`, `$S/r2/walk*.py`) against the actual `python -m demo.app` server process, using a fresh scratch runs and ledger directory and no live session.
- Jobs are the **real offline `repair` CLI with host Icarus**; no fake child is used here.
- Clicks are real mouse events; the keyboard path uses real key events.
- Request headers come from the browser's own network events.
- Logs and screenshots are in `$S/r2/after*/`.

| Step | Observed (corrected code) |
| --- | --- |
| Start (mouse) | POST carried `Origin: http://127.0.0.1:<port>`, `Sec-Fetch-Site: same-origin`, `Referer: …/?mode=mock`. Exactly one run was created and the job exited 0. After the automatic reload the page showed **PASS** ("Verified pass by the trusted adder4 checker."), with attempt 0 FAIL (compile error) and attempt 1 PASS (`after/2-finished.png`). |
| Reload | No POST; run count unchanged |
| Back | Navigated to `/?mode=mock`; no POST; run count unchanged |
| Double click on Start | One POST; exactly one new run |
| Cancel (mouse), real CLI | Start, then Cancel on the running page. Exit **130** "interrupted by SIGINT", one cancel step. The page shows **NO VERDICT** with "result.json is missing: the run is incomplete" (`after/6-after-cancel.png`). |
| Keyboard only | Type-ahead in the sequence select, Tab to **Start offline mock run**, Enter. `repeat-wrong-behavior` gives **FAIL** (exit 1, "Definite failure: the final candidate did not verify."); `provider-failure-initial` gives **UNKNOWN** (exit 3, "Verdict unknown: …") (`after3/k1-fail.png`, `after3/k2-unknown.png`) |
| Recorded view | Both runs listed. Each run page says "Recorded result: viewing reads stored evidence only. No new inference and no execution." and has no forms. The UNKNOWN run offers only the summary, because it has no candidate. |
| Browser download | Clicking the attempt-1 candidate and summary links saved `…-attempt1-candidate.v` (215 bytes, byte-identical to the stored `attempts/001/candidate.v`, `cmp`) and `…-summary.json` |
| Narrow layout | 390 and 375 px, mock page and run page: `scrollWidth == clientWidth` (no overflow) |
| Server exit | SIGINT after each walkthrough; the server exited 0 |

The same walkthrough on the R1 code (`$S/r2/before/`) failed at the first click with 403, as in §1.

**Not covered here:**
- Safari, which Codex used, was not driven.
- Firefox, screen readers, dark mode and reduced motion were not rechecked in this round.
- Codex's own rendered re-check remains the independent evidence.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L5-R1-I1 (Important) | **Claimed fixed** | `same-origin` policy; real-browser Start, Cancel and keyboard submissions succeed with the real origin; null and foreign origins are still refused (tests, plus the `accept-null-origin` mutant); the R1 code fails in Chrome exactly as in Codex's Safari capture. Safari itself was not rerun by Claude Code. |
| M3L5-R1-I2 (Important) | **Claimed fixed** | Shutdown from idle, running, cancelling and finished states, with escalation and a lost-escalation fallback; real server process exits by SIGTERM, Ctrl-C and SIGHUP during cancellation leave no child; a second Ctrl-C cannot cut the wait short; 7 of the 8 behavioural failures on the R1 code are I2 cases (§3.2; the eighth is I1's referrer policy) |
| M3L5-R1-N1 (Minor) | **Claimed fixed** | README wording (§1), consistent with `isolation.leftover_containers` and LD-D4 |
| R1 Docker-evidence gap | Closed in review R2 | Rerun here with Docker running (§3.1) |

**Re-review acceptance (reviews R1 §5 and R2 §4), as covered here:**
- a fresh real-browser offline Start succeeds once;
- duplicate, refresh, back and cross-origin protections hold;
- browser Cancel works;
- shutdown is bounded from every state, with a discriminating server-exit test;
- the evidence, verdict and download boundaries are unchanged (`views.py` and the static assets are unchanged by hash);
- the cleanup documentation is corrected;
- desktop, narrow, keyboard and FAIL/UNKNOWN states were checked.

The browser evidence is Claude Code's, in Chrome. Codex's Safari recheck is still the independent check.

## 5. Limitations

- **After Cancel the page opens on the Live tab.** The Cancel redirect (`/?notice=cancelling`) carries no mode, so the page falls back to the default tab. The job panel and result are correct. This is a cosmetic follow-up, not fixed here, to keep the change minimal.
- **Server exit can take up to about 100 s** (two 45 s grace periods plus margins) when the command resists. This is deliberate, so the CLI's cleanup is not cut short. The server says how long it may wait.
- **Unit test helper.** It still adds a literal Origin by default. Browser behaviour is pinned by the policy test, the null-origin negative and the real-browser walkthroughs, not by the helper.
- **Browser coverage.** No automated browser test is in the repository, because it would need a DevTools client or a new dependency. The walkthroughs are scratch scripts.
- **Earlier limitations stand.** See handoff R1 §5: no live run through the page, the brief ledger read, coarse progress, and single-user local use.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L5 corrections" is **released**. Next is Codex's re-review, `M3L5_DEMO_REVIEW_R3.md`, including a rendered browser check. L6, actual live evidence (LD-AC11) and FPGA G1/AC13–AC14 remain separate.

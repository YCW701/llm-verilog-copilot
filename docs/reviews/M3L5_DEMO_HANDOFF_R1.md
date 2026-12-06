# M3 Live Demo L5 Handoff R1: Thin Localhost Webpage

**Date:** December 2, 2026
**Authority:**
- [M3L4B_INSPECT_CLI_REVIEW_R3](M3L4B_INSPECT_CLI_REVIEW_R3.md) §5: "L5 may begin under claim".
- The [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md) L5 row and its "L5 design workflow — UI UX Pro Max" section.
- The user's L5 choices, recorded as [DECISIONS LD-D6](../DECISIONS.md#ld-d6--l5-webpage-stack-and-modes-adopted-december-2-2026): a stdlib server instead of the plan's Streamlit suggestion, and live, mock and recorded modes in this slice.

**Implementer:** Claude Code
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11), and the plan requires that review to check the rendered interface as well as the tests. This is not an independent review or approval.

**Not done:**
- No paid or live API call and no real model output. No live run has been started through the page.
- No dependency install, build or image pull. Docker Desktop was not started.
- No commit or push.
- No change under `src/`, to `pyproject.toml`, the top-level README, fixtures, contracts, the plan or any reviewed module or test (§2).
- L6 rehearsal not started.

## 1. What was built

`demo/` is a small local webpage. It uses only the Python standard library and has no repair logic of its own.

**Server.**
- `ThreadingHTTPServer` bound to `127.0.0.1` only; there is no option for another address.
- Started with `.venv/bin/python -m demo.app [--port 8765] [--runs-dir runs/demo] [--live-session ID] [--ledger-dir DIR]`.
- `runs/` is already Git-ignored.

**Jobs.**
- Each run is the reviewed CLI started as a child: `python -m verilog_copilot live-verify …` or `python -m verilog_copilot repair …`, with `start_new_session=True`, cwd the repository root and `PYTHONPATH=<repo>/src`. The webpage therefore uses the same service, ledger, isolation gate and writers as the command line.
- Live runs use a fixed `LiveRunConfig`: adder4, the isolated verification mode, `PROPOSED_PROFILE_ID`, and a run directory under `--runs-dir`. It is serialized with the reviewed `to_jsonable` and written with mode 0600 and `O_EXCL`. The page has no field that changes the model, profile, limits or task.
- One job at a time.
- **Cancel** sends SIGINT to the CLI's pid (not its process group), so the CLI's reviewed interrupt handling runs. If the CLI is still running after `CANCEL_GRACE_S` = 45 s it gets SIGTERM, and after another 45 s SIGKILL. 45 s is longer than the isolated launcher's own cleanup allowance (`tools.isolation.CLEANUP_ALLOWANCE_S` = 30 s), so SIGTERM never cuts that cleanup short. After SIGKILL the page says labelled worker containers may need manual cleanup.
- Server shutdown (Ctrl-C or SIGTERM) cancels a running job the same way first.

**Views.**
- A run is opened only if it is a plain directory directly under the runs directory; symlinks and hidden names are refused.
- `record_family` picks the reader, and the reviewed `inspect_live_run` or `inspect_repair_run` inspects it.
- A verdict (PASS, FAIL or UNKNOWN) is shown only from a complete inspection. Otherwise the page shows NO VERDICT and lists the inspection problems. The child's exit status is listed separately and never used as the verdict.
- An unsupported or unreadable run gets a notice that nothing in it was interpreted.
- Downloads: each attempt's `candidate.v`, re-hashed against the inspected sha256 when read, and a generated public summary (JSON). Nothing else is served from a run.

**Requests.**
- Every request must carry `Host: 127.0.0.1:<port>` or `localhost:<port>`; any other gets 421.
- GET and HEAD are read-only: page loads, status polling and downloads. Other methods get 405.
- The only state changes are two POSTs, `/jobs` (start) and `/cancel`. Each must:
  - be same-origin (`Origin` and `Sec-Fetch-Site` when sent);
  - carry the page's random token (compared with `hmac.compare_digest`) and a one-time nonce (at most 256 outstanding);
  - be `application/x-www-form-urlencoded`, at most 4096 bytes, with no repeated field.
- Each accepted POST is answered with 303 (Post/Redirect/Get).
- Every response carries a strict CSP (`default-src 'none'`, same-origin script and style only, no inline script or style, no external origin), `nosniff`, `no-referrer`, `X-Frame-Options: DENY`, `no-store` and `Cross-Origin-Opener-Policy: same-origin`.
- All stored and model text is escaped with `html.escape`. The status script writes only `textContent`.

**Live gating.** A live run is offered only when all of these hold:
- the server was started with `--live-session`;
- `ANTHROPIC_API_KEY` is set in the server's environment (never typed into the page);
- the optional SDK is importable.

Each run also needs the confirmation box ticked. The CLI then applies its own reviewed checks: profile measurement, ledger lock and reservation, and the US$1 / US$5 limits. A refusal (exit 2, or no run directory) is shown as a blocked notice with the command's own message.

**API key.**
- The key is removed from a mock child's environment. Only a live child inherits it, because the CLI needs it.
- Captured command output, a bounded 8 KiB tail, is redacted before display.

**Budget figures.**
- The page shows the session's ledger totals only on a full page load, never while a job is running, and never creates the ledger directory.
- A busy ledger (`LedgerBusy`) is shown as a state, not an error.

## 2. Changed files

| File | Lines | SHA-256 |
| --- | --- | --- |
| `demo/__init__.py` (new) | 3 | `40957fdd9529df6fcdb0aa52751e2ada674fa469ef9a00f59428df231a9997b8` |
| `demo/app.py` (new): server, request rules, rendering | 606 | `a2a73ce204659dc4823d5123ba464b57b0e53b4d7224d8796373c3b0ddddf3dc` |
| `demo/jobs.py` (new): child processes, cancel, live configuration | 269 | `c8cef2cf55ce159697347bdf634df94027b9a7fc4a45daaec48ae640aa2267db` |
| `demo/views.py` (new): run resolution, inspection, downloads | 395 | `5780531987b84af3def0a951f8f1d64787c6a7910d97123841d2446bfb4fa842` |
| `demo/static/app.css` (new) | 173 | `fc5d8e278552fb828481ca838cb4bdfe6419181c3cc12795c492bd214a324c98` |
| `demo/static/app.js` (new): status polling | 74 | `56d7268e27b5dd9b0cc6fea27041e0d2b5d66fb2a0c58ce1c2cc0ef04490ce4f` |
| `demo/README.md` (new) | 88 | `e95c82fd4361b4bc8697c01bfa7af98f4a0372b4f1c316a9db716b7e73fcf058` |
| `tests/unit/test_demo_app.py` (new): 29 test functions, 44 cases | 492 | `3860bf1d266232042ca44c483a8b20c046d1528c57a6610475d5f1f47520b6c8` |
| `tests/integration/test_demo_mock_icarus.py` (new): 2 cases | 50 | `1e72d24a409677b8c5fcda5f58e0e080631db75b0380f20287821c28f0cf00a2` |
| `docs/DECISIONS.md` | — | LD-D6 (the user's choice) and one proposed L5 sub-block (LD-P26–LD-P28) appended at the end of §10 |
| `docs/reviews/M3L5_DEMO_HANDOFF_R1.md` (new) | — | this file |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | — | one status line and one handoff row; the claim row (released) and one dated sentence |

**Unchanged, checked:**
- `find src pyproject.toml -newer docs/reviews/M3L4B_INSPECT_CLI_REVIEW_R3.md -type f` lists nothing.
- The same check over `tests sandbox docs/contracts docs/milestones README.md CONTRIBUTING.md` lists only the two new test files.
- `src/verilog_copilot/live_inspection.py` still hashes to `efcb7103…`, the R3-reviewed reader.

## 3. Design workflow (UI UX Pro Max)

The plan's L5 design workflow was followed:
- **Skill read.** The installed `ui-ux-pro-max/SKILL.md` was read.
- **Search.** The local search tool was run as `search.py "developer tool dashboard engineering" --design-system`; its output was inspected before anything was adopted.
- **Nothing persisted.** No `--persist`, so no design-system file was written to the repository.

| From the search | Decision |
| --- | --- |
| Swiss/minimal style | Adopted: a plain engineering workspace, with a task panel, mode tabs, a job panel, attempt cards with stage chips, candidate code and downloads. |
| Dark slate developer palette | Adopted as the default, with a light scheme under `prefers-color-scheme: light`. All colors are CSS tokens. |
| Google Fonts pairing | Rejected. It is an external resource, which the CSP forbids and a demo laptop may lack; system UI and monospace fonts are used. |
| FAQ/landing page pattern | Rejected. The plan says marketing compositions are unnecessary. |
| GSAP motion | Rejected. The plan says decorative motion is unnecessary. The only transition is a short color change, disabled under `prefers-reduced-motion`. |

**Plan checklist items** (plan §6, item 3):
- **Visible labels.** Both form fields have visible labels: the fixture sequence select and the confirmation checkbox. The mode tabs are text links with a one-line description each.
- **Keyboard focus.** A 3 px `:focus-visible` ring on links, buttons and inputs.
- **Status not by color alone.** Live, mock and recorded are badges with text. PASS, FAIL, UNKNOWN and NO VERDICT each have text plus an icon shape (check, cross, question mark, dash) as well as color.
- **States.** Idle, live unavailable (with reasons), live available, confirmation needed, running (with polled stage progress), cancelling, cancelled, refused or blocked, finished, tampered (no verdict), unsupported run and empty runs list.
- **Projector readability.** Base text 16 px with line height 1.5; code at 15 px in its own scrolling block.

**Contrast** (WCAG relative-luminance ratio, computed from the CSS tokens by `$S/contrast.py`):

| Scheme | Text on surface | Muted text | Accent | PASS badge | FAIL badge | UNKNOWN badge | Live badge | Lowest pair |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dark | 15.0 | 10.6 | 7.3 | 6.5 | 5.8 | 8.7 | 8.3 | **5.8** |
| Light | 17.9 | 10.4 | 5.9 | 4.6 | 5.3 | 6.4 | 7.6 | **4.6** |

Every computed pair meets 4.5:1. This is a token calculation, not a measurement of the rendered page.

## 4. Evidence

**Environment:**
- macOS (Darwin 27.2.0), the repository `.venv` (Python 3.14), host `iverilog`/`vvp` on `PATH`. Nothing was installed.
- **The Docker daemon was not running** for this session. Docker Desktop was not started.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l5`, with suite logs in `$S/runs-suite/`, the runner `$S/runall.sh`, the mutant builder `$S/mutants.py` and screenshots in `$S/shots*/`.
- **Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs-suite/<name>-tmp`, one configuration after another.

### 4.1 Test results

| Selection | Result |
| --- | --- |
| `tests/unit/test_demo_app.py tests/integration/test_demo_mock_icarus.py` | **46 passed** (44 unit + 2 integration) |
| Whole suite (host Icarus, SDK present, Docker daemon down) | **2242 passed, 33 skipped.** All 33 skips are "isolated worker unavailable: the worker image … is not available locally": 28 in `test_isolated_icarus.py`, 5 in `test_live_verify_icarus.py`. Total 2275 = 2229 at L4b R3 + 46 new. |
| Whole suite, `PATH=/usr/bin:/bin` (no host Icarus) | **2149 passed, 126 skipped:** 93 "iverilog and/or vvp not found on PATH" (including the 2 demo integration tests) and the same 33 worker skips |
| Whole suite, SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2112 passed, 163 skipped:** 131 "optional Anthropic SDK ('live' extra) not installed" (as at R3: 108 adapter, 16 service, 6 inspection, 1 live-verify) and 32 worker skips. All 46 demo tests pass with the SDK hidden. |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2242 passed, 33 skipped**, all "isolation tests disabled". With Docker down this is the same set as the first row. |
| After the runs | No new `.pytest_cache`. Leftover containers: **not checked**, because `docker ps` failed with "Cannot connect to the Docker daemon" (the runner's `0` is the count of an empty output, not evidence). |

At R3 the no-Icarus run had 95 Icarus skips and no worker skips. Here, the 4 cases at `test_isolated_icarus.py:105` check the worker before host Icarus (line 109), so they now report the worker reason: 95 + 2 new demo − 4 = 93. Every configuration totals 2275.

**What did not run because Docker was down.** Every test that starts a real worker container skipped, so this handoff has no fresh run of:
- the L3 isolated-worker integration tests;
- the L4 `live-verify` isolated tests;
- the combined real-adapter + real-worker regression.

L5 changes none of the code those tests exercise (§2), and Codex's R3 review ran them with Docker. A Docker-on rerun is still owed before L6. The leftover-container check could not run either: "container check not run (daemon down)", not zero leftovers.

### 4.2 Acceptance mapping

**LD-AC9** (the UI calls the same service; nothing multiplies jobs or bypasses the spend reservation; closing the page starts nothing; Cancel leaves honest partial evidence):

| Requirement | Tests |
| --- | --- |
| Same service as the CLI | `test_a_confirmed_live_run_is_the_reviewed_live_verify_command` (exact argv, config loads with the reviewed `load_live_config`, 0600, no key in it); `test_the_live_config_matches_the_reviewed_contract_example`; integration: the real `repair` CLI child with host Icarus, PASS and FAIL |
| Refresh, reconnect, double click and second tab cannot multiply jobs | `test_get_requests_never_start_a_job`, `test_a_submitted_form_starts_one_job_and_redirects`, `test_a_double_submitted_form_starts_one_job`, `test_a_second_tab_cannot_start_a_job_while_one_runs` |
| The spend reservation is not bypassed | The page never reserves or writes. It starts the CLI, which takes the ledger lock and reservation itself (L4, reviewed). `test_a_page_load_never_creates_the_ledger`, `test_a_page_load_never_takes_the_ledger_lock_while_a_job_runs`, `test_a_refused_live_run_shows_the_commands_reason` |
| Live needs explicit submission | `test_live_runs_are_unavailable_without_session_key_and_sdk` (3 cases), `test_a_live_run_needs_the_confirmation_box` |
| Closing the page starts nothing | GET is read-only (`test_get_requests_never_start_a_job`); the script only polls `/api/status` with GET and reloads with GET |
| Cancel | `test_cancel_sends_sigint_to_the_command_and_keeps_its_partial_state` (exit 130 shown, run directory kept), `test_cancel_escalates_when_the_command_does_not_stop` (SIGTERM 143; SIGKILL −9 with the cleanup warning), `test_the_signal_goes_to_the_command_pid_only` |

**LD-AC10** (escaping; safe downloads; keys never reach the browser; local only):

| Requirement | Tests |
| --- | --- |
| Malicious model text escaped | `test_model_text_is_rendered_escaped` (a model response, stored by the real service through the fake provider, whose candidate contains `</code></pre><script>…</script>` and `<img src=x onerror=…>`; neither appears unescaped), `test_the_page_has_no_inline_script_style_or_handlers`, `test_every_response_carries_the_security_headers` |
| Downloads cannot traverse, follow symlinks or include private files | `test_downloads_are_the_allowlisted_candidate_and_summary` (stored files such as `result.json` and `manifest.json`, a missing attempt, malformed keys, traversal, encoded traversal and a hidden run name all give 404), `test_a_symlinked_or_hidden_run_is_never_opened`, `test_a_candidate_changed_after_inspection_is_not_served`, `test_a_tampered_run_shows_no_verdict_and_offers_no_download` |
| Keys never reach the browser | `test_the_key_never_appears_in_pages_status_or_output` (a child that prints the key: the output tail is redacted, and no page or status response contains it); `test_a_submitted_form_starts_one_job_and_redirects` (a mock child's environment has no key); `test_a_confirmed_live_run_is_the_reviewed_live_verify_command` (only the live child inherits it; the config file does not contain it). Keeping the key out of worker, prompts and artifacts is the CLI's reviewed L4 behaviour and was not re-tested here. |
| Local only | `test_the_server_listens_on_loopback_only`, `test_another_host_header_is_refused` (5 cases), `test_forged_or_malformed_posts_are_refused` (9 cases), `test_a_repeated_field_and_an_unknown_sequence_are_refused` |

**Other views:** `test_a_recorded_run_view_is_read_only`, `test_an_unsupported_or_empty_run_is_not_interpreted` and `test_status_reports_progress_by_file_presence_only`.

**Unit test doubles.** The unit tests use fake child commands (short Python scripts that exit, sleep, ignore SIGINT, print the key or refuse) through an injected `popen`. They need no key, network, Docker or Icarus. The live-run views in the unit tests use runs written by the reviewed writer with the scripted fake provider.

### 4.3 Single-change mutants

`$S/mutants.py` copies `demo/` into `$S/mut/<name>/` and changes one line there (symlinking `src`, `tests`, `sandbox`, `docs` and `pyproject.toml`). It then runs `tests/unit/test_demo_app.py` from that root. The test file imports `demo` through `importlib.util.find_spec`, so the mutated copy is the one tested. Log: `$S/mutants.log`.

Rerun on the final code (log `$S/mutants-final.log`); every mutant is caught:

| Mutant | Change | Result |
| --- | --- | --- |
| `no-host-check` | accept any Host header | 5 failed |
| `no-token-check` | skip the page-token comparison | 2 failed |
| `no-nonce` | skip the one-time nonce | 1 failed |
| `no-origin-check` | skip the Origin check | 2 failed |
| `get-starts-job` | a GET to `/jobs` starts a mock job | 1 failed |
| `no-escape` | `html.escape` replaced by identity | 1 failed |
| `no-download-rehash` | serve candidate bytes without re-hashing | 1 failed |
| `mock-child-gets-key` | keep the key in a mock child's environment | 1 failed |
| `signal-group` | signal the process group instead of the pid | 1 failed |
| `no-symlink-refusal` | follow a symlinked run directory | 1 failed |
| `no-confirm` | start a live run without the confirmation box | 1 failed |
| `no-busy-guard` | read ledger totals while a job runs | 1 failed |
| `refusal-folded` | show a refused run like a finished one | 2 failed |
| `ledger-created` | create the ledger directory on page load | 1 failed |
| `no-redaction` | show the output tail unredacted | 1 failed |

Each run reports 44 tests in total. The `no-busy-guard` run also shows one warning; its test fails as intended.

### 4.4 Rendered self-check (implementer only)

Screenshots were taken with headless Chrome through a small DevTools-protocol client (`$S/cdp.py`). The client was needed because headless Chrome will not size a window below 500 px; a device-metrics override was used instead. They are in `$S/shots/`, `$S/shots2/`, `$S/shots3/` and `$S/shots4/`.

**Data behind the screenshots:**
- **Offline mock states:** real mock runs (the `repair` CLI with host Icarus).
- **Live-run views** (`live-fakeworker-repaired`, `live-fakeworker-exhausted`): written by `$S/make_live_fake.py` with the **scripted fake provider and a fake worker launch**. They are not live model output and not real isolated verification. A real-worker version (`$S/make_live.py`) failed because Docker was down.
- **Running, cancelled, refused-live and live-available states:** **fake child commands**.

| Checked | Result |
| --- | --- |
| Widths 1280, 1024, 390 and 375 px (dark and light schemes across the set) | No horizontal page overflow (`document.documentElement.scrollWidth ≤ clientWidth` at each). Code blocks scroll inside their own box; facts stack below 480 px. |
| Keyboard focus | After Tab, "Offline mock" shows the focus ring (`shots4/focus-ring-1280-dark.png`). |
| Refused live run | Blocked notice with the command's message (`shots4/refused-1280-light.png`). |
| Running and cancelled | `shots3/running-1280-light.png`, `shots3/running-390-dark.png`, `shots3/cancelled-1280-dark.png` |
| Live unavailable and available | `shots/1-live-unavailable.png`, `shots3/live-available-1280-dark.png` |
| Finished mock, FAIL run, recorded, phone | `shots/2-mock-finished.png`, `shots/3-run-fail.png`, `shots/5-recorded.png`, `shots/4-phone.png`, `shots2/recorded-390.png` |
| Repaired and exhausted live views (fake worker) | `shots2/live-repaired-1280-dark.png`, `shots2/live-repaired-375.png`, `shots2/live-exhausted-1024-light.png`, `shots3/exhausted-390-light.png` |

The scratch screenshots are not repository evidence and may be cleared with the scratchpad. The plan requires Codex's own rendered review.

## 5. Limitations

- **No live run through the page.** The live argv and configuration are checked exactly, and live views are tested on fake-provider runs. A real run needs Q02 account readiness and an explicit, budgeted assignment (LD-AC11). This slice satisfies no part of LD-AC11.
- **Cancel with the real CLI was not exercised through the page.** Cancel is tested with fake child commands for signals, escalation and display. The CLI's own SIGINT handling is the L4-reviewed behaviour.
- **The budget read briefly takes the ledger lock.** It happens only on a full page load with no job running. A CLI `live-verify` started from a terminal at that instant is refused before any spend (`LedgerBusy`), not double-counted.
- **Progress is coarse.** While a run is going, the status shows which stage files exist. The inspected detail appears when the run ends.
- **Single-user local tool.** It is not hardened for a shared machine: any local process that can reach the loopback port and read the page could act as the page. The key never reaches the page, and paid runs still need the confirmation box and the CLI's own limits.
- **Docker-dependent tests** did not run in this session (§4.1).
- **The rendered check is the implementer's own** (§4.4).
- **Proposals.** LD-P26–LD-P28 are proposals for team adoption. LD-D6 records the user's stack and modes choice.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L5 — thin localhost webpage" is **released**. Next is Codex's review, `M3L5_DEMO_REVIEW_R1.md`, which the plan requires to include the rendered interface. Still separate from this slice:
- a Docker-on rerun of the full suite;
- L6 rehearsal;
- an actual live run (LD-AC11, after Q02 and a budgeted assignment);
- physical FPGA G1 and AC13–AC14.

**Ledger note:** the ROADMAP paragraph "Current next-work priority, December 1, 2026" still says L5 is next under a new claim. That paragraph is outside this claim, so Claude Code left it for Codex to update.

**Cancel and SIGTERM.** The page's second step is safe because `cli.main` installs a SIGTERM/SIGHUP handler for every command, which raises `_TerminationRequested` so the same cleanup runs as for SIGINT (`src/verilog_copilot/cli.py:83-95`, `:519-546`). That is why the README says only SIGKILL can leave a worker container behind.

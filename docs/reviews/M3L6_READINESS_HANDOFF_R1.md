# M3 Live Demo L6 Readiness Handoff R1 (with L5 Polish)

**Date:** December 2, 2026

**Authority:**
- [M3L5_DEMO_REVIEW_R3](M3L5_DEMO_REVIEW_R3.md) §6: "Next bounded task for Claude Code: L6 readiness and rehearsal under its own exact-file claim. Carry the two Minor follow-ups into a small claimed polish batch or explicitly defer them."
- **User decision, December 2, 2026:** "Readiness only". This slice makes **no paid call**. The paid live run becomes a separate assignment once Q02 is confirmed.

**Implementer:** Claude Code
**Status:** implemented and rehearsed by Claude Code; Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call, and no request to Anthropic of any kind. The live-path checks ran with the key removed; a network tripwire recorded zero connection attempts.
- No real model output. LD-AC11 is untouched.
- No install, image build or pull, commit or push.
- No change under `src/`, `pyproject.toml`, `sandbox/`, fixtures, contracts, the plan, `demo/jobs.py`, `demo/views.py` or the static assets.
- L6 *acceptance* is not claimed. The plan's L6 also needs an authorized live scenario and Codex's formal review.

## 1. What was done

**L5 polish (review R3 Minor items):**
- **M3L5-R3-N1, Cancel resets the tab.** The Cancel redirect now keeps the cancelled job's own mode: `/?mode=mock&notice=cancelling` or `/?mode=live&notice=cancelling` ([demo/app.py:524-532](../../demo/app.py#L524-L532)).
  - The mode comes from a fixed table indexed by the job manager's own `job.kind`, never from the request.
  - A Cancel POST carrying a different `mode` field is ignored, and no job is started.
- **M3L5-R3-N2, SIGINT timing wording.** [demo/README.md](../../demo/README.md) now reads: "the CLI gets SIGINT immediately; if it is still running, SIGTERM after 45 seconds, then SIGKILL after another 45 seconds".

**L6 readiness:**
- **Runbook** [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) (new), written for the team members who run rehearsals. It covers:
  - what each mode may and may not claim;
  - one-time setup, including "do not rebuild the worker image on the qualified Mac";
  - a pre-rehearsal checklist and a **no-spend check of the live path**;
  - the offline rehearsal scenarios A–E;
  - the authorized paid-run procedure, with the LD-D4 limits and a note that the ledger is per machine;
  - honest fallbacks, post-run evidence and privacy checks, and troubleshooting.
  - Every command and expected result in it was executed (§3.2, §3.3).
- **Top-level README** brought up to date. Before, it still said the live service, CLI and webpage were "planned" and that model-generated RTL is never executed. Changes:
  - the header and overview;
  - the status table (runtime model integration, plus new rows for isolated execution and the demo webpage);
  - the status paragraph and the execution restrictions (`verify` always blocks model output; `live-verify` runs it only in the isolated worker under LD-D5);
  - the `live` extra paragraph and the repository tree (live modules, `tools/isolation*`, `demo/`, `sandbox/`, `docs/demo/`);
  - a short "Run the local demo webpage" section;
  - the latest independently executed suite (L5 R3: 2290, and 2193 + 97).
  - Everything else in the README is unchanged. It still says no live API result is claimed.

## 2. Changed files

| File | Change | SHA-256 (before → after) |
| --- | --- | --- |
| `demo/app.py` | Cancel redirect mode (N1) | `d7f48b02…` → `f61c38efa679cb1057e1efcf1d20705874a9470bad302fad4449192c19884e0c` |
| `demo/README.md` | SIGINT timing wording (N2) | `ab86d2d1…` → `4be203f376fd62fcd81f0c71f5ef2f3f39b4d71f0e80d0228b050f7a0b6b53cb` |
| `tests/unit/test_demo_app.py` | The existing Cancel-redirect assertion now expects `/?mode=mock&notice=cancelling`; 2 appended cases | `72a46cf5…` → `982da239d9c13e9ec7416beb72ed6a67287f062adba098a4ecbc3fec4e91b38a` |
| `tests/integration/test_demo_server_exit.py` | Its Cancel-redirect assertion only (same change). Claim widened in the ROADMAP before the edit. | `b7d113d0…` → `ee8f64cdb4d3fd3e878160b23e2b03d565bc649fb775ff01d723888b432901ba` |
| `docs/demo/LIVE_DEMO.md` | New runbook | `7392543981908f79383ad5bc61c37132afcde28114b7d92d1327a7cf3a755d98` |
| `README.md` | Status/live/isolation sentences, tree, demo section, test summary (+26 / −10 lines) | — |
| `docs/reviews/M3L6_READINESS_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — |

**Unchanged, by hash:**
- `demo/jobs.py` `ac3236f8…`
- `demo/views.py` `57805319…`
- `demo/static/app.css` `fc5d8e27…`
- `demo/static/app.js` `56d7268e…`

`find src pyproject.toml sandbox -newer docs/reviews/M3L5_DEMO_REVIEW_R3.md -type f` lists nothing.

**New test** `test_cancel_returns_to_the_cancelled_jobs_own_tab`, with cases [mock, live]. Each case:
1. starts a job of that mode;
2. cancels it with a POST whose `mode` field names the *other* mode;
3. expects the redirect to the job's own mode and the selected tab;
4. checks that exactly one command was started.

## 3. Evidence

**Environment:** as in handoff R2.
- macOS, the repository `.venv` (Python 3.14.6), Icarus 13.0 on `PATH`.
- Docker Desktop 29.9.3 with worker image `bfe3fe1360fa`, the SDK 2.13.0 installed, and headless Google Chrome 158.0.8127.89.
- `ANTHROPIC_API_KEY` is **not set** in this environment.

**Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l5`. L6 material is in `$S/l6/`, browser scripts in `$S/r2/walk*.py`, and suite logs in `$S/runs-l6/`.

### 3.1 Tests

| Selection | Result |
| --- | --- |
| `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **63 passed** (55 unit, 6 server-process, 2 real offline CLI) |
| Whole suite (Docker, host Icarus, SDK) | **2292 passed, no skips** (2290 at L5 R3 + 2) |
| `PATH=/usr/bin:/bin` (no host Icarus) | **2195 passed, 97 skipped**, all "iverilog and/or vvp not found on PATH" |
| SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2161 passed, 131 skipped**, all "optional Anthropic SDK ('live' extra) not installed" |
| `VC_ISOLATION_TESTS=off` | **2259 passed, 33 skipped**, all "isolation tests disabled". The first attempt in `$S/runall-l6.sh` was cut off when the session ended; this configuration was rerun alone (`$S/runs-l6/dockeroff2.log`). |
| After the runs | 0 containers labelled `verilog-copilot.isolated-worker`; no leftover demo server, wrapper or child process (`pgrep`) |

**The N1 regression fails on the R3-approved code.**
- `$S/l6/old-n1/` is a copy of `demo/` with only the Cancel branch restored. Its `app.py` hashes to exactly the R3-reviewed `d7f48b02e833…`.
- There, `-k "cancel_returns or cancel_sends"` gives **3 failed**: both new cases and the updated existing assertion.

**Mutant.** `cancel-mode-from-request` takes the redirect mode from the POST's `mode` field instead of the job. On a copy of `demo/` (`$S/l6/mut-n1/`), `-k cancel` gives **3 failed, 3 passed**. The 23 earlier mutants were not rerun: their target lines are unchanged.

### 3.2 No-spend check of the live path

**What it runs.** The real `live-verify` with the configuration the webpage writes (`demo.jobs.live_config`, profile ID `docker-desktop-icarus-v1`). The key is removed (`env -u ANTHROPIC_API_KEY`), and a scratch `--ledger-dir` is used.

**The adapter path.** With no key, the adapter raises `missing_credentials` in `_client` before it imports the SDK or builds any client (`providers/anthropic.py:724-731`). Nothing can be sent.

**Tripwire.** A scratch `sitecustomize` audit hook (`$S/l6/tripwire/`) logged and refused every `socket.connect` and `getaddrinfo` in the CLI process.
- **Positive control:** a connection attempt to `203.0.113.1:443` was refused and logged.
- **Preflight:** the log is **empty**, so no connection or lookup was attempted. Docker is reached by the `docker` CLI subprocess, outside this hook.

| Observed (exit 3) | Value |
| --- | --- |
| Measured profile | `docker-desktop-icarus-v1`, digest **`f7a96dc7d0ec…`**: the adopted LD-D5 profile, so the gate is open on this Mac |
| Calls | `0 inference, 1 token count, 0 repair`; `provider_calls.json` has `"sdk_calls": 0`, `"outcome": "missing_credentials"` |
| Stop / verdict | `token_count_failed` / unknown |
| Ledger (scratch) | reserved 1000000 µUSD, then `settled`, `charged_microusd: 0`, note "no inference request was sent" |
| Inspection | `inspect_live_run`: **complete**, no problems, verdict UNKNOWN |
| Stored run | no `sk-ant` string and no home-directory path; no worker launched (no candidate) |
| Worker containers | 0 before and after |

The runbook's §3 commands were then run **exactly as written** from the repository root. They gave the same result and wrote `runs/preflight/` (live_config-1.json, run-1/, ledger/). That directory is Git-ignored (`git status --short runs/` is empty) and is left in place as the runbook's example output. The §3 checklist commands gave:
- Icarus 13.0 banners;
- Docker 29.9.3;
- image `bfe3fe1360fa`;
- no leftover worker;
- SDK 2.13.0;
- key `missing`.

**What this check does not cover.** The account, key validity, quota and network path. Only a real authorized run tests those.

### 3.3 Offline rehearsal in a real browser (runbook §4)

**Setup.**
- Headless Chrome was driven through the DevTools protocol (`$S/r2/walk4.py`) against the actual `python -m demo.app --live-session rehearsal-l6` process.
- The server had **no key** in its environment, and the runs directory was in scratch.
- Jobs are the real offline `repair` CLI with host Icarus.
- The runs directory also held a copy of the no-spend live run, to check how the recorded view presents it.

| Runbook step | Observed |
| --- | --- |
| Live tab, no key | "Live runs are unavailable. ANTHROPIC_API_KEY is not set in the server's environment. Nothing will be sent or reserved." No live form is rendered. |
| A: `syntax-error-then-correct`, mouse | POST with the real origin; exit 0; **PASS**, "Verified pass by the trusted adder4 checker." |
| B: `repeat-wrong-behavior`, keyboard only (type-ahead, Tab, Enter) | exit 1; **FAIL**, "Definite failure: the final candidate did not verify." |
| C: `provider-failure-initial`, keyboard only | exit 3; **UNKNOWN** |
| D: `timeout-not-repaired`, then Cancel (mouse) | redirect `/?mode=mock&notice=cancelling`; exit 130 "interrupted by SIGINT"; one SIGINT step; the selected tab is still **Offline mock** (N1 fixed); **NO VERDICT** |
| E: Recorded | All five runs listed. Each run page carries "Recorded result: viewing reads stored evidence only…". Downloads: PASS and FAIL runs offer the summary and both candidates; UNKNOWN offers the summary only; the cancelled run offers none. |
| Recorded no-spend live run | **Live Claude UNKNOWN**, stop `token_count_failed`, "Inference calls 0 (token counts 1, repairs 0, retries 0)", "0 input / 0 output tokens", "reserved US$1.00; estimate US$0.00", attempt 0 `not_invoked` (`$S/l6/rehearsal/E-live-preflight-recorded.png`) |
| Server stop | SIGINT; exit 0 |

The timeout sequence's CLI duration was also measured at about 11 s (`time`), which the runbook's scenario D relies on.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L5-R3-N1 (Minor) | **Claimed fixed** | The redirect keeps the job's own mode, never the request's. New test [mock, live]; 3 failures on the R3 code; browser step D. |
| M3L5-R3-N2 (Minor) | **Claimed fixed** | README wording matches `jobs.py:207` (SIGINT immediately) and `_escalate` (each later signal after one grace period). |
| M3L5-R1-I1/I2/N1 | Fixed (verified in review R3) | Their tests are unchanged and pass, apart from the one redirect assertion updated for N1. |

**L6 plan items, at readiness level:**

| Item | Status |
| --- | --- |
| `docs/demo/LIVE_DEMO.md` | Done |
| README and status updates | Done |
| Fresh offline scenarios | Executed (§3.3) |
| Stored evidence and secret checks | Executed (§3.2, §3.3) |
| Tests without optional tools/SDK | §3.1 |
| **Authorized live scenario** | **Not run, by the user's choice.** It waits for Q02 and a budgeted assignment. |
| Codex's formal L6 review | Pending |

## 5. Limitations

- **No real live run.** Nothing here shows the account, key, quota, network or model behaviour. The runbook's §5 paid-run procedure is written from the reviewed code and has not been exercised. LD-AC11 remains pending.
- **The no-spend check uses the real ledger code** in a scratch directory. In the real ledger it would add a settled US$0 entry, so the runbook directs it to a scratch ledger.
- **Wording on the recorded zero-call run.** The page says "token counts 1" for a token-count call that never reached the SDK (`sdk_calls: 0`). The neighbouring "Inference calls 0" and "0 input / 0 output tokens" keep it honest, but the wording could be sharper. This is noted, not changed.
- **Browser coverage.** The checks are Claude Code's, in headless Chrome. Safari and narrow widths were not repeated in this slice; R2 and R3 covered them.
- **Ledger total across machines.** The ledger is per machine, so the team's US$25 total across machines must be tracked by the team (stated in the runbook).
- **Interrupted live runs.** An interrupted run leaves a US$1 reservation open, and there is no reviewed command to resolve it yet (stated in the runbook).

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L6 readiness" is **released**.

**Next:**
1. Codex's review of this readiness slice.
2. Then, when the user confirms Q02 and assigns a budget, a separately claimed **authorized live run**. Follow runbook §5: one `live-verify` trajectory, US$1 reserved, US$5 session ceiling. That would be the first LD-AC11 evidence.

Physical FPGA G1/AC13–AC14 remain separate.

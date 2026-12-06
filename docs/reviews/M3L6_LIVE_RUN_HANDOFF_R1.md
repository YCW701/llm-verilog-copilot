# M3 Live Demo L6 Live-Run Handoff R1 (First Authorized Trajectory: Blocked at Authentication)

**Dates:** December 3–4, 2026

**Authority:**
- [M3L6_READINESS_REVIEW_R4](M3L6_READINESS_REVIEW_R4.md) §4: complete Q02 readiness, then a separately assigned actual live trajectory under LD-D4.
- **User authorization, December 3, 2026:** "I authorize one paid live trajectory, within the existing $1 reservation, $5 session and $25 aggregate limits. Use session demo-2026-12-03. Do not automatically retry or start another trajectory."
- **User authorization, December 4, 2026:** "You are authorized to run one paid trajectory, including up to two repairs … Use session demo-2026-12-03. Do not start a second trajectory." The user started the demo server with the key in their own terminal.

**Implementer:** Claude Code
**Status:** evidence recorded by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

## 0. Outcome in one paragraph

**No live inference happened; LD-AC11 is not met.** The no-spend preflight passed on both days, and the qualified profile `f7a96dc7…` was measured on December 4. The authorized trajectory was started once through the demo webpage. The Anthropic API rejected the server's credential on the run's first operation, the free token-count call, with **HTTP 401 `authentication_error`**. The run stopped there, as designed:
- 0 inference calls, 0 tokens, no candidate and no simulation;
- no repair;
- spend **US$0**: the reservation was settled at 0;
- no worker launched, and none left over.

Two earlier unpaid attempts on December 3 ended the same way: one with no key in the terminal, one with a 401. As instructed, no further trajectory was started. **Blocker:** a valid Anthropic API key for this account (Q02 account readiness).

**Not done:**
- No application, test, gate or configuration change.
- No install, build or pull, commit, push or FPGA work.
- The key was never read, printed or stored by Claude Code. My process never had it: `[ -n "$ANTHROPIC_API_KEY" ]` was false there. The demo server held it, and I did not inspect that process's environment.

## 1. Preflight (executed, no spend)

**December 4, 2026, before the run.** Runbook §3, run from the repository root.

The first attempt that day was refused, because Docker Desktop was not running:
- `docker info` → "Cannot connect to the Docker daemon";
- `live-verify` exit 2, "the isolated execution gate is closed on this host (runtime_unavailable); nothing is reserved and no paid call is made".

I stopped and reported this to the user. After the user started Docker Desktop and the demo server, the checks were rerun:

| Check | Result |
|---|---|
| `docker info --format '{{.ServerVersion}}'` | `29.9.3` |
| `docker image ls verilog-copilot-icarus-worker:1 --format '{{.ID}}'` | `bfe3fe1360fa` (the qualified image) |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | empty |
| `iverilog -V`, SDK version | Icarus 13.0; `anthropic` 2.13.0 |
| No-spend check: `env -u ANTHROPIC_API_KEY PYTHONPATH=src .venv/bin/python -m verilog_copilot live-verify --config runs/preflight/live_config-2026-12-04.json --session preflight --ledger-dir runs/preflight/ledger --allow-paid-call` | exit **3**; `token_count_failed`; `calls: 0 inference, 1 token count, 0 repair`; **profile `docker-desktop-icarus-v1 (f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952)`**; `reserved 1000000 µUSD; ledger settled, estimate 0 µUSD` (scratch ledger) |
| Stored `provider_calls.json` | `"sdk_calls": 0`, `"outcome": "missing_credentials"` |
| `inspect_live_run(runs/preflight/run-2026-12-04)` | complete, no problems |
| Workers afterwards | none |

**December 3, 2026.** The same checklist and no-spend check (`runs/preflight/run-2026-12-03`) gave the same results. Also on December 3: the 67 focused demo tests passed (`.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py`).

**Data check.** The stored `request.json` holds only the public `adder4` task (description, ports, constraints) and the prompt built from it (`rtl-oneshot-v1`). It contains no checker, reference RTL or personal data. The model label is `claude-opus-5-5`.

## 2. The attempts (all in session `demo-2026-12-03`, real ledger `~/.verilog-copilot/live`)

| # | Date / how | Run directory (Git-ignored) | Run ID | First operation | Outcome | Ledger entry |
|---|---|---|---|---|---|---|
| 1 | Dec 3, CLI in the user's terminal | `runs/live/demo-2026-12-03-run-1` | `run-c62192ec…` | `count_tokens`, `sdk_calls: 0` | `missing_credentials`: the terminal printed `missing` for the key check | settled, 0 µUSD |
| 2 | Dec 3, CLI in the user's terminal, behind a key-present guard | `runs/live/demo-2026-12-03-run-2` | `run-ce1bf9ca…` | `count_tokens`, `sdk_calls: 1` | **HTTP 401 `authentication_error`** (1 request, 130 transport bytes, 2.3 s) | settled, 0 µUSD |
| 3 | **Dec 4, the authorized trajectory**, started through the demo webpage | `runs/demo/live-20261204-232332-19a3df` | `run-2d78cfa8a7ff4fd9b95bd635b9b27c8c` | `count_tokens`, `sdk_calls: 1` | **HTTP 401 `authentication_error`** (1.93 s) | settled, 0 µUSD |

None of the three attempts reached inference. The key's authentication failed, or was absent, before any paid call. Attempts 1 and 2 were run by the user. Before attempt 2, I said that a further attempt needed the user's decision, and the user ran it. Attempt 3 is the trajectory the December 4 instruction authorized. No attempt was retried automatically.

### Attempt 3 in detail

**How it was started.** Scratch script `…/scratchpad/live/start_and_watch.py`:
- It read the Live tab and checked that the live form was offered and that no job was active.
- It sent **one** `POST /jobs` with the page's own token and nonce, `mode=live` and `confirm=yes`, plus a same-origin `Origin` header and `Sec-Fetch-Site: same-origin`, as a browser does.
- The server answered `303 → /?mode=live&notice=started`. The script never retries.
- It then polled `/api/status` every 2 s.

The log (`…/scratchpad/live/watch.log`) shows the job finished after 3.1 s with exit 3, "verdict unknown".

**The page before the run:**
- live form offered, no "unavailable" notice;
- `Committed: US$0.00 this session (demo-2026-12-03), US$0.00 in total`; `Remaining: US$5.00 this session, US$25.00 in total`; `Open reservations: 0`;
- the server was idle.

**The page after the run:**
- caption "Live Claude command finished with exit status 3 (verdict unknown) after 3 s. The verdict below comes from the inspected evidence, not the exit status.";
- an UNKNOWN verdict;
- budget unchanged (US$0.00 committed, US$5.00 / US$25.00 remaining, 0 open reservations);
- no `sk-ant` text in either page.

**The CLI output** (from `/api/status`):
```text
stop:      token_count_failed
verdict:   unknown
calls:     0 inference, 1 token count, 0 repair
attempt 0: not_invoked, category -, isolated -
profile:   docker-desktop-icarus-v1 (f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952)
spend:     reserved 1000000 µUSD; ledger settled, estimate 0 µUSD
```

**The stored call record** (`attempts/000/provider_calls.json`): `operation: count_tokens`, `sdk_calls: 1`, `outcome: authentication`, `http_status: 401`, `service_error_type: authentication_error`, `input_tokens: null`.

**`inspect_live_run`:** **complete**, no problems:
- `final_verdict: unknown`, `inference_calls: 0`;
- usage 0 input / 0 output tokens.

**Stored files:**
- `manifest.json`, `public_task.json`, `result.json`;
- `attempts/000/request.json` and `attempts/000/provider_calls.json`.

There is no response, candidate or worker evidence, because none was produced.

**Afterwards:**
- labelled worker containers: none;
- no `sk-ant` string in the run directory, in `runs/live/`, or in either saved page.

## 3. What this evidence does and does not show

**It shows** that the authorized paid path behaves safely when authentication fails, end to end, on the qualified Mac:
- the gate measured the qualified profile;
- US$1 was reserved in the real ledger, and settled at 0 once no inference was sent;
- the provider's 401 was recorded as an authentication failure with no retry;
- the run was stored, and its inspection is complete with an evidence-derived UNKNOWN;
- the webpage showed it as UNKNOWN, with unchanged budget figures;
- no worker was launched.

**It does not show any of the following**, and none is claimed:
- an actual model response, extracted candidate or isolated simulation result;
- usage or cost from a real inference;
- a repair: no repair request occurred;
- account quota or credits.

**LD-AC11 and full L6 remain pending.**

**Q02 account readiness is not met.** The credential configured in the user's terminal on December 3, and in the demo server's environment on December 4, was rejected by the API. Likely causes, none verifiable by Claude Code without seeing the key:
- a revoked, disabled or mistyped key;
- a credential that is not a Console Messages API key (for example a subscription or tool login token);
- stray characters.

The adapter talks only to the fixed public endpoint and ignores `ANTHROPIC_BASE_URL` (`providers/anthropic.py:92`). A key meant for a proxy or gateway would therefore also be rejected.

## 4. Ledger state (real ledger, read-only, after attempt 3)

Three entries, all in session `demo-2026-12-03`, each with `reserved_microusd: 1000000`, `status: settled` and `charged_microusd: 0`:
- `run-c62192ec…`
- `run-ce1bf9ca…`
- `run-2d78cfa8…`

They commit US$0, so the session still has US$5.00 and the development total US$25.00. There are no open reservations, and the ledger was never edited by hand.

## 5. Changed files

- `docs/reviews/M3L6_LIVE_RUN_HANDOFF_R1.md` (new; this file).
- `docs/DECISIONS.md`: one dated Q02 evidence note.
- `docs/reviews/README.md`: one status line and one handoff row.
- `docs/ROADMAP.md`: the claim row (now released) and one dated sentence.

**Git-ignored run outputs (not committed):**
- `runs/preflight/run-2026-12-03`, `runs/preflight/run-2026-12-04`;
- `runs/live/` (attempts 1–2, their configurations and console logs);
- `runs/demo/live-20261204-232332-19a3df` (attempt 3).

The real ledger (`~/.verilog-copilot/live/spend_ledger.json`) was written only by the reviewed CLI.

## 6. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:**
1. Codex reviews this evidence (rule 11).
2. The user obtains a working Console API key. A safe, prompt-free check is the free token-count step itself. The next live attempt needs a **new explicit authorization**, because the authorized trajectory has been used. The LD-D4 budget is untouched.
3. A later live-evidence handoff then reports the actual response, the simulation result, usage, the ledger state and any real repair.

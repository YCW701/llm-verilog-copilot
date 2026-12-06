# Live demo runbook (L6, updated for demo v1)

How to prepare, rehearse and run the Verilog copilot demo on the demo laptop. It covers:
- the offline rehearsal, which needs no API key and costs nothing;
- a no-spend check of the verified example's live path;
- paid runs, which are used only when they have been explicitly authorized.

The webpage itself is described in [demo/README.md](../../demo/README.md). This runbook says what to do, in order, and what each result means.

**Status, December 5, 2026 (demo v1):**
- The page has three tabs: **Describe** (the default), **Mock** and **History**. The verified 4-bit adder example sits inside Describe. Each job has its own page, and each result its own page with **Back to Describe** ([contract demo_v1](../contracts/demo_v1/README.md); reviews up to [V1-D2 R2](../reviews/M3_DEMO_V1D2_PAGES_REVIEW_R2.md)).
- **One real live run has been made**, through the earlier page: `claude-opus-5-5` generated `adder4` once, and it passed the trusted checker (256/256) in the isolated worker, with **no repair**, for about US$0.003 ([live-run review R2](../reviews/M3L6_LIVE_RUN_REVIEW_R2.md)). That is one sample of one task. A real repair has not been seen, and there are no benchmark or FPGA results.
- **Subsequent evidence, December 6, 2026:** one user-initiated Describe run recorded a successful live generation and inspects complete ([evidence note](LIVE_CUSTOM_RUN_2026-12-06.md)). It remains **Generated — not verified**, with no compilation, simulation or repair. Automated tests and the scripted headless Chrome rehearsal use fake providers ([V1-E handoff](../reviews/M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md)); the person-operated checklist remains open.
- Every further paid run needs an explicit, budgeted assignment ([DECISIONS LD-D4](../DECISIONS.md#ld-d4--initial-messages-api-spending-policy-adopted-november-23-2026), total amended to US$20 by [LD-D7](../DECISIONS.md#ld-d7--demo-v1-workflow-and-us20-local-development-ceiling-december-5-2026)) and a working key (Q02).

## 1. What the demo may and may not claim

| What is on the page | What it shows | What it is not |
| --- | --- | --- |
| **Describe** (a circuit you name and describe) | One `claude-opus-5-5` generation for your description (`live-generate --spec`): at most 1 inference, no repair. A usable result reads **Generated — not verified**; otherwise **No usable candidate**, with the reason. One stored live example is documented in the December 6 evidence note; it is not functional verification. | Verified hardware. Nothing is compiled, simulated or checked, and the page never shows PASS, FAIL or UNKNOWN for it. A stored admission `fail` comes from an extraction, interface or policy check, not a simulation. |
| **Verified adder example** (inside Describe, "Try the verified adder example") | One real `claude-opus-5-5` (high effort) trajectory for the fixed `adder4` task: at most 3 calls, 2 repairs, verified by the trusted checker in the isolated Docker Icarus worker. | A benchmark score. One run of one task is an example, not a pass rate. Its text cannot be edited; to change the circuit, use Describe (generation only). |
| **Mock** | The real repair pipeline: real Icarus diagnostics become sanitized feedback, and the next candidate comes from a reviewed fixture sequence. | A model result. The "model" is canned text. |
| **History** | Stored runs by name, newest first. Opening one reads its stored evidence again with the reviewed inspector. No new inference, no execution. | A new run. |

Rules for every rehearsal and demo:
- **Say what is on screen.** The page labels every result (Custom · Live Claude, Live Claude, Offline mock, recorded); keep those labels visible.
- **Report the outcome the page shows, by kind:**
  - **Verified example, Mock and older stored runs:** a verdict (PASS, FAIL, UNKNOWN) appears only when the stored run inspects complete; otherwise the page shows NO VERDICT.
  - **Describe:** never a verdict. The headline is "Generated — not verified" or "No usable candidate"; an incomplete run shows NO VERDICT.
  - The command's exit status is listed separately and is never the verdict.
- **Do not claim** FPGA results (AC13/AC14 are still open), benchmark numbers, that a described circuit works, or that a live repair happened unless the run on screen shows one.

## 2. One-time setup of the demo laptop

**Only the verified adder example needs a qualified machine.** Its isolated execution is qualified on **one machine only**: the Mac whose Docker installation and worker image match the adopted profile `f7a96dc7…` ([DECISIONS LD-D5](../DECISIONS.md#ld-d5--single-mac-q05-icarus-execution-policy-adopted-november-30-2026)). On any other machine the example is refused before any spend.

**Describe is generation only.** It runs no HDL tool and no Docker worker, and it measures no isolation profile, so it does not depend on that qualification. It still needs `--live-session`, the key and the `live` extra, and it is paid. It has not been run for real on any machine, and no other operating system has been tested.

**Mock and History** need neither a key nor Docker.

1. **Repository and Python** (from the repository root):
   ```sh
   python3 -m venv .venv
   .venv/bin/python -m pip install -e '.[dev]'
   ```
   For paid runs (Describe or the verified example), also install the optional `live` extra (`.[dev,live]`). It pins the Anthropic SDK version the adapter was tested with.
2. **Icarus Verilog** on `PATH` (`iverilog -V`, `vvp -V`). The Mock tab uses host Icarus.
3. **Docker Desktop** installed and running, for the verified example only.
4. **The worker image** `verilog-copilot-icarus-worker:1`, for the verified example only.
   - **Do not rebuild it on the qualified Mac.** A rebuild gives a new image ID, which changes the measured profile and closes the isolation gate.
   - The qualified image is ID `bfe3fe1360fa…`.
   - Building it on a new machine (`docker build --pull=false -t verilog-copilot-icarus-worker:1 sandbox/`, see `sandbox/Dockerfile`) does not qualify that machine.

## 3. Before every rehearsal (about 10 minutes)

Run from the repository root. None of these steps makes an API call.

| Check | Command | Expected |
| --- | --- | --- |
| Icarus | `iverilog -V` and `vvp -V` | version banners |
| Docker (verified example only) | `docker info --format '{{.ServerVersion}}'` | a version, not an error |
| Worker image (verified example only) | `docker image ls verilog-copilot-icarus-worker:1 --format '{{.ID}}'` | `bfe3fe1360fa` |
| No leftover worker | `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | empty output |
| SDK (paid runs only) | `.venv/bin/python -c "import anthropic; print(anthropic.__version__)"` | `2.13.0` |
| Key present (paid runs only) | `[ -n "$ANTHROPIC_API_KEY" ] && echo set \|\| echo missing` | `set`. Never print the key itself. |
| Demo tests | `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_demo_app.py tests/unit/test_demo_v1_pages.py tests/unit/test_demo_v1_cancel.py tests/unit/test_demo_v1_display.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | all passed |

### No-spend check of the verified example's live path

This runs the real `live-verify` command with the API key **removed** from its environment. Steps 1–4 below happen exactly as in a paid run; step 5 is where it stops. (It was not re-run during the demo v1 work; the command is unchanged.)
1. It measures this machine's isolation profile.
2. It checks the gate.
3. It reserves US$1 in a **scratch** ledger.
4. It stores the run.
5. It stops at the first API step, because no key is present. No client is created and nothing is sent.

```sh
mkdir -p runs/preflight
.venv/bin/python -c 'import json, sys; sys.path[:0] = [".", "src"]
from demo.jobs import live_config
from verilog_copilot.tools.isolation import PROPOSED_PROFILE_ID
print(json.dumps(live_config(sys.argv[1], PROPOSED_PROFILE_ID), indent=2))' "$PWD/runs/preflight/run-1" > runs/preflight/live_config-1.json
env -u ANTHROPIC_API_KEY PYTHONPATH=src .venv/bin/python -m verilog_copilot live-verify \
  --config runs/preflight/live_config-1.json --session preflight --ledger-dir runs/preflight/ledger --allow-paid-call
```

The configuration is the one the webpage uses for the verified example: the same function writes it. Use a new `run-N` name each time, because an existing output directory is refused.

**Expected** (exit status 3):
- `stop: token_count_failed`, `calls: 0 inference, 1 token count`. The token-count operation was attempted locally and never dispatched;
- `profile: docker-desktop-icarus-v1 (f7a96dc7…)`;
- `spend: reserved 1000000 µUSD; ledger settled, estimate 0 µUSD`.

The stored `provider_calls.json` records `"sdk_calls": 0` and `"outcome": "missing_credentials"`.

**What a refusal means:**
- **Exit 2 with "the isolated execution gate is closed":** this machine, its Docker installation or its image does not match the adopted profile. The verified example will be refused here, so rehearse offline.
- **Profile digest other than `f7a96dc7…`:** the gate refuses for the same reason.

**What this checks** (review M3L6-R1-N2):
- the configuration;
- the measured isolation profile and gate;
- the reservation, in a scratch ledger;
- request preparation;
- the missing-key handling: a token-count operation is attempted locally and fails with **zero SDK or HTTP dispatch**;
- storage of the run, and its inspection.

**What it stops before.** Building the SDK client or transport, inference, candidate extraction, the isolated worker launch and repair. Those stages are covered only by separate automated tests, not by this check: the adapter against a mock HTTP transport ([test_anthropic_provider.py](../../tests/unit/test_anthropic_provider.py)), the service with a scripted provider, including unusable model text ([test_live_service.py](../../tests/unit/test_live_service.py)), bounded live repair with a scripted provider and a scripted worker envelope ([test_live_verify.py](../../tests/unit/test_live_verify.py)), and the real isolated worker with reviewed fixture texts, including real-worker repair ([test_isolated_icarus.py](../../tests/integration/test_isolated_icarus.py), [test_live_verify_icarus.py](../../tests/integration/test_live_verify_icarus.py)). It also does **not** check the account, the key, quota, the network or the model. It does not exercise Describe (`live-generate`).

**Afterwards.** The `runs/preflight/` directory is ignored by Git. Delete it when you no longer need it. Its scratch ledger never touches the real one.

## 4. Offline rehearsal (no key, no cost)

**Start the server:**
```sh
.venv/bin/python -m demo.app
```
Open the URL it prints (default <http://127.0.0.1:8765/>). New runs go to `runs/demo/`, which is ignored by Git. The terminal also prints `live runs: unavailable: …`, and Describe shows "Paid runs are unavailable." with the reason: that is expected without `--live-session` and a key. Nothing can be sent or reserved.

Open **Mock**, choose a sequence, then press **Start offline mock run**. The page moves to the job's own page while it runs, then to the result.

| # | Sequence | Expected on the page | Exit |
| --- | --- | --- | --- |
| A | `syntax-error-then-correct` (default) | **PASS**. Attempt 0 fails with `compile_error`; attempt 1 passes **256 of 256 checks**. | 0 |
| B | `repeat-wrong-behavior` | **FAIL**: "Definite failure: the final candidate did not verify." | 1 |
| C | `provider-failure-initial` or `timeout-not-repaired` | **UNKNOWN**: "Verdict unknown: no definite pass or failure was established." | 3 |
| D | `timeout-not-repaired` (it runs for about 10 seconds), then **Cancel job** on the job page while it runs | The job page stays, with exit status 130 (interrupted by SIGINT) and "The job was cancelled; its partial evidence is kept." (or "The command ended without creating a run directory." if it was cancelled very early). **View result**, when shown, opens the partial run: NO VERDICT, with its inspection problems listed. | 130 |
| E | **History**, then open a run by its name | The stored result again, read from its evidence only. Download `candidate.v` and the public summary. | — |

**Also try:**
- **Navigation.** **Back to Describe** gives an empty form with its box unticked. **Back to History** returns to the list. A running job keeps running when you leave its page; every tab then links to it ("A job is running — View progress"), and starting another is disabled.
- **The keyboard.** On Describe, Tab moves through the skip link, the logo, the three tabs, Name, Description, Advanced options, the confirmation box, Generate, then the folded sections. Every stop shows a focus outline. On Mock, Tab to the sequence list, type to choose, Tab to **Start offline mock run**, then press Enter.
- **Nothing starts twice.** Refreshing, a double click, browser Back and Forward, and following links never start another job. Each form can be sent once.
  - The browser's Back button may bring back a page you already submitted, still filled in and ticked. Pressing its button again is refused ("That form was already submitted or has expired, so nothing new was started."); reload the page to start again.
  - Forward to a submitted form shows the browser's own "Confirm Form Resubmission" page. Do not confirm it; it would only be refused as a duplicate.
  - A **Cancel job** button left on an old job page never stops a newer job: it shows "That job is no longer running, so nothing was cancelled."

**Stop the server** with Ctrl-C. If a job is running, the server cancels it first and waits for it. Pressing Ctrl-C again does not cut that wait short. After a restart, History keeps every name; an old job page says "This job is not tracked by this server …" and points to History.

## 5. Paid runs (authorized runs only)

Do this only when **all** of these hold:
- Q02 is confirmed for the account;
- the run is part of an explicit, budgeted assignment;
- for the verified example: the no-spend check (§3) passed on this machine today.

**Limits** (LD-D4, with the total amended by LD-D7 on December 5, 2026; fixed, and not changeable from the page):

| Limit | Value |
| --- | --- |
| Reserved per run | US$1 |
| Session ceiling | US$5 |
| Development total (local project budget) | US$20 for every new run. Runs recorded under the earlier US$25 total stay readable; an old configuration asking for more than US$20 is refused before anything is reserved. |
| Calls per run | Verified example: at most 3 (1 initial, 2 repairs), no retries. Describe: at most 1 inference after a token count, no repair, no retries. |
| Trajectory deadline | 600 s |

The ledger lives on this machine only (`~/.verilog-copilot/live` by default). Earlier commitments in the ledger still count against the US$20; nothing is reset. The team's US$20 total across machines must be tracked by the team.

**Steps:**
1. In the terminal that will run the server, set the key from your own secure source. Never type it into the page, a file in the repository, a chat or a log. Then check it with `[ -n "$ANTHROPIC_API_KEY" ] && echo set`.
2. Choose one session ID for the whole rehearsal or demo, for example `rehearsal-2026-12-05`. Reuse it for every run in that session, because a new ID starts a new US$5 session.
3. Start the server:
   ```sh
   .venv/bin/python -m demo.app --live-session rehearsal-2026-12-05
   ```
   The terminal prints `live runs: available (paid; each needs the confirmation box)`. If it prints `unavailable: …` instead, the reason is given: no session, no key or no SDK.
4. On **Describe**, check the remaining budget shown above the confirmation box. Then either:
   - **the verified example:** open "Try the verified adder example", tick its box and press **Run the verified example** once; or
   - **a described circuit:** enter a Name and a Description (Advanced options are optional), tick the box and press **Generate** once. Its confirmation also says that the description, the module name and any declared ports are sent to the Claude API, and that everything entered is stored in the runs directory. Do not include secrets.
5. The page moves to the job's own page. It polls on its own; refreshing is safe. **Back to Describe** leaves the job running. When the job ends, an ordinary result opens by itself; a job that needs attention stays on its page with the reason.
6. Read the result:
   - **verified example:** the verdict, stop reason, number of calls and repairs, each attempt's stages, its candidate and the sanitized feedback sent with any repair, and the spend line. A live repair is evidence only if the run on screen shows a repair attempt that was really sent;
   - **described circuit:** "Generated — not verified" with the module (Copy code, Download), or "No usable candidate" with the reason. Nothing was compiled, simulated or checked.
7. **Afterwards:**
   - After the verified example, check for a leftover worker (§3 command): it should be empty.
   - Keep the run directory under `runs/demo/` as evidence. Do not commit it, because `runs/` is ignored.
   - Record the run name, its name on the page, session ID, outcome and spend for the team.

**If the run is refused** (exit 2: the job page says "The command refused the run (exit status 2)" and shows the command's message), **read the message, then check the ledger before retrying.** Exit 2 alone, or any message alone, does not prove that no reservation was written (reviews M3L6-R1-N1 and M3L6-R2-N1).

**What the message usually means:**
- **Normally refused before any reservation:**
  - an invalid configuration;
  - a closed isolation gate ("the isolated execution gate is closed on this host …"; verified example only);
  - a busy ledger ("another live run is active (the ledger lock is held)");
  - a budget ceiling ("… would exceed its … ceiling");
  - "the ledger was not updated".

  Nothing was sent. Fix the stated cause, or fall back to §4.
- **An existing output directory** ("output path already exists …"): if the directory was found in the first check, nothing was reserved. The same message can also come later, after a reservation was written, if the directory appeared in between. The command then tries to close that reservation. If closing also fails, the reservation stays open, and the message does not say so. Nothing was sent in either case.
- **"the ledger was updated but its durability was not confirmed"**, or another ledger read or write problem: a reservation may exist. Nothing was sent.
- **"artifact already exists: …"** is different. It comes from inside a run that has already started, when a file appeared in the run directory, and a request may already have been sent. Treat it like an interrupted run: keep the run directory, and check the ledger as below (the entry may be settled with a charge, ambiguous, or still reserved).

**Check the ledger read-only before any retry:**
- Use `python3 -m json.tool ~/.verilog-copilot/live/spend_ledger.json` (or the `--ledger-dir` the server was started with), or the "Committed" and "Open reservations" figures under "Settings, budget and what is stored" on Describe. The page shows these only for the live session of the running server, and only while no job is running.
- A `"status": "settled"` entry counts only its `charged_microusd`, so a settled entry at 0 does **not** count against the ceilings.
- A `"status": "reserved"` or `"ambiguous"` entry counts its **full** reservation against the session and development totals. Note a reserved entry's run ID for the team, as for an interrupted run below.
- If the ledger cannot be read, or its state is unclear, treat the reservation as open: keep the conservative accounting.
- Never edit, reset or delete the ledger, and do not retry blindly.

**If you cancel a paid run, or it is interrupted:**
- the partial evidence is kept;
- the US$1 reservation **stays open** and keeps counting in full against the session and development totals;
- there is no reviewed command to resolve it yet, so note the run ID for the team;
- after the verified example, check for a leftover worker as above.

## 6. Fallback during a demo

If paid runs are unavailable or refused, or the network fails:
- switch to **Mock** or **History**;
- **say so**: "this is the offline rehearsal mode with canned model responses", or "this is a stored run";
- never present a mock or stored run as a new live one.

The page's labels are there for this.

## 7. After a rehearsal: evidence and privacy checks

| Check | Command or action |
| --- | --- |
| No key in stored runs | `grep -rl "sk-ant" runs/demo runs/preflight` prints no file names. A "No such file" message only means that directory was not used. |
| No leftover worker | the `docker ps … label=verilog-copilot.isolated-worker` command from §3 prints nothing |
| Nothing staged by accident | `git status --short runs/` prints nothing, because `runs/` is ignored |
| Downloads | Only `candidate.v` files and the public summary are offered. Logs and trusted checker files never are. |
| Sharing a run | **Never edit a stored run directory**: it is the original evidence, and any edit breaks the hashes its inspection checks. Share the page's downloads (`candidate.v` and the public summary). If more is needed, share a *copy*, labelled as sanitized and not the original. For example, `manifest.json` records local absolute paths that include your username (review M3L6-LIVE-R2-N3). A described circuit's run also stores its name and description. |

## 8. Troubleshooting

| Symptom | Meaning and action |
| --- | --- |
| `could not listen on 127.0.0.1:8765` | The port is in use. Start with `--port 8766` and open that port. |
| Describe says "Paid runs are unavailable." | The reason is shown. Restart with `--live-session`, set the key in that terminal, or install the `live` extra. Mock and History still work. |
| The job page says "The command refused the run (exit status 2)" | The command refused the run; its own message is shown. A reservation may still exist: check the ledger before retrying, as in "If the run is refused" in §5. |
| "another live run is active (the ledger lock is held)" on start, or "the ledger is in use by another live run" in the budget figures | A `live-verify` from a terminal is running, or the page was reading the budget at that moment. Nothing was reserved. Wait and retry. |
| "That form was already submitted or has expired, so nothing new was started." | The form was sent before (a refresh, a double click, or a page brought back by browser Back). Nothing new started. Reload the page to submit again. |
| "That job is no longer running, so nothing was cancelled. …" | **Cancel job** was pressed on an old job page. Any newer job keeps running; open it from Describe ("View progress"). |
| "This job is not tracked by this server …" | The server restarted, or a newer job replaced that one. Saved runs are in History. |
| Page shows NO VERDICT | The stored evidence is incomplete or inconsistent; the inspection problems are listed. This is expected after Cancel. |
| A worker container is listed after a run | The cleanup did not finish (for example Docker stopped responding), or the job was killed. Remove only the containers that the label check lists, and only after the job has stopped. |

## 9. Not covered by this runbook

- **Physical FPGA demonstration** (G1, AC13/AC14) is separate and still open.
- **Other tasks or machines.** The verified path is qualified only for `adder4` on the LD-D5 Mac. Describe is generate-only and has not been run for real anywhere.
- **Benchmark evaluation** (VerilogEval/RTLLM, pass@k) is planned, not implemented.

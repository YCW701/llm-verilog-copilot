# Local demo webpage (live demo L5, demo v1)

A small local webpage for the Verilog copilot demo. It runs on the demo laptop, answers only on `127.0.0.1`, and uses only the Python standard library: there is nothing extra to install.

The webpage has no repair logic of its own. Each run starts the reviewed command-line tool as a child process. The webpage then shows what that run stored, read through the reviewed inspectors.

## Start it

From the repository root:

```sh
.venv/bin/python -m demo.app                          # Mock and History only (no key, no cost)
.venv/bin/python -m demo.app --live-session demo-1    # also offers paid runs: Describe and the verified example
```

Then open <http://127.0.0.1:8765/>. Stop the server with Ctrl-C; a running job is cancelled first (see *Cancel* below).

| Option | Default | Meaning |
| --- | --- | --- |
| `--port` | 8765 | Loopback port. There is no option to listen on another address. |
| `--runs-dir` | `runs/demo` | Where new runs are written and stored runs are listed (ignored by Git). |
| `--live-session` | none | The rehearsal or demo session ID; the US$5 per-session spend ceiling counts against it. Without it, paid runs are unavailable. Reuse the same ID for the whole session: a new ID starts a new session total. |
| `--ledger-dir` | `~/.verilog-copilot/live` | The spend ledger. The default is the one the CLI uses, so the single-run lock covers both. |

## Three tabs

The page has exactly three tabs ([contract demo_v1 §7–§8](../docs/contracts/demo_v1/README.md)). Older links such as `?mode=custom`, `?mode=live` and `?mode=history` still open the matching tab, and no link ever starts anything.

| Tab | What happens | API call | Spend |
| --- | --- | --- | --- |
| **Describe** (default) | **Generate:** runs `python -m verilog_copilot live-generate --spec FILE --allow-paid-call` for a circuit you name and describe: one generation request, generate-only, no repair. The result is never compiled, simulated or checked. | Yes | Up to US$1.00 reserved per run in the local ledger |
| ↳ **Try the verified adder example** (a folded section inside Describe) | **Run the verified example:** runs `python -m verilog_copilot live-verify --allow-paid-call` with the fixed reviewed configuration: adder4, `claude-opus-5-5` at high effort, verify in the Docker Icarus worker, up to 2 repairs. | Yes | Up to US$1.00 reserved per run in the local ledger |
| **Mock** | **Start offline mock run:** runs `python -m verilog_copilot repair` with a reviewed fixture sequence. The team-authored fixtures are verified with host Icarus. | No | None |
| **History** | Lists stored runs by name, newest first, and opens one to show its evidence. (URL `?mode=recorded`, unchanged.) | No | None |

Paid runs (Describe and the verified example) are offered only when all of these hold:
- the server was started with `--live-session`;
- `ANTHROPIC_API_KEY` is set in the server's environment (never typed into the page);
- the optional `live` extra (the Anthropic SDK) is installed.

Otherwise Describe says "Paid runs are unavailable." with the reason, and nothing can be sent or reserved. Each paid run also needs its own confirmation box ticked.

- **The verified example.** The command measures the Docker isolation profile before reserving anything. On any machine other than the qualified development Mac, or if Docker Desktop is not running, it refuses with no paid call. Its task text cannot be edited: a form carrying any Describe field is refused.
- **Describe.** It uses no Docker worker and no HDL tool, so it measures no profile.

## Describe (generation only)

This tab follows custom specification version "2" in [contract demo_v1 §2–§5](../docs/contracts/demo_v1/README.md). Version "1" records ([custom_spec v1](../docs/contracts/custom_spec_v1/README.md)) still open in History.

**The form.**
- **Name** (required): a label for the design, 1 to 80 characters in any language. It is shown in History and on the result, and stored with the run. It is not sent to the API; a module name derived from it is.
- **Description** (required): at most 2,000 characters and 4,000 bytes. Mention widths, timing and reset behaviour if they matter.
- **Advanced options** (optional, folded): a module name (a Verilog identifier of up to 64 characters), the ports (one per line, for example `output [3:0] q`: at least one output, at most 32 ports, no `inout`), and a clock and reset, which need declared ports. Left empty, the module name is derived from the Name and the model chooses the ports.
- Ticking the paid-run box also confirms that the description, the module name and any declared ports are sent to the Claude API, and that everything entered is stored in the runs directory. Do not include secrets.

**A rejected form** starts nothing, writes nothing and reserves nothing.
- It comes back (status 422) with a fixed message next to each problem field, the confirmation box unticked, and Advanced open if the problem is there.
- A field that looks like a credential, or that holds control characters, is cleared rather than shown again.
- A malformed request gets a generic error and none of its text is shown again.

**The result is never PASS, FAIL or UNKNOWN.** There is no trusted checker for a design you describe, so nothing is compiled, simulated or checked. The result page is headed by the Name and shows one of two headlines:
- **Generated — not verified.** The module is shown up front, with Copy code and Download, and the note that nothing compiled, simulated or checked it. When the model chose the ports, the page lists the ports read from the generated module; when you declared them, it says the module matches them.
- **No usable candidate**, with the reason. For example:
  - the reply had no single usable Verilog block;
  - the module does not declare the required module name or ports;
  - it uses a construct the demo does not allow;
  - the provider call failed;
  - no generation request was sent.

  If the stored output was rejected, it appears only inside the attempt details, labelled "Rejected output (not usable)".

**The stored verdict and category** appear only in the run details, labelled as an admission check on which nothing was simulated. The public summary download keeps the usual keys and adds a `custom` block that says the same.

**A run that is incomplete or does not match the contract's outcome table** shows NO VERDICT. A cancelled run is one example.

**The command's exit status** is shown with its custom meaning:
- 1: output rejected before any verification;
- 2: refused or stopped (see its message);
- 3: generated, not verified, or no usable reply;
- 0: would be an inconsistency.

## Jobs, results and History

- **The job page.** An accepted start goes to the job's own page, `/jobs/<job id>`: its name, progress, **Cancel job**, **Refresh status**, and **Back to Describe** with the sentence "The job keeps running; return here from Describe." The page polls the server's status and reloads itself when the job ends.
- **When the job ends.** An ordinary ending opens its result page. A job that needs attention stays on its page with the reason, **View result** (only when a run directory exists), **Back to Describe** and **History**. Attention cases are a refusal (exit 2), a cancellation, an unexpected exit, a command that created no run, and a run whose stored evidence is incomplete. For a paid run the page says to check the ledger's open reservations before retrying.
- **While a job runs**, every tab links to it ("A job is running — View progress"), and starting another is disabled. After an attention ending, Describe and Mock show one line, "The last job needs attention.", with the reason and **View job**.
- **A job page exists only for this server's current job.** After a restart, or once a newer job has replaced it, its address says "This job is not tracked by this server …" and points to History.
- **The result page** (`/runs/<run>`, from History or after a job) shows the headline and its source, then the latest candidate's Verilog (line-numbered, with Copy code and Download). Attempts and run details are folded away. It ends with **Back to Describe** (a fresh, empty form) and **Back to History**.
- **History** lists stored runs newest first, by name: a described circuit's validated Name; otherwise a readable fallback such as "4-bit adder (verified example)" or "4-bit adder · offline mock". Each row shows the time in UTC to the second, the kind and the outcome. Repeated names are told apart by time. Run IDs stay in each result's technical details; no folder is renamed. Above the list, **Latest command details** holds the current job's exit status, cancel steps and output (collapsed normally, open when that job needs attention).

## What the page shows

- **Verdicts come only from evidence.** For the verified example, Mock runs and older stored runs, a verdict (PASS, FAIL or UNKNOWN) is shown only when the stored run inspects complete with the reviewed inspector. Otherwise the page shows "NO VERDICT" and lists the inspection problems. The child's exit status is listed separately and never used as the verdict. A described circuit never gets a verdict (see above).
- **Attempt detail.** Each attempt shows its stages, checker counts, the sanitized feedback sent with a repair, and its candidate RTL.
- **Labels.** Every result says whether it came from a live run or an offline mock. Generated RTL is always labelled `model_generated`.
- **Downloads.** Only each attempt's `candidate.v` (for a described circuit, also a stored rejected output) and a generated public summary can be downloaded. Logs and trusted checker files are never offered.
- **Budget.** Describe shows the remaining local budget above each confirmation box; "Settings, budget and what is stored" has the full figures. A fresh ledger shows US$20.00 in total and US$5.00 per session; earlier commitments reduce it, and exact sub-cent amounts are kept, for example `US$19.994904`. This is an estimate kept on this machine, not an Anthropic account balance.
- **Layout.** A simple, light page (dark when the system asks for it), in one column. Each verdict has its own word and icon shape, so colour is never the only cue. Long names wrap. Candidate code is plain escaped text: its rendering time grows only linearly with the 64 KiB preview. There are no external fonts or assets, no inline styles or scripts, and the script uses `textContent` only; its only additions are status polling and the "Copy code" button. The screenshots in [docs/demo/screenshots/ui-r2/](../docs/demo/screenshots/ui-r2/) and [ui-r1/](../docs/demo/screenshots/ui-r1/) show the **earlier, pre-v1 page** (four modes, no job page).

## Safety properties

Each property below has a test in [tests/unit/](../tests/unit/): mainly `test_demo_app.py`, `test_demo_v1_pages.py`, `test_demo_v1_cancel.py` and `test_demo_v1_display.py`.

**Nothing starts by accident.**
- Loading, refreshing or navigating the page, status polling and downloads are all read-only. Only the two form submissions, a start and Cancel, change anything.
- At most one job runs at a time.
- Each form carries a one-time code, used up as soon as the form is accepted for checking. The same form sent again (a refresh, a double click, or a page brought back by the browser's Back button) is refused as already submitted and starts nothing.
- **Back to Describe** gives a fresh, empty form with the box unticked. The paid-confirmation boxes also opt out of the browser's form restoration (`autocomplete="off"`), so a page the browser reloads on Back does not come back with consent already given.

**Cancel** stops only the job whose page it is on. The form names its job, and the server cancels only if that job is still the one running; an old job page's Cancel never stops a newer job ("That job is no longer running, so nothing was cancelled."). Then:
- the CLI gets SIGINT immediately; if it is still running, SIGTERM after 45 seconds, then SIGKILL after another 45 seconds;
- after an interrupt, the CLI keeps the partial evidence. A paid run's spend reservation stays open and counts in full against the session until it is resolved (DECISIONS LD-D4);
- for the verified example, the CLI's interrupt handling tries to remove its worker container within a bounded cleanup allowance, but that is an attempt, not a guarantee. If Docker is unavailable or stops responding, the cleanup can fail; after SIGKILL it never runs, and the page says so.

**After a cancelled, failed or forced verified-example run, check for a leftover worker before the next run.** List them with `docker ps --all --filter label=verilog-copilot.isolated-worker`; the isolated backend itself uses this check, and there should be none. Remove only containers that this check lists, and only after the job has stopped.

**Stopping the server** (Ctrl-C, SIGTERM or SIGHUP) first stops a running or cancelling job the same way and waits for its command, for at most the two grace periods plus a few seconds. Pressing Ctrl-C again during that wait does not cut it short. If the command still cannot be confirmed stopped, the server says so, names its pid and exits with status 1.

**Requests from elsewhere are refused.**
- Each request must address the server as `127.0.0.1:<port>` or `localhost:<port>`.
- Each form submission must come from the page itself and carry the page's random token and a one-time code. The page uses `Referrer-Policy: same-origin`, so the browser sends the page's real origin with these submissions; a submission with `Origin: null` or from another origin is refused.
- The page loads no external resources and runs no inline script.
- All stored and model text, and every name, is escaped before display.

**The API key is never displayed.** Only a paid run's child process inherits it, and any captured command output is redacted.

**Stored runs are treated as untrusted.**
- A run is only ever a plain directory directly under the runs directory; symlinks are refused.
- Candidate bytes are re-hashed when they are read.
- A run of another kind is shown as not inspected.

## Tests

```sh
.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_demo_app.py tests/unit/test_demo_v1_pages.py \
  tests/unit/test_demo_v1_cancel.py tests/unit/test_demo_v1_display.py \
  tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py
```

- **Unit tests:** they use fake child commands and fake providers, so no API key, network, Docker or Icarus is needed.
- **Integration tests:** the server-exit test runs the real server process with a fake child; the mock test runs the real offline command and host Icarus, and skips when `iverilog`/`vvp` are not on `PATH`.

## Limitations

- **Limited real-model evidence.** On December 4, 2026, one authorized verified-example run passed on its first attempt, with no repair ([live-run review R2](../docs/reviews/M3L6_LIVE_RUN_REVIEW_R2.md)). On December 6, one user-initiated Describe run recorded a successful live custom generation and inspects complete ([evidence note](../docs/demo/LIVE_CUSTOM_RUN_2026-12-06.md)); it remains **Generated — not verified**, with no compilation or simulation. Automated Describe tests use fake providers. A real repair through the page has not been seen, and further paid rehearsals need their own authorization.
- **Browser evidence for the v1 page is a scripted headless Chrome rehearsal, not a person using a browser.** On December 5, 2026, the installed Chrome (headless) was driven over the DevTools protocol against the real server and CLI with a fake provider: the Describe flow, Copy and Download, Back and Forward, the keyboard order, a 390-pixel viewport, Mock, Cancel in two tabs, a refusal and a server restart ([V1-E handoff](../docs/reviews/M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md)). Before an audience, rehearse once by hand on the demo machine. The earlier page was checked natively by Codex ([C2b review R4](../docs/reviews/M3L7_C2B_DISPLAY_REVIEW_R4.md)); during that review Chrome sometimes showed a blank content area while the server still returned the page, and the cause is unverified.
- **The budget figures briefly take the ledger lock.** They are read only on a full page load when no job is running, and the read takes the same lock as a paid run. A CLI `live-verify` started at that exact moment is refused before any spend.
- **Progress during a run is coarse.** It shows which stage files exist so far. Details appear when the run ends.
- **No pre-fill.** "Edit and generate again" (contract V1A-P11, optional) is not implemented; Back to Describe always gives an empty form.
- **History names to the second.** Two runs with the same name in the same second look alike; their run IDs differ in the details.

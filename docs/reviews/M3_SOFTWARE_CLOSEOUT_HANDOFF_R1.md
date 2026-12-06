# M3 Non-FPGA Software Closeout — Status Text (N1) and LD-AC1–LD-AC12 Matrix, Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3_SOFTWARE_STATUS_REVIEW_R1.md](M3_SOFTWARE_STATUS_REVIEW_R1.md):
- finding **M3-STATUS-R1-N1** (Minor), in §1;
- §4 item 2 (the final software acceptance matrix), in §2.

**Authorization:** the user's "codex reviewed continue" after that review. This is documentation only. **No paid call, FPGA work, commit, push or tag change.**
**Status:** this is the implementer's mapping, and it awaits Codex review. **It is not an approval or a closeout:** Codex reviews the final matrix (status review §4 item 2).

**Evidence labels used below:**

| Label | Meaning |
| --- | --- |
| **Codex-executed** | Independently run in the cited, dated Codex review. |
| **Claude-reported** | Run by the implementer and not independently repeated. |
| **New (Claude)** | Run by Claude Code for this handoff, on December 5, 2026. |

The kind of evidence is named in each case: real API, fake provider, mocked HTTP transport, controlled fixture, or real isolated worker.

## 1. M3-STATUS-R1-N1: active status text

The review named three places. A sweep for stale wording found a fourth, the root README's demo row. The LD-AC12 check (§2) found two more instruction gaps, which were also fixed. That row still said "L5" and listed three modes. The sweep searched for "awaits review", "awaiting review", "still pending", "walkthrough … pending", "checked only by the implementer" and "is still required". It covered:
- `README.md`;
- `demo/README.md`;
- `docs/demo/LIVE_DEMO.md`;
- `docs/contracts/live_demo_v1/README.md`;
- `docs/contracts/custom_spec_v1/README.md`.

| File | Before | After |
| --- | --- | --- |
| [demo/README.md](../../demo/README.md) Limitations, the rendering bullet | "Rendering was checked only by the implementer … independent rendered review is still required." | Says what Codex rendered natively and what it did not:<ul><li>**Rendered (C2b R4, Chrome):** the custom form and both outcomes, Recorded, focus, copy and downloads.</li><li>**Not rendered natively:** the redesigned Live and Offline panels, which were reviewed from source and implementer screenshots (UI R2).</li><li>**Earlier page:** the L5 page was checked in Safari (L5 R3).</li></ul>The intermittent blank-content risk is kept, with its cause unverified, and the manual rehearsal is recommended. |
| Same file, the described-circuit bullet | "…browser walkthrough (paste, keyboard, focus) is still pending (C2a review R2, N1)." | The walkthrough was done by Codex with a fake provider in C2b R4, which closed C2A-R2-N1. There is still no real described-circuit run, and C3 needs its own authorization. A real result would still be "generated, not verified". |
| [custom_spec_v1/README.md](../contracts/custom_spec_v1/README.md) status line | "C2b is implemented and awaits review" | C2b is approved with non-blocking issues (R3), and R4 closed C2a's N1. C1–C2 are implemented and technically reviewed. This is **not team adoption**: the title keeps "proposed", and LD-P29–LD-P36 and Q-C1–Q-C4 keep their labels. There has been no real run, and C3 needs its own authorization. |
| [DECISIONS.md](../DECISIONS.md), end of the L7 section | — | **Appended** a dated current-status note. It lists each slice's approving review and states that the evidence is fake-provider or mocked only. It says the proposals stay **proposed** (not adopted) and that no paid call is authorized. The December 4 snapshot and every LD-P row are unchanged. |
| [README.md](../../README.md), "Local demo webpage" row | "Implemented and reviewed (L5) … live, offline mock and recorded modes" | "(L5–L7)" with four modes. Describe a circuit is described as generation only and never verified, tested with fake providers only, with no real request made. Adds a C2b R4 link. |
| [demo/README.md](../../demo/README.md), the sentence after the mode table (LD-AC12) | "Each live run also needs the confirmation box ticked. The command measures the Docker isolation profile before reserving anything…" | The confirmation sentence covers both modes. The profile measurement is now scoped to **Live Claude**, and a new line states that Describe a circuit uses no Docker worker or HDL tool, so it measures no profile. Checked in `cli.py`: `_cmd_live_generate` (line 549 onward) has no profile, isolation or gate step. |
| [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) §1, "What the demo may and may not claim" (LD-AC12) | The table listed only Offline mock, Recorded and Live Claude | Added one **Describe a circuit** row. It shows one generation with no repair, the "Generated — not verified" result, and that the mode is fake-provider-tested only, with no real run and C3 needing its own assignment. It is **not** verified hardware: nothing is compiled, simulated or checked, there is never a PASS, and a stored admission `fail` comes from an extraction, interface or policy check, not a simulation. |

**Not changed:**
- historical reports and handoffs;
- LD-P labels;
- `M3_LIVE_DEMO_PLAN.md`;
- ROADMAP line 179 (Codex's next-work line);
- any application, test, fixture or contract-record file.

**Checks:**
- Every relative link in the first four edited files resolves: **144 links, 0 broken**. The handoff, index and ROADMAP also resolve, with 0 broken.
- `git diff --check` is clean on every edited file.
- No test reads these Markdown files. Tests read only the JSON examples in `docs/contracts/live_demo_v1/` and `generation_v1/`.

## 2. LD-AC1–LD-AC12 acceptance matrix

The criteria are from [M3_LIVE_DEMO_PLAN §8](../milestones/M3_LIVE_DEMO_PLAN.md#8-test-matrix-and-final-software-acceptance). In the Status column:
- "Evidenced" means the cited reviews independently executed checks covering the criterion within the stated scope.
- It does **not** mean currently re-qualified unless it was rerun.

| ID | Status (implementer's mapping) | Evidence (attribution, date, kind) | Remaining limits |
| --- | --- | --- | --- |
| **LD-AC1** regressions, full suite with/without Icarus | **Evidenced, current tree:** latest Codex-executed full suite plus a new no-host run (§3) | <ul><li>**Codex-executed:** 2771 passed, no skips ([C2b R2](M3L7_C2B_DISPLAY_REVIEW_R2.md), Dec 5).</li><li>**Claude-reported:** 2774 passed, no skips, on today's unchanged source ([C2b handoff R3](M3L7_C2B_DISPLAY_HANDOFF_R3.md)).</li><li>**Latest Codex no-host-Icarus full suite:** 2193 passed / 97 skipped ([L5 R3](M3L5_DEMO_REVIEW_R3.md), Dec 2), on an older tree.</li><li>**New (Claude), §3:** the no-host-Icarus full suite on the current tree gave **2677 passed / 97 skipped**. Every skip is "iverilog and/or vvp not found on PATH".</li></ul> | The current-tree no-host total is Claude-reported until Codex repeats it. No Docker-off or SDK-hidden full suite was run on the current tree; the latest is L4b R3 (Docker-off 2196/33, Dec 1). |
| **LD-AC2** adapter: initial and repair calls, exact model and effort, deterministic text, no ignored parameters or retries | **Evidenced (offline)** | **Codex-executed:** adapter suite 137 passed, SDK-hidden 29/108, independent probes 15 passed ([L2a R3](M3L2A_ADAPTER_REVIEW_R3.md), Nov 23). The L2a R1/R2 findings (body bound, overall deadline, client lifetime, malformed stream) were fixed and verified. Kind: mocked HTTP transport and fake SDK. | Real model identity, refusal and usage formats are seen only in the single real run (AC11). Minor L2a-R3-N1 (cleanup allowance on the final host) is in that review. |
| **LD-AC3** fake-transport error coverage, no secret in errors, counted attempts | **Evidenced (offline)** | Exercised over a mocked transport and reviewed in [L2a R1](M3L2A_ADAPTER_REVIEW_R1.md) to [R3](M3L2A_ADAPTER_REVIEW_R3.md). **New (Claude) keyword check** of `tests/unit/test_anthropic_provider.py` (counts of test names or literals matching each category, not a coverage proof): auth 3, quota/rate 5, connection 10, read timeout 7, deadline 7, malformed or invalid 12, refusal 14, truncation or max_tokens 4, cancel or interrupt 9, non-text 3. Unknown usage is handled in the adapter, service, ledger and inspection tests, and is a stated limit in L4b R3. `sdk_calls` is stored per attempt and checked in later tests, for example C2b handoff R3's before-dispatch case. | Real network timing and real quota behaviour are not exercised. |
| **LD-AC4** zero model-RTL launches when isolation is missing or unqualified | **Evidenced (offline, with real refusals)** | **Codex-executed:** closed-gate refusal before reservation, with a process-dispatch spy ([L4a R1](M3L4A_SERVICE_REVIEW_R1.md), Dec 1); the model-output gate on the real host ([L3 R2](M3L3_ISOLATION_REVIEW_R2.md), Nov 30); real mismatching identities refused. Custom runs launch no HDL tool: "generated-not-verified and no HDL" is met ([C1c R1](M3L7_C1C_CLI_REVIEW_R1.md)). | The default local M1 gate is unchanged. Only the one adopted profile (LD-D5) opens the gate. |
| **LD-AC5** worker qualification and probes; hashes recorded | **Evidenced on one host, dated** | **Codex-executed:**<ul><li>filesystem, network, secret, resource and cancellation probes ([L3 R2](M3L3_ISOLATION_REVIEW_R2.md), Nov 30);</li><li>the exact profile `f7a96dc7…0e952` (`docker-desktop-icarus-v1`; Docker 29.9.3 linux/arm64; image `bfe3fe13…`; worker Icarus 11.0) reproduced ([registry R1](M3L3_REGISTRY_REVIEW_R1.md), Dec 1);</li><li>the profile re-measured for the real run ([live-run R2](M3L6_LIVE_RUN_REVIEW_R2.md), Dec 4).</li></ul> | This is **dated** qualification for a single Mac (LD-D5). It was not re-measured for this handoff, and no other host is qualified. |
| **LD-AC6** real isolated pass, compile error, mismatch, timeout and incomplete-checker outcomes; failures never pass | **Evidenced (controlled fixtures in the real worker)** | **Codex-executed:** reviewed fixture outcomes with host parity, and attach, capture, exit and signal faults normalized to infrastructure failure ([L3 R2](M3L3_ISOLATION_REVIEW_R2.md)). Inspector refusals: L4b R1 found that re-hashed, edited run copies were accepted; L4b R2 and R3 verified the fixes, retaining 26 prior reviewer assertions ([L4b R1](M3L4B_INSPECT_CLI_REVIEW_R1.md), [R3](M3L4B_INSPECT_CLI_REVIEW_R3.md)). | The fixtures are team-authored texts labelled `model_generated`. The only real model candidate passed (AC11). |
| **LD-AC7** controlled path: success, cycle, two-repair exhaustion, budget stop, non-repairable; evidence survives | **Evidenced (fake provider with the real worker)** | **Codex-executed:** pass, repetition, exhaustion, insufficient time or artifacts, blocked execution and non-repairable outcomes "met in tested cases". Combined SDK, mock-HTTP and real-worker cases: 3 passed ([L4a R1](M3L4A_SERVICE_REVIEW_R1.md)). Stored-evidence inspection is in [L4b R3](M3L4B_INSPECT_CLI_REVIEW_R3.md). | **This is controlled repair, not a real model repair.** The heavy-JSON-escaping budget case may end as a storage error rather than a graceful stop, a limitation disclosed in L4a R1. |
| **LD-AC8** provider-visible requests carry only public material; positive control | **Evidenced** | **Codex-executed:** sentinel scan of the repair-request provider view, with a positive control, for scripted and real compiler output; mismatch feedback never carries the nonce ([L4a R1](M3L4A_SERVICE_REVIEW_R1.md)). For the real run, the saved prompt equals the rendered public task, and a secret-pattern scan found no match ([live-run R2](M3L6_LIVE_RUN_REVIEW_R2.md)). Custom prompts carry only the user's description, between fixed delimiters, and the declared interface ([C1a R1](M3L7_C1A_RECORDS_REVIEW_R1.md)). | The secret scan is a bounded heuristic (live-run R2 §2). No real repair request exists to scan. |
| **LD-AC9** UI uses the same service; no duplicated jobs or bypassed reservation; honest cancel | **Evidenced (offline, real server)** | **Codex-executed:**<ul><li>automated, real-server and natively rendered Start, duplicate safety, Cancel/NO VERDICT and shutdown ([L5 R3](M3L5_DEMO_REVIEW_R3.md), Dec 2);</li><li>custom POST transport, limits and one-job start ([C2a R2](M3L7_C2A_INPUT_REVIEW_R2.md));</li><li>a native over-limit submission created no job ([C2b R4](M3L7_C2B_DISPLAY_REVIEW_R4.md)).</li></ul>The one real page run was reserved and settled in the ledger ([live-run R2](M3L6_LIVE_RUN_REVIEW_R2.md)). | Cancelling during a **real** API request has not been exercised. |
| **LD-AC10** escaping, safe downloads, keys never exposed, local only | **Evidenced (offline)** | **Codex-executed:**<ul><li>escaping, downloads and loopback boundaries ([L5 R1](M3L5_DEMO_REVIEW_R1.md) and [R3](M3L5_DEMO_REVIEW_R3.md));</li><li>custom field and credential-pattern refusals ([C2a R2](M3L7_C2A_INPUT_REVIEW_R2.md));</li><li>native downloads byte-identical to the stored candidate and summary ([C2b R4](M3L7_C2B_DISPLAY_REVIEW_R4.md)).</li></ul> | Bounded tests and heuristics only; no external security audit. |
| **LD-AC11** at least one real generation verified in the qualified worker; live repair labelled separately | **Met for the one-generation requirement; live repair pending; custom real run not made** | **Codex-executed:** one real `claude-opus-5-5` `adder4` generation. It passed 256/256 in the qualified worker with **zero repairs**, settled at 3076 micro-US$ (about US$0.003). A fresh worker repeat also passed ([live-run R2](M3L6_LIVE_RUN_REVIEW_R2.md), Dec 4; follow-ups [R3](M3L6_LIVE_RUN_REVIEW_R3.md)). | <ul><li>**No real repair:** no actual failed candidate has been repaired by a real model, and all repair evidence is controlled (AC7).</li><li>**No real described-circuit request:** C3 is optional and unauthorized.</li><li>One sample is not a pass rate.</li></ul> |
| **LD-AC12** setup, CLI and UI instructions match implemented commands and versions; handoff and independent review; no FPGA or checkpoint claim | **Implementer check done (§3); awaits Codex review** | **New (Claude):** the `--help` output of `live-generate` (including `--spec`), `live-verify` and `demo.app` matches the commands, options and defaults documented in `demo/README.md`, `docs/demo/LIVE_DEMO.md` and `README.md`. The demo's custom argv in `demo/jobs.py:189` matches the README's mode table, which abbreviates `--config`, `--session` and `--ledger-dir`. Two instruction gaps were found and fixed (§1): the README's profile sentence now covers Live Claude only, and the runbook's mode table gains its custom row. The SDK pin is `live = ["anthropic==2.13.0", …]` in `pyproject.toml`; the real run's environment recorded `anthropic` 2.13.0 ([live-run handoff R1](M3L6_LIVE_RUN_HANDOFF_R1.md)), and 2.13.0 is installed today. Earlier, **Codex-executed:** documented commands and 56 links checked ([readiness R1](M3L6_READINESS_REVIEW_R1.md)). | Fresh installation and setup steps were **not re-executed** for this handoff, so they stand on readiness R1 and the L3 setup evidence. **No claim** is made that FPGA AC13/AC14, full M3 or an academic checkpoint is complete. |

**Overall:** each criterion has evidence within the scope stated in its row. Read together, the matrix supports a **software** closeout **with these open items**:
1. no real live repair (a claim that stays pending, not a gap in LD-AC11's one-generation requirement);
2. no real described-circuit run (C3 is optional);
3. the clean manual demo-host browser rehearsal (§4);
4. proposal adoption by the team.

That conclusion is Codex's to make in the next review.

## 3. Commands and results (all offline; `ANTHROPIC_API_KEY` unset; no network request)

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/closeout`.

| Command | Result |
| --- | --- |
| `shasum -a 256 demo/app.py demo/views.py tests/unit/test_demo_app.py` | `193fbb3e…3bd093`, `ef638497…`, `52aaf099…72b`: unchanged from C2b handoff R3 and the status review. |
| `env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-noicarus --junitxml=$S/noicarus.xml` (the `PATH` form used in L5 R3) | **2677 passed, 97 skipped in 248.17 s, exit 0.** junit: tests 2774, failures 0, errors 0, skipped 97. **Every one of the 97 skips** reports "iverilog and/or vvp not found on PATH". 2677 + 97 = 2774, the same total as the Claude-reported normal suite. The run log is `$S/noicarus.log`. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (afterwards) | Empty, exit 0: no workers left. |
| `.venv/bin/python -m verilog_copilot live-generate --help`, `… live-verify --help`, `.venv/bin/python -m demo.app --help` | Exit 0. Compared with the docs as in the LD-AC12 row. Output is saved in `$S/help.txt`. |
| `.venv/bin/python -c "import sys,anthropic,pytest; …"`, `iverilog -V`, `docker info --format '{{.ServerVersion}}'` | Python 3.14.6, `anthropic` 2.13.0, pytest 9.2.0, host Icarus 13.0, Docker 29.9.3, observed today. Dated evidence: live-run handoff R1 recorded `anthropic` 2.13.0 and host Icarus 13.0; live-run R2 recorded the worker's Icarus 11.0, Docker 29.9.3 and profile `f7a96dc7…`. |
| Link and whitespace check over the four edited docs (a Python relative-link resolver plus `git diff --check`) | 144 links, 0 broken; whitespace clean. |

**Not run:**
- the normal full suite: the source is byte-identical to the Claude-reported 2774 run, and the review warned against redundant campaigns;
- Docker-off and SDK-hidden full suites;
- any browser session;
- any paid or real API request;
- any worker re-qualification;
- fresh installation or setup steps.

## 4. Open items for the user and team (not acted on)

1. **Clean manual demo-host rehearsal** (status review §4 item 1). The user has not done one. It is an open, non-blocking risk. It needs no key and costs nothing. It can use the fake child from the C2b handoffs:
   ```sh
   cd /Users/ycw/Desktop/Capstone
   env -u ANTHROPIC_API_KEY .venv/bin/python /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal/serve.py /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal 8799
   ```
   Then open `http://127.0.0.1:8799/?mode=custom`. Module `counter4` gives a generated result; any other name gives an interface rejection. The scratchpad may be cleared by a reboot. If the blank page recurs, record:
   - browser and version;
   - route;
   - server log;
   - console.
2. **Optional C3** (a real described-circuit run): needs a separate budgeted authorization.
3. **Real live repair:** only if a live-repair claim is wanted, with an actual failed candidate and no forced or mislabeled failure.
4. **Team adoption** of LD-P29–LD-P36 and Q-C1–Q-C4, and named owners (Q01).
5. **Publication:** the reviewed working tree is uncommitted at HEAD `5d02350`. A commit or push needs a separate authorization.

FPGA AC13/AC14 remain separately required for full M3 and are outside this work.

## 5. Files changed

| File | Change |
| --- | --- |
| `demo/README.md` | The two Limitations bullets (rendering; described circuit), and the sentence after the mode table on measuring the profile |
| `docs/contracts/custom_spec_v1/README.md` | The status line only |
| `docs/DECISIONS.md` | One appended dated current-status note |
| `README.md` | The "Local demo webpage" status row only |
| `docs/demo/LIVE_DEMO.md` | One Describe a circuit row in the §1 mode table |
| `docs/reviews/M3_SOFTWARE_CLOSEOUT_HANDOFF_R1.md` | This handoff (new) |
| `docs/reviews/README.md` | One status line and one handoff row |
| `docs/ROADMAP.md` | The claim row and one dated sentence |

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

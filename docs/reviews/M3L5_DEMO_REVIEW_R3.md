# M3 Live Demo L5 — Independent Correction Review R3

**Date:** December 2, 2026 (America/New_York)  
**Milestone/slice:** M3 live demo L5, thin localhost webpage  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — L5 software in the tested scope**  
**Reviewed handoff:** [M3L5_DEMO_HANDOFF_R2.md](M3L5_DEMO_HANDOFF_R2.md)  
**Earlier reviews:** [R1](M3L5_DEMO_REVIEW_R1.md), [R2](M3L5_DEMO_REVIEW_R2.md)

## 1. Conclusion and scope

The original Important findings **M3L5-R1-I1 and M3L5-R1-I2 are independently verified fixed**, and the original Minor cleanup-guarantee finding **M3L5-R1-N1 is fixed**. No remaining verified Important or Critical L5 defect blocks the next bounded software step. Two Minor follow-ups are recorded below.

Reviewed the actual app/job-manager changes, appended unit tests, new real-server-process tests, cleanup documentation and decision note against the shared specification, architecture, roadmap, team responsibilities and live-demo plan. Used the user-selected UI UX Pro Max guidance for keyboard focus, status clarity and rendered-interface review. The fixed stdlib/CLI architecture remains consistent with LD-D6; no second repair controller or provider implementation was introduced.

Compared hashes with the independent R2 inventory. Changed application files are only `demo/app.py` and `demo/jobs.py`; changed existing tests are only `tests/unit/test_demo_app.py`, with new `tests/integration/test_demo_server_exit.py`. `demo/README.md`, the dated decision note and handoff/navigation documents are the other submitted changes. Production `src/`, `demo/views.py`, static assets, trusted fixtures, packaging and previous reports are preserved. A scratch reconstruction of the original app/job manager matches the independently saved R1/R2 hashes exactly; its diff confirms the correction scope.

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review covers the current uncommitted working tree. Approval is for the tested software/interface, offline mock, mocked-HTTP and reviewed-fixture execution scope. **It does not establish actual live API generation/repair, L6 acceptance, faculty-checkpoint completion or full M3/physical FPGA completion.**

## 2. Independently executed tests

Existing Python 3.14.6 environment, host Icarus and the already-running Docker runtime/worker. No dependencies, images or tools were installed, built or pulled. Let `S=/private/tmp/capstone-l5-r3-uutxd68i`. All current-source commands ran from the repository root with:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Logs were captured in `$S/<name>.log`.

| Name / selection | Independent result |
| --- | --- |
| `full`: entire suite | **2290 passed, 0 skipped**, 275.77 s |
| `no-icarus`: entire suite with `PATH=/usr/bin:/bin` | **2193 passed, 97 skipped**, 213.42 s; all skips explicitly require missing host `iverilog`/`vvp` |
| `focused`: `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **61 passed**, 45.16 s: 53 unit, 6 real-server-process, 2 real offline CLI/host-Icarus cases |
| `original-shutdown`: `/private/tmp/capstone-l5-review-3xhtxsdb/test_review_probes.py -k shutdown` | **1 passed, 1 deselected**, 2.91 s; original independent I2 assertion unchanged |
| `old-negative`: two current regression controls against exact reconstructed R1 source | **2 expected failures**, 7.66 s; details below |

The full-suite JUnit XML confirms all **33 worker cases passed without skips**: 28 isolated-worker cases and 5 live-verification worker cases, including the real adapter + mocked HTTP + real worker repair regression. After both full runs, `docker ps -a --filter label=verilog-copilot.isolated-worker -q` exited 0 with empty output: **0 leftover labelled containers**.

For the old-source controls, inspected and ran the handoff's scratch-only `rebuild_r1.py` into `$S/rebuilt-r1`, verified both reconstructed hashes against the independent earlier inventory, and inspected the resulting diff:

```text
app.py   a2a73ce204659dc4823d5123ba464b57b0e53b4d7224d8796373c3b0ddddf3dc
jobs.py  c8cef2cf55ce159697347bdf634df94027b9a7fc4a45daaec48ae640aa2267db
```

Ran pytest from that scratch root with `PYTHONPATH="$S/rebuilt-r1:/Users/ycw/Desktop/Capstone/src"`, the same common flags and these exact node IDs:

```text
tests/unit/test_demo_app.py::test_the_referrer_policy_keeps_the_real_origin_on_the_pages_own_form_posts
tests/integration/test_demo_server_exit.py::test_stopping_the_server_while_a_job_is_cancelling_waits_for_the_command[sigterm]
```

The first fails on the old `no-referrer` header. The second fails specifically because the old server exits while its child remains alive, not merely because a new return value/message is absent. The process-test fixture kills the old-control child afterward; its PID was independently confirmed gone. These are expected failures of obsolete scratch source; neither occurs on the corrected source.

**Not independently rerun:** the complete 13-failure old-source matrix, the 23-mutant campaign, SDK-hidden or isolation-disabled full suites. Their handoff counts remain implementer evidence. No paid API call, actual model output, external live-provider request, synthesis or FPGA execution was performed.

## 3. Independent rendered and run evidence

Started the actual `.venv/bin/python -u -m demo.app` on loopback port 8769 with fresh scratch runs/ledger directories, no live session, and no Anthropic credentials in the server environment. Interacted through native Safari using the computer-use tool; did not substitute headless scripts for this independent browser check.

| Browser action | Independently observed result |
| --- | --- |
| Fresh offline form submission, default `syntax-error-then-correct` | POST returned **303** and created exactly one run. Actual reviewed offline CLI/host Icarus completed with exit 0. Rendered **Offline mock PASS**, initial compile error, repair PASS, **256/256 checks, 0 errors**, public diagnostics and candidate links. This directly closes the Safari failure from R1. |
| Refresh and Back after that run | No additional start POST or run. Safari's restored page can show its earlier cached view; loading the current page retrieves current manager state. |
| Keyboard fixture selection and Start | Selected `timeout-not-repaired` by typing in the native select; used Safari Option-Tab to focus Start and Enter to submit. Visible focus indicators were present. |
| Timeout run allowed to finish | Rendered **Offline mock UNKNOWN**, `simulation_timeout`, no asserted pass; exit 3. |
| Second timeout run, then actual browser Cancel | POST `/cancel` returned **303**. Actual offline CLI exited **130**, with SIGINT recorded. Page rendered **Offline mock NO VERDICT** and explained missing `result.json`/incomplete evidence. |
| Recorded list and saved passing run | Clearly labelled read-only stored evidence with no new inference/execution. Passing run retained its offline provenance, attempts, checker count and allowlisted download links. |
| Desktop and enlarged-text layout | Readable labels/code, text plus icon status, visible keyboard focus. Browser zoom exercised reflow from two columns to a stacked workspace without visible page-wide clipping in the observed view. Zoom was restored afterward. This is not a measured 375/390 px device test. |

Server logs and saved directories independently confirm **three start POSTs, one Cancel POST and exactly three runs**: one pass, one timeout/unknown, one interrupted run without a result. No live job or spend ledger was created. Artifact names/timestamps use UTC and can show December 3; the review's local date is December 2.

Separately performed read-only HTTP GETs for the actual passing run's public summary and attempt-1 candidate. Both returned 200; summary parsed as JSON, and downloaded RTL exactly matched its stored bytes/hash `a2aa7671…`. Those GETs created no additional run. A first scratch comparison used an incorrect fixed sample-directory name; corrected the probe to locate the stored generated sample ID and reran successfully. This was a review-harness path error, not an application failure. Browser download links were rendered; the actual download-body comparison used HTTP, not a browser save dialog.

The first attempt to click Cancel occurred after its timeout run had already finished; that attempt does not count as cancellation evidence. The subsequent keyboard-started run was successfully cancelled while running, as described above. Native automation occasionally lost accessibility references; refreshed/reopened only the review tab rather than inferring a product defect from tool state.

Closed the review tab, restored zoom, stopped the scratch server normally, observed `stopped.` and confirmed its port was closed. Dark mode, reduced motion, screen-reader operation, measured mobile widths, actual double-click browser submission and final-failure browser walkthrough were not independently repeated. Existing automated negatives cover duplicate submission, one-job enforcement, hostile origins, secret handling, escaping, downloads and failed-result rendering; implementer's additional Chrome walkthroughs remain separately labelled evidence.

## 4. Closure of previous findings

| Previous ID / severity | Status | Independently verified basis |
| --- | --- | --- |
| **M3L5-R1-I1 — Important: browser form rejected** | **Fixed** | [app.py:79](../../demo/app.py#L79) uses `Referrer-Policy: same-origin`. Actual Safari Start and Cancel work. Host, origin, Fetch-Site, token and nonce checks are unchanged; the null-origin negative passes. The old-header regression fails against the exact earlier source. The obsolete null-Origin success assertion is intentionally not required to pass: null origins must still be refused. |
| **M3L5-R1-I2 — Important: shutdown skips cancelling job** | **Fixed** | [jobs.py:233](../../demo/jobs.py#L233) marks closing, handles running/cancelling/finished/idle states, waits and has a bounded fallback; [app.py:610](../../demo/app.py#L610) handles server-exit waiting and repeated signals. Original independent probe now passes. All six actual-server-process cases and the new ready-synchronized unit cases pass. The server-exit behavioral control fails on the old source. |
| **M3L5-R1-N1 — Minor: cleanup guarantee too strong** | **Fixed** | [demo/README.md:59](../../demo/README.md#L59) now describes bounded cleanup attempts, runtime failure, labelled leftovers and reservation reconciliation honestly. No worker-cleanup guarantee is inferred from successful tests. The timing clarification below is a separate Minor issue. |

R2 introduced no new application defect; its open findings are the same three IDs now closed. Earlier backend/service/reader approvals and their documented limits remain intact. No trusted checker, expected result or execution gate was weakened to obtain a pass.

## 5. Non-blocking findings

### M3L5-R3-N1 — Minor: Cancel resets the workspace to Live mode

**Status:** verified; deferred polish. **Reference:** [app.py:529](../../demo/app.py#L529).

The Cancel redirect omits `mode`, so cancelling an offline mock opens the default Live tab. Reproduced in Safari. The job/result panel still correctly says Offline mock, and no new call is started; this is not a provenance or spending bypass. It is distracting during a demonstration.

**Recommendation:** preserve the cancelled job's validated kind when choosing the redirect mode, and add a small regression for cancelling an offline job. Do not accept an arbitrary redirect target or introduce automatic fallback/start behavior. This does not block L6 readiness work.

### M3L5-R3-N2 — Minor: first cancellation signal timing is ambiguous in README

**Status:** verified wording issue; deferred. **Reference:** [demo/README.md:57](../../demo/README.md#L57).

“SIGINT, then SIGTERM, then SIGKILL, each after a 45-second grace period” suggests the initial SIGINT is delayed. [jobs.py:207](../../demo/jobs.py#L207) sends it immediately; subsequent escalation waits one grace period each.

**Recommendation:** say “SIGINT immediately; if still running, SIGTERM after 45 seconds, then SIGKILL after another 45 seconds.” Keep the documented server-exit margins and cleanup limitations. No application change is needed for this item.

## 6. Acceptance and next step

**L5 software gate is technically approved with the two Minor follow-ups above.** LD-AC9's submission/cancellation requirements now have automated, real-server and independently rendered offline evidence. LD-AC10's existing request/evidence/download boundaries remain covered; the changed code preserves them. LD-AC12's L5 commands, handoff and rendered review are supported within the explicit environment/coverage limits above.

The new regressions test the important behaviors, not only the changed signatures: ready markers prevent early-signal races; an already-cancelling child must be stopped before shutdown returns; real server exit must leave no synthetic command; repeated interrupts cannot abandon the wait; null/foreign origins remain rejected. Some return-value/message assertions additionally pin the new reporting contract and should not be presented as independent behavioral proof by themselves.

**Next bounded task for Claude Code:** L6 readiness and rehearsal under its own exact-file claim. Carry the two Minor follow-ups into a small claimed polish batch or explicitly defer them. Preserve the reviewed configuration, shared CLI/service/ledger and isolation gate; use honest offline/recorded fallback labels. The adopted US$25/US$5/US$1 spending policy is unchanged; actual live work still requires account/quota/data readiness and its explicit budgeted assignment. This review makes no paid request.

**Remaining acceptance:** LD-AC11 needs authorized actual API generation linked to qualified isolated verification; any live-repair claim needs actual repair evidence rather than mock mechanics. L6 rehearsal/demo evidence, proposal adoption where required and physical FPGA G1/AC13–AC14 remain separate. Q05 qualifies only LD-D5's exact single-Mac Icarus profile; no other host or synthesis/FPGA tool is approved by these tests. Full M3 and the professor's end-to-end baseline must not be declared complete from this L5 review.

**Follow-up acceptance for N1/N2:** cancelling an offline run retains the offline mode without a new job; live cancellation remains correctly labelled; documentation matches immediate SIGINT and bounded escalation. No blocking correction or additional full-suite rerun is required merely to begin separately scoped L6 readiness work.

**Review edits and preservation:** this new report, review-index current status/new row and roadmap current-next-work/ownership entry only. Application/test/fixture files, earlier reports/handoffs, personal instructions and Git refs are unchanged by this review. No install, build, pull, actual model generation, paid call, commit, push or tag change.

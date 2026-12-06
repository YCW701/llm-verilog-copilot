# M3 Live Demo L5 — Independent Review R1

**Date:** December 2, 2026 (America/New_York)  
**Milestone/slice:** M3 live demo, L5 thin localhost webpage  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED**  
**Reviewed handoff:** [M3L5_DEMO_HANDOFF_R1.md](M3L5_DEMO_HANDOFF_R1.md)

## 1. Scope and conclusion

Reviewed `demo/app.py`, `demo/jobs.py`, `demo/views.py`, both static assets, `demo/README.md`, the demo unit/integration tests, and their integration with the approved CLI and inspection boundaries. Read the shared project contract, live-demo plan, LD-D6 and proposed LD-P26–LD-P28. Applied the user-selected UI UX Pro Max skill and inspected the actual rendered page using native Safari, in addition to automated HTTP tests.

The architecture is appropriately thin: the webpage starts the reviewed CLI rather than implementing another repair controller; the CLI retains provider, ledger and verification policy; reviewed inspectors supply result verdicts. The fixed adder4 task, provenance labels, escaped output, bounded public views and allowlisted downloads are suitable for this slice. The stdlib stack follows adopted LD-D6; no framework migration is requested.

Two verified **Important** defects block L5 approval: ordinary Safari form submission is rejected, and shutdown does not wait for a job already being cancelled. No new Critical defect was established. Passing existing tests does not close these two gaps. L6 acceptance/rehearsal should wait for corrections and independent re-review; earlier scoped software approvals remain intact.

Review snapshot: HEAD `5d023500fbbcfd5f2f586017e8aef9ea168b467d`, with the existing uncommitted implementation preserved. This report assesses that working-tree snapshot, not just committed HEAD.

## 2. Independently executed verification

Existing local Python 3.14.6 environment; host Icarus available in the normal PATH. No dependencies were installed. Let `S=/private/tmp/capstone-l5-review-3xhtxsdb`. All commands ran from the repository root. The scratch logs/XML are local supplementary evidence, not durable repository artifacts.

Common pytest flags below: `-p no:cacheprovider -q -rs -W error::SyntaxWarning`. Each invocation also used `PYTHONDONTWRITEBYTECODE=1`, `--basetemp "$S/<name>-tmp"`, and `--junitxml="$S/<name>.xml"`, with output captured in `$S/<name>.log`.

| Invocation, in addition to common flags | Scratch name | Independent result |
| --- | --- | --- |
| `.venv/bin/python -m pytest` | `full` | **2242 passed, 33 skipped**, 174.06 s |
| `VC_ISOLATION_TESTS=off .venv/bin/python -m pytest` | `docker-off` | **2242 passed, 33 skipped**, 173.82 s |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest` | `no-icarus` | **2149 passed, 126 skipped**, 130.46 s |
| `.venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_mock_icarus.py` | `demo` | **46 passed**, 29.81 s |
| `.venv/bin/python -m pytest "$S/test_review_probes.py"` | `probes` | **2 failed**, 4.43 s; both reproduce the defects below |

Normal full-suite skips explicitly report that `verilog-copilot-icarus-worker:1` is unavailable locally. Docker-off skips explicitly report disabled isolation tests. The no-host-Icarus variant additionally skips cases requiring `iverilog`/`vvp`. These are **not Docker qualification passes**. The focused suite includes the two actual offline CLI/host-Icarus integration cases.

Also independently executed:

- Loaded the actual loopback app in native Safari; inspected the rendered offline mock page and the disabled live-mode explanation without a live session. Desktop light layout was readable, with the task, mode distinction, sequence selector and submit button visible.
- Clicked the actual offline submit button: **403**, twice, on two scratch server instances. A scratch-only handler subclass recorded selected incoming headers, then delegated to the unchanged POST handler; it confirmed `Origin: null`, `Sec-Fetch-Site: same-origin`, no Referer and the correct loopback Host. No key or request body was captured.
- Replayed those observed browser headers in a focused test; reproduced 403. Independently tested shutdown using a harmless Python child that ignores SIGINT/SIGTERM; shutdown returned with that child still alive. The probe killed and reaped its child in `finally`.
- Closed the review browser tab, stopped both scratch servers and confirmed their ports were closed.
- Compared review-start file hashes: before final review-document writes, only the claimed roadmap ledger had changed. Application code, tests, fixtures, prior reviews, personal instructions and Git refs were unchanged by the review.

Not independently executed: paid API calls, actual model generation/repair, live webpage submission, Docker-worker tests, the SDK-hidden suite, the implementer's mutation campaign, mobile/dark/reduced-motion or screen-reader testing. Implementer screenshots and those reported checks remain implementer evidence. The browser defect prevented a successful browser-based job/cancel/result walkthrough; the passing HTTP integration tests do not substitute for that walkthrough.

## 3. Findings

### M3L5-R1-I1 — Important: the response policy breaks ordinary browser form submission

**Status:** verified, unresolved; blocks L5 demo readiness.

**References:** [demo/app.py:72](../../demo/app.py#L72), [demo/app.py:488](../../demo/app.py#L488), [tests/unit/test_demo_app.py:80](../../tests/unit/test_demo_app.py#L80).

Every HTML response sets `Referrer-Policy: no-referrer`. In the reviewed Safari session the page's same-origin form POST therefore arrived with `Origin: null`. The POST handler permits only the literal loopback origins and rejects that request before its valid form token/nonce can be checked. Clicking **Start offline mock** produced the error page “Cross-origin requests are refused.” The shared POST checks also apply to Cancel and live submission; the independently observed failure was the offline Start button.

Captured metadata:

```text
Host: 127.0.0.1:8768
Origin: null
Sec-Fetch-Site: same-origin
Referer: absent
HTTP response: 403
```

The current test helper always injects an accepted literal Origin for POSTs (lines 83–84), so all 46 demo tests can pass while this actual browser flow fails.

**Reproduction:** start `.venv/bin/python -m demo.app` with a fresh scratch runs directory and no live session; open its displayed loopback URL in Safari; select Offline mock and submit a reviewed sequence. Observe 403 instead of the 303/job. Scratch probe: obtain `demo.form()`, then POST `/jobs` with its token/nonce, `mode=mock`, `sequence=pass-first`, and the captured Origin/Fetch-Site headers. The expected product-level success assertion fails with actual status 403.

**Recommended fix:** make the document referrer policy compatible with same-origin form POSTs, for example `same-origin`, while retaining exact Host/origin validation, Fetch-Site checking, page tokens and single-use nonces. **Do not solve this by broadly allowing `Origin: null` or disabling CSRF checks.** Keep cross-origin/null-origin negative tests. The scratch header replay diagnoses the current product failure; its acceptance assertion does not prescribe trusting null origins after the fix.

**Regression evidence required:** a real browser page load → form submit → 303 → exactly one offline child/run; refresh/back/double submission must not add work. Add a header-policy regression and show forged/cross-origin submissions remain rejected. Exercise Cancel through the rendered browser after the fix, without a paid call.

### M3L5-R1-I2 — Important: shutdown returns while an already-cancelling child remains alive

**Status:** verified, unresolved; blocks L5 lifecycle acceptance.

**References:** [demo/jobs.py:194](../../demo/jobs.py#L194), [demo/jobs.py:224](../../demo/jobs.py#L224), [demo/app.py:595](../../demo/app.py#L595), [tests/unit/test_demo_app.py:201](../../tests/unit/test_demo_app.py#L201).

`cancel()` changes the job state to `cancelling` and starts a daemon escalation thread. `shutdown()` calls `cancel()` again; that call raises `JobError` for any state other than `running`, so shutdown immediately returns. If the user clicks Cancel and then stops the server during cleanup, server exit no longer waits for the job. Both the reaper and escalation threads are daemon threads (jobs.py lines 176 and 201).

**Reproduction:** use the existing `make`/`FakePopen` test helpers with a Python child that installs SIGINT/SIGTERM ignore handlers, writes a ready marker and sleeps. With `grace_s=0.15`, wait for that marker, call `jobs.cancel()`, then `jobs.shutdown()`, and assert `job.process.poll() is not None`. This fails: `poll()` is `None` when shutdown returns. The scratch test explicitly kills/reaps the child afterward.

**Consequence:** the shutdown method demonstrably violates its wait-for-child contract. Losing daemon escalation when the actual server exits can leave CLI/API/tool work running without the webpage. That server-exit/orphan consequence follows from the source lifecycle; a real live call or worker orphan was **not** created to prove it. Existing cancel tests wait for `finished` before teardown, so they miss this interleaving.

**Recommended fix:** handle both `running` and already `cancelling` jobs during shutdown. Reuse one cancellation/escalation sequence, wait within the documented bounds and reap the child before normal server exit; report inability to finish cleanup explicitly. Preserve PID-only signals and the CLI's cleanup grace. Do not add a second repair engine, signal unrelated process groups or relax the ledger policy.

**Regression evidence required:** ready-synchronized children for shutdown from running, already cancelling, finished and idle states; resistant children exercise escalation. Include an actual demo-server subprocess test: request cancellation, stop the server before the grace expires, and verify server/child termination and no leftover test process. Preserve partial-evidence/ledger semantics; no paid call is needed.

### M3L5-R1-N1 — Minor: cleanup documentation promises more than the backend guarantees

**Status:** verified wording issue; operational consequence not newly reproduced with Docker.

**Reference:** [demo/README.md:59](../../demo/README.md#L59).

“Only SIGKILL can leave a worker container behind” is too strong. Runtime unavailability or failed cleanup can also leave a worker, and I2 exposes a separate lifecycle gap. The previously reviewed backend has bounded cleanup attempts, not a guarantee that an unreachable runtime removes a container.

**Recommended fix:** explain that forced termination or failed/unavailable runtime cleanup may require checking/removing the correctly labelled worker, preserving partial evidence and reconciling any open reservation. Point to the existing reviewed operational guidance rather than inventing broad cleanup commands. Do not claim normal interrupt cleanup always succeeds.

## 4. Acceptance assessment and earlier issues

| Contract | Assessment at this review |
| --- | --- |
| LD-D6 / L5: thin loopback webpage over existing implementation | Architecturally consistent; fixed reviewed CLI arguments, one active manager job, three distinct modes. Existing focused tests pass. |
| LD-AC9: explicit submission, refresh/duplicate safety, cancellation | Automated token/nonce/one-job tests pass, but **not accepted**: I1 blocks real form submission and I2 breaks shutdown during cancellation. |
| LD-AC10: escaping, public downloads, server-side key, localhost | Reviewed implementation and existing negative tests support these boundaries in tested offline scope. No new bypass reproduced. Real live/worker evidence is not established here. |
| LD-AC12: usable commands, truthful instructions, independent rendered review | Commands/imports and desktop rendering checked; working browser submission remains blocked and N1 needs wording correction. Full UI acceptance pending. |
| LD-AC1 and earlier software regressions | Full normal, Docker-off and no-host-Icarus suites executed as reported above; skipped worker cases remain explicit. |
| LD-AC11 / L6: actual real-model demonstration | **Pending, not claimed.** Requires account/data readiness and explicitly authorized, budgeted execution with the qualified backend. |
| Physical FPGA G1 / AC13–AC14 | **Pending and unchanged.** This software review supplies no board evidence. |

This is L5's first review, so there are no earlier L5 findings to close. Earlier L4b R1-I1/I2/I3 and R2-I1 remain **fixed within their prior reviewed scope**; no underlying implementation changed during this review, and relevant regressions are in the executed suite. The prior [L4b R3 review](M3L4B_INSPECT_CLI_REVIEW_R3.md) limitations remain **deferred**: internal-error attribution ambiguity, fixed-control profile reconstruction, unknown usage and inspection as consistency rather than independent proof. No previous verdict is rewritten by this report.

Q02 account/quota/data readiness, named student assignments, pending proposal adoption, authorized actual live evidence and required physical FPGA work remain separate. LD-P26–LD-P28 are proposals; this review does not adopt them for the team. Q05 remains adopted only for LD-D5's exact single-Mac Icarus profile; unavailable worker tests here do not qualify another machine or synthesis/FPGA tools.

## 5. Prioritized handoff and re-review gate

Claude Code should read this report, claim exact correction files and:

1. Fix **I1** without weakening request protections; supply a successful actual browser offline submission and its stored result.
2. Fix **I2** with bounded shutdown for an already-cancelling job; add discriminating lifecycle tests and demonstrate no surviving synthetic child.
3. Correct **N1**, then exercise browser Start, status/result display, Cancel, recorded view and allowlisted downloads. Check desktop and a narrow layout, keyboard focus and readable failure/unknown states. Keep fake/recorded/live provenance explicit.
4. Rerun focused and appropriate full regression variants. Preserve the approved CLI/backend/storage and trusted assets unless a separate justified claim is needed. Report unavailable Docker/SDK checks honestly; no install, image pull or paid call is required to fix these defects.
5. Save a unique correction handoff with issue-by-issue status, changed files, exact commands, browser/environment evidence and limitations; release ownership for independent R2 review.

**Re-review acceptance:** I1 and I2 are independently closed, request-integrity negatives still pass, child cleanup is bounded and observed, no premature verdict is rendered, documentation reflects actual cleanup limits, and there is a successful rendered offline walkthrough. L5 technical approval would still not constitute real-model/academic baseline, L6 rehearsal or full M3/FPGA acceptance.

**Review edits:** only this new report, the review history index and the roadmap review-status/ownership entries. No application/test/fixture edits, historical report changes, paid requests, actual model output, dependencies, image builds/pulls, commits, pushes or tag changes.

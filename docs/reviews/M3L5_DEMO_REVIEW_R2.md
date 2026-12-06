# M3 Live Demo L5 — Docker Evidence Review R2

**Date:** December 2, 2026 (America/New_York)  
**Milestone/slice:** M3 live demo L5; evidence-only follow-up  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED**  
**Reviewed handoff:** [M3L5_DEMO_HANDOFF_R1B.md](M3L5_DEMO_HANDOFF_R1B.md)  
**Previous review:** [M3L5_DEMO_REVIEW_R1.md](M3L5_DEMO_REVIEW_R1.md)

## 1. Scope and conclusion

Claude's latest work is a Docker-on evidence addendum, not a correction implementation. The main addendum claim is independently confirmed: **2275 tests pass with no skips**, including all 33 real-worker tests. No labelled worker containers remain afterward.

This improves verification coverage but does not close the previous L5 findings. File hashes confirm that the implementation, tests and cleanup documentation are unchanged from R1. Both independent defect probes still fail. L5 remains **CHANGES REQUIRED**; fix and re-review it before L6 rehearsal relies on the webpage. Earlier scoped L1–L4 approvals are unchanged.

Compared the entire previous review inventory with the current snapshot: 252 existing files are unchanged apart from the roadmap and review-index updates; the only added file is handoff R1B. In particular, all `demo/` assets, both demo test files, production modules, trusted fixtures and prior reports are unchanged. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; the reviewed work includes the existing uncommitted files.

Read the shared specification, architecture, decisions, roadmap, team responsibilities, R1 review and R1B handoff. This round verifies the addendum and open issues; it does not repeat or claim a new rendered-interface review. The actual Safari observations remain the independently executed R1 evidence against the identical interface.

## 2. Independently executed evidence

Existing Python 3.14.6 environment; Docker Desktop already running. Read-only runtime checks returned server version `29.9.3` and local image:

```text
verilog-copilot-icarus-worker:1
sha256:bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a
```

No installation, daemon startup, image build or image pull was performed by this review. Let `S=/var/folders/cg/krdhc7ws45g8drmlcnpm093w0000gn/T/capstone-l5-r2-1kj1052b`. From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/full-tmp" --junitxml="$S/full.xml"

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
  /private/tmp/capstone-l5-review-3xhtxsdb/test_review_probes.py

docker ps -a --filter label=verilog-copilot.isolated-worker -q
```

| Check | Independent result |
| --- | --- |
| Full suite, Docker and host Icarus available | **2275 passed, 0 skipped**, 249.04 s |
| Worker-test entries in full-suite JUnit XML | **33 passed**: 28 isolated-worker tests and 5 live-verification worker tests; no skip/failure/error entries |
| Real adapter + real worker compile-error repair regression | Passed as part of the full suite, using mocked HTTP and reviewed fixture responses |
| Two unchanged R1 independent defect probes | **2 failed**, 2.88 s; browser-header replay returned 403 and shutdown returned with the cancelling child alive |
| Labelled containers before/after | Both Docker queries exited 0 with empty output: **0 leftovers** |

Logs/XML and the inventory comparison are under `$S`. Scratch probes are supplementary local evidence; R1 documents their reproduction logic. The synthetic child's probe cleans up with `kill()`/`wait()` in `finally`.

These tests use reviewed fixture bytes, fake providers and/or mocked HTTP. Some fixture bytes are deliberately labelled `model_generated` to exercise the production gate; they are not actual model responses. No real API call or paid inference was made, and no actual model-generated design was obtained.

**Not independently rerun in R2:** R1B's no-host-Icarus, SDK-hidden and isolation-disabled configurations. Their new Docker-on totals remain implementer-reported. R1's independently executed variants remain valid evidence for their earlier Docker-unavailable/disabled environment, not independent confirmation of R1B's different counts. No new browser walkthrough, live submission, mobile/dark/accessibility session, FPGA build or board demonstration was executed in R2.

## 3. Previously identified findings

No new application defect was established in this evidence-only round. Preserve the original issue IDs and R1 reproduction details.

| Issue / severity | Status | Current evidence and consequence | Required action |
| --- | --- | --- | --- |
| **M3L5-R1-I1 — Important:** ordinary browser form submission blocked | **Unresolved** | [app.py:72](../../demo/app.py#L72) still sets `Referrer-Policy: no-referrer`; [app.py:488](../../demo/app.py#L488) still rejects the `Origin: null` captured from actual Safari submission in R1. The rerun header-replay probe again returns 403. Existing HTTP tests inject a literal accepted Origin at [test_demo_app.py:84](../../tests/unit/test_demo_app.py#L84), masking browser compatibility. | Make the response policy compatible with same-origin forms, while preserving Host/origin/Fetch-Site/token/nonce protections. Verify a real browser submission starts exactly one offline job. Do not broadly permit null origins. |
| **M3L5-R1-I2 — Important:** shutdown skips an already-cancelling child | **Unresolved** | [jobs.py:224](../../demo/jobs.py#L224) still calls `cancel()` and immediately returns on `JobError`; [jobs.py:197](../../demo/jobs.py#L197) still refuses the `cancelling` state. Ready-synchronized synthetic child remains alive when shutdown returns. Daemon escalation can be lost on server exit; no live API or actual worker orphan was created to demonstrate that consequence. | Reuse the existing cancellation sequence and boundedly wait/escalate/reap when shutdown encounters either a running or already-cancelling job. Add actual server-exit and ready-synchronized lifecycle regressions. Preserve CLI cleanup grace and PID-only signalling. |
| **M3L5-R1-N1 — Minor:** overly strong cleanup guarantee | **Unresolved** | [demo/README.md:59](../../demo/README.md#L59) still says only SIGKILL can leave a worker. Successful cleanup in this test run does not establish that runtime failures can never leave one. | Explain that forced termination or failed/unavailable runtime cleanup can require manual attention, preserving partial evidence and reconciling open reservations through the reviewed procedure. |

The null-Origin replay is diagnostic evidence for the unchanged response-policy/browser combination. After a correct policy fix, null-origin negative requests should remain rejected; accepting that particular request merely to make the scratch assertion pass is not an acceptable fix. The acceptance evidence is a fresh browser submission using the corrected policy, plus preserved request-integrity negatives.

R1B describes R1 review as still pending. That status is stale: R1 already exists and requires changes. Keep dated handoffs immutable; the correction handoff must reference the existing R1 findings and this R2 evidence, rather than treating passing Docker tests as approval.

## 4. Acceptance and next bounded task

- **Docker evidence gap from R1: closed for the normal full-suite configuration.** All 33 previously skipped worker cases now execute and pass on the existing host/image, with no labelled leftovers. This does not qualify another host, synthesis/FPGA tool or revised runtime profile.
- **LD-AC9 and the browser portion of LD-AC12: still not accepted.** I1 and I2 are unresolved. The successful browser Start → status → inspected result and browser Cancel walkthrough remain due.
- **Earlier tested escaping/download/evidence boundaries:** retained; no corresponding source changes or new bypass established. Full passing tests do not imply that every untested UI interaction is correct.
- **LD-AC11, L6 and physical FPGA G1/AC13–AC14:** pending and unchanged. Actual account/quota/data readiness, explicitly authorized budgeted live evidence and hardware evidence remain separate. This report does not adopt LD-P26–LD-P28 or claim faculty-checkpoint completion.

**Claude's next task:** read R1/R2, claim exact correction files, fix I1 and I2, correct N1, then save a unique correction handoff and release ownership. Do not start L6 acceptance on the unchanged webpage.

**Re-review acceptance:** fresh real-browser offline Start succeeds once; duplicate/refresh/back and cross-origin protections remain effective; browser Cancel works; shutdown from idle/running/cancelling/finished states is bounded and leaves no test child; the actual server-exit interleaving has a discriminating regression; evidence/verdict/download boundaries remain intact; cleanup documentation is accurate; relevant full and focused tests pass with skips stated. Record rendered desktop/narrow-layout, keyboard and failure/unknown-state checks. No paid call is needed to correct these defects.

**Review changes:** only this new report, the current review-index status/new review row and roadmap status/ownership entry. Historical reports/handoffs, application code, tests, trusted fixtures, personal instructions and Git refs are preserved. No commit, push or tag change.

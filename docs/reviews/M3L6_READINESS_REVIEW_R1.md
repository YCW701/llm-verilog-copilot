# M3 Live Demo L6 — Independent Readiness Review R1

**Date:** December 2, 2026 (America/New_York)  
**Milestone/slice:** M3 live demo L6 readiness only, with L5 minor corrections  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — readiness scope only**  
**Reviewed handoff:** [M3L6_READINESS_HANDOFF_R1.md](M3L6_READINESS_HANDOFF_R1.md)  
**Previous applicable review:** [M3L5_DEMO_REVIEW_R3.md](M3L5_DEMO_REVIEW_R3.md)

## 1. Conclusion and scope

Both remaining L5 Minor findings, **M3L5-R3-N1 and M3L5-R3-N2, are independently verified fixed**. The README now accurately identifies the implemented live software path while retaining the absence of actual model evidence. The runbook provides useful offline, no-spend and separately authorized live procedures. No blocking application defect was established in this batch. Two Minor runbook corrections are recommended below, before using its paid-run instructions.

This approves the submitted **preparation/readiness work**, not complete L6 acceptance. No real Anthropic request, actual model output, live repair result, academic-checkpoint completion or physical FPGA evidence was obtained. LD-AC11 and hardware G1/AC13–AC14 remain pending.

Read the shared project contract, architecture, decisions, ownership ledger, team responsibilities, live-demo plan, prior review, handoff, README and new runbook. Inspected the actual Cancel branch and test changes. Reused UI UX Pro Max guidance for the limited rendered-state check; no visual redesign was needed.

Compared with the independent L5 R3 inventory: the only application change is `demo/app.py`'s Cancel-mode selection. `demo/README.md`, the two demo test files, root README and navigation/handoff documents are the other changed files; `docs/demo/LIVE_DEMO.md` and the readiness handoff are new. `src/`, worker/backend, job manager, readers, static assets, packaging, trusted fixtures and previous reviews are unchanged. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review includes the existing uncommitted working tree.

## 2. Independently executed tests and checks

Existing Python 3.14.6 environment, host Icarus and already-running Docker worker. No installation, image build/pull or fresh-environment setup was performed. Let `S=/private/tmp/capstone-l6-review-ze2gzn4d`. Current-source pytest commands ran from the repository root with:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

| Name / selection | Independent result |
| --- | --- |
| `full`: entire suite | **2292 passed, no skips**, 353.39 s |
| `focused`: `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **63 passed**, 49.36 s: 55 unit, 6 server-process, 2 real offline CLI/host-Icarus cases |
| `no-icarus-focused`: same focused selection with `PATH=/usr/bin:/bin` | **61 passed, 2 skipped**, 46.52 s; both skips explicitly require host Icarus |
| `old-negative`: new `test_cancel_returns_to_the_cancelled_jobs_own_tab`, both parameters, against exact prior source | **2 expected failures, 53 deselected**, 5.79 s |
| No-spend `live-verify`, described below | Exit **3**, complete UNKNOWN evidence, zero SDK calls/network attempts, scratch ledger settled at zero |
| Reservation durability-fault probe, described below | Exit **2**, reservation remains visible; confirms the runbook N1 wording defect |

JUnit confirms all **33 real-worker cases passed**, including the real adapter + mocked HTTP + real worker regression. The final `docker ps -a --filter label=verilog-copilot.isolated-worker -q` query exited 0 with empty output: **0 labelled leftovers**.

For sensitivity, reconstructed only the previous Cancel branch in a scratch copy. Its `app.py` matches the independently saved R3 hash `d7f48b02e833ccc2642dd7fc2ed7c96e3a3339d95400995f62fb285467c02c76`. Inspected its diff: no other application change. From `$S/old-n1`, with `PYTHONPATH="$S/old-n1:/Users/ycw/Desktop/Capstone/src"` and an explicit import-path assertion, ran the current unit file with `-k cancel_returns`. Both cases fail on the old redirect and pass on current source. An initial invocation from the repository root loaded current code and passed; it is retained separately as `current-targets.*` and is not counted as old-source evidence.

Also executed `python -m demo.app --help` and `python -m verilog_copilot live-verify --help` through the local virtual environment, checked metadata/options against the documented commands and verified **56 local documentation links**. Did not rerun installation, image-building or paid procedures. Generated evidence is in scratch, not the real spend ledger or repository run examples.

**Not independently rerun:** complete no-host-Icarus, SDK-hidden or isolation-disabled full-suite configurations reported in the handoff; the complete mutation campaign; every browser rehearsal scene. The independently executed no-host check here is the focused suite, not a claim of independently reproducing the handoff's `2195/97` full-suite total. Earlier dated review evidence remains intact.

## 3. No-spend live-path reproduction

Executed `$S/check_preflight.py`, a review-only harness that:

1. Removes every `ANTHROPIC*` environment variable from the CLI child.
2. Writes the actual webpage configuration using `demo.jobs.live_config` and the existing proposed profile ID, with a fresh scratch output/ledger/session.
3. Installs a scratch `sitecustomize` audit hook that records and refuses Python `socket.connect` and `socket.getaddrinfo`. A separate positive control attempts a connection and is blocked/logged before network access.
4. Runs the actual `.venv/bin/python -m verilog_copilot live-verify --config <scratch> --session review-preflight --ledger-dir <scratch> --allow-paid-call`, preserving the reviewed implementation.
5. Reads the stored evidence with `inspect_live_run` and independently checks the ledger and provider-call metadata.

Observed:

```text
exit:          3
profile:       docker-desktop-icarus-v1
profile hash:  f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952
stop/verdict:  token_count_failed / unknown
calls:         0 inference, 1 token-count operation, 0 repair
SDK dispatch:  sdk_calls = 0; outcome = missing_credentials
inspection:    complete, no problems
ledger:        reserved 1000000 microusd; settled; charged_microusd = 0
network log:   no Python connection or name-lookup attempts
```

Observed CLI child executable names were `docker`, `file`, `git` and `uname`; no host compiler/simulator was launched. Docker's own local daemon communication is outside the Python audit hook. The missing-credential check occurs before SDK client construction; zero SDK dispatch plus the absent credential is additional evidence that no provider request was possible. This is a local missing-credential check, not a real account/network/model test. The local ledger's zero charge is not a billing-account observation.

Used fresh scratch paths rather than overwriting Claude's existing `runs/preflight/run-1`. The tested configuration/function/CLI are the documented ones. The runbook correctly warns that existing output directories are refused.

## 4. Rendered rehearsal check and limits

Started the actual loopback server on port 8769 with `--live-session review-l6`, fresh scratch runs/ledger directories and all Anthropic credentials removed. Native Safari showed the correct missing-key reason and no live submission form. Keyboard-selected `timeout-not-repaired` and started the real offline CLI; it finished with exit 3 and rendered **Offline mock UNKNOWN / simulation_timeout**.

The attempted Cancel interaction did not produce a Cancel POST before that short run completed, so it is **not counted as independent browser proof of the mode-preservation fix**. Subsequent manual browser activity took priority and the remaining browser walkthrough was stopped. No model request or live job was made. The two independent HTTP tests verify the corrected mock/live redirect and selected tab; the prior R3 review retains its actual Safari cancellation/NO VERDICT evidence against the unchanged job manager.

The full A–E Chrome walkthrough, current retab behavior in a real browser, recorded zero-call live view, measured narrow widths and new browser download saves remain implementer evidence in this round. No screen-reader, dark-mode or mobile-device qualification is claimed. The server was stopped normally and its port was confirmed closed; the review tab's final closure was not confirmed after manual browser activity.

## 5. Status of previous findings

| Previous ID | Status | Evidence |
| --- | --- | --- |
| **M3L5-R3-N1 — Minor: Cancel resets mode** | **Fixed** | [app.py:526](../../demo/app.py#L526) uses the returned job's internal kind and a fixed `mock/live` table, never the request's mode. Both new cases deliberately submit the opposite mode, verify the redirect/selected tab and assert that cancellation starts no additional job. They discriminate against the exact prior source. |
| **M3L5-R3-N2 — Minor: SIGINT timing wording** | **Fixed** | [demo/README.md:57](../../demo/README.md#L57) now states immediate SIGINT followed by separate 45-second escalation periods, matching the unchanged implementation. |
| **M3L5-R1-I1/I2/N1** | **Fixed; prior closures retained** | Header, bounded shutdown and truthful cleanup guarantees remain unchanged; their focused/full regressions pass. No gate or trusted expectation was weakened. |

## 6. Non-blocking findings

### M3L6-R1-N1 — Minor: exit 2 does not prove no reservation was written

**Status:** verified; documentation follow-up. **Reference:** [LIVE_DEMO.md:156](../demo/LIVE_DEMO.md#L156).

The runbook says a refused run with exit 2 reserved/sent nothing. That is true for configuration/gate/lock/budget refusals before reservation, but not every ledger error. [cli.py:469](../../src/verilog_copilot/cli.py#L469) maps `LedgerError`, including `LedgerCommitUncertain`, to exit 2. [live_ledger.py:273](../../src/verilog_copilot/live_ledger.py#L273) can raise this after the ledger replacement is visible but directory fsync fails.

**Independent reproduction:** `$S/check_refusal_ledger.py` runs the actual keyless `live-verify` with a fresh scratch ledger, denies Python network attempts and injects `OSError` only for fsync of that ledger directory. CLI returns **2** with “the ledger was updated but its durability was not confirmed”; the ledger contains a **reserved 1000000 microusd** entry, no run directory was created and no request was sent. The conservative reservation/accounting behavior is correct; the blanket runbook explanation is wrong.

**Recommendation:** distinguish known pre-reservation refusals from ledger/storage uncertainty. For ledger errors, read the specific CLI error and inspect the ledger; retain any visible/uncertain reservation and do not reset accounting or blindly retry. This is not a spending bypass or an application regression. Correct the wording before relying on the paid-run procedure; no ledger rewrite or framework is requested.

### M3L6-R1-N2 — Minor: narrow the stated coverage of the no-spend check

**Status:** verified wording overstatement. **Reference:** [LIVE_DEMO.md:91](../demo/LIVE_DEMO.md#L91).

“Everything on this machine's side of the live path, up to the network” is broader than the exercised branch. Missing credentials stop before SDK client/transport construction, inference, candidate extraction, worker launch and repair. Profile measurement and the successful missing-key result do not themselves test those stages.

**Recommendation:** name the checked components: configuration, measured gate identity, scratch reservation, request preparation, missing-credential handling, storage and inspection. Cite the separate automated worker/adapter tests, and retain account/key/quota/network/model readiness as untested. Say explicitly that a token-count **operation was attempted locally**, with **zero SDK/HTTP dispatch**. Similarly, the handoff's general “every command ... was executed” statement must be read with its later explicit exclusions: installation and the paid procedure were not exercised. Preserve the historical handoff; clarify coverage in the runbook/next handoff.

## 7. Acceptance and next task

Readiness-only acceptance is supported: L5 polish is verified, the runbook and README describe the actual implementation, focused/full tests pass, the missing-key path leaves truthful linked evidence, and no actual model success or completed hardware result is invented. The two documentation follow-ups above do not invalidate the approved software; a small separately claimed documentation correction is appropriate.

**Next:** correct N1/N2, establish the remaining Q02 account/quota/data readiness, then use a separately assigned authorized trajectory under the already adopted LD-D4 policy: US$1 reservation inside the US$5 session/US$25 aggregate budget. No new spending-policy approval is implied by this review, and no paid execution was authorized or performed by the review itself. Keep the same session for a rehearsal and coordinate the aggregate across machines, as the runbook already explains.

**Full L6 remains pending:** LD-AC11 requires an actual authorized API generation linked to qualified isolated verification and complete evidence. Only claim live repair if a repair request really occurred; mock mechanics or the zero-call preflight do not establish it. Record actual failures honestly and use labelled offline/recorded fallback. Physical FPGA G1/AC13–AC14, named assignments and any outstanding team decisions remain separate; no full M3 or professor-checkpoint completion is approved here.

**Follow-up acceptance:** runbook refusal instructions distinguish visible/uncertain reservations; preflight coverage matches its actual stop point; any later paid-run handoff reports actual SDK calls, model response, isolated evidence, usage/ledger state and limitations without secrets. A documentation-only correction needs consistency checks, not another unchanged full-suite campaign. Any implementation changes or actual live evidence require their own claim/review.

**Review edits:** this new report, review-index current status/new row and roadmap current-next-work/ownership entry only. Application/tests/trusted assets, historical handoffs/reviews, personal instructions, real spend ledger and Git refs are preserved. No install, image build/pull, paid call, actual model generation, commit, push or tag change.

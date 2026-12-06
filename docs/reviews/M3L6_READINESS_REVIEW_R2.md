# M3 Live Demo L6 — Runbook Correction Review R2

**Date:** December 2, 2026 (America/New_York)  
**Milestone/scope:** L6 documentation corrections and readiness only  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — readiness approval retained**  
**Reviewed handoff:** [M3L6_READINESS_HANDOFF_R2.md](M3L6_READINESS_HANDOFF_R2.md)  
**Previous review:** [M3L6_READINESS_REVIEW_R1.md](M3L6_READINESS_REVIEW_R1.md)

## 1. Conclusion

The preflight coverage correction, **M3L6-R1-N2, is fixed**. The main reservation warning in **M3L6-R1-N1** is substantially improved, but one residual blanket statement about existing-output refusals remains inaccurate for the race/cleanup-failure path described in the handoff. This remains a **Minor, non-blocking readiness issue**, with a concrete wording correction below. The webpage's existing overbroad exit-2 headline is documented and deferred to a separate implementation claim.

Confirmed by comparison with the independent R1 inventory: only `docs/demo/LIVE_DEMO.md`, navigation/ownership documents and the new handoff changed. All application code, tests, root README, job manager, backend, fixtures, configuration, personal instructions and prior reports are unchanged. Shared contract/architecture/decisions and their existing gates remain applicable. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; review covers the working-tree documentation.

No full/focused pytest suite was rerun: this batch changes documentation only. The **2292 passing tests** and other suite results in R1 are prior independently executed evidence, not new R2 results. No actual provider call, model output, installation, image build/pull or Git publication occurred.

## 2. Independently executed checks

Scratch evidence: `S=/private/tmp/capstone-l6-r2-gjncm6ej`.

- Read the updated runbook and handoff against actual `cli.py`, `live_service.py`, `live_ledger.py`, `live_storage.py` and the webpage's refusal display.
- Resolved all **9 relative runbook links**; verified **5 specifically referenced test-function names** by Python AST inspection. Both checks passed.
- Checked the actual untracked runbook bytes for trailing whitespace: **0**. A Git diff-only check would not cover this untracked file.
- Independently executed **four scratch-only fault/control scenarios**, all meeting their asserted expected outcomes, through the actual `live-verify` CLI entry point. Removed all `ANTHROPIC*` environment variables and installed a Python connection/name-lookup tripwire; **0 Python network attempts** occurred. Every scenario stops before a provider request. The real spend ledger was not used.

Command:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  /private/tmp/capstone-l6-r2-gjncm6ej/probe_guidance.py
```

The harness writes the actual webpage configuration to a fresh scratch path, invokes `cli.main(["live-verify", "--config", ..., "--session", "review-docs", "--ledger-dir", ..., "--allow-paid-call"])`, and injects only the stated filesystem fault. Docker's local daemon communication is outside the Python network hook; no RTL candidate or worker execution is needed for these pre-provider scenarios.

| Scenario | Exit / message | Independently read ledger state |
| --- | --- | --- |
| Ledger replacement fails before publication | **2**; `the ledger was not updated (OSError)` | No ledger entry |
| Directory fsync fails after replacement | **2**; `the ledger was updated but its durability was not confirmed (OSError)` | **reserved**, 1000000 microusd |
| Output directory appears after the initial pre-check; reservation cleanup succeeds | **2**; `output path already exists, refusing to overwrite` | **settled**, charge 0 |
| Same output-directory race; reservation cleanup fails | **2**; same `output path already exists` message | **reserved**, 1000000 microusd |

For both race cases, a wrapper creates the output directory immediately before calling the real `LiveRun.create`. For the last case only, the ledger's second write (closing the reservation) raises `LedgerError`; the initial reservation write is real and succeeds. `live_service.py` preserves the primary `OutputExistsError` and adds a cleanup note, while `cli.py` prints only the exception string. This converts the handoff's previously untested race/failed-close concern into independently reproduced evidence.

Saved results are in `probe-results.json`; the script exits successfully only after asserting all four classifications/states. These are synthetic filesystem faults with real control flow, not actual production failures or paid API activity.

**Not run:** pytest suites, browser rehearsal, another normal no-spend preflight, SDK/account/network/model validation, setup/install, paid procedures, synthesis or FPGA tools. Their unchanged commands/earlier evidence were inspected, not represented as newly executed.

## 3. Previous issue status

| Issue | Status | Evidence |
| --- | --- | --- |
| **M3L6-R1-N1 — Minor: exit 2 does not prove no reservation** | **Unresolved — partially corrected** | [LIVE_DEMO.md:164](../demo/LIVE_DEMO.md#L164) now correctly says exit 2 alone does not establish ledger state; durability-failure instructions preserve reservations. But lines 167–175 still classify an existing-output message as unreserved and describe a rare later refusal as leaving a settled zero entry. The fourth independent scenario contradicts that remaining assertion. |
| **M3L6-R1-N2 — Minor: preflight coverage overstated** | **Fixed** | [LIVE_DEMO.md:91](../demo/LIVE_DEMO.md#L91) names the checked components; lines 81/96 distinguish a local token-count attempt from zero SDK/HTTP dispatch; line 99 explicitly excludes client/transport construction, inference, extraction, worker launch, repair and account/network/model checks. Referenced test files/functions exist. Handoff R2 explicitly corrects the earlier command-execution claim while preserving R1. |
| **M3L5-R3-N1/N2 and earlier L5 closures** | **Fixed; prior closures retained** | Application/test hashes match the independently reviewed R1 snapshot. This documentation task introduces no implementation change. |

## 4. Concrete follow-ups

### Residual M3L6-R1-N1 — Minor: qualify the existing-output example

**References:** [LIVE_DEMO.md:170](../demo/LIVE_DEMO.md#L170), [LIVE_DEMO.md:175](../demo/LIVE_DEMO.md#L175), [live_service.py:374](../../src/verilog_copilot/live_service.py#L374), [cli.py:469](../../src/verilog_copilot/cli.py#L469).

The runbook's top-level warning and read-only ledger instructions are good. Remove the remaining implication that every existing-output refusal has no reservation, or that every post-reservation refusal necessarily settles at zero. The same visible primary message can accompany either a settled-zero or still-reserved entry.

**Recommended wording:** an output directory found in the initial pre-check adds no entry; the same error can also occur later. For filesystem/race or ledger errors, inspect the ledger before retrying. A `settled` zero entry does not count against the ceilings; a `reserved` entry counts in full. If the ledger cannot be read or state is uncertain, retain conservative accounting and do not reset it or blindly retry.

This needs a small documentation edit, not a ledger redesign. It is already bounded by the conservative ledger and is not a spending bypass; readiness approval remains intact. Correct it before relying on this refusal guidance during a paid rehearsal.

### M3L6-R2-N1 — Minor: webpage refusal headline still overstates accounting

**Status:** verified existing limitation; deferred outside this documentation-only claim. **Reference:** [demo/app.py:327](../../demo/app.py#L327).

The webpage still says “nothing was sent or reserved” for every exit 2. The independently reproduced reserved-entry cases contradict its reservation claim. The runbook now explicitly warns operators to trust the detailed error and actual ledger state instead, so this is not an undisclosed new defect in the correction batch.

**Recommendation:** in a separate minimal implementation claim, use neutral exit-2 wording that directs the operator to the message and ledger instead of asserting no reservation. Do not reinterpret an exit code as evidence of the complete request/accounting history. Add a focused regression with a refusal that has a retained reservation; preserve evidence-derived verdicts and all execution/spend gates. The handoff's suggestion to expose cleanup notes is reasonable but remains a proposal, not an adopted requirement or implemented fix.

## 5. Acceptance and next step

The documentation updates may be retained. N2 is closed; N1 needs the narrow wording change above, and the existing UI headline remains a non-blocking follow-up. No blocking application regression was established, and no unchanged full-suite campaign is required for a documentation-only correction.

**Next bounded task:** finish the runbook qualification, and preferably soften the webpage headline under its own exact-file claim/test before the first paid rehearsal. Continue Q02 account/quota/data readiness without treating this review as authority to make a paid request. An actual trajectory remains a separately assigned action under the unchanged US$1 reservation / US$5 session / US$25 aggregate policy; do not reset accounting to bypass an unresolved reservation.

**Follow-up acceptance:** the runbook permits both settled-zero and retained-reservation outcomes for post-check races; no message alone is used to infer absent entries; unknown/unreadable state stays conservative. If the UI is changed, verify a retained-reservation refusal no longer displays the unreserved guarantee, with targeted tests and relevant regressions. Keep historical reports immutable.

Full L6/LD-AC11, actual model generation/repair evidence and the required physical FPGA G1/AC13–AC14 demonstration remain pending. Other hosts and synthesis/FPGA tools are not qualified by these probes; no faculty checkpoint or full M3 completion is approved.

**Review edits:** this report, review-index current status/new row and roadmap current-next-work/ownership entry only. Application/test/fixture files, earlier reviews/handoffs, personal instructions, real spend ledger and Git refs are preserved. No install, image build/pull, actual model generation, paid call, commit, push or tag change.

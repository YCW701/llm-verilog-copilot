# M2-F Review R3 — Replay regression fixes

**Date:** November 22, 2026  
**Milestone:** M2-F, single-hop offline replay and provider substitution  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES**

## Scope and provenance

This round independently verifies Claude Code’s test changes in [handoff R3](M2F_REPLAY_HANDOFF_R3.md) against [review R1](M2F_REPLAY_REVIEW_R1.md). Claude Code added the bounded FIFO test and replaced the equivalent-record test with latency and RTL edits. I compared the working tree against the prior review snapshot. The replay adapter, controller, CLI, models, storage, and CLI integration tests retain their earlier SHA-256 hashes. The M2-F source approval comes from [Claude Code’s source-scoped R2 review](M2F_REPLAY_REVIEW_R2.md), which discloses its earlier retention of the source as implementer of record. Codex authored that source. Together the reviewed scopes close the M2-F gate for offline replay. M2-G milestone acceptance remains pending.

## Independently executed tests

macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0. `SCRATCH` was a new directory outside the checkout. The three commands below exited 0.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/no-icarus"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/r3-fixes" tests/unit/test_providers.py -k 'fifo_in_place or edited_and_rehashed'
```

| Check | Result |
| --- | --- |
| Full suite with Icarus | **876 passed** in 53.31 s. |
| Full suite without Icarus on `PATH` | **823 passed, 53 skipped** in 15.71 s. All skips cited missing `iverilog` or `vvp`. |
| FIFO and edited-recording cases | **3 passed, 62 deselected** in 0.38 s. |
| Focused run artifacts | `inspect_run` marked all three replay runs complete. Every verdict was `unknown`. The FIFO stored `replay_record_invalid`. Both edited recordings retained the original mock kind and the edited source’s response bytes and hash. No replay run contained a `.vvp` file. |

Live providers, model-generated RTL execution, concurrent-path modification, and the handoff’s file-guard mutation were outside this run. The mutation result remains implementation evidence from Claude Code.

## Earlier findings

| ID | Severity | Status | Independently verified evidence |
| --- | --- | --- | --- |
| M2F-R1-N1 | Minor | **Fixed** | `tests/unit/test_providers.py:509–528` substitutes a real FIFO for the recorded response, calls the public CLI in a child bounded by `timeout=24`, and turns a timeout into a test failure. The observed result was exit 3 with `provider_error` and a stored `replay_record_invalid`. The bound keeps a blocking read from stalling pytest. |
| M2F-R1-N2 | Minor | **Fixed** | `tests/unit/test_providers.py:560–588` changes metadata in one case and the `adder4` operator from addition to subtraction in the other. The test checks that each edit changed the original document, updates the linked hashes, asserts a successful provider response with the expected text/hash, and verifies that `verify` was never called. Both runs ended `provenance_blocked`. The replay event measures its own latency (`src/verilog_copilot/providers/replay.py:261–264`). |
| M2F-R2-N1 | Minor | **Unresolved, non-blocking** | Replay validates the source fields it consumes. Whole-run validation remains an explicit `inspect_run` operation. Put that boundary in the architecture and README or record a team decision to require whole-run validation before replay. |
| M2F-R2-N2 | Minor | **Unresolved, non-blocking** | For generate-only mock replay the provenance stage can be `ok` with no execution origin (`src/verilog_copilot/controller.py:229–232`). Clarify the meaning for result readers before using these records in evaluation. |
| M2-E N1–N4, D-5, path-check/open race | Minor or recorded limitation | **Deferred** | The R3 test-only changes leave these unchanged. Source references can contain absolute local paths. A concurrent rewrite of a replay directory remains outside the supported operating assumptions. |
| M2-E N5 and D-4 | Minor or observation | **Fixed earlier / closed** | The old M2-E statement that generation was unavailable was removed. The source reviewer measured D-4 in R2 and reported no exception escape in its probes. This round did not repeat the source probes. |

## New finding and handoff

- **M2F-R3-N1 — Minor.** The current status in `README.md:12,64` and `docs/milestones/M2_PLAN.md:25,315` still presents replay review as pending or points to the draft handoff. This can send teammates back to a completed review. Refresh those status notes during M2-G and link the combined source and regression evidence.
- **M2-G acceptance:** Execute and document the full M2-AC1–AC12 matrix in the [M2 plan](../milestones/M2_PLAN.md#12-acceptance-and-test-matrix), including offline CLI examples, artifact evidence, and the trusted-execution gate. Save the milestone handoff and obtain its independent verdict before claiming M2 complete.

This round changed the review report, review index, and roadmap ledger/status. Application files, tests, fixtures, earlier reports, and Git refs were preserved.

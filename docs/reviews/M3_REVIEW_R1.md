# M3 Independent Review R1 — Offline Software Acceptance

**Date:** November 23, 2026  
**Milestone:** M3 / M3-F software gate, criteria AC1–AC12  
**Round:** R1  
**Reviewer:** Codex  
**Software verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the closed offline `adder4` fixture scope.  
**Full M3 status:** **NOT COMPLETE / NOT TECHNICALLY APPROVED** — required physical FPGA criteria AC13/AC14 have no evidence.

Reviewed [M3_HANDOFF_R1.md](M3_HANDOFF_R1.md), its [evidence companion](M3_HANDOFF_R1_EVIDENCE.md), the shared project contract and [M3 plan](../milestones/M3_PLAN.md). This report accepts the demonstrated offline software gate with the qualifications below. It does not waive hardware, establish a live-model baseline or assert faculty approval.

## 1. Authorship and preservation

Claude Code authored the M3 application/tests and this acceptance handoff. Codex authored the M3 plan and prior reviewer probes, but no M3 application code. Codex previously authored portions of M2; the pre-M3 corrections received Claude's separate [M2 R2 review](M2_REVIEW_R2.md). The current baseline comparison verifies preservation and behavior, not a new claim of independent authorship review of every M2 line.

Compared all application/test/fixture hashes with the preceding review snapshot: **none changed**. The approved M3-A/B/C/D/E source, tests, registry, M1/M2 behavior and trusted assets are preserved. Shared instructions, specification, architecture, decisions and team roles are unchanged. The updated M3 plan and README status/evidence text were inspected.

This is review-only. Only this report, the history index and the required roadmap status/ownership entry are edited. No application/test/fixture, README, plan, historical report or handoff is modified. No dependency installation, live API call, commit, tag change or push is performed.

## 2. Independently executed verification

Environment: existing `.venv`, macOS, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. Evidence directory: `/private/tmp/capstone-m3-review.43ipimwe/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3-review.43ipimwe/full --junitxml /private/tmp/capstone-m3-review.43ipimwe/full.xml` | **1434 passed**, 89.24 s; `full.log`, `full.xml`. Process-table access was authorized for the existing active-simulator signal-cleanup tests. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3-review.43ipimwe/no-icarus --junitxml /private/tmp/capstone-m3-review.43ipimwe/no-icarus.xml` | **1343 passed, 91 skipped**, 33.18 s; `no-icarus.log`, `no-icarus.xml`. All skips identify missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3-review.43ipimwe/acceptance.py /private/tmp/capstone-m3-review.43ipimwe/acceptance` | Re-executed the inspected companion probe in fresh scratch: 12 real public-CLI trajectories plus 12 real-verification provider-spy trajectories; `acceptance.log`, `acceptance/report.json`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3-review.43ipimwe/audit_evidence.py` | Independently authored assertions pass for all CLI outcomes, call/retry counts, parents/repeats, recorded artifact hashes, checker results and privacy controls; `audit.log`, `acceptance/reviewer_audit.json`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3-review.43ipimwe/map_results.py` | Every declared criterion test node exists in the independently executed suites. JUnit mapping confirms all reported per-set counts and the M1/M2 baseline totals; `mapped-results.json`, `mapped-results.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3-review.43ipimwe/test_acceptance_extra.py --basetemp /private/tmp/capstone-m3-review.43ipimwe/additional` | **1 passed**, 0.20 s: synthetic inconclusive checker at the actual controller boundary makes one call, no repair, unknown outcome and an inspectable result; `additional.log`. |

The companion scripts were extracted verbatim to scratch after source inspection. They collect/report evidence, so their zero exit code alone was not treated as acceptance; the separate reviewer audit asserts the expected results and independently repeats the privacy scan/positive control. No probe source or output was added to application/tests or existing `runs/` folders.

The criterion sets overlap. Their counts below are mappings of test cases that actually ran in the two full suites, **not additional isolated executions or additive test totals**. M1/M2 counts were also derived from those executed JUnit records by excluding the eight M3 files, avoiding an unnecessary duplicate run:

| Unique test group | With Icarus | Without Icarus |
| --- | --- | --- |
| Preserved M1/M2 | **880 passed** | **827 passed, 53 skipped** |
| M3 additions | **554 passed** | **516 passed, 38 skipped** |
| Entire suite | **1434 passed** | **1343 passed, 91 skipped** |

The M1/M2 totals match the pre-M3 correction baseline. The selected cases for every criterion also match the handoff's stated counts.

## 3. Acceptance matrix

“Met” below applies to the tested offline fixture profile. AC6 explicitly retains the established reservation/runtime limitations; the table does not turn these into a general resource sandbox.

| Criterion | Independent disposition and evidence | Mapped with tools / without tools |
| --- | --- | --- |
| **AC1** mismatch → repair → pass | **Met.** Real initial checker: 256 checks, 120 errors. Repair carries aggregate feedback, correct parent/hash links, and final 256 checks/zero errors. CLI exits 0; evidence inspects complete. | 35 passed / 14 passed, 21 skipped |
| **AC2** compiler-error repair | **Met.** Real broken attempt has compile failed, simulation not run. Reviewed repair passes. Candidate and verified-copy hashes agree. | 39 passed / 14 passed, 25 skipped |
| **AC3** calls/repairs/retries | **Met.** Initial pass consumes one call; successful one-repair paths consume two. Cycle consumes three; failed provider calls are counted. Zero retries. Actual provider spy agrees with recorded counts. Default-limit exhaustion remains a labeled provider/trust/verifier double. | 100 passed / 88 passed, 12 skipped |
| **AC4** terminal outcomes and trust | **Met within fixture scope.** Provider, timeout, missing-tool, extraction/interface/policy and provenance cases stop appropriately. Unreviewed bytes never reach verification in the negative tests. Reviewer additionally verifies `checker_inconclusive` through the controller with a synthetic verifier, one call and zero repairs. | 56 passed / 31 passed, 25 skipped; plus reviewer probe |
| **AC5** repeat/cycle/exhaustion | **Met.** Repeated hashes have fresh candidate IDs and no verification directory. One-repair exhaustion retains mismatch then compile failure. Accepted default-limit controller-double coverage is unchanged. | 60 passed / 36 passed, 24 skipped |
| **AC6** budgets | **Met for the tested reservation/capture/retained-artifact behavior, with qualifications.** Controlled clock, prompt, feedback, per-stream and storage boundary tests pass. There is a cleanup-inclusive 104 s verification reservation and a compiled-image estimate, not hard timers/disk limits inside M1. No arbitrary-RTL resource guarantee is accepted. | 42 passed / 41 passed, 1 skipped |
| **AC7** provider privacy | **Met for reviewed fixtures.** Actual provider objects/views and stored provider-visible files have zero hits for the tested private paths, checker signatures and real nonces. Positive control finds those terms in private evidence. Hostile-diagnostic/sentinel regressions pass. | 49 passed / 45 passed, 4 skipped |
| **AC8** evidence and immutability | **Met.** All 12 normal runs inspect complete; all artifact hashes independently resolve. Tampering, cross-run parents, wrong indexes/IDs, invalid JSON/types/Unicode, FIFOs, symlinks, collisions and incomplete runs retain regression coverage. | 158 passed / 154 passed, 4 skipped |
| **AC9** interruption/errors | **Met on tested macOS.** Signals land while `vvp` runs; 130/143, no new result, partial evidence, no surviving recorded child. Post-commit signals preserve already-completed evidence and report it accurately. Capture failures cannot pass. | 17 passed / 12 passed, 5 skipped |
| **AC10** M1/M2 preservation | **Met.** Exact baseline counts above; all four M3 compatibility guards pass. Trusted fixture hashes and approved source are unchanged. Prior E2 reconstruction established unchanged pre-E2 command bodies. | 880 baseline + 4 guards / 827 baseline, 53 skipped + 4 guards |
| **AC11** public examples | **Met.** All 12 fresh public CLI runs reproduce expected exits/stops; metadata contains no invented token/cost usage. Tests and prior probes cover README-equivalent paths including spaces/Unicode. | 27 passed / 12 passed, 15 skipped |
| **AC12** handoff and independent review | **Met for software handoff/review.** Both handoff documents were read and checks independently executed; this report and the updated index supply the review artifact. | Documentation/review evidence |
| **AC13** board availability and programming smoke test | **Not met / not started.** No selected/qualified board, build host, tools or actual programming evidence. | No hardware test executed |
| **AC14** verified core on physical FPGA | **Not met / not started.** No source-linked bitstream/programming and observed physical I/O evidence. | No hardware test executed |

The AC9 distinction is intentional: cancellation during active work produces an incomplete run; a signal after the completion marker does not erase an already committed result. This matches the independently reviewed state-aware reporting correction.

## 4. Fresh runtime and privacy audit

All 12 public CLI runs matched independently asserted expected exit, stop, category and call counts. Real compiler errors never simulated. All successful trajectories ended with 256 checks and zero errors. Repeat/cycle attempts had no second verification of repeated bytes; zero retries and null usage were preserved.

The production-provider spy observed **19 requests** across the 12 sequences, matching recorded call counts. The provider-visible union was `attempt_index`, `feedback`, `max_response_bytes`, `previous_candidate_text`, `prompt_text`, `prompt_version`, `request_id`, `settings`, `task`. Initial and repair request shapes differ as designed.

The independently repeated scan covered **38 provider-visible files**, **25 private search terms including 9 actual nonces**, and found **0 hits**. Its positive control found **20 of those 25 terms** in private verification records/simulator logs. These are this review's counts, rather than the handoff's separately reported 19/24 positive-control figure. Full request objects and provider views were also scanned by the replayed spy probe, with zero reported hits, and their counts/results were independently audited.

This is meaningful negative evidence for the selected fixture and terms, reinforced by sanitizer tests; it is not proof of privacy for every future benchmark or diagnostic format. It is not evidence of model intelligence: responses are reviewed canned fixtures, and default-limit exhaustion uses explicitly labeled doubles.

## 5. Findings, readiness gate and follow-ups

### M3-R1-G1 — Important readiness gate: physical FPGA acceptance is missing

**References:** `docs/milestones/M3_PLAN.md` section 8, AC13/AC14; `docs/DECISIONS.md:75` (Q11); `docs/reviews/M3_HANDOFF_R1.md:263`–267.

**Verified state:** the handoff explicitly says hardware work has not started and supplies no board, toolchain/build-host qualification, programming or physical I/O evidence. No hardware test was independently executed. This is an acknowledged milestone gap, not a newly discovered software defect.

**Consequence:** the mandatory full fall M3 gate cannot be marked complete or technically approved. A local software demonstration, optional webpage or model call cannot satisfy AC13/AC14.

**Required next actions:** confirm actual board/part access, build/programming host, toolchain/license/programmer and hardware owner under Q11. First execute and record the known-good board smoke test (AC13). Then build/program an identified simulation-passing core with linked source/wrapper/constraints/bitstream identities and observe predefined physical I/O (AC14). Use exact-file claims and obtain independent review of the resulting evidence. No board purchase, model, availability or successful programming is assumed here.

### M3-R1-N1 — Minor: persist controller-level inconclusive-checker coverage

**References:** `docs/reviews/M3_HANDOFF_R1.md:148`; `tests/unit/test_repair_controller.py` (no current `checker_inconclusive` controller case).

The handoff uses the exhaustive repairability table for this AC4 edge. The reviewer separately exercised the actual controller with a synthetic inconclusive M1 result: it correctly returned unknown, made one call, invoked no repair and saved an inspectable result. Thus behavior is verified and not a software-approval blocker.

**Recommendation:** add this small labeled controller regression at the next owned test change. Do not add or alter a trusted checker to manufacture the outcome.

### Other non-blocking planning/evidence notes

- DECISIONS section 9 still labels M3 record choices and M3-P9 as proposed/pending review. Their technical implementation is reviewed; team adoption is not established by this report. Refresh review pointers/status separately and record any actual adoption authority before treating these proposals as team-confirmed architecture.
- The handoff's correction to the old Git assertion is verified: `git diff --quiet HEAD -- src/verilog_copilot/tools` returns **1**; `icarus.py`/`simulation.py` retain the previously approved hashes `86c0bf26…`/`17ceeec6…`. `process.py`, tracked fixtures, `storage.py` and `pyproject.toml` return 0 for their checks. This is pre-existing uncommitted M2 work, not an M3 modification. Whole-file inventories, including untracked fixtures, were used for preservation rather than relying on `git diff` alone. Historical handoffs remain immutable.
- The evidence script is a report generator; its exit status alone does not assert acceptance. The independent audit supplied strict assertions. If the probe becomes a reusable automated gate, add explicit failure status under a separate claim.

## 6. Prior-issue disposition

| Issue family | Current status |
| --- | --- |
| M3-A original I1/I2 and M3A-R2-N1 | **Fixed; retained.** Reviewed record checks and validated nested storage loading remain covered; approved source unchanged. |
| M3-B original I1/I2/I3/N1 | **Fixed; retained.** Bounded evidence reads, feedback limits and private-name regressions pass. |
| M3B-R2-N1 | **Resolved by implemented feedback preflight**, retaining the pending team-decision label for M3-P9. |
| M3C-R1-N1 | **Accepted coverage complete:** default-limit controller double plus real one-repair CLI exhaustion. No third fixture required. |
| M3C-R1-N2 | **Deferred**, minor for the closed static registry. |
| M3-D I1–I4/N1 and R2-I1 | **Fixed; retained.** Approved storage and regressions unchanged. |
| M3-E1 I1/I2/N1 | **Fixed; retained.** Cleanup-aware reservation, response normalization and never-invoked deadline coverage pass. |
| M3-E2 N1/N2 | **Fixed for reported cases; retained.** Current status and completion-boundary messages remain corrected. |

## 7. Scope, limitations and next gate

Software acceptance is limited to reviewed offline `adder4` responses on the tested macOS environment. The cleanup reservation, executable-size estimate and disclosed parent-path race remain known limits. They are not a hard execution sandbox. Linux, a clean dependency install/checkout, SIGHUP, second-signal timing and a live provider were not independently tested in this milestone run.

Q02 and Q05 remain gates before live generation and processing model-produced RTL. The actual off-the-shelf-model academic baseline is not demonstrated by mock/replay repair. Benchmark scores, synthesis area/timing, hardware performance, faculty checkpoint completion and advisor approval remain unclaimed.

**Next required work is M3-HW, with Q11 resolved and AC13/AC14 evidence produced.** Minor regression/planning follow-ups may proceed under their own claims. A thin local demo webpage can be a separately assigned presentation task; it does not replace hardware or relax execution trust.

The next full-M3 review must retain this software evidence, track G1 and prior issues explicitly, verify the source-to-board path and actual observations, and only then consider complete milestone approval. No software rewrite is required by this review.

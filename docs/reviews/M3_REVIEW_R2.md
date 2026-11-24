# M3 Independent Review R2 — Inconclusive-Checker Regression

**Date:** November 23, 2026  
**Milestone:** M3 / M3-F offline software acceptance follow-up  
**Round:** R2  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES**, for the offline software scope only.  
**Full M3:** **NOT COMPLETE / NOT TECHNICALLY APPROVED**; physical FPGA AC13/AC14 remain unmet.

Reviewed Claude Code's [M3_HANDOFF_R2.md](M3_HANDOFF_R2.md) against [M3_REVIEW_R1.md](M3_REVIEW_R1.md), the [M3 plan](../milestones/M3_PLAN.md) and the shared project contract. **M3-R1-N1 is independently verified fixed.** No new blocking software defect was found. This review does not establish a live-model baseline, team adoption of proposals or faculty approval.

## 1. Scope and preservation

The actual delta from the R1 review's saved SHA-256 inventory is exactly:

- One appended test in `tests/unit/test_repair_controller.py`.
- New implementation handoff `docs/reviews/M3_HANDOFF_R2.md`.
- Handoff status/index/ownership updates in `docs/reviews/README.md` and `docs/ROADMAP.md`.

All application source, other tests, fixtures, registry, README, M3 plan, DECISIONS, personal assistant instructions and historical reports remain byte-identical to the R1 snapshot. The previous controller test file is an exact **25,536-byte prefix**, with **1,862 bytes appended**. Its SHA-256 changed from `9f0a10d514c774a71d7d9ac4420f409d84c8b1135e8b34fbb7b177b333b64365` to the reported `1d8f82c50a0076a940ccd025cfb3e56d9d7594f1508b45c4fd85dbe868ec9989`.

This is review-only: reviewer edits are confined to this new report, the review index and required roadmap status/ownership entries. No application or test edits, dependency installation, live API calls, commits, pushes or tag changes.

## 2. Independently executed checks

Used the existing local `.venv` and Icarus environment. Scratch evidence: `/private/tmp/capstone-m3-r2-review.fv33z68m/`.

| Executed command | Result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3-r2-review.fv33z68m/full --junitxml /private/tmp/capstone-m3-r2-review.fv33z68m/full.xml` | **1435 passed**, 90.02 s. Process-table access was authorized for the existing simulator signal/cleanup tests. Saved `full.log` and `full.xml`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3-r2-review.fv33z68m/no-icarus --junitxml /private/tmp/capstone-m3-r2-review.fv33z68m/no-icarus.xml` | **1344 passed, 91 skipped**, 32.22 s. Every skip explicitly reports unavailable `iverilog` and/or `vvp`. Saved `no-icarus.log` and `no-icarus.xml`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3-r2-review.fv33z68m/sensitivity.py` | Scratch-copy control: **1 passed**. Removing the non-repairable stop: **1 failed as expected**. The optional category mutation setup then stopped on its own replacement assertion before that variant executed; corrected separately below. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3-r2-review.fv33z68m/category_probe.py` | Corrected scratch-only category mutation: **1 passed**, as expected because the separate definite-failure requirement still prevents repair. |

The two full-suite JUnit files were parsed independently: the new regression passes in both environments. They contain **57 controller passes** with Icarus, and **43 controller passes / 14 skips** without it. These are subsets of the full runs, not additional isolated suite executions. The implementer's reported 1435 and 1344/91 totals are reproduced.

The sensitivity probes use copied source/tests and the new test node, selected with `-p no:cacheprovider -q` and scratch `--basetemp`; the copied configuration and `PYTHONPATH` point to the copy. No production source was mutated. Saved outputs are `sensitivity-control.log`, `sensitivity-no-nonrepairable-stop.log`, `sensitivity-category-only.log` and `sensitivity-results.json`.

## 3. Findings and prior-issue disposition

### M3-R1-N1 — Minor, fixed: permanent controller-level inconclusive-checker coverage

**Reference:** `tests/unit/test_repair_controller.py:535`–561.

**Verified:** the test uses the real controller, real reviewed mock provider and real storage, with an explicitly labeled synthetic verifier. Its selected sequence would normally repair a mismatch. The synthetic result instead contains an unknown verdict and an inconclusive checker; no trusted fixture/checker is modified.

The assertions verify the non-repairable stop, final unknown/category, one provider call, zero invoked/prepared repairs, one initial request, no repair request, one verification, a single inconclusive attempt, complete saved-run inspection and absence of attempt `001`. It is not just a pure-policy table test.

**Sensitivity evidence:** removing the stop at `repair_models.py:904` makes the test fail when real storage refuses the attempted transition: `a repair attempt follows only a completed, repairable attempt`. The storage safety layer catching the transition does not make the mutant pass. Adding only `checker_inconclusive` to the repairable-category table leaves the test passing because `is_repairable` independently requires `Verdict.FAIL` (`repair_models.py:689`–707). That is expected layered behavior, not evidence that inconclusive outcomes are repairable.

**Disposition:** fixed; no further change required for N1.

### M3-R1-G1 — Important milestone gate, unresolved: physical FPGA evidence

**References:** [M3_PLAN section 8](../milestones/M3_PLAN.md#8-acceptance-matrix), AC13/AC14; `docs/DECISIONS.md:75` (Q11).

The correction does not supply board/part availability, qualified build/programming tools or physical I/O evidence. No hardware check was performed during this review. This is an acknowledged readiness gap, not a new application defect. **Full fall M3 cannot be marked complete.**

**Required action:** resolve Q11 with actual board/part, toolchain/license, host/programmer and hardware owner; record a known-good programming smoke test; then build/program an identified simulation-passing core with source, wrapper, constraints and bitstream identities and observe predefined physical I/O checks. Save a new handoff for independent review. A software CLI or webpage does not close this gate.

| Carried item | Status after R2 |
| --- | --- |
| R1 software AC1–AC12 approval | **Retained within the prior offline scope.** Source/fixtures are preserved and the full regressions pass. AC4 gains the permanent controller case. |
| Earlier M3-A/B/D/E issue closures recorded in R1 section 6 | **Retained**; approved source is unchanged and its regressions pass. No new per-issue adversarial reproduction is claimed. |
| M3C-R1-N1 default-limit exhaustion coverage | **Accepted coverage retained**: controller double plus real one-repair CLI evidence from the prior review; no third fixture required. |
| M3C-R1-N2 closed-registry field-type hardening | **Deferred**, minor, unchanged. |
| R1 DECISIONS review-pointer/adoption note | **Deferred** to a separately owned documentation/decision update. Review approval does not adopt M3-P1–P9 for the team. |
| R1 evidence-script exit-status qualification | **Retained**: report generators are not assertion gates; this review relies on actual pytest outcomes and sensitivity checks. |

## 4. Acceptance and remaining limitations

| Criterion / gate | R2 disposition |
| --- | --- |
| R1 N1: permanent regression with unknown, one call and no repair | **Met**, including mutation sensitivity and execution without Icarus. |
| M3-AC4: inconclusive checker is terminal | **Met for the labeled controller double**; no claim that real Icarus produced an inconclusive result here. |
| M3-AC10: preservation and with/without-tool regressions | **Met for this correction.** Application/fixture hashes match R1 and both complete suites pass. |
| M3-AC12: handoff and saved independent review | **Met for software follow-up**, through the R2 handoff and this indexed report. |
| Other software criteria AC1–AC3, AC5–AC9 and AC11 | **Prior scoped approval retained**, supported by unchanged implementation and full regression results. The 12-sequence CLI/privacy acceptance probe was not separately rerun in this test-only follow-up. |
| M3-AC13 / AC14 | **Not met / unchanged.** Physical board evidence remains required. |

Known limits remain: offline reviewed `adder4` fixtures only; no live-model demonstration or benchmark score; Q02/Q05 remain gates for live integration and processing model-produced RTL. The 104 s verification-start reservation is not a hard timer inside M1, the compiled image size remains estimated, and the disclosed parent-path race is unchanged. Linux, SIGHUP, second-signal timing and a clean dependency installation were not tested here. The earlier independent CLI/privacy audit remains dated R1 evidence, not a fresh R2 execution.

## 5. Next bounded task and re-review criteria

1. No further application fix is required for M3-R1-N1. Preserve the new regression.
2. Team/Roles 3 and 4 should resolve Q11 and begin M3-HW under exact-file claims. Save actual qualification and programming observations rather than assumed availability.
3. Refresh active planning/review pointers and record actual proposal adoption separately; retain historical records unchanged.

The next full-M3 review must explicitly track G1, verify AC13/AC14 evidence linking the simulation-passing core to the physical board, retain software regression coverage, and distinguish fixture evidence from real-model evidence. Approval of this correction does not approve hardware that has not been demonstrated.

# M2 Review R1 — Offline milestone acceptance

**Date:** November 22, 2026  
**Milestone and round:** M2-G, milestone acceptance, R1  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for offline M2 on `adder4`.

## Review scope

This review reproduces the acceptance evidence in [Claude Code’s M2-G handoff](M2_HANDOFF_R1.md) against the [12 acceptance criteria](../milestones/M2_PLAN.md#12-acceptance-and-test-matrix). The application, tests and fixtures match the previous M2-F review snapshot. The current code is in the working tree on `726ceaf`, with source hashes recorded in the checked manifests. The M1 tagged baseline resolves to `e2e1066`.

Codex did not author the M2-G handoff and reran acceptance independently of it. For source independence, this verdict combines the non-author slice reviews. Codex reviewed Claude Code’s [contracts](M2A_CONTRACTS_REVIEW_R4.md), [mock and prompts](M2B_MOCK_REVIEW_R2.md), [extraction](M2C_EXTRACTION_REVIEW_R2.md), [storage](M2D_STORAGE_REVIEW_R4.md) and [replay tests](M2F_REPLAY_REVIEW_R3.md). Claude Code reviewed Codex’s [controller and CLI](M2E_CONTROLLER_REVIEW_R1.md) and [replay source](M2F_REPLAY_REVIEW_R2.md). Neither agent was a non-author of the entire milestone. This is a technical acceptance assembled from those reviews and a fresh integration run.

## Independently executed commands

macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0. These commands ran from the repository root. `SCRATCH` is `/private/tmp/capstone-m2g-review.7wLO2y`, created for this review. Scripts, logs and acceptance artifacts are in that scratch directory.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/no-icarus"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$SCRATCH/matrix.py"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$SCRATCH/cli_acceptance.py"
```

- **Full suite:** 876 passed in 53.89 s with Icarus. 823 passed and 53 skipped in 15.43 s with `PATH=/usr/bin:/bin`. All skips cite missing `iverilog` or `vvp`.
- **Matrix:** Re-expanded the handoff Appendix A node IDs and ran AC1–AC11 separately both ways using `python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp <fresh> <nodes>`. Ran the eight M1 baseline files alone both ways. All reported counts matched.
- **CLI and probes:** Recreated 19 direct CLI invocations and two instrumented invocations for signals with distinct scratch outputs. Also ran an AC2 spy through the real controller and checked the completed runs with `inspect_run`. An initial signal run could not use `/bin/ps` under the local sandbox and was excluded. The final scratch observer recorded each actual `vvp` child PID at spawn and confirmed the PID existed before the signal and was gone after CLI exit. It left the production runner unchanged.
- **Documentation checks:** `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$SCRATCH/post-docs" tests/unit/test_rtl_policy.py tests/unit/test_generation_models.py` passed 309 tests after the status updates. Verified 169 local Markdown links and anchors and ran `git diff --check`.
- **Not executed:** SIGHUP, concurrent changes to replay source files, live inference, simulation of model-generated RTL, VerilogEval/RTLLM, synthesis and FPGA. These results cover the adopted offline scope and do not establish the academic model baseline.

## Acceptance criteria

All 12 criteria met within the adopted offline scope. Counts in the table overlap because some tests verify more than one criterion.

| Criterion | With Icarus | Without Icarus | Independent evidence |
| --- | ---: | ---: | --- |
| AC1 — Offline one-shot | 26 passed | 22 passed, 4 skipped | Raw and fenced mocks save the pinned candidate and pass Icarus. Each stored run records one provider call, zero retries and zero repairs. Mock usage is null. Generate-only returns `unknown`. |
| AC2 — Public/private boundary | 13 passed | 13 passed | The real controller called the spy exactly once. Its view matched the task and request allowlists. Private checker path, source line, top name and nonce label were absent from the full request and saved input artifacts. |
| AC3 — Provider substitution | 25 passed | 25 passed | Both adapters pass the shared checks. The public CLI uses the same controller and writer. Replay saves identical RTL. Second-hop and model-label mismatch store normalized errors. The provenance branch in `controller.py:120–131` enforces the safety contract. |
| AC4 — Extraction | 31 passed | 31 passed | Raw and fenced inputs preserved. In 13 completed attempts the stored byte span reconstructs the candidate exactly. Empty and multiple-block output stopped before verification. Truncation and line endings were checked by the tests. |
| AC5 — Interface checks | 52 passed | 52 passed | The ANSI subset accepts supported ports and rejects mismatches. Unsupported forms are distinct. `wrong-interface` stopped before verification. A valid header with a bad body reached Icarus and returned `compile_error`. |
| AC6 — Lineage | 6 passed | 6 passed | Identical samples got distinct run, sample, trajectory, request, response and candidate IDs, identical fingerprints and candidate hashes, attempt 0 and no parent. The generation schema is 1 and embeds M1 verification schema 3. |
| AC7 — Reviewed verification | 22 passed | 18 passed, 4 skipped | All ten registered mock outcomes matched. Correct designs passed 256 checks. Wrong RTL returned `test_mismatch`. Bad syntax never simulated, policy rejection never compiled and admitted hang returned `simulation_timeout`/`unknown`. |
| AC8 — Execution gate | 23 passed | 18 passed, 5 skipped | Saved mock replay in verify mode returned `provenance_blocked` without a verification directory. The test suite checked the real-tool launch spy for recorded live output, unchanged model origin, tampered records and the valid reviewed-mock control. M2-P2 permits source-preserving trust eligibility. Requiring independent registry authority and declining to grant it to editable replay records meets the constraint. |
| AC9 — Failure and cancellation | 14 passed | 14 passed | Failure, missing Icarus and generation-only did not report pass. Interrupting the observed simulator yielded SIGINT 130 and SIGTERM 143. Both retained request, response, candidate and partial verifier files, reaped the observed `vvp` child, and left no completed result. |
| AC10 — Evidence preservation | 12 passed | 12 passed | Each completed record’s artifact hashes verified, including verification copies where present. All 22 manifest source hashes matched the workspace. Collision returned exit 2 with the original file tree unchanged. Containment and incomplete-evidence regressions passed. |
| AC11 — M1 compatibility | 289 passed | 241 passed, 48 skipped | M1-only rerun gave 287 passed and 239 passed with 48 skips. The eight M1 test files and trusted fixtures match the tag. Original CLI `verify` passed 256 checks. An AST import scan found no imports of test modules from the 22 production modules. |
| AC12 — Reproducible handoff | Reviewed | Reviewed | The documented offline mock and replay outcomes reproduced using fresh output paths. The handoff, this review, the history index and current status point to the executed scope and limitations. Appendix B has minor command omissions below. |

## Review findings and dispositions

| ID | Severity | Status and recommendation |
| --- | --- | --- |
| M2G-R1-N1 | Minor | **Unresolved.** Handoff Appendix B assigns rows 2 and 7 the same implicit `--output` path (`M2_HANDOFF_R1.md:253,258,274`). Rows 15 and 16 omit required `--output` (`:266–267`). Literal repetition exits 2 instead of exercising those provider outcomes. The independent run used unique paths and reproduced every outcome. Give future acceptance examples explicit per-run destinations. |
| M2G-R1-N2 | Minor | **Unresolved.** `CONTRIBUTING.md:25` still describes M2 as future work, and `docs/DECISIONS.md:323` ends with M2-F awaiting review. Refresh those pointers at the next documentation handoff while preserving the adopted decision and the dated record. |
| M2F-R3-N1 | Minor | **Fixed.** Verified the handoff’s updated M2 review pointers and synchronized the current README, architecture, M2 plan and roadmap with this verdict. |
| M2F-R2-N1/N2 | Minor | **Unresolved, documented.** `docs/ARCHITECTURE.md:108` and the README describe the source-field validation boundary and why the provenance stage can say `ok` with no origin. The team can decide whether to require full source inspection or revise the status vocabulary. |
| M2F-R1-N1/N2 | Minor | **Fixed.** The bounded FIFO and actual edited-record regressions in the R3 review still pass in the full suite. |
| Earlier M2-A–D blockers | Important in their review rounds | **Fixed in the linked re-reviews.** Contract consistency, fixture I/O, extraction/interface and storage containment/inspection evidence remain current. No app or test change appeared in the acceptance handoff. |
| M2-E N1–N4, D-5, concurrent replay-path changes, FU-M1-1 | Minor or documented limitation | **Deferred.** Carry forward CLI exit-code inconsistencies, Git metadata limits, absolute replay references, the replay path-check/open race and the M1 version-log collision. D-4 remains closed in its source review, and M2-E N5 was fixed earlier. |

## Handoff

M2 is technically complete locally for the adopted offline milestone. Live provider access and budget (Q02) and execution isolation (Q05) remain separate gates. Named student ownership (Q01) remains open. Keep the model-generated RTL execution gate closed. Before beginning M3, agree on the repair budget and repairable outcomes (Q06) and assign the bounded implementation. No new team decision was adopted in this review.

The report, review index and current-status documentation were updated. Historical reports and handoffs, application code, tests, fixtures and Git refs were preserved.

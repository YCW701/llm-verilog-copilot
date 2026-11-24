# M3-E1 Independent Review R1 — Bounded Repair Controller

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-E part 1 (controller)  
**Round:** R1  
**Reviewer:** Codex; implementation authored by Claude Code.  
**Verdict:** **CHANGES REQUIRED**

Reviewed [M3E_CONTROLLER_HANDOFF_R1.md](M3E_CONTROLLER_HANDOFF_R1.md) against the shared specification, architecture, decisions and [M3 plan](../milestones/M3_PLAN.md), including prior [M3-D approval R3](M3D_STORAGE_REVIEW_R3.md). Ordinary repair sequences work and the complete existing suite passes. Two important gaps remain: cleanup is omitted from the verification time reservation, and malformed provider metadata can produce a returned pass whose saved run fails inspection.

The split into controller E1 and CLI E2 is reasonable. No CLI is claimed or reviewed here. The user-facing clarification permitting controller test-double coverage of default-limit exhaustion is honored; adding a third fixture is **not** required for this slice.

## 1. Scope and preservation

| New file | SHA-256 at review |
| --- | --- |
| `src/verilog_copilot/repair_controller.py` | `0982c40099c661d040d4e5a81ebc8c3a259ce2299d6abb1ae64c769dd244b357` |
| `tests/unit/test_repair_controller.py` | `1fbf52a37306995c3b686c51ac64158b8d3f44bb3ef9f0cdee6ee846bf15ef9b` |

Compared all pre-existing source/test hashes with the M3-D review snapshot: **none changed**. Controller source is 392 lines and its test file 426. M1/M2, `cli.py`, M3-A/B/C/D, fixtures and registry pins remain intact. The previously read shared instructions/plans are unchanged apart from the disclosed DECISIONS note, which was inspected. That note records the exhaustion coverage choice and proposes M3-P9.

This is review-only. Codex edits only this report, the review index and the required roadmap status/ownership entry. No source/test/fixture, dependency, historical report, commit, tag or remote change is made by the reviewer.

Documentation checks passed: `git diff --check`, all 170 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming the exact edit scope and unchanged Git heads/tags.

## 2. Independently executed tests

Environment: macOS, existing `.venv`, Python 3.14.6, pytest 9.2.0, Icarus 13.0. Local scratch evidence: `/private/tmp/capstone-m3e-review.gp8ew3h3/`.

| Executed command | Result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-review.gp8ew3h3/full` | **1398 passed**, 65.84 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-review.gp8ew3h3/no-icarus` | **1322 passed, 76 skipped**, 27.55 s; `no-icarus.log`. All skips identify missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_controller.py --basetemp /private/tmp/capstone-m3e-review.gp8ew3h3/focused` | **47 passed**, 8.74 s; `focused.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3e-review.gp8ew3h3/test_controller_probes.py --basetemp /private/tmp/capstone-m3e-review.gp8ew3h3/probes-final` | **2 failed, 9 passed**, 1.24 s; `probes-final.log`. Reviewer-authored probes outside the repository. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3e-review.gp8ew3h3/real_controller_probe.py` | **12/12 actual controller runs with real Icarus** matched sequence stops/call counts and inspected complete. A thirteenth run reproduces the malformed-metadata finding with actual Icarus verification. `real.log`, `real/summary.json`. |

The 12 normal smoke runs use production provider/trust/verifier/clock defaults and each sequence's declared repair count, with the other limits at their defaults. In particular, `exhausted-one-repair` has **one** allowed repair; this is not default-two-repair exhaustion. The hanging sequence actually timed out after approximately 10.16 s. No API, replay repair provider or model-generated RTL execution was used.

The nine passing additional probes cover the previously untested deadline after repair-request preparation (`NOT_INVOKED`), five malformed response/envelope variants normalized as provider errors, provider cancellation leaving partial evidence, lowered response limits, and the feedback-floor exact/one-below boundary. The two failures are detailed below. An initial scratch import-path error was corrected before the final probe run; it was not an application failure.

Claude's mutation experiments were not independently rerun as separate experiments. Passing implementer-reported mutations are not used as substitute evidence.

## 3. Important findings

### M3E-R1-I1 — Verification reservation omits cleanup from the trajectory budget

**Severity:** Important; resolve before E1 approval/dependent CLI integration.

**References:** `src/verilog_copilot/repair_controller.py:144`–145, `:340`–351 and `:360`–365. The existing runner's cleanup allowance is in `src/verilog_copilot/tools/process.py:32` and `:228`–233. The M3 plan sections 2 and 5 require the trajectory budget to include probes and cleanup.

**Source evidence:** `verification_time_needed` reserves only two version-probe timeouts plus compile and simulation caps: **60 seconds** with default limits. The runner kills/reaps the process and then joins two capture pumps, each with up to **5 seconds** of drain grace, after the subprocess wait. This time is absent from the controller's reservation. A start-time check against the sum of execution caps therefore does not reserve the full allowed operation.

**Executed controlled-time reproduction:** the reviewer probe reaches the pre-verification check at elapsed 119 s of the 180 s trajectory. The controller sees 61 s remaining and admits the 60 s reservation. A synthetic verifier models those stage budgets plus 2 s of cleanup, within the runner's existing allowed grace. It returns the normal passing record. The controller publishes:

```text
stop_reason: passed
duration_s: 181.0
trajectory_deadline_s: 180.0
```

The duration assertion fails. This is a controlled-clock/resource-policy counterexample, **not a measured wall-clock overrun by real Icarus**. Normal smoke runs stayed within their budgets. The current after-attempt policy prioritizes a pass, so checking elapsed time only after verification does not repair the missing reservation.

**Consequence:** the claimed total trajectory bound can be exceeded while each individual subprocess uses its configured execution cap. Slow capture/cleanup is not merely a hypothetical extra provider call; it is part of the existing runner's documented lifecycle.

**Recommended fix:** reserve a documented conservative cleanup/drain allowance as well as execution caps, or propagate the remaining deadline through the tool boundary so stages and cleanup are budgeted together. Recheck available time at the launch boundary. Keep actual verification evidence intact; do not fix this by silently relabeling a known functional pass after the fact or changing trusted expectations. Any shared runner/M1 API changes need their own exact-file claim and compatibility tests; a broad runner rewrite is unnecessary. Add controlled-time boundary tests including cleanup and ensure insufficient time halts before starting verification.

### M3E-R1-I2 — Invalid response metadata survives normalization and breaks stored-run inspection

**Severity:** Important; resolve before E1 approval/dependent CLI integration.

**Reference:** `src/verilog_copilot/repair_controller.py:148`–175, particularly `:170`–175. Compare the approved storage read-boundary encoding check at `src/verilog_copilot/repair_storage.py:938`–957.

**Verified reproduction:** an injected provider wraps `RepairMockProvider("pass-first")` and returns its exact reviewed response unchanged except for `created_at="\ud800"`. IDs, adapter identity, raw text, hashes and candidate provenance remain correct. `_invoke` accepts the response because `models.check_response` does not reject that metadata's encodability. Storage's ASCII JSON serializer writes it, and the controller verifies the correct fixture and returns a pass. Inspection then rejects the saved response as unencodable.

Both the synthetic-verifier probe and a separate run with **real Icarus** reproduce:

```text
returned verdict/category: pass / none
inspect_repair_run(...).complete: False
problem: attempts/000/response.json contains text that cannot be encoded as UTF-8
```

**Consequence:** the controller can return an apparently completed result that fails the approved storage's own input contract. The correct fixture really passed; this does **not** show incorrect RTL obtaining a functional pass or bypassing execution provenance. It shows malformed provider output is not fully normalized before it reaches verification and publication. The default mock's normal timestamp is valid; the injected provider deliberately tests the adapter-fault boundary `_invoke` claims to handle.

**Recommended fix:** validate canonical UTF-8 serializability of the entire normalized response inside `_invoke`, alongside its existing record validation, before writing it or authorizing downstream work. Convert expected encoding/serialization failures into the existing bounded `internal_error` response with a generic message. Retain cancellation propagation and valid Unicode. Add tests for unencodable metadata in the initial and repair response, requiring an inspected-complete provider-error run and no verification of the affected attempt. Keep the approved storage rejection and fingerprint rules unchanged.

## 4. Non-blocking coverage note

**M3E-R1-N1 — Minor:** the permanent tests do not exercise the prepared-but-never-invoked deadline path described in the handoff. The independent reviewer probe does reach it: time passes during repair-request construction, the request is retained, no repair call occurs, counters are `(provider_calls=1, prepared_not_invoked=1)`, and the saved result inspects complete. Add this positive case to the permanent suite during correction. Its current behavior is verified correct; this is not another implementation blocker.

## 5. What works and carried-issue disposition

| Requirement / prior item | Assessment |
| --- | --- |
| Per-attempt provenance and execution gate | Actual sequence runs and negative provider-swapping tests pass. Trust requires the scripted raw-response pins plus exact extracted candidate bytes. Expectations are not used as controller verdicts; arbitrary changed bytes are blocked. |
| Correct stage and failure routing | Initial pass, repaired mismatch, repaired compile error, repeat/cycle, one-repair exhaustion, provider failure, timeout and pre-verification rejections produce their expected stored outcomes in all 12 real runs. |
| Lineage and storage integration | Candidate IDs/parents, previous bytes, feedback and result records validate. All normal smoke runs inspect complete. Git revision is collected before output creation. Existing source/tests and schemas are preserved. |
| **M3B-R2-N1**, feedback-budget stop representation | **Implemented resolution verified:** rejecting insufficient feedback budgets before creating files avoids an unrepresentable later stop. The exact floor and one-below tests pass. Proposed M3-P9 is technically reasonable for this offline scope; this review does not promote its team-decision status. |
| **M3C-R1-N1**, default-limit exhaustion | **Controller coverage fixed:** the labeled test double exercises three distinct repairable failures, three calls, two repairs, a budget stop and preserved failures. This follows the prior user-facing clarification. Real CLI one-repair exhaustion remains E2 work; a third registry fixture is not required. |
| **M3C-R1-N2**, static sequence field typing | **Deferred**, minor for the closed reviewed registry. |
| M3-D original/R2 findings | **Fixed; prior approval retained.** Approved storage is unchanged and its regressions execute in the full suite. I2 is an integration omission before that storage boundary, not a request to weaken it. |

Module separation is appropriate: orchestration uses provider-neutral records, the approved registry/RTL helpers and public verifier/storage boundaries. Test doubles are explicit injection points and production imports no test code. Offline-only configuration remains intact. No new framework, SDK or dependency is introduced.

The artifact check is explicitly an estimate, including a 1 MiB `sim.vvp` allowance. M1 can still write that executable before storage measures it. This disclosed limitation remains for the resource/isolation work; the current review establishes normal reviewed-fixture behavior, not a hard runtime disk sandbox. Parent-path races disclosed in M3-D are unchanged and were not exploited here.

## 6. Acceptance and correction gate

M3-E1 demonstrates the controller portions of AC1–AC5 and integration/provenance portions of AC7/AC8/AC10. AC6's complete time accounting is not met by the current reservation (I1), and malformed-response evidence integrity needs I2. CLI commands, signal handling and usage documentation belong to E2; they are not missing work within this agreed E1-only handoff. Full M3-F and physical FPGA AC13/AC14 remain pending.

Prioritized Claude Code actions:

1. Fix **I1** with explicit cleanup-aware time accounting at the tool-launch boundary. Preserve existing outcome evidence and M1/M2 behavior.
2. Fix **I2** by normalizing responses that cannot satisfy the storage encoding boundary. Verify both initial and repair cases, no extra retries/calls and no verification of malformed responses.
3. Add the positive never-invoked deadline case (**N1**) and permanent regressions for I1/I2. Re-run the full/focused suites with and without Icarus and the 12 real controller sequences.
4. Save a unique correction handoff addressing this report, release ownership and obtain the next independent review before E2 relies on the controller.

Re-review acceptance: both important adverse probes safely terminate with valid stored evidence rather than exceed the modeled launch budget or return an uninspectable completed result; all nine passing reviewer controls remain passing; all 12 normal real-Icarus sequence results remain unchanged; default-limit exhaustion remains clearly labeled as test-double evidence. Preserve the registry, trusted fixtures, schemas, storage checks and prior reports. Live model access/isolation and the required FPGA demonstration remain separate gates, not established by this controller review.

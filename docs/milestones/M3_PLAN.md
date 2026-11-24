# M3 implementation plan

**Date:** November 22, 2026  
**Scope update:** November 23, 2026, recording the user's November 22 report that the professor requires a physical FPGA demonstration in fall M3.  
**Project:** An LLM Copilot for Verilog Design, Rutgers ECE Group 62, four undergraduate students, academic year 2026–2027. Advisor Professor Hang Liu.  
**Status (updated November 23, 2026):** The offline repair software slices M3-A to M3-E are implemented and each independently **APPROVED WITH NON-BLOCKING ISSUES**; see the [review index](../reviews/README.md). The software acceptance handoff for AC1–AC12, [M3_HANDOFF_R1](../reviews/M3_HANDOFF_R1.md), awaits independent review. The physical FPGA track (M3-HW, AC13/AC14) has not started; board and tool access remain Q11. Claude Code implements the slices and Codex reviews each handoff. Named student assignments remain Q01.

## 1. Baseline and goal

Build the roadmap's **M3 — Bounded simulation-guided repair**. Start with reviewed offline `adder4` responses, real Icarus verification, bounded feedback, and traceable repair attempts. A failing initial candidate followed by a passing fixture demonstrates the controller and evidence path. Live LLM repair remains dependent on provider access and validated RTL execution isolation.

**Full fall M3 acceptance includes a physical FPGA demonstration.** The user reported the professor's requirement in DECISIONS C20. Begin board qualification alongside the repair work, then demonstrate an identified, simulation-passing copilot candidate through observable board I/O. Preserve M7 for the final hardware demonstration. The offline software slices provide intermediate evidence toward this expanded M3 gate.

M2 passed [milestone acceptance](../reviews/M2_REVIEW_R1.md). Claude Code's [correction review R2](../reviews/M2_REVIEW_R2.md) independently verified the pre-M3 changes with 880 tests passed with Icarus and 827 passed with 53 tool-dependent skips without it. These are previous executed results. This planning task ran documentation checks.

Follow [PROJECT_SPEC](../PROJECT_SPEC.md), [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS section 8](../DECISIONS.md#8-offline-m3-repair-defaults), and [TEAM_ROLES](../TEAM_ROLES.md). M3 contributes to **Checkpoint 2 — FALL · FINALS: Core system**. Technical fixture demonstrations establish engineering behavior. The academic off-the-shelf-model baseline requires actual model evidence. Semester reports and schedules stay in the team's Google Docs.

## 2. Adopted first-slice policy

| Control | Initial value or behavior |
| --- | --- |
| Repair triggers | Only checker-confirmed `test_mismatch` or compiler `compile_error`. |
| Trajectory | One initial sample and at most two repairs, at most three provider invocations total, zero transport retries. |
| Time | 180 seconds total measured with a monotonic clock. Compile at most 30 seconds, simulation at most 10 seconds, each capped by remaining trajectory time. |
| Feedback | At most 20 sanitized entries, at most 4 KiB UTF-8 in total. Only candidate compiler diagnostics or aggregate checker counts. |
| Artifact retention | 32 MiB per trajectory. Per-stream capture at most 1 MiB. Reserve space for terminal metadata before starting a stage. |
| Text bounds | Retain M2's 64 KiB public task and complete prompt limits, and 1 MiB response/candidate limits. If the previous candidate plus public task and feedback cannot fit the prompt, stop with an explicit budget reason. |
| Stop | Pass, exhausted repair budget, deadline, repeated candidate hash, artifact/prompt budget, cancellation, or any non-repairable result. |

All sizes count encoded bytes. Budget checks and manifests record effective values. The first repeated extracted candidate hash anywhere in the trajectory stops before another verification. A pass stops immediately. A provider failure consumes its invocation and stops. A request prepared but never invoked is recorded separately from actual invocation counts.

Stop reasons describe controller termination. Retain each attempt's generation and M1 verdict/category separately. A failure budget ending does not create a functional pass. Timeout, unsupported input, infrastructure failure and blocked execution retain their established meaning. Interrupted runs retain partial evidence and existing signal exit behavior.

## 3. Code inspection and compatibility

The following restrictions exist in the current code and must be handled deliberately.

| Existing entry point | Current restriction | M3 integration |
| --- | --- | --- |
| `models.check_request` | Only attempt index 0. | Add repair-specific request records and validation. Preserve M2 validation. |
| `models.check_candidate_consistency` | Initial candidate, no parent. | Add repair candidate lineage records. Reuse common value types and validation where applicable. |
| `config.GenerationLimits` | One call, zero repairs and retries. | Add a separate repair config with explicit limits. |
| `GenerationRun` | One `attempts/000`, one sealed trajectory and terminal one-shot result. | Add a repair trajectory writer. Reuse hashing and exclusive publication primitives. |
| `Provider.generate` | Takes the M2 `GenerationRequest`. | Keep it for the initial call. Introduce a narrowly scoped repair operation alongside it. |
| `controller.run_one_shot` | Owns an entire one-shot output root and terminal publication. | Use its behavior as the integration reference. A repair run must own one root and all attempts. Factor shared attempt operations only when required, with M2 behavior tests. |
| `verify` | Requires a trusted origin, blocks model-generated RTL. | Invoke through the same M1 boundary after independently establishing per-attempt provenance. |

The proposed M3 outer record family uses `repair_schema_version: "1"`. M1 verification remains schema 3. Existing M2 generation schema 1, examples, replay layout and validators keep their meaning. M3-A must record this extension in DECISIONS before dependent slices rely on it. Do not silently permit later attempts in M2 schema 1.

## 4. Proposed interfaces for review

These are M3-A implementation targets. Exact fields and signatures are reviewed in its handoff before downstream integration.

| Module | Proposed responsibility and interface |
| --- | --- |
| `repair_models.py` | Frozen provider-neutral `RepairLimits`, `RepairConfig`, `RepairRequest`, `RepairCandidate`, `RepairAttempt`, `RepairResult`, `RepairStopReason` and `SanitizedFeedback`, plus explicit validators. Reuse M2 `TaskSpec`, `GenerationResponse`, extraction/interface outcomes, hashes and IDs. |
| `feedback.py` | `build_feedback(verification, candidate, limits) -> SanitizedFeedback`. Consume bounded captured compiler data privately. Emit only approved public fields and safe diagnostics. |
| `repair_prompts.py` | `build_repair_request(task, previous_candidate, feedback, context) -> RepairRequest`. Version the template and fingerprint all provider-visible content and model settings. |
| `providers/repair_mock.py` | Scripted offline adapter with existing `generate(initial_request)` and `generate_repair(repair_request)`. Return `GenerationResponse` and advertise capabilities. Select only registered reviewed response cases. |
| `repair_storage.py` | One repair run writer with exclusive immutable attempt publication, lineage binding, budget accounting, inspection and final result publication. |
| `repair_controller.py` | `run_repair(task, provider, config, verification_context) -> RepairResult`. Own the bounded loop and stop policy. Reuse existing extraction, interface, registry provenance and M1 verification behavior. |
| `cli.py` | Add an explicit `repair` command after the controller is reviewed. Keep existing `verify` and `generate` behavior and exit semantics. |

A repair request needs run/sample/trajectory/request IDs, positive attempt index, previous candidate ID and byte hash, public task, previous candidate RTL, sanitized feedback, model label/settings, prompt version/fingerprint and response bound. Pass no `VerificationBundle`, run paths, private checker, replay source path or fixture sequence into it.

A repair candidate binds response ID, attempt index, parent ID and exact extracted bytes. Parent chains stay in the same run and sample. Each candidate has a fresh ID even when its bytes repeat. The final result reports actual calls, completed repairs, attempt verdicts, final stop reason and artifacts. A dependent repair is never an independent pass@k sample.

## 5. Feedback and execution integrity

Compiler output is untrusted input. Do not send raw log text to the provider. Match diagnostics only to the executed candidate copy, normalize its name to a public label and retain supported line/column information. Drop unmatched continuations and source excerpts. Redact private paths and nonce material before serialization. Tests must inject private-source sentinels and adversarial diagnostics. Truncation must be explicit and UTF-8 safe. If useful text cannot be established safely, use a minimal category-based summary.

For `test_mismatch`, expose the category and bounded aggregate check/error counts only. Keep individual private vectors and expected output hidden. Store raw logs locally under the artifact cap. Q08 still governs later benchmark feedback and held-out verification.

For every scripted response, the harness must look up the reviewed registry case itself and validate the raw response and extracted bytes. Script membership, a provider's declaration, prior verification and a repeated fixture hash alone grant no execution authority. Treat arbitrary or recorded live content as model-generated. Replayed mock content still has no execution origin. Do not execute it through the repair path.

Use the existing process runner, controlled tool environment and cleanup. Budget the version probes and cleanup as well as compile and simulation when enforcing the trajectory deadline. Reject another stage if its evidence cannot be retained within the remaining artifact budget. Reserve and document terminal-metadata space. No live call is part of the initial fixture slice.

## 6. Artifact layout

Proposed repair layout, distinct from M2's one-shot result contract.

```text
<repair run>/
  manifest.json
  public_task.json
  tasks/adder4/samples/<sample id>/
    attempts/000/             initial request, response, candidate and verification
    attempts/001/             repair request and feedback, response, candidate and verification
    attempts/002/             second repair when permitted
    trajectory.json           ordered attempt references and parent links
  result.json                 final repair result, published last
```

Each attempt records prompt/response/extraction evidence, exact hashes, stage results and verifier evidence when executed. A request may exist without a response after interruption. Do not seal an incomplete trajectory as complete. Artifact limits include logs, version probes, copies, records and temporary publication space. Resume is outside the initial slice. Existing runs stay readable under their original contract.

Historical M2 replay records can have provenance `ok` with no origin. Layout/hash inspection alone does not certify record semantics or execution trust. Evaluation should check candidate origin and outcome, and apply validators appropriate to the recorded version. Preserve the historical evidence.

## 7. Bounded implementation slices

Slice names below are the proposed internal breakdown of the existing M3 milestone.

| Slice | Deliverable | Proposed technical lead and cross-review |
| --- | --- | --- |
| **M3-A — Repair records and policy** | Frozen limits, request/candidate/result contracts, repairability and stopping rules, pure validation tests, versioned schema decision. | Roles 1/2 implement. Role 3 reviews failure policy. Role 4 reviews lineage/accounting. |
| **M3-B — Safe feedback and repair prompt** | Sanitization, diagnostic bounds, versioned prompts and public/private sentinel tests. | Role 2 implements. Role 3 reviews leakage and verification meaning. |
| **M3-C — Reviewed fixture sequences** | Offline failing-to-correct, repeat and exhausted sequences using the closed registry. No changes to existing trusted expectations. | Roles 2/3 implement. Role 4 checks response/source pins and cases. |
| **M3-D — Trajectory storage and limits** | Immutable multi-attempt evidence, parent bindings, incomplete-run inspection, artifact-budget behavior and cancellation evidence. | Role 1 implements. Role 4 reviews and documents reproduction. |
| **M3-E — Repair controller and CLI** | One bounded loop with real Icarus on reviewed fixtures, integration into `repair`, baseline compatibility. | Roles 1/2 integrate. Roles 3/4 review lifecycle and evidence. |
| **M3-HW — Fall board integration track** | Qualify board/tools first, then integrate a verified copilot core, build/program it, and record physical I/O and source-to-bitstream evidence. Proposed workflow permits human-initiated build/programming. | Role 3 leads board/wrapper/constraints. Role 4 owns build and demo evidence. Roles 1/2 review reproduction and core provenance. |
| **M3-F — Acceptance and independent review** | Full matrix, fresh CLI and physical-board evidence, implementer handoff and saved independent review. Requires the hardware track as well as the repair slices. | All roles contribute evidence. Codex independently reviews Claude Code's changes. |

The repair sequence started with M3-A; B and C followed its review under disjoint claims, then D and E. Board access and a known-good tool/programming smoke test can proceed in parallel under M3-HW. Core integration follows simulation verification. Shared files remain under one active editor, and the storage/controller slices depend on reviewed contracts. Named student assignments remain open.

### Fall hardware work

1. Confirm the board model, FPGA part/revision, actual access, build host, toolchain/version/license and programming connection. Check laboratory equipment before buying. Basys 3 is a candidate from the project conversation, with selection still pending Q11.
2. Build and program a known-good team-authored smoke test. Save commands, constraints and observed I/O. This qualifies the board path.
3. Choose the demonstration core and expected physical behavior. The existing `adder4` task is a proposed starting point: eight switch inputs and five LED outputs can show carry handling, including 15 + 1 = 16. Map actual pins only from the selected board's documentation.
4. Put board adaptation in a reviewed wrapper and fixed pin/clock/reset constraints. Keep the verified core hash and re-verify any changed core. Use the generated/repaired core that the recorded pipeline actually verified.
5. Reproduce synthesis, implementation, bitstream generation and programming. A team member may initiate each stage. Record source, wrapper, constraint and bitstream hashes, tool reports and the exact programmed image.
6. Observe predefined physical I/O cases and save the evidence. Report whether candidate generation was live, recorded-model or reviewed mock. Claim actual model behavior only with actual model evidence. No requirement for a live API call during the presentation is inferred from the board requirement.

Proposed board files live separately from provider/prompt code, for example under `hardware/<confirmed-board>/`. Once the board is selected, claim exact wrapper, constraint, build-script and hardware-instruction paths before writing them. Keep software trajectory evidence and board build artifacts traceably linked. Q05 also governs tool processing of model-generated RTL. Q11 is a fall M3 dependency and must be raised as a blocker if access is unavailable.

## 8. Acceptance matrix

All entries are planned checks for M3. This plan asserts no passing M3 tests.

| ID | Required evidence |
| --- | --- |
| M3-AC1 | Offline wrong-behavior fixture returns real `test_mismatch`, a repair request contains only sanitized feedback, and a reviewed correct response passes all 256 checks. Attempt indexes, parent IDs and hashes agree. |
| M3-AC2 | The syntax-error fixture returns real `compile_error` without simulation, then a reviewed repair compiles and passes. |
| M3-AC3 | Pass at attempt 0 makes one provider call. Success after one repair makes two calls. Never exceed three calls or two repairs. Zero retries. Count provider failures accurately. |
| M3-AC4 | Provider failure, timeout, missing tools, unknown checker outcome, extraction/interface rejection, provenance block and policy rejection produce no repair invocation. Verification never executes untrusted content. |
| M3-AC5 | Repeat and cycle sequences stop before another compiler invocation. Exhaustion records its reason and retains each prior failure. Distinct candidate IDs retain equal hashes where appropriate. |
| M3-AC6 | Deadline, insufficient prompt space, diagnostic cap, UTF-8 feedback bound, per-stream capture and artifact cap are enforced. Tests use controlled time and bounded stubs. Budget exhaustion preserves earlier evidence and is never counted as pass. |
| M3-AC7 | The actual provider sees no checker/reference source, nonce, private vectors, expected outputs or absolute paths. Hostile diagnostic text, trusted-source compiler errors and private sentinels do not leak. |
| M3-AC8 | All saved references and byte hashes resolve. Cross-run parents, skipped indexes, mutated evidence and contradictory outcomes are refused. Existing output paths are left untouched. Completed records are distinct from interrupted runs. |
| M3-AC9 | SIGINT/SIGTERM leave partial artifacts, no completed pass and no running tool children. Storage/capture failures preserve their classification. |
| M3-AC10 | M1 and M2 public commands, generation-schema-1 behavior, trusted fixtures and replay gate retain their regression coverage. Execute with and without Icarus and report tool-dependent skips. |
| M3-AC11 | `repair` CLI examples run in fresh directories and reproduce the initial failure, repair, final trusted verdict and stopping reasons. No mock token/cost or model-accuracy claims. |
| M3-AC12 | Implementation handoff lists files, commands/results, artifacts and limitations. Independent `M3_REVIEW_R1.md` records disposition against this matrix and the review index links it. |
| M3-AC13 | The selected physical board is available and a known-good programming smoke test works. Record part/revision, build/programming host and tool versions, constraints, commands and observed I/O. |
| M3-AC14 | A simulation-passing copilot core is built and programmed on the board. Source/core, wrapper, constraints and bitstream identities are linked. Predefined physical I/O checks pass with observed evidence. Manual initiation is acceptable. Label fixture, recorded-model and live-model evidence accurately. |

## 9. First Claude Code assignment

The original M3-A assignment below was delivered in its [implementation handoff](../reviews/M3A_CONTRACTS_HANDOFF_R1.md) and approved with non-blocking issues in [review R2](../reviews/M3A_CONTRACTS_REVIEW_R2.md). It defines the bounded software contract slice. Its scope stays separate from M3-HW, whose exact file claim follows board selection.

- New `src/verilog_copilot/repair_models.py`.
- New `tests/unit/test_repair_models.py`.
- `docs/DECISIONS.md` for the reviewed M3 record-extension proposal and its compatibility rationale.
- New `docs/reviews/M3A_CONTRACTS_HANDOFF_R1.md`.
- `docs/reviews/README.md` for its handoff link.
- `docs/ROADMAP.md` for ownership and progress.

Implement pure records, validators and policy decisions first. Cover finite numeric limits and booleans, repairable versus terminal categories, correct parent/hash/ID bindings, counters, stop reasons, and contradiction rejection. M3-A must make the separate repair-provider operation and storage-facing contract concrete for later slices. Preserve the M2 interfaces.

Run the targeted new tests and existing contract tests. Save exact executed commands/results and remaining limitations in the handoff, then release ownership for Codex review. Subsequent code changes and shared-controller refactoring require their own claims. Do not install dependencies or begin live calls as part of this slice.

## 10. Open gates and handoff

- Q01 needs named students and availability, including a board custodian and demonstration operator. This plan supplies role-level responsibilities. Claude Code is the assigned AI implementer and Codex the reviewer for the current sequence.
- Q06 is adopted for initial offline M3 under the user's instruction to apply the recommendations. Live request/token budgets remain Q02.
- C19 targets Opus 5.5 at high effort for the later runtime Messages API adapter. No live adapter or account access is established by this plan.
- Q05 requires adopted and validated isolation before model-generated RTL can execute. Q08 remains a gate for benchmark repair feedback.
- Q11 requires board/tool/build-host access and a working programming path during M3. The initial semi-automatic workflow is a proposal and the board remains unselected. Fully autonomous board deployment is outside the required acceptance evidence.
- M3-A must finalize the new record family and migration boundaries before B–E rely on them. Its pure contract slice adds no hardware tooling. M3-HW owns the fall FPGA work. Benchmark metrics and M5 synthesis/STA qualification remain separate.

This planning handoff created the plan and updated current decision/status guidance and the historical replay vocabulary note. Documentation consistency checks are recorded in the roadmap claim. No application implementation or M3 test execution is claimed.

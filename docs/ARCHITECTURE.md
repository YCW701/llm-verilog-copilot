# Architecture

Planning baseline: November 8, 2026. This describes the intended modular Python system; no application modules existed at the planning baseline. Core boundaries are adopted in [DECISIONS.md](DECISIONS.md); concrete tools and defaults remain proposals where marked.

Current status (M1 closeout, November 8, 2026): `cli.py`, `models.py`, `storage.py`, `rtl.py` (admission screen only), `tools/{process,icarus,simulation}.py` and `benchmarks/local_fixtures.py` implement the offline M1 harness. Codex technically approved it in [reviews/M1_REVIEW_R3.md](reviews/M1_REVIEW_R3.md) (APPROVED WITH NON-BLOCKING ISSUES) for the trusted-fixture scope. Its deviations from section 3 are recorded in DECISIONS section 6 (M1-D6); those entries remain **proposed** until the team confirms them. No provider, repair, benchmark or synthesis component exists yet.

Current planning update (November 11, 2026): Group 62 has **four undergraduate ECE students**, academic year **2026–2027**, advised by Professor Hang Liu. [TEAM_ROLES.md](TEAM_ROLES.md) proposes four technical ownership areas, with named assignments pending. The published M1 baseline and test evidence are recorded in [R4](reviews/M1_REVIEW_R4.md). M2 remains unimplemented; its contracts are proposed in [M2_PLAN.md](milestones/M2_PLAN.md). The future system below supports the [four academic checkpoints](ROADMAP.md#academic-checkpoints-and-milestone-mapping); M1 alone does not satisfy the off-the-shelf-model baseline.

Decision update (November 15, 2026): the user adopted M1-D1–D6, including the implemented verifier signature, schema 3 and the documented M1 deviations. Earlier dated pending statements above are historical. M2-A draft records/configuration have been handed off for independent review; M2 generation/repair remains incomplete. The user also requires a physical FPGA demonstration in M7 (DECISIONS C17).

Current M2-A review and adoption (November 16, 2026): [R4](reviews/M2A_CONTRACTS_REVIEW_R4.md) is **APPROVED WITH NON-BLOCKING ISSUES** for records/configuration only. Original I1–I4/N1 and M2A-R3-I1 are independently verified fixed. The user accepted M2-P1–P5, including ANSI-only initial interfaces and single-hop replay; see DECISIONS section 7. The public task/registry, prompt builder and mock provider now exist; extraction and ANSI interface validation are implemented and reviewed; generation storage is implemented and reviewed. The mock controller and generation CLI passed independent review. Replay is implemented and awaiting review. Full M2 remains incomplete and model-generated RTL execution remains blocked.

Current M2-B review (November 16, 2026): [R2](reviews/M2B_MOCK_REVIEW_R2.md) is **APPROVED WITH NON-BLOCKING ISSUES** for the delivered public task/registry, prompt and mock slice. M2B-R1-I1 is independently verified fixed: filesystem errors now normalize without swallowing cancellation. Fresh results: 588 passed with Icarus, 540 passed / 48 labeled skips without, 106 focused passes and 13 independent probe/control passes. Next: remaining M2-C extraction/interface and M2-D storage, then M2-E controller/CLI and M2-F replay. Full M2 remains incomplete; generated-RTL execution remains blocked.

Current M2-C review (November 22, 2026) is **APPROVED WITH NON-BLOCKING ISSUES**. The decimal-range exception, escaped-top classification, quadratic duplicate scan and surrogate-text validator issue are verified fixed. The full suite passed 720 tests with Icarus and 672 with 48 skips without it. [M2-C review R2](reviews/M2C_EXTRACTION_REVIEW_R2.md).

The November 22 M2-D R4 re-review is **APPROVED WITH NON-BLOCKING ISSUES**. Inspection containment and malformed-reference fixes are verified. Independent results were 816 passed with Icarus, 768 passed and 48 skipped without it, and all 14 prior probes passed. [M2-D review R4](reviews/M2D_STORAGE_REVIEW_R4.md).

M2 passed technical acceptance **with non-blocking issues** for offline mock generation and single-hop replay. The M2-G review covers acceptance across the controller, providers, artifact store and existing M1 verifier. [M2 technical review](reviews/M2_REVIEW_R1.md).

## 1. System flow

```mermaid
flowchart TD
    USER[Specification or experiment configuration] --> CLI[CLI and configuration validation]
    DATA[Immutable benchmark assets] --> BA[Benchmark adapter]
    BA -->|Public TaskSpec| CTRL[Generation and repair controller]
    CLI --> CTRL
    CTRL --> PROMPT[Prompt and RTL extraction]
    PROMPT --> PROVIDER[Runtime provider interface]
    PROVIDER --> MOCK[Offline mock adapter]
    PROVIDER --> LIVE[Configured API or local adapter]
    PROVIDER -->|Model response| PROMPT
    PROMPT -->|Candidate RTL| CTRL
    CTRL --> SIM[Simulation adapter]
    BA -->|Private verification bundle| SIM
    SIM --> RUNNER[Bounded tool process runner]
    RUNNER --> SIMTOOLS[Icarus or Verilator]
    SIMTOOLS --> RUNNER
    SIM --> VERDICT[Structured verdict and sanitized feedback]
    VERDICT -->|Failure and remaining budget| CTRL
    VERDICT -->|Pass or terminal failure| EVAL[Evaluation and aggregation]
    EVAL -->|Passing candidates only| SYN[Synthesis and timing adapter]
    SYN --> RUNNER
    RUNNER --> SYTOOLS[Proposed Yosys and OpenSTA]
    SYTOOLS --> RUNNER
    CTRL --> STORE[Run artifact store]
    SIM --> STORE
    SYN --> STORE
    STORE --> EVAL
    EVAL --> REPORT[JSON and CSV reports]
```

The controller decides what happens next. Adapters execute bounded operations and return structured data. The runtime model never controls shell commands, benchmark assets, or the pass/fail oracle.

## 2. Components and ownership boundaries

| Component / future path | Owns | Must not own |
| --- | --- | --- |
| `cli.py`, `config.py` | Input validation, selected adapters, explicit budgets, exit summary. | Repair policy, provider SDK calls, parsing tool logs. |
| `models.py` | Versioned provider-neutral records and outcome enums. | Tool invocation, SDK objects, implicit global configuration. |
| `controller.py` | Candidate lineage, stop conditions, one-shot/repair state machine. | Simulator-specific flags, benchmark file parsing, direct SDK calls. |
| `prompts.py`, `rtl.py` | Versioned generation/repair templates, bounded feedback, deterministic extraction and interface validation. | Changing testbenches, silently inventing missing interfaces. |
| `providers/` | Request/response normalization, capabilities, bounded transport retries, mock/API/local adapters. | Testbench access, compiler execution, deciding functional correctness. |
| `tools/process.py` | Argument-list subprocess execution, working directory, controlled environment, timeouts, process-tree cleanup, log limits. | Model-generated commands or simulator verdict interpretation. |
| `tools/simulation.py`, `tools/icarus.py` | Simulation contract, backend commands, compile/run outcome normalization. | Prompting and repair budgets. |
| `benchmarks/` | Task loading, fixed verification bundles, benchmark-specific verdict rules and provenance. | Provider selection or rewriting scoring assets. |
| `evaluation/` | Experiment scheduling, independent sampling, lineage-aware aggregation, pass@k, exports. | Treating dependent repairs as independent samples. |
| `synthesis/` | Passing-candidate mapping, reference comparison, area and timing reports. | Declaring functional pass or inventing missing constraints. |
| `storage.py` | Atomic artifact writes, IDs, hashes, schema version, replay metadata. | A database service or hidden selection of the best candidate. |

Use a simple synchronous controller first. No agent framework, web server, queue, distributed scheduler, or database is needed. Start with standard-library dataclasses, typing/Protocols, argparse, JSON, pathlib, and subprocess; add small dependencies only for demonstrated needs.

## 3. Contract baseline

These are semantic contracts, not final Python signatures. Freeze their first implementation in M1/M2; record incompatible changes and increment artifact schema versions.

| Record | Required information |
| --- | --- |
| `TaskSpec` | Task ID, public description, required top/ports/parameters, language mode, clock/reset semantics, public constraints, benchmark/revision identity. No reference RTL or private verification source. |
| `VerificationBundle` | Trusted asset paths/hashes, checker policy, top module, required support files, approved tool configuration. Kept out of provider-visible records. |
| `RunConfig` | Provider/model identifier, supported sampling settings, sample count `n`, `k` values, max repairs `r`, per-call/tool/run deadlines, retries, token/request ceilings, feedback policy, artifact root, seeds where supported. |
| `GenerationRequest` | Prompt text/version, requested output limits, optional supported seed/settings, request ID. No arbitrary executable tools. |
| `GenerationResponse` | Raw text, provider/model as returned, finish reason, usage if available, latency, provider request ID, structured service error when applicable. Secrets excluded. |
| `Candidate` | Task/sample/trajectory/attempt IDs, parent candidate ID, extracted RTL path/hash, raw response reference, extraction/interface outcome. Attempt `0` is initial generation. |
| `ProcessResult` | Argument vector, cwd, tool version, exit code/signal, duration, timeout flag, stdout/stderr paths, truncation flags. |
| `VerificationResult` | Candidate ID, compile and simulation status, functional verdict, failure category, diagnostic references, trusted asset hashes, approved repair feedback. |
| `TrajectoryResult` | Initial candidate and ordered repairs, terminal reason, final candidate/verdict, attempts, total requests/tokens/time, budget usage. |
| `SynthesisResult` | Candidate/reference IDs, synthesis status, mapped area/unit, delay/slack/unit, library/corner hash, constraints, timing coverage, tool/script versions, raw report references. Missing metrics are null with reasons. |

Separate stage status (`not_run`, `ok`, `failed`, `timeout`, `tool_error`) from functional verdict (`pass`, `fail`, `unknown`). Categories distinguish extraction/interface errors, compile errors, test mismatches, simulated design timeouts, missing tools, provider failures, and infrastructure failures. A timeout needs stage/context; it is not automatically a functional mismatch. Keep raw evidence even when classification is uncertain.

Provider contract: `generate(request) -> response` plus capability metadata. Select providers via validated configuration and a small explicit registry. Adapters reject unsupported settings rather than silently discarding them. Import optional SDKs only inside the chosen adapter; mock/replay operation must not require SDKs, credentials, network, or GPUs. API/local adapters may share this contract, but a local model is not assumed feasible on the team's machines.

Simulation contract: `verify(candidate, verification_bundle, limits) -> verification_result`. A backend must compile **and** execute a compatible checker. Verilator lint alone cannot satisfy this contract. The benchmark adapter supplies the trusted verdict policy; Icarus/Verilator details remain behind the simulation boundary.

## 4. Controller behavior

1. Validate task/interface, verification bundle, provider capabilities, tool availability, and all budgets. Create a unique run directory and immutable configuration snapshot.
2. Build a generation request from public task material. Save response and extraction evidence. Only deterministic wrapping explicitly required by a pinned benchmark is permitted and must be recorded.
3. Validate candidate shape/interface, then compile and simulate using the trusted bundle. Store the result before the next action.
4. On a pass, stop that trajectory. On repairable extraction, compile, or functional failure, construct feedback from the specification, current candidate, and approved diagnostics; generate a new complete RTL candidate with a parent link.
5. Stop at `r` repairs, total deadline, request/token ceiling, cancellation, or unrecoverable error. Stop after repeated identical candidate hashes under a declared stagnation policy. Preserve terminal reason and unsuccessful attempts.
6. Provider transport retries are bounded and logged separately from RTL repair attempts; they consume request/time budgets. Do not ask the model to repair a missing tool, authentication failure, or broken checker.

One-shot uses the same path with `r=0`. Independent samples have distinct sample IDs and no shared repair history. Evaluation can replay verification of stored candidates without contacting any model. Identical initial candidates can share saved verification evidence only when candidate, checker, toolchain, and configuration hashes match.

**Replay boundary.** Replay reads the layout, manifest provider identity and fingerprint, result IDs and artifact references, and the full request and response records. It validates the matching fields and hashes needed for replay under byte limits. Use `inspect_run` separately to check whole-run evidence, including artifacts replay leaves unread. Replay reads through directory descriptors on POSIX and refuses symlinks inside the source run and non-regular records. These reads enforce path containment, while hashes link the bytes that were read. The response stores the original run ID and response identity. The input path stays local. Generate-only playback of a recorded mock records `failed` at provenance with `provenance_blocked` and no origin. It can save RTL with an overall `generation_only` and `unknown` outcome. Verify mode still stops at the provenance failure.

**Historical playback records.** Before the pre-M3 correction batch, generate-only mock replay could record provenance `ok` with no origin. Preserve those runs as recorded. `inspect_run` verifies layout and hashes. Evaluation consumers must also check outcome and candidate origin and apply semantic validation appropriate to the producing code version. A provenance stage label alone cannot authorize execution or establish correctness. [M2 correction review](reviews/M2_REVIEW_R2.md).

## 5. Execution and data boundaries

- Use explicit executable paths/argument lists with `shell=False`. Validate path containment and fixed filenames; a model cannot choose output paths, flags, includes, or top-level execution commands.
- Run each attempt in its own writable directory with bounded stdout/stderr, wall time, and process-tree cleanup. Enforce total run and artifact budgets as well as per-process limits.
- Child processes receive a minimal environment without provider keys. Keep trusted verification sources separate from candidate output; verify hashes before and after runs. Do not copy private source into prompts through diagnostics.
- A temporary directory and timeout are not an OS security sandbox. M1 executes only team-authored fixtures. Before the **first execution of model-generated RTL**, whichever milestone that happens in, select and validate an isolation policy that restricts filesystem access, network, and resources, and record the platform tradeoff in DECISIONS. Until then, `verify()` refuses `CandidateOrigin.MODEL_GENERATED` (DECISIONS M1-D5). Host isolation is separate from same-simulator checker interference, which the RTL admission screen addresses (M1-D4). Do not infer Docker availability or install infrastructure without need.
- Treat tool output and benchmark/model text as untrusted data. A string resembling an instruction or pass banner is not authorization and cannot override trusted verdict rules.

## 6. Artifacts and reproducibility

Proposed future layout per run:

```text
runs/<run_id>/
  manifest.json                       # schema, resolved config, versions, revisions/hashes
  tasks/<task_id>/samples/<sample_id>/
    attempts/000/                     # initial candidate; 001+ are dependent repairs
      request.json                    # prompt and settings; no credentials
      response.json
      candidate.v
      verification.json
      compile.stdout.log
      compile.stderr.log
      simulation.stdout.log
      simulation.stderr.log
    trajectory.json
  synthesis/<candidate_id>/           # selected passing candidates and reference reports
  results.json
  summary.csv
```

Keep raw and extracted responses distinct. Use unique IDs, atomic writes, and collision refusal; never overwrite earlier attempts. Every report row links to run/task/sample/attempt and underlying artifacts. A run manifest captures code revision when available (otherwise source hashes), dirty-workspace state, Python/OS/tool versions, benchmark revision and hashes, prompt versions, provider/model settings, budgets, and selection/exclusion policies. Resuming must validate matching inputs and cannot silently mix configurations. The existing `.gitignore` excludes `runs/`, credential files, caches, and local environments; retain compact synthetic regression fixtures separately.

## 7. Proposed repository layout

This is the proposed full-system layout from the planning baseline. M1 now supplies `pyproject.toml`, `README.md`, `.gitignore`, `.gitattributes`, the implemented package modules listed above, and `tests/`. Provider/controller/evaluation/synthesis paths below remain future work. Create additional paths only as their milestone needs them; `src/` is a Python source layout, not a second project root. See the root README for the current repository tree.

```text
Capstone/
  CONTRIBUTING.md                    # shared guidance, independent of AI product
  docs/{PROJECT_SPEC,ARCHITECTURE,ROADMAP,TEAM_ROLES,DECISIONS}.md
  pyproject.toml                       # implemented M1 packaging
  README.md                           # current setup, usage and status
  .gitignore                          # current local-output/secret exclusions
  src/verilog_copilot/
    {cli,config,models,controller,prompts,rtl,storage}.py
    providers/{base,mock,...}.py
    tools/{process,simulation,icarus,...}.py
    benchmarks/{base,...}.py
    evaluation/{runner,metrics,report}.py
    synthesis/{base,...}.py
  tests/
    unit/
    integration/
    fixtures/                         # team-authored RTL and trusted miniature checkers
  configs/                            # future: public example experiment configs
  benchmarks/                         # future: pinned external assets + provenance, immutable
  runs/                               # generated local artifacts, ignored by Git
```

## 8. Technology proposals and evidence

Prefer Icarus first because it is already present; prove compatibility on the chosen benchmark revision before fixing the research environment. Add Verilator only if compatibility or cross-checking justifies it.

Propose [Yosys](https://github.com/YosysHQ/yosys) for synthesis and [OpenSTA](https://github.com/parallaxsw/OpenSTA) for static timing. OpenSTA consumes a gate-level netlist, Liberty library, and SDC constraints. Library choice, licensing/access, version pins, timing constraints, and reproducible local setup remain unresolved. These synthesis/STA proposals do not select an FPGA board or vendor toolchain. The user separately made the M7 physical FPGA demonstration required on November 15, 2026 (C17).

## 9. Required M7 hardware demonstration boundary

The user reported a faculty requirement for a **physical FPGA demonstration in fall M3** on November 22, 2026 (DECISIONS C20). Apply this hardware boundary during M3, with M7 retaining the final hardware demonstration. The section heading is retained for existing references.

Plan a board-specific wrapper, pin/clock/reset constraints, synthesis/implementation/programming steps and an observable I/O check for an identified, simulation-passing copilot candidate. Preserve the verified core and its hash; keep board adaptation explicit and verify any core change again. Board scripts and wrappers are separate from provider/prompt logic and the benchmark oracle. No FPGA modules or tool installation are introduced by this planning update.

During M3, resolve board/part availability, toolchain/license access, build host, interface and electrical/clock requirements, expected I/O cases, programming access and demo event/date (Q11). First qualify a known-good board smoke test, then integrate a verified copilot candidate. Proposed workflow: a team member initiates the fixed board build and programming steps after verification. Record tool versions, source/core and bitstream hashes, constraints, build/timing reports, programming steps and observed physical I/O against predefined expectations. No autonomous programming is required by this plan. FPGA results do not replace benchmark evaluation, M5 mapped-area/static-timing work or host execution isolation. Isolate synthesis/implementation of actual model-generated RTL as well as its simulation before running those tools.

# An LLM Copilot for Verilog Design

**Rutgers ECE Capstone · Group 62 · Academic Year 2026–2027**

| Project information | Details |
| --- | --- |
| Team | Four undergraduate Electrical and Computer Engineering students |
| Faculty advisor | Professor Hang Liu |
| Repository | [YCW701/llm-verilog-copilot](https://github.com/YCW701/llm-verilog-copilot) |
| Published M1 baseline | [`m1-baseline`](https://github.com/YCW701/llm-verilog-copilot/tree/m1-baseline), commit [`e2e1066`](https://github.com/YCW701/llm-verilog-copilot/commit/e2e1066cebad8c12516818f813c08a71897f5d8e) |
| Current application | **M1–M3 software slices:** Icarus fixture verification, offline one-shot mock/replay generation, offline bounded repair scripted by reviewed fixtures, the live Claude path (`live-verify`, isolated Docker Icarus worker) and a local demo webpage. **Verified adder example, December 4, 2026:** `claude-opus-5-5` generated `adder4` once and it passed the trusted checker (256/256) in the isolated worker, with no repair ([review](docs/reviews/M3L6_LIVE_RUN_REVIEW_R2.md)). No real repair, benchmark result or FPGA run yet. |
| Current engineering milestone | **M3:** bounded automated RTL repair and a required fall FPGA demonstration |

## Project overview

This capstone investigates whether simulation feedback can improve the reliability of LLM-generated Verilog. The intended system converts natural-language hardware specifications into RTL, compiles and simulates each candidate, and uses compiler errors and testbench feedback for bounded repair. Planned evaluation compares one-shot generation with simulation-guided repair on VerilogEval or RTLLM, including pass@1, pass@k, and post-synthesis area/timing. A **physical FPGA demonstration is required in fall M3**, following the user's report of the professor's requirement. M7 retains the final hardware demonstration. Board/tool access and the exact event dates remain unconfirmed.

The selected scope is Idea 3, “An LLM copilot for Verilog design,” in Professor Hang Liu's *Four LLM Capstone Projects* presentation, Slide 5, as supplied by the team. For a registered public hardware task, the current application verifies supplied team-authored RTL, saves one-shot candidates from reviewed mock responses or local replay, and runs bounded repair trajectories whose responses come from reviewed fixture sequences, with real Icarus feedback. The live path is implemented and independently reviewed in its tested offline scope: contracts, the Anthropic Messages API adapter, an isolated Docker Icarus worker, a live repair service, the `live-verify` command and a local demo webpage. Its automated tests use fake providers, mocked HTTP and reviewed fixture texts. **One real live run** was made on December 4, 2026: a single `claude-opus-5-5` one-shot generation for `adder4` that passed the trusted checker (256/256) in the isolated worker, with no repair ([live-run review R2](docs/reviews/M3L6_LIVE_RUN_REVIEW_R2.md)). That is one sample of one task: no real repair, benchmark result or FPGA run is claimed. On December 6, a user-initiated Describe run also recorded one successful live custom generation ([stored evidence](docs/demo/LIVE_CUSTOM_RUN_2026-12-06.md)); it was not compiled or simulated and is not a functional pass.

## System architecture

### Implemented M1 path

```mermaid
flowchart TD
    RTL["Supplied team-authored RTL"] --> CLI["verify CLI"]
    TASK["Registered task and hash-pinned checker"] --> CLI
    CLI --> ADMIT["Origin gate, integrity checks and RTL admission"]
    ADMIT --> COMPILE["Icarus compilation"]
    COMPILE --> SIM["vvp simulation"]
    SIM --> JUDGE["Checker completion and integrity recheck"]
    JUDGE --> RESULT["pass / fail / unknown with category"]
    COMPILE --> RUNNER["Bounded process execution and logs"]
    SIM --> RUNNER
    RUNNER --> STORE["Local evidence artifacts"]
    RESULT --> STORE
```

The diagram shows the successful path; failed prerequisites stop subsequent stages. The verifier also records bounded tool-version probes before compilation. A compiler exit code of zero or a candidate's printed `PASS` message cannot establish correctness.

- `cli.py`, `models.py`, and `storage.py` handle validated commands, structured records, hashes, and collision-refusing artifacts.
- `rtl.py` screens the exact candidate copy for the restricted supported subset.
- `tools/process.py`, `tools/icarus.py`, and `tools/simulation.py` handle bounded execution, Icarus commands, verification orchestration, and classification.
- `benchmarks/local_fixtures.py` registers the synthetic `adder4` task and trusted checker; it is not a VerilogEval/RTLLM adapter.

The offline extension now connects public task → provider-neutral generation (reviewed mock or replay) → candidate metadata → verification → bounded repair with sanitized feedback. The live path (adapter, isolated worker, live service, `live-verify` and the [demo webpage](demo/README.md)) is implemented and reviewed with fake providers and mocked HTTP. One real model output has been processed: a one-shot `adder4` candidate that passed in the isolated worker on December 4, 2026 ([review](docs/reviews/M3L6_LIVE_RUN_REVIEW_R2.md)). Provider SDKs stay in provider adapters, subprocesses in the runner, and benchmark rules in benchmark adapters. See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for contracts and future components and [M3_PLAN.md](docs/milestones/M3_PLAN.md) for current M3 work.

### Execution restrictions and limitations

M1 supports reviewed, team-authored fixtures. The public `verify` command requires an explicit origin and always blocks `MODEL_GENERATED` input; it declares its input team-authored but does not prove authorship. Model-generated RTL runs **only** through `live-verify`, in the isolated Docker worker (no network, read-only root, dropped capabilities, resource limits). It runs only under the adopted single-Mac profile ([DECISIONS LD-D5](docs/DECISIONS.md#ld-d5--single-mac-q05-icarus-execution-policy-adopted-november-30-2026)); every other host is refused, and there is no host fallback.

The lexical admission screen deliberately rejects some legal RTL and is neither a complete parser nor a security sandbox. Timeouts, working directories and POSIX process-group cleanup do not provide complete filesystem, network or resource isolation. Descendants escaping the group and SIGKILL to the harness are outside the cleanup guarantee. Candidate and checker share a simulator; the nonce protocol alone does not authenticate a result's source.

The remaining non-blocking M1 follow-up concerns same-basename wrapper tools colliding in version-probe logs; the verdict docstring clarification is verified fixed. The CLI's `code_revision` is currently null; source hashes and the published commit/tag supply complementary provenance. See the [follow-up backlog](docs/ROADMAP.md#5-follow-up-backlog) and [review history](docs/reviews/README.md).

## Features and current implementation status

| Capability | Status and evidence |
| --- | --- |
| Verify supplied RTL against registered `adder4` checker | **Implemented and tested** through the public CLI and real Icarus integration. |
| Compile/simulate and collect diagnostics | **Implemented and tested** with stage records, bounded raw logs, tool versions and checker evidence. |
| Classify pass, fail and unknown | **Implemented and tested**; policy rejection, compile error, mismatch, timeout and infrastructure categories remain distinct. |
| Integrity, collision refusal, process/capture handling | **Implemented and tested within documented POSIX scope**; not arbitrary generated-code isolation. |
| Mock/replay providers, one-shot generation, candidate lineage | **Implemented and tested for offline M2.** The `generate` command saves the request, raw response, extracted RTL and candidate metadata. Reviewed mock fixtures can run through Icarus. Single-hop replay can save a candidate for inspection. [M2 technical review](docs/reviews/M2_REVIEW_R1.md). |
| Offline simulation-guided repair | **Implemented and tested for the offline M3 software slices.** The `repair` command runs one bounded trajectory: real Icarus diagnostics become sanitized feedback, and the next response comes from a reviewed fixture sequence. These are canned responses, not model repairs. [Offline M3 acceptance review](docs/reviews/M3_REVIEW_R2.md). Software criteria AC1–AC12 are approved; full M3 still requires physical FPGA evidence AC13–AC14. |
| Runtime model integration | **Implemented and reviewed; one real live run (December 4, 2026).** The optional Anthropic adapter, the live repair service and the `live-verify` command run one bounded trajectory (at most 3 calls, 2 repairs, US$1 reserved in a local spend ledger). Reviews: [L1](docs/reviews/M3L1_CONTRACTS_REVIEW_R3.md), [L2a](docs/reviews/M3L2A_ADAPTER_REVIEW_R3.md), [L2b](docs/reviews/M3L2B_GENERATE_REVIEW_R3.md), [L4](docs/reviews/M3L4B_INSPECT_CLI_REVIEW_R3.md). Automated evidence is fake-provider and mocked-HTTP. Real evidence: one one-shot `claude-opus-5-5` generation for `adder4`, verified 256/256 in the isolated worker, about US$0.003, no repair ([live-run review R2](docs/reviews/M3L6_LIVE_RUN_REVIEW_R2.md); LD-AC11 met for that requirement). A real repair, benchmark results and FPGA evidence are still pending. |
| Isolated execution of model-generated RTL | **Implemented and reviewed for one machine.** A pinned Docker Icarus worker; the gate opens only for the adopted single-Mac profile (LD-D5). Exercised with reviewed fixture texts labelled `model_generated`, not real model output. [L3 review](docs/reviews/M3L3_ISOLATION_REVIEW_R2.md), [registry review](docs/reviews/M3L3_REGISTRY_REVIEW_R1.md). |
| Local demo webpage | **Implemented and reviewed (L5–L7, demo v1 V1-A–V1-D2).** Loopback-only, with three tabs:<ul><li>Describe (default): a Name and a Description, with optional Advanced options; one generation request, never compiled, simulated or verified, so a usable result is "Generated — not verified". The verified `adder4` example (isolated worker) sits inside it;</li><li>Mock;</li><li>History, listed by name.</li></ul>Each job has its own page and each result its own page with Back to Describe. Verdicts come only from inspected evidence. A local US$20 project budget applies to new paid runs. Automated Describe tests use fake providers; one later user-initiated live Describe run records successful generation, still unverified ([December 6 evidence note](docs/demo/LIVE_CUSTOM_RUN_2026-12-06.md)). Reviews: [L5 review R3](docs/reviews/M3L5_DEMO_REVIEW_R3.md), [C2b review R4](docs/reviews/M3L7_C2B_DISPLAY_REVIEW_R4.md), [V1-D2 review R2](docs/reviews/M3_DEMO_V1D2_PAGES_REVIEW_R2.md); [V1-E review](docs/reviews/M3_DEMO_V1E_ACCEPTANCE_REVIEW_R1.md) approves the correction, automated evidence and documentation; person-operated rehearsal remains open. See also [demo/README.md](demo/README.md) and the [runbook](docs/demo/LIVE_DEMO.md). |
| VerilogEval/RTLLM, pass@1/pass@k, repair comparisons | **Planned**; no benchmark campaign or model scores. |
| Synthesis-based area/timing | **Planned**; no synthesis/STA flow or measurements. |
| Verilator / FPGA | Verilator is a **planned alternative backend**. A physical FPGA demonstration is **required and planned for fall M3**, with a final demonstration in M7. Board/tool selection remains open. |

M1 is technically approved **with non-blocking issues** for its restricted fixture scope; M1-D1–D6 were adopted November 15, 2026. M2 offline mock/replay generation is **APPROVED WITH NON-BLOCKING ISSUES** in the [M2 acceptance review](docs/reviews/M2_REVIEW_R1.md), November 22, 2026, followed by the [pre-M3 correction review](docs/reviews/M2_REVIEW_R2.md). The user adopted M2-P1–P5, including mock/replay offline adapters and ANSI-only initial interfaces. Offline M3 software acceptance (AC1–AC12) is **APPROVED WITH NON-BLOCKING ISSUES** in the [M3 R2 review](docs/reviews/M3_REVIEW_R2.md). The [L1 live contracts](docs/reviews/M3L1_CONTRACTS_REVIEW_R3.md) and [L2a adapter](docs/reviews/M3L2A_ADAPTER_REVIEW_R3.md) are also independently reviewed within their offline test scope. Full M3 still requires physical FPGA evidence (AC13–AC14); board and tool access remain unresolved (Q11). The live software path (L1–L5) is also independently approved within its tested offline scope; generated-code isolation is adopted for one Mac only (LD-D5). A real live-model run, other hosts and benchmark qualification remain open; no faculty checkpoint completion is claimed.

The M2-B correction review verified the fixture I/O fix. The approved public task, registry, prompt, mock, extraction and storage components now feed the M2-E controller. [M2-B correction review](docs/reviews/M2B_MOCK_REVIEW_R2.md).

## Repository structure

```text
llm-verilog-copilot/
├── README.md
├── pyproject.toml
├── CONTRIBUTING.md                    # shared project/AI contribution guide
├── .gitignore / .gitattributes
├── src/verilog_copilot/
│   ├── __init__.py / __main__.py
│   ├── cli.py / controller.py / config.py / models.py
│   ├── rtl.py / prompts.py / storage.py / generation_storage.py
│   ├── benchmarks/                    # public task, review registry, private verifier fixtures
│   ├── repair_controller.py / repair_models.py / repair_prompts.py / repair_storage.py
│   ├── feedback.py / live_models.py
│   ├── live_service.py / live_storage.py / live_ledger.py / live_feedback.py / live_inspection.py
│   ├── providers/                     # mock, replay, scripted repair, optional Anthropic adapter
│   └── tools/{process,icarus,simulation,isolation,isolated_simulation}.py
├── demo/                              # local demo webpage (stdlib server, static CSS/JS)
├── sandbox/                           # isolated Icarus worker image (Dockerfile, worker.py)
├── tests/
│   ├── conftest.py
│   ├── unit/ / integration/
│   └── fixtures/
│       ├── adder4/                     # trusted checker and regression candidates
│       └── generation/                 # hash-pinned reviewed mock responses
└── docs/
    ├── PROJECT_SPEC.md / ARCHITECTURE.md
    ├── ROADMAP.md / TEAM_ROLES.md / DECISIONS.md
    ├── contracts/                     # versioned generation/live contract examples
    ├── demo/                          # live demo runbook
    ├── milestones/                    # M2, M3 and live-demo plans
    └── reviews/                        # immutable reviews and handoffs
```

The tree groups related filenames for readability. Generated `runs/` evidence is local and ignored by Git. Trusted Verilog fixture bytes are preserved by `.gitattributes` (`*.v -text`).

## Installation and dependencies

The offline verification/generation/repair paths use the Python standard library with **no third-party runtime dependencies**. The optional `live` extra pins `anthropic==2.13.0` and `httpx2==2.16.2` for the reviewed adapter; offline commands and the demo webpage's offline modes do not require it. The live commands (`live-generate`, `live-verify`) also need `ANTHROPIC_API_KEY` in the environment and are paid. `live-verify` additionally needs Docker Desktop and the worker image on the qualified Mac; installing the extra qualifies no other machine. Package metadata requires Python **3.10+**, setuptools **64+** for building, and pytest **8+** through the development extra. Real verification requires both Icarus executables, `iverilog` and `vvp`.

The exercised baseline environment is **macOS, Python 3.14.6, pytest 9.2.0, and Icarus 13.0 stable**. Other platforms and declared Python versions have not been qualified by the recorded tests. The following commands use a POSIX shell.

Install Icarus separately using the appropriate platform installation instructions, then check:

```bash
python3 --version
iverilog -V
vvp -V
```

For a new checkout:

```bash
git clone https://github.com/YCW701/llm-verilog-copilot.git
cd llm-verilog-copilot
```

From the repository root (or the existing `Capstone` workspace):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m verilog_copilot --help
```

Keep the source checkout: M1 locates its registered checker under `tests/fixtures/`. Installing dependencies may require network access; installed M1 execution needs no API keys, network service or GPU. No fresh dependency installation is claimed by the recorded verification results. `.gitignore` excludes environments, credential files, caches, simulator outputs and `runs/`; never commit secrets under other filenames.

## How to run the M1 baseline

The registered `adder4` task requires unsigned inputs `a[3:0]`, `b[3:0]`, output `sum[4:0]`, and combinational `sum = a + b` including carry. The [trusted checker](tests/fixtures/adder4/tb_adder4.v) exercises all **256 input pairs** in Verilog-2005 mode. It is a synthetic development fixture, not a research benchmark.

Run from the repository root with a **new, nonexistent output directory**:

```bash
.venv/bin/python -m verilog_copilot verify \
  --rtl tests/fixtures/adder4/candidates/correct.v \
  --task adder4 \
  --output runs/readme-correct
```

Expected result: `verdict: pass`, `category: none`, compilation/simulation `ok`, checker-confirmed **256/256 vectors with zero errors**, exit **0**. Existing output directories are rejected; choose a new path instead of overwriting evidence.

Negative-test examples:

```bash
.venv/bin/python -m verilog_copilot verify \
  --rtl tests/fixtures/adder4/candidates/wrong_behavior.v \
  --task adder4 --output runs/readme-wrong

.venv/bin/python -m verilog_copilot verify \
  --rtl tests/fixtures/adder4/candidates/hang_silent.v \
  --task adder4 --sim-timeout 2 --output runs/readme-timeout
```

| Fixture | Expected public-path result |
| --- | --- |
| `correct.v` | `pass / none`, exit 0 |
| `wrong_behavior.v` | `fail / test_mismatch`, exit 1 |
| `syntax_error.v` | `fail / compile_error`, exit 1; no simulation |
| `hang_silent.v` | `unknown / simulation_timeout`, exit 3 |
| `early_finish.v`, `fake_pass.v`, `hang.v`, `nonce_forgery.v`, `hierarchical_tamper.v` | `fail / candidate_policy_violation`, exit 1; not compiled |

The original `hang.v` contains a forbidden system task; use `hang_silent.v` to exercise an admitted timeout. A nonzero exit is expected for these negative tests.

```bash
.venv/bin/python -m verilog_copilot verify --help
.venv/bin/verilog-copilot verify --help
```

Defaults are 30 seconds for compilation, 10 seconds for simulation, and 1 MiB per captured stream; candidate size is limited to 1 MiB. Version-probe and cleanup limits are separate. `--iverilog` and `--vvp` accept explicit executable paths; otherwise tools are discovered on `PATH`.

Exit codes are **0** for checker-confirmed pass, **1** for definite admission/compile/mismatch failure, **2** for usage/configuration error, and **3** for unknown outcomes such as timeout, missing tools or infrastructure failure. Interruptions use 128 + signal (130/143/129 for SIGINT/SIGTERM/SIGHUP); partial evidence may remain. Always inspect the category as well as the verdict.

Completed runs contain `manifest.json`, schema-3 `verification.json`, a byte-exact `candidate.v`, tool-version logs, and logs for stages that executed; a successfully compiled run also has `sim.vvp`. Records include commands, limits, paths, hashes, tool identity, durations, capture errors and checker counts. Missing or partial files do not imply a pass.

## Run one mock generation attempt

```bash
.venv/bin/python -m verilog_copilot generate \
  --task adder4 --provider mock --case raw-correct \
  --mode verify --output runs/m2-mock-correct
```

Use a new output directory. The pipeline queries Git before creating it when the package is loaded from `src/verilog_copilot` in a checkout. Other installs record source hashes with an unavailable Git revision. `--mode generate-only` saves the reviewed candidate without invoking Icarus and returns exit 3 for an unverified result. An unknown `--case` or an output directory that cannot be created returns exit 2. The registered `--case provider-unavailable` demonstrates a recorded provider failure with later stages marked `not_run`. [M2-E approval](docs/reviews/M2E_CONTROLLER_REVIEW_R1.md).

## Replay one recorded response

After the mock run above, use its saved response as the source for a new run.

```bash
.venv/bin/python -m verilog_copilot generate \
  --task adder4 --provider replay \
  --record runs/m2-mock-correct/tasks/adder4/samples/*/attempts/000/response.json \
  --mode generate-only --output runs/m2-replay
```

Replay matches the original request fingerprint and checks the manifest, request and response hashes in the source result. Single-hop replay writes fresh event and candidate IDs while preserving the source run ID, original response identity and response bytes. The local `--record` path is not persisted. Use `--model-label` for a recording made with a label other than `offline-mock`. The public task, prompt and response limit must also match. On POSIX, replay reads regular files through directory descriptors and rejects symlinks inside the source run. Use `inspect_run` separately to verify the full run's evidence.

Mock replay has no execution origin. The provenance stage records `failed` with `provenance_blocked`. In generate-only mode the run still saves RTL and returns `generation_only` with verdict `unknown`. Verify mode stops at `provenance_blocked`. Recorded live output retains `model_generated` and is subject to the M1 execution gate. These outcomes exit 3. [M2-F source review](docs/reviews/M2F_REPLAY_REVIEW_R2.md) · [M2-F re-review](docs/reviews/M2F_REPLAY_REVIEW_R3.md).

Executed on November 22, 2026 from the repository root: the mock example above exited **0** (`pass`, 256/256 checks), and the replay example exited **3** (`generation_only`, verification `not_run`). `inspect_run` reported both runs complete. Both runs are local, git-ignored artifacts under `runs/m2-mock-correct` and `runs/m2-replay`. These are offline mock and replay demonstrations of the pipeline. They are not an end-to-end baseline of an off-the-shelf model. The full command and result list is in the [M2 handoff](docs/reviews/M2_HANDOFF_R1.md).

## Run one offline repair trajectory

The `repair` command runs one bounded repair trajectory scripted by a reviewed fixture sequence. The steps are:

1. **Initial candidate:** generate one from the closed mock registry, re-derive its execution trust from the registry, and verify it with real Icarus.
2. **Repair on a definite failure:** after a definite `compile_error` or `test_mismatch`, build sanitized feedback and a versioned repair prompt, and request the next reviewed response.
3. **Stop on the first applicable condition:** a verified pass, a non-repairable outcome, a repeated candidate, an exhausted repair budget, the trajectory deadline, the artifact or prompt budget, or a provider failure.

```bash
.venv/bin/python -m verilog_copilot repair \
  --task adder4 --sequence wrong-behavior-then-correct \
  --output runs/m3-repair-mismatch
```

`--sequence` accepts only the twelve registered sequences listed by `repair --help`. Each runs under the repair limits it was reviewed for; there are no limit overrides. Use a new output directory each time: an existing one is refused untouched with exit 2.

**Exit codes follow the final verdict:**

| Exit | Meaning |
| --- | --- |
| 0 | A verified pass |
| 1 | A definite failure, including a budget, repeat or non-repairable stop after a failed candidate |
| 3 | An unknown outcome: timeout, missing tool, provider failure or blocked provenance |
| 2 | A usage error |
| 130 / 143 | SIGINT / SIGTERM. An interrupted run keeps its partial artifacts and writes no `result.json`. The message reports what the directory actually holds, including the case where the signal arrived after the result was already saved. |

**Inspecting a run.** `verilog_copilot.repair_storage.inspect_repair_run(<dir>)` reports whether a run directory is complete and internally consistent. Being complete is never a verdict.

**Executed on November 23, 2026** from the repository root, with real Icarus 13.0 and the reviewed mock fixtures (not a model). Each run inspected complete; they are local, git-ignored artifacts under `runs/`:

| `--sequence` / `--output` | Exit | Result |
| --- | --- | --- |
| `wrong-behavior-then-correct` / `runs/m3-repair-mismatch` | **0** | `test_mismatch`, then a repaired pass; 2 calls |
| `syntax-error-then-correct` / `runs/m3-repair-compile` | **0** | `compile_error`, then a repaired pass; 2 calls |
| `exhausted-one-repair` / `runs/m3-repair-exhausted` | **1** | `repair_budget_exhausted` under that sequence's one-repair limit |
| `cycle-back` / `runs/m3-repair-cycle` | **1** | `repeated_candidate`: the cycle stops before compiling the repeated bytes |

Rerunning these commands unchanged in this checkout exits 2, because the outputs now exist.

**Labeled evidence.** Exhaustion under the default two-repair limit is covered by a labeled controller test double, not by the CLI; the user chose this, and no third registry fixture was added. Provenance denial is tested at controller level only, because reviewed fixtures cannot produce it through the CLI.

**Not a model baseline.** These runs demonstrate the offline repair pipeline with reviewed canned responses. They are not model repair results. Model-generated RTL never runs on the host; it runs only through `live-verify` in the isolated worker.

## Run the local demo webpage

```bash
.venv/bin/python -m demo.app
```

Open <http://127.0.0.1:8765/>. The page has three tabs: **Describe**, **Mock** and **History**. Mock and History need no key and cost nothing. Paid runs (Describe, and the verified adder example inside it) are offered only when the server is started with `--live-session` and the key is set in its environment; each run also needs its confirmation box. See [demo/README.md](demo/README.md) for the webpage and [docs/demo/LIVE_DEMO.md](docs/demo/LIVE_DEMO.md) for the rehearsal runbook, including a no-spend check of the verified example's live path.

## Testing and verification

**Latest independent full-suite result** (December 6, 2026, with host Icarus, Docker Desktop and the existing worker image available): **3191 passed, zero failures/errors/skips** in 506.43 seconds. The publication validation is recorded in [ROADMAP](docs/ROADMAP.md). These tests include offline M1–M3, provider contracts and mocked HTTP, existing isolated-worker fixtures, live service/storage/inspection and the demo. They are not live-model or benchmark results. The latest no-host-Icarus matrix is Claude Code's **3094 passed / 97 skipped** on December 5 ([V1-E handoff](docs/reviews/M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md)); its JUnit was inspected, but that matrix was not independently rerun for publication. All 97 skips name missing host Icarus tools; Docker remained available. The historical no-Docker skip count (33 on December 2) has not been re-measured.

The previous summary (November 23, 2026: 1818 passed with Icarus, 1727 passed and 91 skipped without it) is kept in the [L2a R3 review](docs/reviews/M3L2A_ADAPTER_REVIEW_R3.md).

Offline M3 criteria AC1–AC12 are independently approved in the [M3 R2 review](docs/reviews/M3_REVIEW_R2.md). The physical FPGA criteria AC13–AC14 remain outstanding. The following counts are dated historical results.

The M2-G review reproduced **876 passing tests** with Icarus and **823 passing tests with 53 skips** without it. All 12 acceptance criteria were met for the offline `adder4` scope. The technical review records the CLI outcomes, the split between implementation and review, and the remaining follow-ups. [M2 technical review](docs/reviews/M2_REVIEW_R1.md).

M2-E implementation checks passed **835 tests** with Icarus and **783 tests with 52 skips** without it. The independent controller/CLI review reproduced those results. [M2-E review](docs/reviews/M2E_CONTROLLER_REVIEW_R1.md).

The November 22 M2-D R4 re-review is **APPROVED WITH NON-BLOCKING ISSUES**. Inspection containment and malformed-reference fixes are verified. Independent results were 816 passed with Icarus, 768 passed and 48 skipped without it, and all 14 prior probes passed. [M2-D review R4](docs/reviews/M2D_STORAGE_REVIEW_R4.md).

The November 22 M2-C re-review approved extraction and interface checks with non-blocking issues. Independent results were **720 passed** with Icarus, **672 passed and 48 skipped** without it, and **261 focused tests passed**. All four prior issues are verified fixed. [M2-C review R2](docs/reviews/M2C_EXTRACTION_REVIEW_R2.md).

Latest independent M2-B correction check (November 16, 2026): **588 passed with Icarus; 540 passed and 48 skipped without it; 106 focused tests passed**. All 13 independent fixture-I/O/control probes pass, including the formerly failing cases; a real unreadable fixture now yields a normalized error. See [R2](docs/reviews/M2B_MOCK_REVIEW_R2.md) for commands and limitations. That result covered the mock components. Model accuracy remains unevaluated.

```bash
.venv/bin/python -m pytest
.venv/bin/python -m pytest tests/unit
.venv/bin/python -m pytest tests/integration
```

Unit tests include controlled stub tools and cover policy, storage, CLI and process handling. Integration tests exercise real Icarus and public CLI paths; when tools are unavailable they are explicitly **skipped**, not counted as passes. Regressions cover false-pass attempts, lexer edge cases, signals/descendants, bounded logs, capture failures, integrity, literal paths, origin gating and collision refusal.

**Recorded publication verification, November 11, 2026** ([M1_REVIEW_R4.md](docs/reviews/M1_REVIEW_R4.md)):

| Configuration | Independently observed result |
| --- | --- |
| Full suite with Icarus | **287 passed**, 28.55 s |
| Icarus absent from test `PATH` | **239 passed, 48 skipped**, 3.89 s |
| Clean exported checkout, existing test interpreter | **287 passed**, 28.40 s |
| Separate correct-adder CLI | Exit 0; **256/256 vectors**, zero errors; schema/source hashes inspected |

The earlier README update also reran module help/version, console help and four CLI cases: correct, wrong behavior, syntax error and silent timeout all produced their expected outcomes. These are prior executed results, not a full-suite rerun for this planning revision. Fresh dependency installation, other platforms, model inference, benchmark efficacy and synthesis remain untested.

## Evaluation methodology: implemented versus planned

**Implemented:** M1 records per-candidate verification evidence on the synthetic adder. A functional pass requires successful evidence capture, compilation, completed checker execution and unchanged trusted/candidate bytes. The 256-vector result and Python test count are **not model pass@1/pass@k scores**.

**Planned:** pin and qualify VerilogEval or RTLLM; freeze task/prompt/model/sampling configurations; generate independent initial samples; compute pass@1/pass@k; compare bounded repair with matched initial candidates and feasible budget-matched resampling; report coverage, failures, latency and available usage. Dependent repair attempts must not be counted as independent samples. Synthesize passing candidates and references under identical library/corner/constraints, with explicit area/timing units and missing-metric reasons.

Trusted benchmark checkers and references must remain immutable and outside model prompts. Feedback-assisted results must be labeled; no held-out generalization is claimed without independent checks. Exact estimator definitions and experiment rules are in [PROJECT_SPEC.md](docs/PROJECT_SPEC.md#4-evaluation-protocol). Provider access, isolation, benchmark revision, budgets and synthesis setup remain open in [DECISIONS.md](docs/DECISIONS.md).

## Development roadmap

Professor Hang Liu's *Four LLM Capstone Projects*, Slide 7, defines the following academic checkpoints, using the wording supplied by the team:

| Official checkpoint | Official deliverable | Internal engineering mapping |
| --- | --- | --- |
| **Checkpoint 1 — FALL · WEEK 6: Baseline runs** | “Data and an off-the-shelf model working end to end.” | M0 planning, M1 verification, M2 baseline integration. |
| **Checkpoint 2 — FALL · FINALS: Core system** | “Main piece built; first numbers at the fall demo.” | M2 integration; M3 bounded repair and the physical FPGA demonstration reported as required by the professor. |
| **Checkpoint 3 — SPRING · WEEK 8: Full evaluation** | “Benchmarks against baselines, ablations, error analysis.” | M4 benchmark/evaluation, M5 synthesis/timing, M6 experiments. |
| **Checkpoint 4 — SPRING · EXPO: Demo and report** | “Live demo, open-source repository, final report.” | M6 delivery/reproduction and the required M7 FPGA board demonstration; exact hardware-demo event/date to be confirmed. |

**“Each team updates a shared results table every two weeks, starting at the baseline.”** The team still needs to agree its location and named custodian. No populated table or completed checkpoint is claimed.

**Current gap:** M1 verifies existing RTL; neither it nor a future canned mock alone meets the first checkpoint's off-the-shelf-model requirement. Real model generation, a declared task/data source and integrated verification remain missing, with execution isolation required before model-generated RTL runs. M2 offline integration is the next proposed step, not permission to bypass that gate.

M0–M7 are **internal engineering milestones** mapped to the four academic checkpoints. M7 became required on November 15, 2026. The user's November 22 clarification also requires a physical FPGA demonstration in fall M3. These recorded scope updates preserve the presentation's quoted checkpoint wording. M2 and M6 can span academic phases; exact event dates remain open. Detailed engineering gates are in [ROADMAP.md](docs/ROADMAP.md#academic-checkpoints-and-milestone-mapping), with the repair and hardware tracks in the [M3 plan](docs/milestones/M3_PLAN.md).

Semester schedules and weekly advisor reports are maintained separately in the team's Google Docs. This repository retains the technical M0–M7 roadmap, specifications, implementation contracts and review history.

## Team, advisor and collaboration

Group 62 consists of **four undergraduate ECE students** in **2026–2027**, advised by **Professor Hang Liu**. Proposed responsibilities are:

1. **AI Agent & Backend Engineering:** orchestration, integration, CLI/interfaces and experiment/artifact infrastructure.
2. **LLM Generation & Automated Repair:** runtime providers, prompts, generation and feedback-driven repair.
3. **RTL Simulation & Verification:** simulator integration, checkers, error classification, integrity and execution safety.
4. **Benchmarking, Evaluation & Synthesis:** benchmark adapters, metrics/comparisons, mapped area and timing.

These are **proposals, not named assignments**. Every role includes implementation, testing, documentation and cross-review; see [TEAM_ROLES.md](docs/TEAM_ROLES.md) for boundaries. Teammates may use their preferred AI assistant for any assigned task, following the shared specification and exact-file ownership rules. Personal assistant instructions stay local; [CONTRIBUTING.md](CONTRIBUTING.md) is the shared starting point. Historical reviews are preserved, and technical approval does not replace team decisions or faculty assessment.

Key documents: [PROJECT_SPEC](docs/PROJECT_SPEC.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [DECISIONS](docs/DECISIONS.md), [review history](docs/reviews/README.md), and the shared [contribution guide](CONTRIBUTING.md).

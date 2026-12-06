# M3 live demo implementation plan for Claude Code

**Date:** November 23, 2026  
**Project:** An LLM Copilot for Verilog Design — Rutgers ECE Group 62, four students, advisor Professor Hang Liu  
**Author:** Codex, planning and technical review  
**Status:** Proposed implementation slices; no live integration, sandbox or webpage is implemented by this document.

**Q05 update, November 30, 2026:** the user adopted the R2-qualified single-Mac Docker Desktop Icarus profile in [DECISIONS LD-D5](../DECISIONS.md#ld-d5--single-mac-q05-icarus-execution-policy-adopted-november-30-2026). This supersedes the original unresolved/runtime-unavailable planning statements for this host only. Policy version `"1"` and profile digest `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952` require a separately reviewed code enablement change; current registries remain empty. [Review R2](../reviews/M3L3_ISOLATION_REVIEW_R2.md) records technical qualification and Minor late-log-I/O follow-up R2-N1 for L4. Other hosts, synthesis and FPGA tools remain unqualified; Q02 readiness and physical FPGA acceptance remain open. This update makes no paid call or implementation change.

## 1. Goal and scope

The user wants a working online software demonstration before proceeding with FPGA implementation. Interpret **online** as a Python application calling the real Anthropic Claude Messages API, with a simple browser interface running locally on the demo laptop. Public hosting, remote users and a production web service are outside this first demo. This interpretation is a planning recommendation, not an additional faculty requirement.

Target flow:

```text
Supported hardware specification
  -> Claude Messages API: Opus 5.5, high effort
  -> extract RTL and validate interface/admission
  -> isolated Icarus compilation and simulation
  -> sanitized feedback on compile error or test mismatch
  -> up to two live repairs
  -> actual verdict, attempt history and downloadable RTL/result
```

Claude Code implements one reviewed slice at a time; Codex independently reviews each handoff. This is an extension of M2/M3, not a replacement or renaming of M0–M7. The user's priority changes work order; it **does not waive physical FPGA AC13/AC14** or approve Q05 isolation. Full M3 remains incomplete until the hardware evidence is reviewed.

Start with the existing public **adder4** task and its unchanged trusted 256-vector checker. A successful run verifies that task under the documented supported RTL subset. General-purpose verification of arbitrary specifications, new benchmarks, synthesis, board deployment and a second live provider are outside this demo slice.

## 2. Inspected baseline and integration gaps

Read the shared [specification](../PROJECT_SPEC.md), [architecture](../ARCHITECTURE.md), [decisions](../DECISIONS.md), [roadmap](../ROADMAP.md), [team roles](../TEAM_ROLES.md), [M3 plan](M3_PLAN.md), current source and latest [M3 review R2](../reviews/M3_REVIEW_R2.md).

| Area | Actual state | Required extension |
| --- | --- | --- |
| Offline software | M1/M2 and offline M3 AC1–AC12 approved with non-blocking issues. R2 independently executed 1435 passes with Icarus and 1344 passes / 91 skips without it. | Preserve these paths and their evidence. These are prior results, not tests run for this plan. |
| Provider API | `providers/base.py` defines initial generation; the repair protocol supports `generate_repair`. No live adapter exists. | Add one optional Anthropic adapter supporting both operations. |
| Configuration | `config.py` allows mock/replay; `repair_models.py` permits only mock repair with a registered sequence. | Add explicit live configuration; live runs must not require or pretend to be fixture sequences. |
| Trust and repairability | `repair_controller.reviewed_trust` derives fixture authority per attempt. `repair_models.is_repairable` requires team-authored verification. | Separate authorship from isolation permission. Model-produced RTL stays model-generated, including after repair and replay. |
| Verification | `tools/simulation.verify` refuses model-generated RTL. `RepairRun.write_verification` accepts M1 schema-3 records. | Introduce reviewed isolated verification and compatible versioned evidence; adding a provider name to an allowlist is insufficient. |
| Storage | Current repair writer/inspection validate offline configuration, manifests, attempt links and schema-1 records together. | Review controller, model, manifest, writer and reader changes as a coordinated contract. Old evidence must retain its original meaning. |
| Presentation | CLI only. | Add a thin local UI after the shared application service works from the CLI. |
| Isolation tooling | `docker`, `podman`, `colima` and `limactl` were not found on this session's PATH. This does not prove they are absent elsewhere. | Qualify an actual execution host and runtime; do not assume an installation, daemon, license or working sandbox. |

The previous reservation of **104 seconds before one M1 verification** includes version probes and cleanup. A slow live provider will compete with the offline 180-second trajectory limit. Do not silently raise that approved offline ceiling or promise a fixed demo latency.

## 3. Proposed architecture and interfaces

```mermaid
flowchart TD
    UI[Local browser UI] --> SERVICE[Shared demo application service]
    CLI[Live CLI entry point] --> SERVICE
    SERVICE --> CTRL[Provider-neutral generation and repair flow]
    CTRL --> API[Anthropic adapter: network and API key]
    API --> CLOUD[Claude Messages API]
    CTRL --> CHECK[Extraction, interface and admission checks]
    CHECK --> GATE[Adopted isolation policy and runtime qualification]
    GATE --> EXEC[Isolated Icarus worker: no API key or network]
    EXEC --> FEEDBACK[Private results to sanitized public feedback]
    FEEDBACK --> CTRL
    CTRL --> STORE[Versioned immutable run evidence]
    STORE --> VIEW[Bounded status, RTL and result views]
    VIEW --> UI
```

Proposed interfaces below must be frozen in L1 before dependent implementation. Suggested names/paths are not existing commands or present file claims.

| Boundary | Proposed interface | Engineering rule |
| --- | --- | --- |
| Live provider | `AnthropicProvider.generate(GenerationRequest) -> GenerationResponse`; `generate_repair(RepairRequest) -> GenerationResponse` | SDK imports, credentials, transport and service-error normalization stay in `providers/anthropic.py`. Use only each request's public view. |
| Live configuration | `LiveRunConfig` plus validated `LiveLimits` | Separate provider options, public model/effort settings, inference budgets and a private execution profile. No fixture sequence requirement. |
| Execution boundary | `verify_isolated(candidate, bundle, limits, run_dir, execution_profile) -> IsolatedVerificationResult` | Trusted host code supplies fixed commands/profile. Missing or unqualified isolation is an unknown blocked outcome, never a host fallback. |
| Execution evidence | `ExecutionReceipt` bound to `IsolatedVerificationResult` | Bind candidate/checker hashes, tools, image identity, enforced limits, process outcomes, captures and policy version. A provider or candidate cannot grant authority by supplying a JSON receipt. |
| Application service | `run_live_demo(task_id, config) -> LiveDemoOutcome` | Shared by CLI and UI; owns the same generation/repair policy and immutable storage, not a second UI-specific repair loop. |
| Presentation | `load_demo_view(run_id) -> DemoRunView` | Read-only, bounded, redacted view built from validated artifacts. Run IDs resolve under a fixed private output root. |

L1 must specify actual fields, validation, outcome categories, storage paths, schema/version dispatch and JSON examples. **Do not insert successful isolated results into legacy M1 records without a reviewed representation.** M1 schema 3 and offline M3 schema 1 are preserved. Recommend a separately tagged live-run envelope and isolated-result record, reusing common types and safe storage primitives; freeze the exact format in L1. Avoid copying the entire controller or storage subsystem. Extract narrowly shared operations only where required and preserve offline regression tests.

## 4. Model, credentials and resource policy

### Selected provider profile

C16/C19 already select the Anthropic Messages API with `model="claude-opus-5-5"` and `output_config={"effort": "high"}`. Do not silently switch models or effort. Official Opus 5.5 guidance currently excludes `temperature`, `top_p`, `top_k` and disabled/manual thinking. Responses may begin with thinking blocks; select text by block type and never treat thinking as RTL. `max_tokens` covers thinking plus text. Verify this again when implementing. [Official migration guidance](https://platform.claude.com/docs/en/models/opus-5-5/migration-guide), [effort reference](https://platform.claude.com/docs/en/build-with-claude/effort).

Use the official Python SDK as an **optional dependency**, imported only by the adapter; pin a tested version in L2. Keep mock/replay usable without the SDK. Configure **zero SDK retries** and explicit request timeouts. Use bounded streaming consumption internally if needed to enforce response limits and cancellation; do not expose SDK objects to controller/storage. Read the key from the backend environment, never a browser field, URL, command argument or artifact. Suppress raw transport exceptions/headers in saved errors. [Official Python SDK documentation](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python).

### Proposed initial limits and adopted spending policy

The user approved the spending values on November 23, 2026 ([DECISIONS LD-D4](../DECISIONS.md#ld-d4--initial-messages-api-spending-policy-adopted-november-23-2026)). Other proposed engineering limits retain their separate review/adoption status. Q02 account/quota/data readiness and outstanding implementation reviews still gate live use.

| Control | Recommendation |
| --- | --- |
| Inference calls | One initial call plus at most two repairs; three invocations total; zero transport retries. |
| Input tokens | At most 16,384 counted model-input tokens per inference request, including instructions. Enforce before sending. |
| Output tokens | `max_tokens=8192` per inference request, including thinking. A token-limited response is truncated/unusable, not a verified candidate. |
| API time | At most 90 seconds per inference operation, capped by remaining trajectory time; bound connect/read and overall duration, not only idle socket waits. |
| Live trajectory | Proposed ceiling 600 seconds. Keep the offline 180-second defaults unchanged. Record the live ceiling and reserve remaining compile/simulation/cleanup before every stage. Stop early when the next stage cannot fit. |
| Text/evidence | Retain existing 64 KiB prompt, 1 MiB response/candidate, 4 KiB feedback, 1 MiB captured stream and 32 MiB retained trajectory limits unless separately justified. Input-token and byte limits both apply. Bound total streamed transport content as well. |
| Concurrency | One active run on the demo machine, across browser sessions and CLI; no job queue or automatic reruns. |
| Spending | **Adopted:** US$25 aggregate initial team development/demo budget, US$5 per rehearsal/demo session within that total, and US$1 reserved per trajectory against both remaining limits. These are approved policy ceilings/reservations, not predicted charges. Enforcement is still planned. |

Count token-preflight API operations separately from inference calls, with finite time/call limits and public-only payloads. Do not describe three inference calls as three total HTTP requests if token counting adds requests.

The pricing page checked November 23 lists base Opus 5.5 rates of US$4/million input and US$20/million output tokens. Under the proposed 16,384/8,192 token caps, three standard, uncached requests have a base inference ceiling of about **US$0.69**. This calculation assumes that profile and current rates; it excludes other products, taxes and activity using the account. Recheck the effective pricing before use. No tools, paid add-ons, explicit caching or premium service tier in this profile. [Official pricing](https://platform.claude.com/docs/en/about-claude/pricing).

Before starting, atomically reserve the trajectory's worst-case charge against a small persistent local budget ledger under the single-run lock. Reconcile reported usage after each response; retain reservation for ambiguous timeout/cancellation charges until resolved. Persist across browser refreshes/restarts. Reject a new job when the configured budget is unavailable. This is a conservative application control, **not an account-wide guaranteed billing cap**. Configure available provider billing controls separately. Usage absent means unavailable, never zero; record any estimate and its pricing date separately from provider usage.

The spending ceiling is now confirmed through LD-D4. No live request is made by this planning update. Assigned paid tests still require actual account/quota and accepted data-use readiness plus the relevant implementation review; the latest L2a review requires corrections. Budget approval does not open the generated-RTL execution gate.

## 5. Execution safety and provenance

Recommend qualifying a **dedicated Linux VM-backed local container worker** for Q05. Docker Desktop is a candidate on the current Mac, not an assumed installed or approved dependency. A different available VM/runtime is acceptable after the same review. Docker documents both security controls and resource limits; a default container is insufficient evidence. [Engine security](https://docs.docker.com/engine/security/), [resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

The proposed first qualification profile must enforce:

- No network, host namespaces, devices, privileged execution, runtime socket or home/repository mounts in the worker; no API key or inherited host environment.
- Fixed pinned image/tool identity, non-root user, dropped capabilities, no privilege escalation and reviewed syscall restrictions. Do not disable isolation to make a tool work.
- Read-only runtime/inputs, narrowly staged candidate and hash-pinned trusted assets; a **size-limited writable workspace** covering compiler output, simulation, temporary files and `sim.vvp`. Do not rely on a post-run retained-artifact check as a disk limit.
- Proposed starting limits: one CPU, 512 MiB memory with no extra swap allowance, 64 processes and 256 MiB writable scratch. These values are qualification targets, not proven sufficient; lower/adjust only through recorded evidence and review.
- Host-controlled wall deadline, bounded logs and deterministic container/descendant cleanup on timeout or interruption. Import only allowlisted regular output files under size/hash checks; refuse symlinks, FIFOs, traversal and extra executables.

The host constructs the execution receipt from the actual launched profile and evidence. It independently checks candidate/checker identity, capture success and the trusted verdict protocol. Preserve the lexical admission screen and anti-false-pass checks: host isolation alone does not stop checker interference inside the simulator.

**Never relabel model output as `TEAM_AUTHORED`, register a live response as a reviewed mock fixture, or remove M1's model-generated gate.** A successful isolated run remains `MODEL_GENERATED`; isolated permission is a separate reviewed fact. Repairability must require consistent isolated evidence, not just a category string or a deserialized receipt. Replayed live responses retain that origin and must undergo current isolated verification before any new execution claim. Initial demo replay may remain read-only if execution replay is not assigned.

Q05 closes only after the team adopts the concrete policy and Codex independently verifies the negative controls on the actual host. L2 can generate/store text before Q05; compilation, elaboration, simulation and synthesis of model output wait for that gate. A missing runtime leaves generate-only usable with an explicit unverified outcome.

## 6. Six implementation slices and review gates

These labels are implementation steps within the current milestones. Proposed paths below are planning targets; Claude must claim each actual file before editing. Shared configuration, CLI, packaging, decisions and roadmap require serialized ownership.

| Slice | Work and suggested paths | Acceptance / handoff |
| --- | --- | --- |
| **L1 — Live contracts and gate design** | Proposed `src/verilog_copilot/live_models.py`, `tests/unit/test_live_models.py`, versioned contract examples under `docs/contracts/live_demo_v1/`; exact per-file list chosen before claiming. Record proposed Q02/Q05 choices in DECISIONS and the compatibility plan for existing models/controller/storage. | Validators cover live identity, settings, budgets, blocked execution, isolated evidence and schema separation. No SDK, API calls, execution bypass or UI. Save `M3L1_CONTRACTS_HANDOFF_R1.md`; stop for Codex review. |
| **L2 — Anthropic adapter and generate-only path** | `providers/anthropic.py`, adapter tests, optional dependency in `pyproject.toml`, reviewed config/service/CLI and storage changes. Use real extraction/interface/admission helpers. | Both provider operations pass contract tests with fake transport. Missing key, auth/quota/timeout, truncated/non-text/oversized responses and cancellation have bounded sanitized evidence. Generate-only never launches HDL tools. One separately authorized live text-only smoke run records model/effort/usage and model-generated origin; it is not a functional pass. |
| **L3 — Isolated Icarus backend** | Proposed `tools/isolation.py`, `tools/isolated_simulation.py`, `sandbox/Dockerfile`, `sandbox/worker.py` and corresponding unit/integration tests. Claim concrete files before building. | Pin and qualify runtime/image on actual host. Reviewed synthetic candidates demonstrate a real pass, compile error, mismatch, timeout and cleanup. Network/host-file/secret access and writable-space/process/memory controls are independently exercised with safe probes. Keep the production model-output gate closed until Q05 adoption and review. |
| **L4 — Live generation, verification and repair service/CLI** | Proposed `live_controller.py` orchestration entry point, shared helpers where justified, reviewed live writer/inspection and CLI changes; do not duplicate whole offline subsystems. | Real model origin plus valid isolated verification can yield pass or a repairable failure; forged/missing evidence cannot. Stop on pass, repeated hash, exhaustion, budgets, infrastructure or unknown checker outcome. Persist each request/response, failure and lineage; record Git state before run files. Test the full path offline with fake API transport and the real isolated backend before authorized live rehearsals. |
| **L5 — Thin localhost webpage** | Proposed `demo/app.py`, `demo/README.md`, optional `demo` dependency extra and UI/service tests. Recommend Streamlit to avoid a separate frontend/backend stack. | Same service as CLI; one active job; submission required for a paid call; no calls on refresh, tab change or download. Key stays server-side. Render model text/code as escaped data. Only allowlisted RTL and public result downloads, with no private checker/raw-log archive. Bind loopback and retain framework request protections. |
| **L6 — Demo rehearsal and acceptance** | `docs/demo/LIVE_DEMO.md`, current README/status updates, new implementation handoff and review-index/ledger entries. | Execute fresh offline and authorized live scenarios; inspect stored evidence and secrets/privacy controls. Repeat tests without optional dependencies/tools and disclose skips. Codex saves a formal independent review. Hardware criteria remain separately open. |

Dependencies: L1 review precedes L2/L3. L2 generate-only and L3 qualification can use disjoint claims, with no automatic delegation assumed. L4 requires both reviews and adopted Q05. L5 may be sketched against approved mock service views, but acceptance requires L4. L6 requires all software slices. Do not start all six in one unreviewed batch.

Streamlit forms batch input until explicit submission; use that for the demo, but add application-level run locking and persistent budget/idempotency controls rather than assuming a form prevents duplicates. Keep framework imports out of the core package. A CLI-only live flow is the first useful vertical slice. [Official form behavior](https://docs.streamlit.io/develop/concepts/architecture/forms).

### L5 design workflow — UI UX Pro Max

**User-selected development skill, November 23, 2026:** use [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) for the demo interface's design, implementation guidance and UX review. It is installed locally for Codex and Claude Code; keep its personal installation outside this repository. It is not a runtime dependency or a substitute for the shared application contract.

When L5 starts, Claude Code must:

1. Read the installed `ui-ux-pro-max/SKILL.md`. Generate a design-system recommendation with its local search tool, using a focused query such as `developer tool dashboard`; inspect the result's fit before adopting it. Save shared design choices only under an exact-file claim, preserving existing artifacts.
2. Use a restrained engineering workspace: supported specification, candidate code, verification stages, attempt history and result downloads. Marketing-page compositions and decorative motion are unnecessary for the demo.
3. Check visible field labels, keyboard focus, readable code/text contrast, projector readability and responsive layout. Express live/mock/recorded mode and pass/fail/unknown using text as well as color. Include useful idle, loading, cancellation, blocked and error states.
4. Use stack-independent guidance if the chosen UI framework has no matching skill dataset. Streamlit remains a proposal; the skill does not require React, Next.js, Tailwind or a framework migration. Backend L1–L4 and their security controls remain governed by the project contracts.

Codex's L5 review must check the rendered interface as well as the service tests. Skill installation and a successful local search are setup evidence, not a claim that a webpage has been built or visually verified. The next implementation task remains **L1 only**.

## 7. Demo experience and honest evidence

The first page should provide:

1. A prominent mode: **Live Claude**, **Offline mock**, or **Recorded result (no new inference)**. Switching mode never silently falls back or starts a call.
2. The supported `adder4` task and its authoritative natural-language behavior/ports, read-only initially. An optional bounded public implementation hint may not change the verification contract. Arbitrary new tasks/specifications require their own trusted checker; do not advertise them as verified by this adder checker.
3. A submit button, effective model/effort, repair limit and remaining configured budget. No provider/model/tool/path entry fields that bypass the reviewed profile.
4. Stage/attempt history: generating, checking interface, isolated compilation, simulation, repair if eligible, final stop. Show checker counts and distinguish pass, fail and unknown. Saved/complete does not mean verified.
5. Candidate RTL per attempt, bounded sanitized diagnostics, actual available usage/time and a download of the selected RTL and public summary. Show the verifier task identity beside any pass.

Rehearsal scenes:

- **Live one-shot:** real Messages response followed by real isolated Icarus verification. If it passes first time, show that honestly; do not force a fake failure or claim a repair occurred.
- **Repair:** verify mechanics with fake transport plus a genuinely failing candidate and real isolated compilation/checker. For a live repair claim, additionally obtain and record an actual repair response to an actual failed candidate. If a natural live failure is not observed, use a separately contracted, explicitly labeled **team-authored seeded bug → live-model repair** demo, recording the seed source and actual inference counts; do not impersonate a live initial generation. This seeded mode is an optional L4 follow-up requiring its own schema/counter tests and claim.
- **Failure/fallback:** exercise missing key, network/quota error, blocked/missing isolation and a bounded negative result. Offline replay/mock remains useful backup but must display its provenance. A recorded successful run is never presented as a fresh API response.

Do not promise success, latency or live repair before rehearsing. A seeded repair is an integration demonstration, not model one-shot accuracy. No benchmark pass@1/pass@k, synthesis result or physical-board result is established here.

## 8. Test matrix and final software acceptance

| ID | Required independently reviewable evidence |
| --- | --- |
| LD-AC1 | Existing offline CLI, records, trusted assets and R2 regression remain intact; execute full suite with/without Icarus and report actual totals. No fixed future test count is prescribed. |
| LD-AC2 | Adapter supports initial and repair operations; exact selected model/effort; text blocks extracted deterministically; unsupported settings rejected; no silently ignored parameters or retries. |
| LD-AC3 | Fake transport covers auth/quota/connection errors, read and overall deadlines, malformed/event/text bounds, non-text-only response, refusal, truncation, usage unavailable and cancellation. No secret in errors/artifacts. Count SDK/HTTP attempts explicitly. |
| LD-AC4 | With missing/unqualified isolation, **zero** model-generated compiler/simulator/synthesis launches; generate-only remains unknown. A spy on actual process dispatch verifies this. No host fallback or trust relabeling. |
| LD-AC5 | Actual worker passes tool/checker qualification and filesystem/network/secret/resource/cancellation probes; image/profile hashes and effective enforcement recorded. Default local M1 gate still rejects model-generated execution. |
| LD-AC6 | Real isolated pass/compile-error/mismatch/timeout and incomplete-checker outcomes are classified correctly. Capture/worker/inspection/tampering failures never pass. Compiler and simulator signals are infrastructure outcomes. |
| LD-AC7 | Full controlled API→candidate→isolated verification→feedback→repair path exercises success, repeated/cycle, two-repair exhaustion, budget stop and terminal non-repairable outcomes. All failed calls/stages and parent hashes survive storage/inspection. |
| LD-AC8 | Actual provider-visible requests contain only public task/candidate/approved feedback. Private sentinels, checker source, nonce, expected vectors and host paths remain absent; positive control proves the scan can detect them. |
| LD-AC9 | UI calls the same service; refresh/reconnect/double-click/multiple sessions cannot multiply jobs or bypass persistent spend reservation. Closing the page does not silently start another run. Cancel cleans active API/tool work and leaves honest partial evidence. |
| LD-AC10 | Known malicious model text is escaped; downloads cannot traverse paths, follow symlinks or include private files/credentials. Keys never reach browser, worker, prompts or artifacts. UI only listens locally. |
| LD-AC11 | At least one authorized **real** API generation is verified by the qualified isolated backend with complete linked evidence. Separately label actual live repair evidence, any seeded start and simulated/fake-transport repair tests; do not equate these. Missing live repair evidence leaves that claim pending. |
| LD-AC12 | Fresh setup/CLI/UI instructions match implemented commands and tested optional versions. Implementer handoff lists exact files, evidence and limitations; Codex independently reviews. No claim that FPGA AC13/AC14 or an academic checkpoint is complete. |

Live tests must be explicitly opted into and budgeted; normal pytest must not discover a key and spend automatically. Isolation tests skip clearly when the runtime is unavailable, but skipped tests cannot close Q05. Test optional SDK/UI absence. No mock token usage/cost, benchmark score, live repair success or sandbox enforcement may be invented.

## 9. Four-person responsibilities

Assignments below are **proposed responsibilities, not named student assignments**. Every role supplies implementation, tests and documentation; shared files are serialized.

| Role | Primary delivery | Cross-review |
| --- | --- | --- |
| 1 — AI Agent & Backend | Live configuration/service/CLI, stage integration, local run locking, UI wiring and cancellation. | Reviews Role 4's storage/reproducibility; Role 2 reviews request/controller policy. |
| 2 — LLM Generation & Repair | Anthropic adapter, model profile, prompt compatibility, response normalization, token/call controls and live rehearsals. | Reviews Role 1's provider boundary; Role 3 reviews redaction and execution implications. |
| 3 — RTL Simulation & Verification | Q05 qualification, isolated worker, checker integrity, safe process/resource enforcement and provenance evidence. | Reviews Role 2's feedback integrity; Role 1 reviews process lifecycle and Role 4 audits identity bindings. |
| 4 — Evaluation & Synthesis | Live artifact/version/inspection extension, usage/budget evidence, demo scenarios and reproducibility. Synthesis stays later. | Reviews run accounting and limitations across roles; Role 1 reviews writer/integration changes. |

Claude Code performs the assigned implementation slices and writes unique handoffs. Codex remains reviewer. No second agent edits the same files. A slice handoff is not its independent technical approval, and technical approval is not team adoption.

## 10. Decisions before dependent work

| Decision | Current disposition / recommended next action |
| --- | --- |
| Meaning of online | Plan assumes local webpage plus internet API, no public deployment. Confirm only if the team actually requires remote hosting. |
| Q02: credentials, quota, data use and spend | **Partially resolved:** model/effort selected and US$25 / US$5 / US$1 spending policy adopted in LD-D4. Account/quota and data-use readiness remain open; enforcement is not yet implemented. Never paste keys into reports/chat. |
| Q05: concrete isolation host/runtime | **Adopted for this one Mac, November 30, 2026 (LD-D5)** following independent L3 R2 qualification. The exact daemon/engine/image-bound profile must be enabled through a separately reviewed change. Keep other hosts and host fallback blocked; synthesis/FPGA tool execution needs separate qualification. |
| Live limits/schema and dependency versions | Proposed here. L1 freezes compatibility; optional SDK/UI versions are pinned only after installation/qualification under their implementation claims. Offline defaults and legacy records remain unchanged. |
| UI and verified task scope | Recommend optional Streamlit on localhost and `adder4` first. New checked tasks and any seeded-live repair mode require explicit task-specific evidence and claims. |
| Team ownership | Q01 named assignments remain open; use the role allocation above without inventing student assignments. |
| Required FPGA | G1/Q11 remain open. The user prioritizes software first; return to actual board/tool qualification once the live software gate is reviewed. No new deadline or waived faculty requirement. |

### First bounded instruction for Claude Code

> Read this plan, the shared contract and the latest M3 review through the review index. Start **L1 only**: propose and implement the pure live configuration/record contracts, fixtures/examples and validators; record Q02/Q05 recommendations as proposals and claim exact files before edits. Explicitly address the mock-only configuration, team-authored-only repairability, schema-3 storage constraint, live limits, isolated permission and legacy-reader compatibility. Do not add the SDK/UI, install isolation tools, make a paid call, execute model-generated RTL, or change M1's gate in L1. Run offline contract tests and relevant regressions, save `docs/reviews/M3L1_CONTRACTS_HANDOFF_R1.md` with exact results and limitations, update the index, release ownership, and stop for Codex review before L2/L3.

This planning task changes documentation only. No implementation, API smoke test, sandbox qualification, UI demonstration or new suite execution is claimed.

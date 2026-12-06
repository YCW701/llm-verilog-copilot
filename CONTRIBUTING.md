# Contributing to the Verilog Copilot

Rutgers ECE Capstone, Group 62 — four students, academic year 2026–2027. Faculty advisor: Professor Hang Liu.

## What we are building

Build a modular Python system that:

1. Converts natural-language hardware specifications into Verilog RTL using interchangeable LLM providers.
2. Compiles and simulates candidates with Icarus Verilog or Verilator.
3. Uses compiler errors and testbench feedback for bounded automated repair.
4. Evaluates one-shot generation versus repair on VerilogEval or RTLLM using pass@1/pass@k and synthesis-based area/timing.

A physical FPGA board demonstration is required in fall M3, following the user's report of the professor's requirement, and M7 retains the final hardware demonstration. Begin board/tool qualification during M3 alongside the repair implementation. Board access and demo details remain open. No API key, GPU, paid service or additional infrastructure is assumed; keep offline mock/replay development possible.

## Where to start

- [README](README.md): installation, commands and verified current behavior.
- [Project specification](docs/PROJECT_SPEC.md): requirements and evaluation rules.
- [Architecture](docs/ARCHITECTURE.md): module interfaces and boundaries.
- [Roadmap](docs/ROADMAP.md): M0–M7, the professor's four checkpoints, current status and file coordination.
- [Team roles](docs/TEAM_ROLES.md): four proposed technical responsibility areas; named assignments are pending.
- [Decisions](docs/DECISIONS.md): adopted requirements, proposals and unresolved questions.

**Current implementation (December 6, 2026):** M1 verification, M2 offline mock/single-hop replay generation and offline M3 bounded repair are technically reviewed. The optional Anthropic adapter, live generation/repair service and local demo are implemented and reviewed in their documented scopes. The demo has Describe, Mock and History tabs; custom Describe output is generation-only, never compiled or simulated. The fixed adder example uses the adopted single-Mac Docker isolation profile. One real API adder run passed on its first attempt with zero repairs; a later user-initiated Describe run records one successful live generation, still unverified ([evidence note](docs/demo/LIVE_CUSTOM_RUN_2026-12-06.md)). Actual live repair has not been demonstrated. V1-E corrections, automated evidence and documentation are approved with non-blocking issues; the person-operated rehearsal remains open. Full M3 still requires physical FPGA evidence AC13–AC14. Benchmark evaluation and synthesis remain planned. [Latest reviews](docs/reviews/README.md) · [Live-demo runbook](docs/demo/LIVE_DEMO.md).

Semester schedules, weekly goals and advisor reports are maintained separately in the team's Google Docs. Keep this repository focused on implementation, technical specifications, milestone contracts and review evidence. No shared Google Docs URL has been supplied.

## How we work

- Coordinate a small task and exact files before editing. Use the roadmap ownership ledger; one editor per file at a time. Any teammate may use their preferred AI assistant. Students remain responsible for understanding and reviewing the changes.
- Follow the existing contracts: provider details stay in adapters, process execution in the runner, and benchmark logic in benchmark adapters. Avoid unnecessary frameworks or unrelated features.
- Preserve trusted checkers, reference expectations and existing evidence. Never change a testbench to make incorrect RTL pass, and keep private checker/reference source out of model prompts.
- Keep generated RTL execution blocked until an isolation policy is adopted and validated. The current lexical screen and timeouts are not a security sandbox. Never bypass the origin gate or trust a model's claimed pass.
- Keep credentials, personal AI instructions, local environments and generated runs out of commits. Personal `AGENTS.md` and `CLAUDE.md` files are optional local configuration, not shared project requirements.
- Run appropriate checks and report actual commands/results, including skips and limitations. Do not claim tests, model performance or faculty approval without evidence.
- Record significant architectural changes in DECISIONS. Proposals remain proposals until adopted by the team. Follow current milestone definitions, preserve the four official checkpoint wording and historical review reports, and record explicit scope changes such as the required M7 FPGA demonstration.
- Hand off changed files, validation and remaining work; release file ownership. Formal milestone reviews and correction summaries belong under `docs/reviews/` using unique filenames. Read the latest applicable report before corrections; an independent reviewer verifies fixes. No particular AI product is required for implementation or review.

For M1, use the existing environment to run `.venv/bin/python -m pytest`. Real-Icarus tests are skipped when the tools are unavailable; skips are not passes. See README for setup and fixture commands.

## Starting a task with an AI assistant

Give your assistant the agreed task and files, then use this brief:

> Read CONTRIBUTING.md, the project specification, architecture, roadmap and the relevant milestone plan or review. Work only on the assigned task, preserve trusted verification assets, and keep provider/tool/benchmark boundaries intact. Coordinate file ownership before edits. Implement the smallest reviewable change, run appropriate available checks, and report changed files, actual results, limitations and the next step. Do not assume credentials, lift execution restrictions or claim planned functionality works.

The four engineering roles describe student responsibilities, not fixed assignments for AI tools. Keep personal prompts and assistant preferences local. The team also needs to agree the location and custodian of the shared results table, updated every two weeks starting at the baseline, as specified in the roadmap.

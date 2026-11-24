# M2-E Implementation Handoff — Controller and CLI

**Date** November 22, 2026 (America/Los_Angeles)  
**Slice** M2-E, offline one-shot controller and CLI  
**Implementer** Codex  
**Status** Implemented and tested. Independent review pending.  
**Dependency** [Approved M2-D storage](M2D_STORAGE_REVIEW_R4.md)

The `generate` command runs one registered mock response through the existing extractor, interface checker, lexical screen, provenance resolution and trusted M1 verifier. It writes the manifest, public task, request, normalized response, candidate metadata and bytes when available, verification evidence when reached, the trajectory, and a final result. The result records every stage, including skipped stages after terminal failures. A completed provider error includes the request and normalized response with no candidate. Interrupted attempts retain the files already written and lack a terminal publication.

Git HEAD and dirty state are captured through `run_process` before `GenerationRun.create`. The two read-only queries use fixed arguments, short timeouts, bounded scratch output, a minimal environment, disabled hooks and disabled optional locks. A missing or unreadable revision is recorded with a reason and the manifest still includes source hashes. The Git metadata is an initial snapshot.

Execution authority requires a match to the closed registry's case and public task, pinned raw response hash and size, and pinned extracted bytes. An unreviewed response carrying the same RTL is recorded as `provenance_blocked` without invoking the verifier. The controller uses the same `GenerationRun` writer reviewed in M2-D, calls public `verify()` with an explicit reviewed origin, and retains the returned M1 category and verdict.

## Changed files and contract clarification

| Change | Paths |
| --- | --- |
| One-shot controller, Git preflight, normalization and ownership of pipeline decisions | `src/verilog_copilot/controller.py` |
| Additive `generate` subcommand and exit/report mapping | `src/verilog_copilot/cli.py` |
| Candidate validation allows successful lexical admission followed by unresolved provenance when no reviewed-fixture evidence exists. Terminal stage and origin still must agree. Records and schema stay the same. | `src/verilog_copilot/models.py` |
| Git ordering, failure records, provenance, byte budgets, interruption, real Icarus outcomes and collision tests | `tests/unit/test_controller.py`, `tests/integration/test_generate_cli.py` |
| Implementation note, runnable example, status, ownership and review navigation | `README.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/milestones/M2_PLAN.md`, `docs/contracts/generation_v1/README.md`, `docs/reviews/README.md`, this handoff |

The original standalone candidate check required a resolved origin whenever the lexical screen passed. The intended `provenance_blocked` result requires admission to have passed and origin to be null. The targeted validator change permits that state without introducing trusted evidence or execution authority. The pre-existing M1 CLI handler and all storage, verifier and fixture files are preserved.

## Executed evidence

macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0. Commands used the existing `.venv` and `PYTHONDONTWRITEBYTECODE=1`. `$run_tmp` refers to `/private/tmp/capstone-m2e.gcVYvH`.

| Check | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$run_tmp/full"` | **835 passed** in 47.70 s. Includes 19 new tests. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$run_tmp/no-icarus"` | **783 passed, 52 skipped** in 11.31 s. All skips identified missing Icarus tools. |
| `.venv/bin/python -m verilog_copilot generate --task adder4 --provider mock --case raw-correct --mode verify --output "$run_tmp/correct"` | Real Icarus pass and stored stage evidence. Manifest HEAD was `726ceafc5b09e4ed8ba352a556ca60731f4b93bc`, with `dirty=true`. |
| `.venv/bin/python -m verilog_copilot generate --task adder4 --provider mock --case provider-unavailable --mode verify --output "$run_tmp/provider-error"` | Recorded `provider_error` / `unknown` with only the provider stage reached. |

The initial focused development run reported 244 passes and four failures. Three exposed that the first provenance-validator edit also changed previously accepted failed-extraction fixtures. The final guard retains that earlier behavior. The fourth was a test expecting `infrastructure_error` when M1 actually returns `missing_tool`. The final suite asserts the original M1 category unchanged. Verification coverage includes all 256 checks for the correct fixture, a wrong-behavior mismatch, a compile error, and a simulator timeout. Early failures and generate-only runs get terminal records with no verifier directory.

## Review and next slice

Review the controller sequencing, preflight Git behavior, response normalization, candidate stage validation and independent origin decision under M2-AC1/2/6–11. Review the trusted fixture and partial-run evidence using the public CLI. Application tests are implementer evidence for M2-E. The M2-D independent review was completed before M2-E code changes.

The runtime provider for this slice is offline mock. Replay remains M2-F after controller and CLI review. Live inference, model-generated execution and M3 repair remain outside this implementation. A filesystem failure or interruption can leave partial evidence. The workflow does not resume a partial run automatically. The implementation and document claims are released in ROADMAP.

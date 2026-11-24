# M2-F Implementation Handoff — Offline Replay

**Date** November 22, 2026 (America/Los_Angeles)  
**Slice** M2-F, single-hop replay and provider substitution  
**Implementer** Codex  
**Status** Implemented and tested. Independent review pending.  
**Dependency** [M2-E independent approval](M2E_CONTROLLER_REVIEW_R1.md)

`generate --provider replay --record <original response.json>` uses the same controller and storage writer as the mock adapter. The source is a completed generation run's `tasks/<task>/samples/<sample>/attempts/000/response.json`. Replay checks the linked manifest, request and response against the hashes recorded by the source result. It checks that the source IDs and adapter metadata agree, and compares the original public task, prompt, model label, settings, budget and fingerprint to the new request. The loader uses bounded JSON reads, rejects duplicate fields and invalid JSON values, and refuses symbolic links inside the source run. It verifies the source artifacts it consumes. Whole-run inspection remains the job of `inspect_run`.

A replay invocation has fresh response and request IDs and retains the original response ID, producer kind, model label and hash in `ResponseSource`. Successful replay preserves original raw UTF-8 bytes and the finish reason. Original failures retain their normalized error and use the response JSON file's hash because they have no raw text. Load, size and fingerprint failures produce normalized errors before any candidate is extracted. Failed replay can leave `source` null when the original could not be established. There is one provider call and zero inference calls or retries.

The execution policy for local recordings is conservative. A saved mock run can yield byte-identical candidate data in generate-only mode. Its user-editable metadata cannot authenticate the original producer, so verify mode records `provenance_blocked`. A replayed live response retains its model-generated provenance and, if the candidate reaches verification, M1 returns `execution_policy_blocked` before tool launch. The synthetic live test uses bytes identical to the trusted `adder4` candidate and verifies the gate with a process spy. A genuine reviewed mock selected directly from the closed registry continues to verify.

## Changed files

| Area | Files |
| --- | --- |
| Strict, bounded single-hop adapter | `src/verilog_copilot/providers/replay.py` |
| CLI provider/record selection and independent origin handling | `src/verilog_copilot/cli.py`, `src/verilog_copilot/controller.py` |
| Record validation | `src/verilog_copilot/models.py`. Successful replay requires a source. Source-less replay errors and generation-only mock playback with unresolved origin are valid. Record fields and schema versions are unchanged. |
| Shared adapter contract and CLI substitution tests | `tests/unit/test_providers.py`, `tests/integration/test_generate_cli.py` |
| Status, choices, runnable usage, ownership, and handoff navigation | `README.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/milestones/M2_PLAN.md`, `docs/contracts/generation_v1/README.md`, `docs/reviews/README.md`, this handoff |

The M2-E review's N5 README issue is addressed. N1–N4 remain deferred. The M1 handler, verifier, RTL screen, storage writer, fixtures and example JSON were preserved.

## Executed evidence

macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0. Commands used the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1` and cache disabled. `$run_tmp` is `/private/tmp/capstone-m2f.5CBNgb`.

| Command or check | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$run_tmp/full"` | **857 passed** in 48.44 s. Includes 22 new tests. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$run_tmp/no-icarus"` | **805 passed, 52 skipped** in 14.92 s. Every skip identified missing Icarus tools. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_providers.py tests/unit/test_controller.py tests/unit/test_generation_models.py tests/integration/test_generate_cli.py --basetemp "$run_tmp/focused"` | **205 passed** in 7.12 s. |
| `.venv/bin/python -B -m verilog_copilot generate --task adder4 --provider mock --case raw-correct --mode verify --output "$run_tmp/original"` | Real Icarus pass. The saved response was the input to the next two runs. |
| `.venv/bin/python -B -m verilog_copilot generate --task adder4 --provider replay --record "$record_path" --mode generate-only --output "$run_tmp/replayed"` | Exit 3, `generation_only`, complete inspection. `$record_path` was the original run's `response.json`. |
| `.venv/bin/python -B -m verilog_copilot generate --task adder4 --provider replay --record "$record_path" --mode verify --output "$run_tmp/replayed-verify"` | Exit 3, `provenance_blocked`, complete inspection. |

Shared tests exercise deterministic payloads, fresh IDs, unsupported settings, invalid requests, byte bounds, and absence of provider network and subprocess calls. Replay-specific tests cover mismatched fingerprints, schema and hash failures, duplicate JSON keys, symlinked parents, recorded errors, second-hop rejection, and synthetic live provenance. Live API access and model-generated simulation remain outside this evidence. Path checks assume a stable source directory during a read. Recordings provide consistency and lineage evidence. Replay execution authority would require separate trusted provenance.

## Next review

Independently verify M2-F and confirm the two-adapter substitution and replay-specific checks. In particular, exercise the same-byte synthetic live case and a malformed recording through the public CLI or controller. Then run the full M2-G acceptance matrix before marking M2 complete. File ownership is released in ROADMAP.

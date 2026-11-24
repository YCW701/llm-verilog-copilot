# M2-F Implementation Handoff R2 — Offline Replay (ownership transferred to Claude Code)

**Date** November 22, 2026  
**Slice** M2-F: single-hop replay and provider substitution  
**Implementer of record** Claude Code. Ownership was transferred from Codex, which wrote the draft described in [M2F_REPLAY_HANDOFF_R1.md](M2F_REPLAY_HANDOFF_R1.md).  
**Addresses** The M2-F assignment. No M2-F review report exists yet, so there are no review issue IDs to close.  
**Status** Implemented and tested; ready for independent Codex review. Not technically approved. M2-G acceptance comes after review.

This is an implementation handoff, not an independent review or approval. Codex wrote most of the M2-F code. I reviewed it and kept it unchanged, so the M2-F review must check that code independently. My tests are not independent evidence about it.

## 1. Ownership: retained vs. changed

### Retained from Codex's draft without edits

I reviewed every file below before making any edit. The four source files are byte-identical to the draft snapshot taken at transfer, and the draft parts of the two test files are byte-identical prefixes. Hashes are SHA-256 prefixes: of the current source files, and of the draft versions of the test files. The draft documentation is unchanged, apart from the README test-count sentence and the index and ROADMAP rows listed under "Changed by Claude Code".

| File | sha256 (prefix) | What it contributes |
| --- | --- | --- |
| `src/verilog_copilot/providers/replay.py` | `a9afc644` | `ReplayProvider` loads strict JSON with bounded reads (duplicate keys, NaN/Infinity and integers over 20 digits rejected; `RecursionError` caught). It refuses symlinks at every path component, checks the run layout and cross-checks artifact hashes against the source `result.json`. It allows a single hop only (original kind `mock`→`mock_case` or `live`→`live_response`, with `source` null) and compares the request fingerprint and content. Each replay gets fresh response and request IDs; the original bytes and finish reason, and `ResponseSource` provenance, are preserved. |
| `src/verilog_copilot/controller.py` | `d3ad604c` | `_resolve_origin` gives replayed live output the `MODEL_GENERATED` origin, so M1 returns `execution_policy_blocked` before any tool launch. Replayed mock output gets no origin, which gives `provenance_blocked` in verify mode and `generation_only` in generate-only mode. A direct mock matched in the closed registry stays `TEAM_AUTHORED`. Also covers the `playback_only` exemption and the existing collect-revision-before-create order. |
| `src/verilog_copilot/cli.py` | `7f824c98` | `--provider {mock,replay}`; `--case` and `--record` are a required, mutually exclusive pair; `--model-label` defaults to `offline-mock`. |
| `src/verilog_copilot/models.py` (M2-F hunks) | `93170ac0` | A successful replay requires a source, while replay errors may have none. The `untrusted_playback` link exemption applies only in generate-only mode, to `generation_only` results with no origin whose original kind is `OFFLINE_MOCK`. Record shapes, enums and schema versions are unchanged. |
| Draft portion of `tests/unit/test_providers.py` | `59239699` (first 428 lines) | Shared mock/replay contract tests and draft replay-specific tests. |
| Draft portion of `tests/integration/test_generate_cli.py` | `ceeb2297` (first 144 lines) | Draft CLI substitution tests, including the subprocess second-hop test. |
| Draft documentation | — | `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/milestones/M2_PLAN.md`, `docs/contracts/generation_v1/README.md`, the README usage paragraph, the R1 handoff, and the ROADMAP and index rows written by Codex. |

### Changed by Claude Code

These changes add tests and update status text only; no application code changed.

| File | Change |
| --- | --- |
| `tests/unit/test_providers.py` | Appended after line 428; the draft bytes are an exact prefix. 2 helpers and 9 test functions, 15 collected cases (one skips without Icarus). |
| `tests/integration/test_generate_cli.py` | Appended after line 144; the draft bytes are an exact prefix. 2 helpers and 3 public-CLI tests. |
| `README.md` | M2-F test-count sentence only. |
| `docs/reviews/M2F_REPLAY_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One new implementation-handoff row. |
| `docs/ROADMAP.md` | My claim row only, now released. |

I did not edit `generation_storage.py` (still `4aa84e1b`, the approved M2-D R4 writer), `storage.py`, the verifier and tools, `local_fixtures.py`, `tests/fixtures/adder4`, the contract example JSON or `pyproject.toml`. `git diff --quiet HEAD` over those paths exited 0. No commit, push or tag change was made.

## 2. Draft review (before editing)

| ID | Observation | Disposition |
| --- | --- | --- |
| D-1 | Requirements 1–4 of the assignment are met by the draft. Section 3 has the public-CLI and in-process evidence. | Retained. |
| D-2 | The draft's live-gate test used absent tools, so it could not show that no process is launched when real Icarus is present. | Strengthened by `test_replayed_live_output_launches_no_process_even_with_real_tools`, which wraps `subprocess.Popen` with the real `find_tools()`, and by a CLI test that puts stub `iverilog` and `vvp` on PATH and checks that they were never invoked. |
| D-3 | The single-hop rejection was pinned only by a CLI subprocess test. When the check is disabled in-process, `generate()` raises `AttributeError` instead of returning a record error. | Pinned by `test_replay_of_a_replay_is_rejected_in_process_as_single_hop`, which requires `replay_record_invalid` and "single-hop" in the message. Application code is unchanged, because the real check is reachable and correct. |
| D-4 | `ReplayProvider.generate` catches `(OSError, ValueError, TypeError, RecursionError)`. An `AttributeError` or `KeyError` would escape, but I found no path to one with the retained code, and the controller already turns provider exceptions into `internal_error`. | Retained; noted for the reviewer. |
| D-5 | `ResponseSource.source_run_ref`, like the manifest's existing `replay_source`, stores the absolute local path. That path can contain the local user name. | Retained (consistent with M2-E); listed as a limitation. |

## 3. Executed evidence

Environment: macOS (Darwin 27.2.0), Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0 at `/opt/homebrew/bin`. All commands used the existing `.venv` and ran from the repository root, with `--basetemp` under the session scratch directory.

### Test suites

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/bt-focused tests/unit/test_providers.py tests/unit/test_controller.py tests/unit/test_generation_models.py tests/integration/test_generate_cli.py` | **223 passed**, 0 skipped (Icarus on PATH). The draft had 205; the 18 new cases account for the difference. |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/bt-full` | **875 passed**, 0 skipped, in 51.97 s (Icarus on PATH). |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/bt-noicarus` | **822 passed, 53 skipped**, in 16.00 s. All 53 skips carry the reason "iverilog and/or vvp not found on PATH", and none has any other reason. The one extra skip compared with the draft (52) is my real-tools Popen-spy test. |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/… tests/unit/test_providers.py` | **64 passed**, 0 skipped (Icarus on PATH). 15 of the cases are new. |
| same, prefixed with `PATH=/usr/bin:/bin` | **63 passed, 1 skipped**: `test_providers.py:455`, "iverilog and/or vvp not found on PATH". |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/… tests/integration/test_generate_cli.py` | **19 passed**, 0 skipped (Icarus on PATH). 3 of the cases are new. |
| same, prefixed with `PATH=/usr/bin:/bin` | **15 passed, 4 skipped**: `test_generate_cli.py:30`, "iverilog and/or vvp not found on PATH". |

After the final README, index and ROADMAP edits, both full runs were repeated with the same totals: 875 passed in 55.27 s with Icarus, and 822 passed with 53 skips, all labeled as missing Icarus, in 16.39 s without it. The source hashes in section 1 were unchanged.

Everything ran offline. No live provider, network access or model-generated RTL simulation was used.

### Public CLI checks

Each command was `.venv/bin/python -B -m verilog_copilot generate --task adder4 …` with output under `<scratch>/cli-final2/`. `inspect_run` reported `complete=True, problems=()` for all five runs that write files.

| Arguments | Exit | Recorded outcome |
| --- | --- | --- |
| `--provider mock --case raw-correct --mode verify` | 0 | Real Icarus verification passed; `verification/` logs are present. |
| `--provider replay --record <original response.json> --mode generate-only` | 3 | `generation_only`, `offline_replay`. `candidate.v` is byte-identical to the original. No `verification/` directory. |
| same record, `--mode verify` | 3 | `provenance_blocked`; no `verification/` directory. |
| `--record <the replay's response.json>` (second hop) | 3 | `provider_error` / `replay_record_invalid` |
| `--record <original> --model-label other` | 3 | `provider_error` / `replay_fingerprint_mismatch` |
| `--provider mock --record <original>` | 2 | Usage error: "mock provider does not take replay_source". |

### What the 18 new test cases cover

- **Execution boundary:**
  - Replayed live output launches no process even when the real Icarus tools are present (in-process `Popen` spy).
  - The public CLI with stub `iverilog` and `vvp` records `execution_policy_blocked`, and the stubs are never invoked.
  - Replayed live output in generate-only mode keeps `model_generated`.
  - A mock recording that was edited and consistently re-hashed still cannot verify, and `verify` is never called.
- **Hostile records** (each returns a normalized `replay_record_invalid`, with nothing raised):
  - 100,000-level nesting, `1e999`, a 50-digit integer, `NaN`, and non-UTF-8 bytes;
  - a FIFO in place of the record, which does not block;
  - a symlinked `result.json`, a missing `result.json`, and a symlinked run root.
- **Faithfulness:**
  - A truncated original stays truncated.
  - Two replays of one record get distinct run, sample, request, response and candidate IDs and produce identical `candidate.v` bytes, in-process and through the CLI.
- **Error path and single hop:**
  - A duplicate-key record given to the CLI becomes a stored provider error.
  - A second hop is rejected in-process as single-hop.

### Mutation check

The mutation check ran on scratch copies of the repository, with the focused suite run against each mutant. `PYTHONPATH` pointed at the mutant's `src`, and a probe confirmed that subprocesses imported the mutant package.

| Mutant (draft code) | Caught by |
| --- | --- |
| A: replayed live output gets `TEAM_AUTHORED` | 4 tests (3 new) |
| B: replayed mock gets `TEAM_AUTHORED` | 5 tests (3 new) |
| C: single-hop check disabled | the draft's CLI test, plus the new in-process test (rerun with the final test file: fails with `AttributeError` at `models.py:757`) |
| D: no per-component symlink check | 1 draft test |
| E: no artifact-hash cross-check | 1 draft test |
| F: no fingerprint comparison | 2 draft tests |
| G: no duplicate-key check | 1 draft test |
| H: unbounded read | 1 draft test |
| I: IDs not fresh | 4 tests (2 new) |

**Caveat:** an earlier mutation run without `PYTHONPATH` was invalid for the CLI subprocess tests, because those subprocesses imported the editable-installed real package. Only the run described above is cited.

## 4. Limitations and untested risks

- The path checks are check-then-read. A source directory modified concurrently during a replay (TOCTOU) is not defended against.
- `source_run_ref` and `replay_source` store absolute local paths. They are not portable and can reveal the local user name.
- Recordings provide evidence of consistency and lineage, not authentication. Replayed mock content never gains execution authority, and trusted replay provenance would need a separate, approved design.
- No live provider, real model output or network access was exercised. Live replay was tested with synthetic records only.
- The M2-E review's non-blocking items N1–N4 remain deferred and were not touched.
- Some of Codex's status text still describes only the draft, and it was outside my claim:
  - the `docs/ROADMAP.md:68` status line links only the R1 handoff;
  - the `docs/ROADMAP.md:109` M2-F row cites the draft's 857/805/205 counts;
  - the README usage paragraph at `README.md:204` links only R1.

  Only the README test-count sentence (line 208) was updated.

## 5. Re-review acceptance criteria and next step

Codex should independently:

1. review the retained draft code in section 1, which has had no independent review;
2. reproduce the full suite with and without Icarus, and the focused run;
3. confirm the execution boundary for replayed live output with real tools present;
4. decide on D-4 and D-5.

The result should be saved as the next review report, for example `M2F_REPLAY_REVIEW_R1.md`. M2-G acceptance follows that review; I have not started it.

## 6. Ownership

My ROADMAP claim row is released ("None (released by Claude Code, 2026-11-22)"). I hold no active editing claim.

# M2-F Review R2: Retained Codex-Authored Replay Source

**Date:** November 22, 2026
**Milestone:** M2-F, single-hop replay and provider substitution
**Review round:** R2. It is source-scoped and complements the test-scoped [M2F_REPLAY_REVIEW_R1.md](M2F_REPLAY_REVIEW_R1.md).
**Reviewer:** Claude Code
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the retained application source.
**Evidence:** [Codex draft handoff R1](M2F_REPLAY_HANDOFF_R1.md), [Claude Code handoff R2](M2F_REPLAY_HANDOFF_R2.md), [Claude Code handoff R3](M2F_REPLAY_HANDOFF_R3.md)

## Relationship to the code under review

| Aspect | Position |
| --- | --- |
| Authorship | Codex wrote all reviewed code. I wrote none of it. |
| My prior role | Implementer of record. I retained the code unchanged in R2 and wrote the D-1 to D-5 notes. |
| My tests | I wrote the R2/R3 tests. They are context only: this verdict rests on fresh scratch probes and direct reading of the source. |
| R3 fixes | M2F-R1-N1 and N2 are my own fixes. This review does not assess them; Codex verifies them. |
| Approval scope | Technical only. This is not team approval. The team can assign a human reviewer if it wants stricter independence. |

## Scope

| File | sha256 prefix | Reviewed portion |
| --- | --- | --- |
| `src/verilog_copilot/providers/replay.py` | `a9afc644` | Whole file (new in M2-F). |
| `src/verilog_copilot/controller.py` | `d3ad604c` | Whole file. No M2-E copy was available for diffing, so I read all 241 lines with emphasis on `_resolve_origin`, `playback_only` and the `verify(..., origin=origin)` call. |
| `src/verilog_copilot/cli.py` | `7f824c98` | The `generate` parser and `_cmd_generate` (lines 109–121 and 204–227). |
| `src/verilog_copilot/models.py` | `93170ac0` | The M2-F hunks only (see below). |

I isolated the `models.py` hunks by diffing against the approved M2-C/D copy (`0f43494f`, kept as a scratch snapshot). That diff has three hunks:

- `check_response`, lines 793–796: successful replays need a source, source-less replay errors are allowed, and non-replay providers cannot carry a source. **New in M2-F.**
- `check_candidate_consistency`, lines 979–983: the M2-E §3.4 change, already reviewed in [M2E_CONTROLLER_REVIEW_R1.md](M2E_CONTROLLER_REVIEW_R1.md). It is shown here only to confirm it is unchanged.
- `check_attempt_links`, lines 1193–1203: the `untrusted_playback` exemption. **New in M2-F.**

## Assessment

**Requirements.** The replay path meets each M2-F requirement:

| Requirement | Conclusion | Evidence |
| --- | --- | --- |
| Same controller and writer as mock | Met | `cli.py:216` builds the provider, then calls `run_one_shot`. No replay-specific storage path exists. |
| Bounded reads | Met | `replay.py:74–78` uses `read(limit + 1)`. Responses are limited to 6 MiB + 64 KiB, requests to 1 MiB, and manifest/result to 8 MiB. |
| Strict JSON | Met | Duplicate keys, nonstandard and non-finite numbers, and integers over 20 digits are rejected. Lone surrogates are re-checked. |
| Symlink and containment | Met | Each component under the run root is checked with `is_symlink`. The root must not be a symlink. The resolved path must stay inside the root and be a regular file (`is_file` excludes FIFOs and devices). |
| Fingerprint | Met | Every request field except the four IDs and `created_at` is compared canonically, including `fingerprint`, model label, task, prompt, settings and limits (`replay.py:212–216`). |
| Artifact hashes | Met | The manifest, request and response hashes and roles are cross-checked against the source `result.json` (`_artifact_hashes`). |
| Single hop | Met | `replay.py:135` requires an original mock or live kind with `source` null. The validator also refuses `original_kind=offline_replay` (P3f). |
| Normalized error path | Met | `_InvalidRecord`, `_FingerprintMismatch` and `_ResponseTooLarge` map to their error codes. Other `OSError`, `ValueError`, `TypeError` and `RecursionError` exceptions become `replay_record_invalid`. |
| Bytes, provenance and fresh IDs | Met | `replace(original, …)` keeps the raw text, hash, byte count, finish reason and error. It assigns a fresh `response_id`, takes the current `request_id`, and attaches a `ResponseSource`. |

**Trust decision (`controller.py:120–131`).** This is the security-critical part, and it is correct:

- The decision keys on `response.provider_kind`. `_call_provider` has already pinned that kind to `caps.kind`, and `run_one_shot` pins `caps.kind` to `config.provider_kind`.
- For a replay, the closed registry is never consulted. Live originals become `MODEL_GENERATED`; mock originals get no origin.
- Without an origin, verify mode stops at `provenance_blocked` (line 230). With `MODEL_GENERATED`, the M1 gate blocks before any tool launch.
- A mock with an exact registry match still gives `TEAM_AUTHORED`. That path is unchanged from M2-E.

**Validator changes.**
- The `check_response` hunk is exact; P3c–P3e exercise each branch.
- The `untrusted_playback` exemption is narrow. It needs all of these at once: generate-only mode, the `generation_only` category, no origin, a `replay_record` provenance source, no reviewed fixture, a replay source present, and an original kind of `offline_mock`. Each near-miss in P3b is rejected.

## Independent evidence

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0. All runs used `PYTHONDONTWRITEBYTECODE=1`.

### Test suites (run fresh for this review)

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/review-r2/bt-full` | **876 passed** in 59.21 s |
| `PATH=/usr/bin:/bin` + the same command, with `--basetemp <scratch>/review-r2/bt-off` | **823 passed, 53 skipped** in 17.93 s. Every skip reads "iverilog and/or vvp not found on PATH". |
| Focused: `tests/unit/test_providers.py tests/unit/test_controller.py tests/unit/test_generation_models.py tests/integration/test_generate_cli.py` | **224 passed** in 11.20 s |

### Scratch probes

The probe script lives only in the session scratch directory (`m2f/review-r2/probes.py`) and is not in the repository. It runs the real package in process, except for P4, which calls the public CLI. It ran with `python -I`. `collect_code_revision` was stubbed in process only. Result: **20 passed, 0 failed.**

| Probe | Result |
| --- | --- |
| **P1, type-swap fuzz (D-4).** Replaces each top-level and one-level-nested field of `response.json`, `request.json`, `manifest.json` and `result.json` with each of nine values: `"x"`, `7`, `-1`, `1.5`, `[]`, `{}`, `null`, `true`, and a 30-digit string. The linked artifact hash is recomputed so deeper validation is reached. Each mutation then runs through `ReplayProvider.generate` and through `run_one_shot` in both modes. | 1,287 mutations and 2,546 controller runs, with no exception escaping. Outcomes: 397 `replay_record_invalid`, 158 `replay_fingerprint_mismatch`, 718 `ok`. Every `ok` replay ended `generation_only` or `provenance_blocked`. None reached verification, and every stored run passed `inspect_run`. |
| **P1 breakdown of the 718 `ok` mutations.** | `request.json`: no mutation was accepted. `response.json`: only legal values (`latency_s` set to 7 or 1.5; `provider_request_id` set to a string). All other accepted mutations were in `manifest.json` or `result.json` fields that replay does not consume (see N1). |
| **P2a.** Replayed mock whose bytes exactly match a closed-registry fixture, verify mode. | Origin `None`, no reviewed evidence, `provenance_blocked`. |
| **P2b.** A replay config that carries `mock_case_id`, passed straight to `run_one_shot`. | `ConfigError` before the run starts ("replay provider does not take mock_case_id"). |
| **P2c and P2d.** A live original with registry-identical bytes, with real Icarus present. | `MODEL_GENERATED` and `execution_policy_blocked`. No `sim.vvp` or compile log was written. |
| **P3a and P3b.** The exact exemption validates. Five near-misses: verify mode; a live original with no origin; provenance source `mock_case`; replay source `None`; category `provenance_blocked`. | Exact case accepted; all five near-misses rejected. |
| **P3c to P3f.** | Successful replay without a source: rejected. Replay error without a source: accepted. Mock response carrying a source: rejected. Source with original kind `offline_replay`: rejected. |
| **P4, CLI misuse.** | `replay --case`, `replay` with neither option, `mock --record`, and `--case` with `--record` all exit 2 with no run written. `--record <directory>` exits 3 with a stored `replay_record_invalid`. |

### Preservation

- `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py`, `tools/`, `local_fixtures.py`, `pyproject.toml` and the contract JSON examples exited 0.
- `generation_storage.py` is still `4aa84e1b`.
- HEAD is still `726ceaf`, and `m1-baseline` is unchanged.

**Not run:** live providers, network access, real model output, simulation of model-generated RTL, mutation testing of the source in this round, and concurrent-modification (TOCTOU) attacks.

## Findings

No blocking issue was found.

| ID | Severity | Finding | Recommendation |
| --- | --- | --- | --- |
| M2F-R2-N1 | Minor | Replay checks only the source-run fields it consumes: the manifest's provider identity, `run_id` and fingerprint, plus the result's IDs and artifact references. In P1, 718 mutations to other fields were accepted, for example `result.json` `stages` or `category`, or `manifest.json` `task` or `limits`. This affects neither trust nor the replayed bytes, which come from the fully checked request and response. The R1 handoff discloses it ("Whole-run inspection remains the job of `inspect_run`"). | Either require `inspect_run(source_root).complete` before replay, or keep the current scope and state it in the ARCHITECTURE replay section. Team choice. |
| M2F-R2-N2 | Minor | Generate-only mock playback records the provenance stage as `ok` while the origin is `None`. The stage's basis text says provenance is *not* established (`controller.py:229–232`), and the validator needs the `untrusted_playback` exemption to accept the combination. Analysis that reads stage status alone could count these runs as resolved provenance. | Document that `ok` here means "provenance stage completed without authority". If the schema is revised later, consider a distinct stage status. Do not change it inside M2-F. |
| D-4 (carried) | Observation, now measured | `generate` does not catch `AttributeError` or `KeyError`. | P1 found no escape in 1,287 mutations, and the controller converts any escape to `internal_error` anyway. No change recommended. Closed as an observation. |
| D-5 (carried) | Limitation | `ResponseSource.source_run_ref` and the manifest's `replay_source` store absolute local paths. These can contain user names and limit portability. | Deferred. Consider a run-relative or redacted reference before shared evidence campaigns. |
| TOCTOU (carried) | Limitation | Path checks happen before the file is opened. A concurrent rewrite of the source directory is not defended against. | Deferred. Documented in R1 and R2. |

## Status of earlier issues

| ID | Status | Notes |
| --- | --- | --- |
| M2F-R1-N1, N2 | Claimed fixed in [R3](M2F_REPLAY_HANDOFF_R3.md), **not assessed here** | Author conflict: Codex must verify them. |
| M2-E N1–N4 | Deferred | Untouched by M2-F. |
| M2-E N5 | Fixed earlier | Fixed in the R1 draft and recorded in M2F-R1. |

## Action items and acceptance criteria

1. **Codex:** verify the R3 fixes for M2F-R1-N1 and N2, and record the result as the next M2-F review report.
2. **Team (optional):** decide N1 (source `inspect_run` versus a documentation note) and the wording for N2. Neither blocks M2-F.
3. **M2-G:** once both the test scope (R1 plus R3 verification) and the source scope (this report) are approved, run the full M2-G acceptance matrix and record the milestone verdict. M2 is not complete until then.

## Limitations of this review

- I have retained and tested this code before, so this review is less independent than one by a fresh reviewer.
- The probes cover type swaps and one-level nesting, not arbitrary deep structural edits.
- I re-verified the earlier mutation results only through the in-process single-hop pin in R2. No new source mutations were run in this round.

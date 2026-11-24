# M2 Milestone Handoff R1: M2-G Acceptance Evidence

| | |
| --- | --- |
| **Date** | November 22, 2026 |
| **Milestone** | M2, offline provider and one-shot generation; slice M2-G (acceptance) |
| **Implementer of this handoff** | Claude Code |
| **Addresses** | [M2 plan §12](../milestones/M2_PLAN.md#12-acceptance-and-test-matrix), criteria M2-AC1 to M2-AC12. Also refreshes the stale status notes from M2F-R3-N1 in [M2F_REPLAY_REVIEW_R3.md](M2F_REPLAY_REVIEW_R3.md). |
| **Status** | Implementer evidence only. **M2 is not complete.** An independent reviewer must execute the checks and save `M2_REVIEW_R1.md`. |

## 1. Authorship and independence

Neither agent is independent of the whole milestone, so the team should choose the M2 reviewer (agent or student).

| Agent | Authored | Reviewed |
| --- | --- | --- |
| Claude Code | M2-A through M2-D; the M2-F tests | M2-E controller and CLI (as reviewer); retained M2-F source (as reviewer) |
| Codex | M2-E; the M2-F replay, controller, CLI and models source | M2-A through M2-D; the M2-F tests |

This handoff changes no application, test, fixture or decision file.

## 2. Changed files

| File | Change |
| --- | --- |
| `docs/reviews/M2_HANDOFF_R1.md` | New (this file). |
| `README.md` | Next-work row, M2 capability row, replay-example paragraph (executed results, M2F-R2-N1/N2 notes, mock-demo caveat), M2 testing sentence. |
| `docs/milestones/M2_PLAN.md` | The status line near line 25 and the §14 status paragraph (M2F-R3-N1). |
| `docs/ARCHITECTURE.md` | The status line near line 19, plus one "Replay boundary" paragraph in §4 that documents current behavior for M2F-R2-N1/N2 and marks both as open team choices. |
| `docs/ROADMAP.md` | The line-68 M2 status line, plus my claim row, now released. |
| `docs/reviews/README.md` | Latest-status line and one handoff row. |

Running the two README examples also created git-ignored local runs at `runs/m2-mock-correct` and `runs/m2-replay`. Earlier `runs/` contents were not touched.

**Reproducibility caveat:** because these runs now exist, rerunning the README commands unchanged in this checkout exits **2** (output path already exists, by design). Use a fresh `--output` and a matching `--record` path, or have the user remove the two directories. I did not delete them.

**Preserved:**
- `git diff --quiet HEAD` exited 0 over `tests/fixtures/adder4`, `storage.py`, `tools/`, `local_fixtures.py`, `pyproject.toml` and the contract example JSON.
- Application hashes match the approved reviews: `replay.py` `a9afc644`, `controller.py` `d3ad604c`, `cli.py` `7f824c98`, `models.py` `93170ac0`, `generation_storage.py` `4aa84e1b`.
- No commit, push or tag change was made.

## 3. Environment and suite results

macOS (Darwin 27.2.0), Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0 at `/opt/homebrew/bin`. Every command ran from the repository root with `PYTHONDONTWRITEBYTECODE=1`. No live provider, network access, credentials or simulation of model-generated RTL were used.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <new dir>` | **876 passed** |
| `PATH=/usr/bin:/bin` + the same command, with `--basetemp <different new dir>` | **823 passed, 53 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |

Counts are as observed; the plan's historical figure of 287 is not used as a target. Section 8 gives the exact timings of the final post-edit runs.

## 4. Per-criterion evidence

**How to read this section:**
- "Tests" means the criterion's own node IDs, run as a single pytest invocation. The node lists are in Appendix A. Each was run with Icarus ("on") and with `PATH=/usr/bin:/bin` ("off").
- "CLI" refers to the public-CLI runs in Appendix B. They were executed into a fresh directory `$ACC`, and their stored JSON was inspected.
- Every CLI run that wrote a result reported `inspect_run(...).complete == True`, and each recorded `provider_calls=1`, `transport_retries=0` and `repair_attempts=0`.

### AC1: offline one-shot mock path from public task to saved RTL. **Met**

- **Tests:** 26 passed on; 22 passed and 4 skipped off.
- **CLI:**
  - `raw-correct` and `fenced-correct` in verify mode both exit 0 (`pass`, 256 checks).
  - `fenced-correct` in generate-only mode exits 3 (`generation_only`, no `verification/` directory).
  - Every reviewed candidate's `candidate.v` sha256 equals its registry `expected_candidate_sha256`.
  - Mock `usage` is null.
- `test_no_subprocess_or_network_during_generation` covers the absence of credentials, network and SDKs.

### AC2: public/private boundary. **Met**

- **Tests:** 13 passed, on and off. They cover the exact public provider-view allowlist, the absence of a private-configuration channel in the request, the import boundaries of prompts, tasks and mock, and the absence of private material in the public task.
- **CLI sentinel scan:** I searched `public_task.json`, `request.json`, `response.json` and `candidate.v` of all 17 stored mock and replay runs (13 mock, 4 replay). The search terms were the trusted testbench's absolute path, its repository-relative path, its longest source line, `testbench_top` (`tb_adder4`) and `nonce_plusarg` (`checker_nonce`).
  - **Request and public-task artifacts:** no hits.
  - **The only hits:** `checker_nonce` appears in the stored *provider output* (`response.json` and `candidate.v`) of `fenced-policy-violation`. That reviewed adversarial fixture contains `$value$plusargs("checker_nonce=%s", n)` by design, which is exactly what the M1 screen rejects (`candidate_policy_violation`, never compiled). It is not provider input.
- **Spy provider (scratch probe, Appendix B).** I wrapped `MockProvider`, keeping its capabilities, recorded each request, delegated, and ran `controller.run_one_shot` in verify mode.
  - **Result:** exactly one request was received, and the run passed.
  - `provider_view()` keys equal `PROVIDER_VISIBLE_REQUEST_FIELDS`, and its `task` keys equal `TASK_SPEC_PUBLIC_FIELDS`.
  - The full request object has 17 fields: IDs, prompt, task, fingerprint, settings and response limit.
  - None of the AC2 search terms appear in it, and neither does the config's `output_dir` or `mock_case_id`.
  - The repository test `test_provider_view_is_exactly_the_public_allowlist` covers an example request only. This probe covers the real controller path.

### AC3: mock and replay interchangeable through one contract. **Met, with a wording note**

- **Tests:** 25 passed, on and off. The shared contract tests are parametrized over both adapters.
- **CLI:**
  - Replay of the saved `raw-correct` response, generate-only: exit 3, `generation_only`, and `candidate.v` byte-identical to the original.
  - Second hop: exit 3, `replay_record_invalid`.
  - `--model-label other`: exit 3, `replay_fingerprint_mismatch`.
- **Wording note for the reviewer:** "Controller is unchanged when selecting replay" holds for orchestration. There is one `run_one_shot` path and providers are selected by validated configuration. However, trust resolution intentionally branches on the provider kind (`controller.py:122–127, 229`), as M2-P2 requires. No live-provider claim is made.

### AC4: deterministic, bounded, transparent extraction. **Met**

- **Tests:** 31 passed, on and off. They cover empty, malformed, multiple-block and unsupported-language input; byte offsets; CR/CRLF/LF preservation; no rewriting; oversize; provider-stage responses not extracted; and truncation staying truncated through replay.
- **CLI:** `empty` and `multiple-blocks` both exit 1 (`extraction_error`, no candidate RTL, no verification).
- **Limitation:** the closed registry has no reviewed truncated mock case, so truncation is evidenced by unit and replay tests only, not by a CLI run.

### AC5: interface checks without overstating parser coverage. **Met within adopted M2-P3**

- **Tests:** 52 passed, on and off. They cover supported ANSI headers; definite mismatches (wrong top, missing, extra or duplicate ports, direction, range, signedness); unsupported legal forms labeled unsupported; and a valid header with a body that the compiler must judge.
- **CLI:**
  - `wrong-interface` exits 1 (`interface_mismatch`, no verification).
  - `fenced-syntax-error` passes the interface check and reaches M1 `compile_error`, with simulation `not_run`.

### AC6: IDs, lineage and schema links. **Met**

- **Tests:** 6 passed, on and off.
- **CLI:** I ran `raw-correct` twice (`mock-raw-correct`, `mock-repeat`).
  - The run, sample, request and candidate IDs are all distinct.
  - The request fingerprint is equal and the candidate sha256 is equal.
  - `attempt_index` 0 and `parent_candidate_id` null.
  - Generation schema "1" embeds M1 verification schema "3". Mock usage is null.
- Replay invocations also get fresh IDs (AC3 tests and a CLI test).

### AC7: reviewed mocks integrate with real M1 verification. **Met**

- **Tests:** 22 passed on; 18 passed and 4 skipped off.

| Case | Exit | Result |
| --- | --- | --- |
| `raw-correct` | 0 | `pass` (256 checks) |
| `fenced-wrong-behavior` | 1 | `test_mismatch` (256 checks) |
| `fenced-syntax-error` | 1 | `compile_error`, simulation `not_run` |
| `fenced-policy-violation` | 1 | `candidate_policy_violation`, no `verification/` directory |
| `fenced-silent-hang` (`--sim-timeout 0.5`) | 3 | `simulation_timeout` |

- Verification copies of `candidate.v` are byte-identical to the stored candidate.

### AC8: unreviewed or model content gains no trusted execution. **Met**

- **Tests:** 23 passed on; 18 passed and 5 skipped off. They cover:
  - a different response with reviewed bytes;
  - live output that stays model-generated, including when replayed;
  - required reviewed-fixture evidence;
  - changed or tampered fixture bytes;
  - a caller-supplied registry being refused;
  - replayed live output reaching the M1 gate without launching any process, even with real tools;
  - edited and re-hashed mock recordings;
  - a valid registered mock still verifying.
- **CLI:** replay of the saved mock in verify mode exits 3 with `provenance_blocked`, no origin, and no verification.
- **Supplementary evidence:** the 20-probe source review in [M2F_REPLAY_REVIEW_R2.md](M2F_REPLAY_REVIEW_R2.md) (P2a–P2d).
- **Decision-text note:** adopted M2-P2 says a replay preserving a reviewed mock source "may qualify" as team-authored. The implementation is stricter: replayed mock content never gains authority, as stated in the DECISIONS M2-F integration note. `test_replay_of_reviewed_mock_case_may_be_team_authored` checks record *consistency* only, not authority. The code is narrower than the decision allows, so this is not a violation. The team may tighten the wording.

### AC9: failure and cancellation do not look like correctness. **Met**

- **Tests:** 14 passed, on and off.
- **CLI:**
  - `provider-unavailable` exits 3 (`provider_error`, `service_unavailable`, later stages not run).
  - With Icarus removed from `PATH`, the run exits 3 (`missing_tool`, `unknown`).
  - Generate-only exits 3 (`unknown`, never `pass`).
  - Retries are 0 in every run.
- **Signals:** `fenced-silent-hang` was run with `--sim-timeout 60`, and the signal was sent after `sim.vvp` existed.
  - **SIGINT:** exit 130 in 0.01 s.
  - **SIGTERM:** exit 143 in 0.01 s.
  - **Both:** no `result.json`; `inspect_run` incomplete; no leftover processes matching the run path.
  - **Files kept, listed by name:** `manifest.json`, `public_task.json`, and `attempts/000/` `request.json`, `response.json`, `candidate.json`, `candidate.v`.
  - **Partial M1 evidence also kept:** `verification/candidate.v`, compile logs, `sim.vvp`, simulation logs, tool-version logs.
  - **Absent:** `trajectory.json` and `verification.json`.
- **Signal harness caveat:** a first attempt sent SIGINT from a non-interactive bash background job. Such jobs start with SIGINT ignored, so the CLI never saw the signal and ran to its 60 s timeout. That attempt is not evidence. The cited result comes from a Python driver (Appendix B).
- **Not exercised:** SIGHUP.

### AC10: evidence preservation and collision refusal. **Met, with a recorded limitation**

- **Tests:** 12 passed, on and off.
- **CLI:**
  - Rerunning into the existing `mock-raw-correct` exits 2. Its file-tree hash is identical before and after.
  - The manifest records `code_revision` `{revision: 726ceaf…, dirty: true, reason: null}` and 22 `source_sha256` entries, all equal to the current files.
  - `git diff` shows the trusted fixtures and checker unchanged.
- **Limitation:** all M2 code is uncommitted on top of HEAD `726ceaf`. The revision alone does not identify the code; `source_sha256` is what pins it. M2-E N3 (dirty state lost above 8 KiB of `git status` output) did not trigger here but remains open.

### AC11: M1 compatibility and execution restrictions intact. **Met**

- **Tests:** the M1 test files plus two M2 guard nodes ran 289 passed on, and 241 passed with 48 skipped off.
- **M1 files alone:** the eight files run alone gave **287 passed** on, and **239 passed, 48 skipped** off. That matches the plan's approved baseline.
- **Baseline identity:** `git diff --quiet m1-baseline -- <those eight files>` exited 0, so these are the `m1-baseline` test files unchanged.
- The CR, line-continuation, number-prefix, capture-error and cleanup regressions are inside those files.
- **CLI:** the original `verify --task adder4 --rtl tests/fixtures/adder4/candidates/correct.v` exits 0 (`pass`, `team_authored`, 256 checks, schema 3).
- **AST import walk:** none of the 22 modules under `src/verilog_copilot` imports `tests`, `generation_examples`, `conftest` or `pytest`.

### AC12: reviewable handoff and reproducibility. **Implementer part met; independent review pending**

- README now lists the two examples as actually executed (exit 0 and exit 3, complete), their git-ignored artifact locations, the replay boundary notes, and the caveat that a mock demo is not an end-to-end model baseline.
- This handoff lists every command (Appendices A and B).
- Q01, Q02, Q05 and the M2F-R2-N1/N2 choices remain unresolved. No proposal is marked confirmed.
- The independent `M2_REVIEW_R1.md` is outstanding.

## 5. Issues carried forward

| ID | State | Note |
| --- | --- | --- |
| M2F-R3-N1 | **Addressed (claimed)** | Status notes refreshed in README, M2_PLAN, ARCHITECTURE and ROADMAP. |
| M2F-R2-N1, N2 | Unresolved, minor | Now documented as current behavior (ARCHITECTURE §4, README). The team decides whether to change behavior. |
| M2-E N1–N4 | Deferred | N1: unknown `--case` exits 3. N2: an `OSError` on the output directory exits 3. N3: 8 KiB dirty-state cap. N4: Git scope is the package directory. |
| D-5 | Deferred | Replay records store absolute local source paths. |
| TOCTOU | Deferred | Replay path checks happen before the file is opened. |
| FU-M1-1 | Deferred | As tracked in the M2-D R4 review. |
| Stale text outside this claim | Open | The DECISIONS "M2-F integration note" still says the changes "await independent review". The README "Current application" row still reads M1. Neither file portion was claimed. |

## 6. Limitations

- All evidence is offline: mock and replay only, one public task (`adder4`), and no live model. The generated-RTL execution gate remains closed (Q05 unresolved).
- The CLI runs used scratch directories outside the repository. The reviewer should rerun Appendix B into a new directory.
- No mutation testing was done in M2-G.
- SIGHUP and concurrent modification of a replay source were not exercised.

## 7. Next step

A reviewer chosen by the team, independent of this handoff, should:
- rerun the full suite both ways;
- rerun Appendices A and B;
- judge the AC3 wording note and the AC8 decision-text note;
- save `M2_REVIEW_R1.md` with a verdict.

M2 is complete only after that review. My ROADMAP claim is released.

## 8. Final post-edit runs

These were run after the status, index and ROADMAP edits. Later edits touched only this handoff file: the accuracy follow-up for AC2, AC9, AC11 and the caveat. The doc-reading test files were rerun after those edits (see the final row).

| Command | Result |
| --- | --- |
| Full suite with Icarus | **876 passed** in 54.34 s |
| Full suite without Icarus | **823 passed, 53 skipped** in 16.56 s. All 53 skips are labeled missing `iverilog`/`vvp`; none has another reason. |
| Doc-reading tests | `tests/unit/test_rtl_policy.py tests/unit/test_generation_models.py`: **309 passed** in 0.63 s; rerun after the handoff-only accuracy edits: **309 passed** in 0.65 s |

## Appendix A: per-criterion test node sets

Run each line as `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp <new dir> <nodes…>`, once on the normal PATH and once with `PATH=/usr/bin:/bin`. Every file below is under `tests/`.

| AC | Nodes | On | Off |
| --- | --- | --- | --- |
| AC1 | `integration/test_generate_cli.py::test_cli_persists_real_icarus_outcomes` `integration/test_generate_cli.py::test_cli_stops_at_terminal_stage_and_preserves_evidence` `unit/test_providers.py::test_no_subprocess_or_network_during_generation` `unit/test_providers.py::test_mock_is_deterministic_with_fresh_ids` `unit/test_providers.py::test_every_registered_case_returns_its_reviewed_response` `unit/test_rtl_generation.py::test_raw_response_is_the_whole_candidate` `unit/test_rtl_generation.py::test_single_fenced_block` | 26 passed | 22 passed, 4 skipped |
| AC2 | `unit/test_generation_models.py::test_provider_view_is_exactly_the_public_allowlist` `…::test_request_has_no_channel_for_private_configuration` `…::test_task_spec_public_field_allowlist` `unit/test_prompts.py::test_request_carries_no_private_or_config_only_values` `…::test_importing_prompts_does_not_load_the_private_bundle` `…::test_prompts_module_import_boundary` `unit/test_local_tasks.py::test_public_task_contains_no_private_verification_material` `…::test_local_tasks_does_not_import_private_verification_code` `unit/test_providers.py::test_provider_import_boundary` `…::test_importing_the_mock_loads_no_verifier_or_tool_code` | 13 passed | 13 passed |
| AC3 | `unit/test_providers.py::test_offline_adapters_share_one_request_response_contract` `…::test_offline_adapters_share_error_and_budget_contract` `…::test_replay_requires_the_original_request_fingerprint` `…::test_replay_rejects_schema_hash_and_identity_errors_even_if_artifact_hash_matches` `…::test_replay_rejects_duplicate_keys_and_over_limit_records` `…::test_hostile_recordings_are_normalized_errors` `…::test_replay_of_a_replay_is_rejected_in_process_as_single_hop` `…::test_unsupported_setting_is_a_normalized_error` `integration/test_generate_cli.py::test_cli_switches_to_replay_then_refuses_a_second_hop` `…::test_cli_records_replay_errors_as_unknown` `…::test_cli_malformed_recording_is_a_recorded_provider_error` | 25 passed | 25 passed |
| AC4 | `unit/test_rtl_generation.py::` `test_empty` `test_malformed_fences` `test_multiple_blocks_are_never_resolved_by_picking_one` `test_line_endings_are_preserved_byte_for_byte` `test_offsets_are_bytes_not_characters` `test_extraction_never_rewrites_content` `test_provider_stage_responses_are_not_extracted` `test_oversized_candidate_is_too_large` `test_raw_candidate_over_the_candidate_limit_is_too_large` `test_unsupported_fence_language` `test_invalid_encoding`; `unit/test_providers.py::test_truncated_original_stays_truncated`; `unit/test_generation_storage.py::test_non_ascii_and_crlf_response_text_round_trips_exactly` | 31 passed | 31 passed |
| AC5 | `unit/test_rtl_generation.py::` `test_supported_ansi_headers` `test_definite_mismatches` `test_unsupported_legal_forms` `test_signed_ports` `test_wrong_top_name_is_a_mismatch_even_when_the_header_is_unsupported` `test_port_order_difference_is_only_a_diagnostic` `test_interface_ok_does_not_imply_admission_or_correctness` `test_body_contents_do_not_change_a_valid_header` `test_stray_text_and_missing_endmodule_are_left_to_the_compiler` | 52 passed | 52 passed |
| AC6 | `unit/test_generation_models.py::test_identical_bytes_keep_distinct_ids` `unit/test_generation_storage.py::test_attempt_dir_matches_the_examples` `…::test_ids_must_bind_to_this_run` `…::test_stored_bytes_and_records_round_trip` `unit/test_providers.py::test_each_replay_invocation_gets_fresh_ids_but_the_same_bytes` `integration/test_generate_cli.py::test_cli_replay_twice_gives_fresh_ids_and_identical_rtl` | 6 passed | 6 passed |
| AC7 | `integration/test_generate_cli.py::test_cli_persists_real_icarus_outcomes` `…::test_cli_stops_at_terminal_stage_and_preserves_evidence` `unit/test_generation_registry.py::test_expected_outcomes_are_contract_categories` `unit/test_rtl_generation.py::test_registered_cases_match_reviewed_expectations` `unit/test_generation_storage.py::test_verification_record_comes_from_real_m1_verify` | 22 passed | 18 passed, 4 skipped |
| AC8 | `unit/test_controller.py::test_different_response_with_reviewed_bytes_has_no_execution_authority` `unit/test_generation_models.py::test_live_model_output_is_never_team_authored_even_when_replayed` `…::test_team_authored_requires_matching_reviewed_fixture_evidence` `unit/test_generation_registry.py::test_reviewed_evidence_rejects_changed_bytes` `…::test_reviewed_evidence_cannot_be_given_a_caller_registry` `…::test_tampered_same_size_file_is_rejected` `unit/test_providers.py::test_tampered_fixture_is_an_integrity_error_never_an_ok_response` `…::test_replayed_live_fixture_bytes_reach_the_model_origin_gate` `…::test_replayed_live_output_launches_no_process_even_with_real_tools` `…::test_edited_and_rehashed_mock_recording_is_replayed_but_cannot_verify` `integration/test_generate_cli.py::test_verify_mode_rejects_authority_from_user_editable_mock_replay` `…::test_cli_replayed_live_output_reaches_the_gate_without_launching_tools` `…::test_cli_persists_real_icarus_outcomes` | 23 passed | 18 passed, 5 skipped |
| AC9 | `unit/test_controller.py::test_provider_exception_is_saved_with_skipped_stages` `…::test_byte_budget_failures_have_terminal_records` `…::test_interruption_preserves_request_without_terminal_result` `integration/test_generate_cli.py::test_cli_handles_missing_icarus_as_unknown` `…::test_cli_stops_at_terminal_stage_and_preserves_evidence` `unit/test_generation_registry.py::test_cancellation_is_not_converted` `unit/test_generation_storage.py::test_cancellation_propagates_and_cleans_up` `unit/test_providers.py::test_response_over_the_request_limit_returns_no_text` | 14 passed | 14 passed |
| AC10 | `integration/test_generate_cli.py::test_cli_refuses_to_replace_completed_run` `unit/test_generation_storage.py::test_existing_output_is_refused_and_left_unchanged` `…::test_symlinked_artifact_path_is_refused` `…::test_symlinked_attempt_directory_is_refused` `…::test_unsafe_ids_are_refused` `…::test_inspection_detects_tampering_after_completion` `…::test_i1_inspection_requires_complete_evidence` `…::test_manifest_content` `unit/test_controller.py::test_git_revision_clean_dirty_and_unavailable` `…::test_git_snapshot_precedes_run_files` | 12 passed | 12 passed |
| AC11 | Whole files: `unit/test_rtl_policy.py` `unit/test_simulation_policy.py` `unit/test_checker_rule.py` `unit/test_process.py` `unit/test_storage.py` `unit/test_cli.py` `integration/test_icarus_verify.py` `integration/test_cli_end_to_end.py`. Plus `unit/test_rtl_generation.py::test_existing_m1_definitions_are_unchanged` and `…::test_policy_constructs_stay_with_the_m1_screen` | 289 passed | 241 passed, 48 skipped |

`…::` repeats the file named immediately before it. All skips cite missing Icarus.

## Appendix B: public-CLI acceptance runs

`gen` stands for `.venv/bin/python -B -m verilog_copilot generate --task adder4`. `$ACC` is a new, empty scratch directory, and `$REC` is `$ACC/mock-raw-correct/tasks/adder4/samples/*/attempts/000/response.json`. Results are from the final fresh run.

| # | Arguments after `gen` (or full command) | Exit | Stored outcome |
| --- | --- | --- | --- |
| 1 | `--provider mock --case raw-correct --mode verify --output $ACC/mock-raw-correct` | 0 | `none`/`pass`, 256 checks, `team_authored` |
| 2 | `… --case fenced-correct --mode verify` | 0 | `none`/`pass`, 256 checks |
| 3 | `… --case fenced-wrong-behavior --mode verify` | 1 | `test_mismatch`, 256 checks |
| 4 | `… --case fenced-syntax-error --mode verify` | 1 | `compile_error`, simulation `not_run` |
| 5 | `… --case fenced-policy-violation --mode verify` | 1 | `candidate_policy_violation`, no origin, no `verification/` |
| 6 | `… --case fenced-silent-hang --mode verify --sim-timeout 0.5` | 3 | `simulation_timeout`/`unknown` |
| 7 | `… --case fenced-correct --mode generate-only` | 3 | `generation_only`/`unknown`, no `verification/` |
| 8 | `… --case empty --mode verify` | 1 | `extraction_error` |
| 9 | `… --case multiple-blocks --mode verify` | 1 | `extraction_error` |
| 10 | `… --case wrong-interface --mode verify` | 1 | `interface_mismatch` |
| 11 | `… --case provider-unavailable --mode verify` | 3 | `provider_error`, `service_unavailable` |
| 12 | `… --case raw-correct --mode verify --output $ACC/mock-repeat` | 0 | `pass`; the AC6 comparison with run 1 |
| 13 | `--provider replay --record $REC --mode generate-only --output $ACC/replay-go` | 3 | `generation_only`, `offline_replay`, origin none; `candidate.v` identical to run 1 |
| 14 | `--provider replay --record $REC --mode verify --output $ACC/replay-verify` | 3 | `provenance_blocked`, no `verification/` |
| 15 | `--provider replay --record <run 13's response.json> --mode generate-only` | 3 | `provider_error`, `replay_record_invalid` |
| 16 | `--provider replay --record $REC --model-label other --mode generate-only` | 3 | `provider_error`, `replay_fingerprint_mismatch` |
| 17 | `PATH=/usr/bin:/bin .venv/bin/python -B -m verilog_copilot generate --task adder4 --provider mock --case raw-correct --mode verify --output $ACC/mock-no-icarus` | 3 | `missing_tool`/`unknown` |
| 18 | Run 1 again into the existing `$ACC/mock-raw-correct` | 2 | Refused. Tree hash (`find . -type f -print0 \| sort -z \| xargs -0 shasum -a 256 \| shasum -a 256`) unchanged. |
| 19 | `.venv/bin/python -B -m verilog_copilot verify --task adder4 --rtl tests/fixtures/adder4/candidates/correct.v --output $ACC/m1-verify` | 0 | `pass`, `team_authored`, 256 checks, schema 3 |
| 20 | SIGINT driver (below) | 130 | No `result.json`; incomplete; artifacts kept; no leftover process |
| 21 | SIGTERM driver (below) | 143 | Same as row 20 |

A row starting with `…` repeats the arguments of row 1, changing only those shown, and writes to `--output $ACC/mock-<case>`.

**AC2 spy probe.** In Python:
1. Wrap `MockProvider("raw-correct")` in an object whose `capabilities` property returns the inner value and whose `generate(request)` appends `request` before delegating.
2. Call `controller.run_one_shot(task, spy, GenerationConfig("adder4", "mock", "offline-mock", GenerationMode.VERIFY, <new dir>, mock_case_id="raw-correct"), VerificationContext(local_fixtures.get_bundle("adder4"), find_tools()))`.
3. Compare `set(req.provider_view())` with `models.PROVIDER_VISIBLE_REQUEST_FIELDS`, and the view's `task` keys with `models.TASK_SPEC_PUBLIC_FIELDS`.
4. Search `json.dumps(models.to_jsonable(req))` for the AC2 search terms and for the config's `output_dir` and `mock_case_id`.

**AC11 baseline.** Run `tests/unit/test_rtl_policy.py tests/unit/test_simulation_policy.py tests/unit/test_checker_rule.py tests/unit/test_process.py tests/unit/test_storage.py tests/unit/test_cli.py tests/integration/test_icarus_verify.py tests/integration/test_cli_end_to_end.py` alone, both ways. Then run `git diff --quiet m1-baseline --` over the same eight files.

**Signal driver.** Run it from Python, not a bash background job. Start `subprocess.Popen` on:

```
python -B -m verilog_copilot generate --task adder4 --provider mock --case fenced-silent-hang --mode verify --sim-timeout 60 --output <dir>
```

Then:
1. Poll until `<dir>/**/sim.vvp` exists, and wait a further 0.5 s.
2. Call `send_signal(SIGINT or SIGTERM)` and `communicate(timeout=30)`.
3. Run `pgrep -f <dir>`, which should find nothing.
4. Check that `result.json` is absent and that `inspect_run(<dir>).complete` is false.

**Inspection checks applied to every stored run:**
- `result.json`: category, verdict, `provider_calls`, `transport_retries`, `repair_attempts`, `verification.checker.checks` and `verification.simulation.status`.
- `candidate.json`: origin, IDs, `attempt_index`, parent ID and sha256.
- `response.json`: `provider_kind`, `error.code` and `usage`.
- `candidate.v`: sha256 compared with the registry's expected candidate hash.
- The presence of `verification/`, and `inspect_run(run).complete`.
- The AC2 search terms and the AC10 manifest fields, as described in section 4.

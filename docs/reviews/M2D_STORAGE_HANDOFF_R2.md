# M2-D Implementation Handoff — Corrections for Review R1

Date: **November 22, 2026**<br>
Milestone slice: **M2-D — generation artifact storage**<br>
Addresses: [M2D_STORAGE_REVIEW_R1.md](M2D_STORAGE_REVIEW_R1.md) (CHANGES REQUIRED), findings **M2D-R1-I1 to I5**<br>
Earlier handoff: [M2D_STORAGE_HANDOFF_R1.md](M2D_STORAGE_HANDOFF_R1.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. Every status below is an implementation claim until independently verified.**

Starting point: the reviewed sources matched R1 exactly. `generation_storage.py` was `de9b3417…` and its test module `8ae26d7b…`.

The manifest section is AST-identical to the reviewed version: `_package_source_hashes`, `check_code_revision`, `build_manifest`, `attempt_dir`, the constants and the error class.

Unchanged:
- `storage.py` and every M1 module;
- `models.py` (`0f43494f…`) and `rtl.py` (`8bfeca36…`), both still equal to the M2-C R2 approved hashes;
- config, the registry and fixtures, providers, prompts, and the approved contract examples.

Model-generated RTL execution remains blocked. **M2 is not complete.** No commit, push or tag change.

## 1. Finding-by-finding status

| Finding | Claimed status | Change in `generation_storage.py` | Regression tests (new) |
| --- | --- | --- | --- |
| **I1**: completion trusted an incomplete list and cached hashes | **Claimed fixed** | `write_result` now requires `result.artifacts` to reference **exactly** the files this run wrote: no omitted stored evidence, no duplicate paths, and names and hashes equal to what was stored. Those must be **exactly the files on disk**: a foreign file, or a missing file, is refused. Every file is **re-hashed from disk** just before publication, and one changed since it was written is refused. `write_verification` also hashes every file M1 left in the verification directory as `verification-evidence`, so that evidence must be referenced and unchanged too. `inspect_run` requires the minimum layout (manifest, public task, request, response and trajectory; `candidate.json` when the result names a candidate; the `verification_ref` when present). It also requires that every file present is referenced, and that every reference hashes correctly. | `test_i1_result_must_reference_every_stored_file` (the exact manifest-only reproduction, plus duplicates), `test_i1_changed_file_on_disk_is_refused_at_result_time` (the exact `candidate.v` reproduction), `test_i1_missing_and_foreign_files_are_refused_at_result_time`, `test_i1_inspection_requires_complete_evidence[trajectory, public_task, request]` (the exact deleted-trajectory reproduction), `test_i1_inspection_flags_unreferenced_files`, `test_i1_forged_result_omitting_required_evidence_is_incomplete`, `test_i1_m1_verification_evidence_is_hashed_and_required`. The test helper now passes complete runtime references (`run.written`). |
| **I2**: inspection followed a symlinked `result.json` | **Claimed fixed** | `inspect_run` refuses a symlinked `result.json` **before reading**, and flags any symlink in the run. It reads `result.json` with a **hard bound**: at most `MAX_INSPECT_JSON_BYTES + 1` bytes from one open handle, so the limit holds even if the file grows after any check. Read and hash `OSError`s now give an incomplete inspection with a diagnostic instead of raising. Out-of-root references are still rejected. | `test_i2_symlinked_result_is_not_complete` (the exact copy-and-symlink reproduction), `test_i2_result_read_is_hard_bounded`, `test_i2_read_and_hash_errors_make_the_run_incomplete` |
| **I3**: the trajectory could be finalized before its candidate | **Claimed fixed** | `write_trajectory` **seals** the attempt. When the provider stage succeeded, judged by `classify_response` against the stored request's budget, the candidate must be stored first. If a verification directory was created, its record must be stored first. After sealing, no candidate or verification can be added. A candidate is refused outright when the provider stage did not succeed. The provider-error path, with no candidate, still seals and completes. | `test_i3_trajectory_cannot_be_sealed_before_the_candidate` (the exact reproduction: refused, then accepted after the candidate, with matching IDs), `test_i3_sealed_attempt_accepts_no_more_records`, `test_i3_seal_alone_blocks_late_verification`, `test_i3_provider_error_path_still_seals_without_a_candidate` |
| **I4**: the manifest could disagree with the effective request | **Claimed fixed** | `write_manifest` requires a `build_manifest()`-shaped document (the exact key set) for this run and task, and keeps the stored content for binding. `write_public_task` must match the manifest's task ID, revision **and content hash**, so two versions sharing a task ID are refused. `write_request` must match the stored task content, prompt version and hash, request fingerprint, model label, settings and **response budget**. `write_response` must match the manifest's provider adapter and kind. Git collection stays in M2-E. | `test_i4_request_must_match_the_manifest` (the exact 512-byte reproduction, plus prompt drift), `test_i4_public_task_content_must_match_the_manifest`, `test_i4_response_adapter_must_match_the_manifest`, `test_i4_manifest_must_be_a_build_manifest_document` |
| **I5**: a fallible read followed the commit point | **Claimed fixed** | `_publish` computes the SHA-256 **from the serialized bytes before publication**. JSON uses the same format as `storage.write_json_exclusive`, with NaN refused. Nothing is read after the atomic link. The link is the explicit **completion point**. A temp-file cleanup failure after a successful link doesn't undo or deny the publication: it is recorded in `GenerationRun.warnings`, and `inspect_run` still reports the leftover file. Before the link, every failure, including `KeyboardInterrupt`, removes the temp file and re-raises (this also replaced a `return` inside `finally`, which Python warns can swallow exceptions). | `test_i5_digest_comes_from_bytes_and_no_read_follows_publication` (the exact post-publication read-fault reproduction), `test_i5_rehash_failure_before_publication_leaves_the_run_incomplete`, `test_i5_cleanup_failure_after_publication_is_a_warning` |
| FU-M1-1 | Deferred; unchanged | — | — |

**API changes, all additive or clarifying:**
- `write_verification` now returns a list (M1 evidence references followed by the `verification.json` reference) instead of one reference.
- New `trajectory_path()` helper.
- New `GenerationRun.warnings`.

## 2. Sensitivity on the exact reviewed source

The reviewed `generation_storage.py` (`de9b3417…`) was swapped into a scratch copy, and the 21 new I1–I5 tests run against it: **21 failed.** Classified by traceback, honestly:

| Kind | Count | Tests |
| --- | --- | --- |
| **Behavioral defect** reproduced (did not raise, reported complete, or raised after publication) | **15** | All of I4 (4) and I5 (3); `i1_result_must_reference_every_stored_file`, `i1_changed_file_on_disk...`, `i1_missing_and_foreign_files...`, `i1_inspection_flags_unreferenced_files`; `i2_symlinked_result...`, `i2_read_and_hash_errors...` (the exception escaped); `i3_trajectory_cannot_be_sealed_before_the_candidate`, `i3_sealed_attempt_accepts_no_more_records` |
| **Mechanism only** | 1 | `i2_result_read_is_hard_bounded`. The old code also reported an oversized `result.json` as incomplete (via `stat`); the test fails on the message. What's new is the hard read bound, which holds when the file grows after `stat`. |
| **API only** (the new helper or return type doesn't exist in the old code) | 5 | `i1_inspection_requires_complete_evidence[3]` and `i3_provider_error_path...` (`trajectory_path`); `i1_m1_verification_evidence...` (list return) |

The three tests added after the mutation round (`i1_forged_result...`, `i3_seal_alone...` and the tightened symlink assertion) were not in that 21-test old-source run.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py` | **79 passed** (was 56; 23 new) |
| The I1–I5 tests against the reviewed source (scratch) | **21 failed**; see §2 |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/pt-with` | **799 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **751 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. |

The four approved example scenarios still store completely, now with complete runtime references; one of them uses a real `verify(..., MODEL_GENERATED)` call.

### Mutation checks

These ran on scratch copies and are not part of the suite.

| Mutation | Tests failed |
| --- | --- |
| A: omitted references allowed | 2 |
| B: no disk re-hash | 3 |
| C: foreign files allowed | 1 |
| D: `result.json` symlink not refused | **survived at first (the general symlink scan still made the run incomplete); caught (1) after pinning the early refusal** |
| E: no required-evidence set | **survived at first; caught (1) by the new forged-result test** |
| F: trajectory sealed before the candidate | 1 |
| G: seal not enforced | **survived at first (the "once" errors masked it); caught (1) by the new seal-only test** |
| H: response budget not bound | 1 |
| I: task content hash not bound | 1 |
| J: hash computed after publication | 1 |
| K: unbounded read | 1 |

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/generation_storage.py` | I1 to I5 (§1). The manifest section is unchanged. |
| `tests/unit/test_generation_storage.py` | The helpers pass complete references, and 23 regression tests were added. |
| `docs/reviews/M2D_STORAGE_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

## 5. Remaining limitations

- **Containment is not race-proof.** The checks run before each write and before completion; concurrent malicious replacement of directories was not tested (R1 agrees this is outside the slice).
- **Leftover temp files block completion.** A temp-file cleanup failure *after* publishing `result.json` leaves a run that `inspect_run` reports as incomplete, even though `write_result` returned. This is intended and visible, never silent.
- **Approved examples stay illustrative.** The R4 example results list only attempt-level references; complete references are a runtime requirement.
- **Deferred:** FU-M1-1.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent re-review**, as `M2D_STORAGE_REVIEW_R2.md`.
2. **After approval, M2-E (controller and CLI).** Collect the full Git revision and dirty state through the bounded runner before creating artifacts, or record a reason with source hashes when they're unavailable. Record every reached stage through `GenerationRun`, including normalized provider failures, and preserve partial evidence. Keep model-generated verification blocked (Q05).
3. **Then M2-F (replay).**

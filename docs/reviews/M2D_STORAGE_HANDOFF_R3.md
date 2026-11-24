# M2-D Implementation Handoff — Corrections for Review R2

Date: **November 22, 2026**<br>
Milestone slice: **M2-D — generation artifact storage**<br>
Addresses: [M2D_STORAGE_REVIEW_R2.md](M2D_STORAGE_REVIEW_R2.md) (CHANGES REQUIRED): the **I1 follow-up** (inspection misses RTL required by the candidate record) and the **I4 follow-up** (the final result can contradict the manifest's run mode)<br>
Earlier handoffs: [R1](M2D_STORAGE_HANDOFF_R1.md), [R2](M2D_STORAGE_HANDOFF_R2.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. Every status below is an implementation claim until independently verified.**

Starting point: the reviewed sources matched R2 §"Independently executed checks". `generation_storage.py` was `a9fedaf2…` and its tests `66f5683b…`.

Only two things changed:
- one check in `write_result`;
- one new inspection helper, `_candidate_problems`, with its single call site in `inspect_run`.

Unchanged: everything else in storage, `models.py` (`0f43494f…`) and `rtl.py` (`8bfeca36…`) at their M2-C approved hashes, `storage.py`, M1, the fixtures and the contract examples.

The `write_verification` list return and `run.written`, both noted by R2 for M2-E, are unchanged. **M2 is not complete.** No commit, push or tag change.

## 1. Finding status

| Finding | Claimed status | Change | Regression tests (new) |
| --- | --- | --- | --- |
| **I1 follow-up**: `inspect_run` reported complete after `candidate.v` and its result reference were removed | **Claimed fixed** | When the result names a candidate, `inspect_run` calls `_candidate_problems`. It reads the contained `candidate.json` (no symlink; at most `MAX_INSPECT_JSON_BYTES + 1` bytes; strict JSON) and checks only what completion needs:<br>• the record describes the result's `candidate_id`;<br>• a **successful** extraction names the fixed `attempts/000/candidate.v`, which `result.json` must reference with a sha256 equal to the record's `candidate_sha256` (the existing check already requires the on-disk file to match its reference);<br>• a **failed** extraction must not name or reference candidate RTL, and completes with metadata alone.<br>It is not a record parser; strict reconstruction remains replay's job (M2-F). | `test_r2_i1_extracted_rtl_must_be_present_and_referenced` (R2's exact reproduction: file and reference removed, `candidate.json` unchanged), `test_r2_i1_referenced_rtl_hash_must_match_the_candidate_record` (a different `candidate.v` with an internally consistent forged reference hash), `test_r2_i1_candidate_json_must_describe_the_result_candidate`. Controls: `test_r2_i1_failed_extraction_completes_with_metadata_only`, `test_r2_i1_controls_still_complete` (all four approved scenarios, including provider error with no candidate). |
| **I4 follow-up**: a `verify` manifest could be finalized with a `generate_only` result | **Claimed fixed** | `write_result` refuses unless `result.mode` equals the stored manifest `mode`, before publication. | `test_r2_i4_result_mode_must_match_the_manifest` (R2's exact reproduction): refused, with no `result.json` and the run incomplete. The valid generate-only and verify scenarios, including provider-error and model-blocked, still complete in `test_r2_i1_controls_still_complete` and the existing layout tests. |

## 2. Evidence

**Sensitivity on the reviewed source.** The reviewed `generation_storage.py` (`a9fedaf2…`) was swapped into a scratch copy, and the six new `r2_` tests run against it: **4 failed, 2 passed**.
- **The 4 failures are all behavioral:** the three I1 cases reported complete, and the I4 case did not raise.
- **The 2 passes are the two controls**, which should pass on both versions.

**Mutation checks** (scratch copies, not part of the suite):

| Mutation | `r2_` tests failed |
| --- | --- |
| A: no mode check | 1 |
| B: no candidate-RTL check | 3 |
| C: no comparison of the RTL reference hash with the record | 1 |
| D: no `candidate_id` binding | 1 |

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py` | **85 passed** (was 79; 6 new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/pt-with` | **805 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **757 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. |

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/generation_storage.py` | The mode check in `write_result`; `_candidate_problems` and its call in `inspect_run`. |
| `tests/unit/test_generation_storage.py` | 6 new tests (§1), plus a `GenerationStage` import. |
| `docs/reviews/M2D_STORAGE_HANDOFF_R3.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

## 5. Remaining limitations

Unchanged from R2 handoff §5:
- containment is not race-proof against concurrent replacement;
- a temp-file cleanup failure after publication leaves a run that inspection reports as incomplete, visibly;
- the approved examples stay illustrative;
- FU-M1-1 is deferred.

Also new: `inspect_run` checks only the candidate fields needed for completeness. It is not a validator of `candidate.json` contents.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent re-review**, as `M2D_STORAGE_REVIEW_R3.md`.
2. **After approval, M2-E (controller and CLI).** Collect the Git revision and dirty state before creating run artifacts, record every stage and failed attempt through `GenerationRun`, take the `verification.json` reference from the list returned by `write_verification`, and finalize with `run.written`.
3. **Then M2-F (replay).**

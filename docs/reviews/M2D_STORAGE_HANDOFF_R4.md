# M2-D Implementation Handoff — Inspection Corrections for Review R3

Date: **November 22, 2026**<br>
Milestone slice: **M2-D — generation artifact storage** (inspection only)<br>
Addresses: [M2D_STORAGE_REVIEW_R3.md](M2D_STORAGE_REVIEW_R3.md) (CHANGES REQUIRED for inspection): **M2D-R3-I1** (out-of-run candidate read through a symlinked parent) and **M2D-R3-I2** (a non-string artifact path raised `TypeError`)<br>
Earlier handoffs: [R1](M2D_STORAGE_HANDOFF_R1.md), [R2](M2D_STORAGE_HANDOFF_R2.md), [R3](M2D_STORAGE_HANDOFF_R3.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. Every status below is an implementation claim until independently verified.**

Starting point: the reviewed sources matched R3. `generation_storage.py` was `ffc7aec5…` and its tests `28983056…`.

Changed: **`inspect_run` and `_candidate_problems` only**, plus the new helper `_contained_file`. By AST comparison against the reviewed source, **every writer definition is unchanged**: `GenerationRun` and all its methods, `build_manifest`, `check_code_revision` and the publication helpers. The writer contract R3 cleared for M2-E is therefore untouched.

Also unchanged: `models.py`, `rtl.py`, `storage.py`, M1, the fixtures and the contract examples. **M2 is not complete.** No commit, push or tag change.

## 1. Finding status

| Finding | Claimed status | Change | Regression tests (new) |
| --- | --- | --- | --- |
| **M2D-R3-I1**: `_candidate_problems` could attempt to read `candidate.json` through a symlinked parent outside the run | **Claimed fixed** | New `_contained_file(root, base, rel)`. It returns a path only if `rel` is a safe relative reference, **no component** (parents included) is a symlink, the resolved path is inside the run, and it is a regular file. All of this is checked **before anything is opened**. Both the candidate read and every artifact hash go through it. | `test_r3_i1_no_candidate_read_through_a_symlinked_parent`: R3's exact sibling-directory reproduction, with a read spy. Only `result.json` is read, and the run is incomplete. `test_r3_i1_parent_symlink_inside_the_run_is_still_refused`: a parent symlink whose target stays inside the run, which a resolved-path check alone would accept. `test_r3_i1_no_artifact_hash_through_a_symlinked_parent`: a hash spy. |
| **M2D-R3-I2**: an artifact `path` given as a JSON array or object raised `TypeError` | **Claimed fixed** | `inspect_run` validates **every** artifact reference with `is_safe_relative_ref` **before** indexing or opening anything, building one dict of validated references (duplicates are reported). The required-evidence check, the unreferenced-file check, `_candidate_problems` and file verification all reuse that dict. A malformed reference gives a bounded diagnostic ("unsafe or malformed artifact reference …") and an incomplete run. A malformed `verification_ref` is reported too. | `test_r3_i2_malformed_artifact_paths_are_reported_not_raised[list, dict, int, None, ../escape.json, /abs.json]` in a run that names a candidate (R3's exact array reproduction, plus an object), and `test_r3_i2_malformed_verification_ref_is_reported_not_raised`. Control: `test_r3_controls_still_complete` (all four approved scenarios, including the normal candidate and the provider error). The failed-extraction control from R3 still passes. |

## 2. Evidence

**Sensitivity on the reviewed source.** The reviewed `generation_storage.py` (`ffc7aec5…`) was swapped into a scratch copy, and the ten `r3_` tests that existed at that point were run: **7 failed, 3 passed.** Classified honestly:
- **3 behavioral.** The candidate read through the symlinked parent happened. The `list` and `dict` paths raised `TypeError`.
- **4 message only** (`int`, `None`, `../escape.json`, `/abs.json`). The old code already reported these as "unsafe artifact reference" and incomplete; the tests fail only on the new message text.
- **3 passed on both versions:** the artifact-hash guard (the old loop already checked resolved containment), the malformed-`verification_ref` guard, and the controls.

The in-run parent-symlink test was added after this run (below).

**Mutation checks** (scratch copies, not part of the suite):

| Mutation | `r3_` tests failed |
| --- | --- |
| A: no per-component symlink check | **survived at first**: the final resolved-path check still caught the out-of-run sibling. Caught (1) after adding the in-run parent-symlink test. |
| B: candidate read uses the raw path | 1 |
| C: no reference validation before indexing | 6 |

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py` | **96 passed** (was 85; 11 new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/pt-with` | **816 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **768 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. |
| AST audit against the reviewed source | Changed: `_candidate_problems`, `inspect_run`. Added: `_contained_file`. Every other definition, the writer included, is identical. |

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/generation_storage.py` | Inspection only (§1). |
| `tests/unit/test_generation_storage.py` | 11 new tests. |
| `docs/reviews/M2D_STORAGE_HANDOFF_R4.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

## 5. Remaining limitations

Unchanged:
- **Not race-proof:** the inspection checks happen before each open. Concurrent replacement of a path component between the check and the open was not tested, and is outside the slice per R1 and R3.
- **Completeness, not validation:** inspection checks only what completeness needs; strict record reconstruction is M2-F's job.
- **Deferred:** FU-M1-1.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent re-review of inspection**, as `M2D_STORAGE_REVIEW_R4.md`, before relying on `inspect_run` for existing runs.
2. **M2-E (controller and CLI)**, under its own file claim, using the unchanged reviewed writer contract. Collect the Git revision and dirty state before creating run files, record every stage and failed attempt through `GenerationRun`, take the `verification.json` reference from `write_verification`'s returned list, and finalize with `run.written`.
3. **Then M2-F (replay).**

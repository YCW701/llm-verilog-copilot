# M2-D Implementation Handoff — Generation Artifact Storage (Round 1)

Date: **November 22, 2026**<br>
Milestone slice: **M2-D — generation artifact storage** ([M2_PLAN §9](../milestones/M2_PLAN.md#9-artifacts-and-metadata), §6 `generation_storage.py`)<br>
Builds on: [M2C_EXTRACTION_REVIEW_R2.md](M2C_EXTRACTION_REVIEW_R2.md) §6 item 1, and the adopted generation schema "1" ([DECISIONS §7](../DECISIONS.md#7-m2-a-generation-contract-choices-adopted-november-16-2026))<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. This is not an independent review or approval.**

**M2 is not complete.**
- No controller, `generate` CLI or replay adapter exists.
- Storage is a component: nothing yet calls it from a real generation run.
- Model-generated RTL execution remains blocked.
- No commit, push or tag change; no dependency installed.
- `storage.py` (M1) is unchanged.

## 1. What was implemented: `src/verilog_copilot/generation_storage.py` (new)

| API | Behavior |
| --- | --- |
| `GenerationRun.create(output_dir, *, run_id, task_id, sample_id)` | Validates the IDs as safe path segments, then creates the run with M1's `create_run_dir`, which refuses an existing path (`OutputExistsError`). It also creates the attempt directory `tasks/<task>/samples/<sample>/attempts/000` (`attempt_dir()`, identical to the approved examples' layout). |
| `write_manifest`, `write_public_task`, `write_request`, `write_response`, `write_candidate`, `create_verification_dir`, `write_verification`, `write_trajectory`, `write_result` | **Write-once, in order.** Each runs its record's `check_*` validator and **binds IDs** to what is already stored: the request to the run, task and sample; the response to the request; the candidate to the request, response and trajectory. Each publishes **exclusively and atomically** (M1's `write_json_exclusive`, plus a byte equivalent built the same way: temp file, fsync, `os.link`, temp removed in `finally`). The resolved target must stay inside the run root and not be a symlink. Each returns a run-relative `ArtifactRef` carrying the file's SHA-256. |
| `write_candidate(candidate, bytes)` | Always writes `candidate.json`. It writes `candidate.v` only for a successful extraction, and only if the bytes' SHA-256 and size equal the record and `candidate_ref` is the layout path. A failed extraction must pass `None` and gets no RTL file. |
| `create_verification_dir()` | Only after `candidate.v` is stored. Creates `attempts/000/verification/` **new and empty** (`create_run_dir`) for public M1 `verify()`; storage writes nothing into it before verification returns. Generate-only and early-stopping runs have no verification directory at all. |
| `write_verification(result)` | Requires an M1 `VerificationResult` with `schema_version == "3"`, the same task, and `candidate_source.sha256` equal to the stored candidate's hash. Writes `verification.json` beside M1's own files without touching them. |
| `write_trajectory()` | `trajectory.json`: one initial attempt, `parent_candidate_id: null`, `repair_attempts: 0`, built only from the stored records (§4). |
| `write_result(result)` | Written **last**. Refused unless all of the following hold:<br>• the manifest, public task, request, response and trajectory are stored;<br>• `check_request`, `check_response`, `check_candidate_consistency` (when a candidate exists), `check_one_shot_result` and `check_attempt_links` all pass;<br>• candidate presence matches the stored candidate;<br>• the attached M1 record equals the stored one, at the stored `verification_ref`;<br>• the result references `manifest.json` (the plan's "manifest hash" link), and every `ArtifactRef` names a file this run stored, with the same name and SHA-256. |
| `build_manifest(config, task, request, capabilities, code_revision)` | Assembles the §9 manifest: schema and layout versions; package, Python and platform; the **caller-supplied** code revision; package source SHA-256s; task ID, revision and hash; prompt version and hash; request fingerprint; provider (adapter, kind, provenance policy, mock case or replay source); model label, mode, settings and limits; the fixed policy (1 call, 0 retries, 0 repairs, 1 sample, 0 live inference calls for offline adapters). Inconsistent inputs are refused. |
| `check_code_revision(record)` | Exactly `{revision, dirty, reason}`. `revision` is a full lowercase 40- or 64-hex Git object ID or `None`, and `reason` is required when it's `None`. Short IDs such as `7b4fbbe` are rejected, and nothing defaults to the baseline. |
| `inspect_run(root) -> RunInspection` | Reports state, **never a verdict**: `complete`, the files present, and any problems. It treats `result.json` as untrusted: bounded read (8 MiB), strict JSON (NaN rejected), schema check, safe and contained references, and a SHA-256 for every referenced artifact. Stray `.tmp` files are reported. It constructs no records. |

**Errors.** Refused or out-of-order records raise `GenerationStorageError`. Filesystem `OSError`s are wrapped in it with `__cause__` kept, and `OutputExistsError` is re-raised unwrapped. `KeyboardInterrupt` propagates, with temporary files cleaned up. A failed write leaves earlier artifacts intact and **no `result.json`**, so the run is detectably incomplete. That is what "recoverable" means here: preserved and detectable evidence, with no automatic resume.

## 2. Boundaries

- **No process execution in storage** (M2_PLAN §6: "no ... shell invocation"). The module imports no `subprocess`, `socket`, `tools.*`, `providers`, `benchmarks` or `rtl`; an AST test checks this. A runtime spy replaces `subprocess.Popen` and `subprocess.run` with failing functions while a whole run is stored.
- **Revision collection** (the Git revision and dirty state through the bounded runner) is therefore **deferred to M2-E**, which supplies the `code_revision` record. This is a deliberate split of plan §9 between storage (shape and recording) and the controller (collection).
- **No verdict selection, origin decision or verifier or provider call.** The single `verify()` call in the tests is the test's own, made with `MODEL_GENERATED`, so the M1 gate stops it before any tool runs.
- **Same consistency-not-authority rule.** Passing the storage checks grants no execution trust.

## 3. Evidence against the approved examples

`test_scenarios_store_completely_in_the_approved_layout` stores **all four approved example scenarios** through the public API. For each, the returned `(name, path)` attempt references equal the example's `artifacts`, the `verification_ref` equals the example's, and `inspect_run` reports the run complete.

Scenario 4 (replayed model output) uses a **real** public `verify(..., origin=MODEL_GENERATED)` into the storage-created verification directory. That directory is empty when handed over, M1 writes nothing (the gate), and afterwards it holds only `verification.json`.

## 4. Deviations and new contract surface (for the reviewer to rule on)

| Item | Choice | Note |
| --- | --- | --- |
| `trajectory.json` shape | `generation_schema_version`, `trajectory_id`, `run_id`, `task_id`, `sample_id`, `attempts` (one entry: `attempt_index` 0, `request_id`, `response_id`, `candidate_id` or null, `parent_candidate_id` null), `repair_attempts` 0 | This is a **new document shape outside `models.py`**, pinned in `TRAJECTORY_KEYS` and `test_trajectory_document_shape`. M3 repair will need it extended under a recorded change. |
| Artifact names | `manifest`, `public-task`, `request`, `response`, `candidate` (used for **both** `candidate.json` and `candidate.v`), `verification`, `trajectory`, `result` | This matches the approved examples, whose builder names both candidate files `candidate`. The **path** is the unique key, and the checks use it. |
| The manifest reference | Required in `result.artifacts` | The approved R4 example results predate storage and don't include it. They were **not** regenerated (outside this claim); the layout test adds the manifest reference on top of the example's references. |
| Git revision collection | Deferred to M2-E | See §2. |
| `live_inference_calls` | `0` for offline adapters, `None` for a live kind | No live adapter exists. |

## 5. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_storage.py` | **56 passed** (all new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-with` | **776 passed**, 0 skipped, exit 0 (720 before plus 56 new) |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **728 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. |
| SHA-256 snapshot, taken before editing, of the shared docs, `storage.py`, `models.py`, `config.py`, `rtl.py`, `prompts.py`, the mock and the registry | All unchanged. Only the claimed ROADMAP and index rows were edited. |

**What the 56 tests cover:**
- all four scenarios stored completely, and the layout identity with the examples;
- byte-exact `candidate.v`, and non-ASCII plus CRLF response text round-tripping exactly;
- a real M1 record;
- the trajectory shape;
- the manifest content and the code-revision shapes (10 cases);
- inconsistent manifest inputs;
- an existing output directory refused and left unchanged; unsafe IDs;
- out-of-order and duplicate writes; ID binding; invalid records;
- candidate bytes (a changed byte, an extra byte, CRLF); failed-extraction candidates; the layout path;
- the M1 record's schema, task and bytes;
- generate-only runs without a verification directory;
- six inconsistent-result refusals that leave the run incomplete, then a valid result accepted;
- result-to-candidate link checks;
- injected `os.link` and `os.fsync` failures (earlier artifacts kept, no `.tmp` left, incomplete); a `mkstemp` failure; cancellation;
- symlink escapes at the file level and at the attempt-directory level;
- inspection after tampering, and of untrusted or malformed `result.json` (NaN, garbage, wrong schema, traversal, missing file);
- the import boundary and the no-process spy.

### Mutation checks

These ran on scratch copies and are not part of the suite. Each mutation was caught by at least one test.

| Mutation | Tests failed |
| --- | --- |
| A: no candidate byte hash check | 1 |
| B: no `check_attempt_links` at result time | 1 |
| C: no artifact hash check | 1 |
| D: no manifest reference required | 1 |
| E: no symlink or containment check | 2 |
| F: no ordering check for the response | 1 |
| G: verification bytes not checked | 1 |
| H: inspection skips hashes | 1 |
| I: request IDs not bound to the run | 1 |
| J: an unknown revision accepted without a reason | 1 |

## 6. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/generation_storage.py` | New. |
| `tests/unit/test_generation_storage.py` | New, 56 tests. |
| `docs/reviews/M2D_STORAGE_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This slice's ledger row only. |

### Status text this slice made outdated (for the documents' owner; not edited here)

| File:line | Outdated statement |
| --- | --- |
| `README.md:64` | "Generation storage, controller and replay remain planned." |
| `docs/contracts/generation_v1/README.md:9` | "The storage coordinator, controller, `generate` CLI and replay adapter do not exist." |
| `docs/ARCHITECTURE.md:11` | "... generation storage, controller, generation CLI and replay remain unimplemented." |
| `docs/milestones/M2_PLAN.md:17` | The same sentence as ARCHITECTURE. |

## 7. Acceptance status and limitations

| Criterion | Status after this slice |
| --- | --- |
| M2-AC10: artifacts preserve evidence and refuse collision | **Component evidence only:** collision refusal leaves the existing output unchanged; candidate and copy hashes; containment and symlink refusal; incomplete runs detectable. Recording the current revision, dirty state and source hashes needs M2-E to collect the revision. The end-to-end checks need the controller and CLI. |
| M2-AC6: IDs, lineage and schema links | **Component support:** stored references resolve with hashes; IDs are bound across records; one attempt with parent null; M1 schema "3" inside generation schema "1". |
| M2-AC1–AC5, AC7–AC9, AC11, AC12 | Not met by this slice. |

Other limitations:
- **Not race-proof:** the containment checks run before each write. Concurrent malicious replacement of directories between the check and the write was not tested.
- **One attempt per run:** storage holds one attempt (`000`) per run, matching M2's one-shot policy. M3 repair will need more attempts and a trajectory extension.
- **Not a parser:** `inspect_run` checks references and hashes. It does not parse or validate record contents; strict loading is M2-F's job.
- **Manifest provenance:** the manifest stores `replay_source` as the configured path string; its containment is M2-F's job.
- **Deferred:** FU-M1-1.

## 8. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent review**, as `M2D_STORAGE_REVIEW_R1.md`.
2. **M2-E controller and CLI.** It collects the code revision through the bounded runner, runs the provider, extraction, interface, admission, independent origin derivation from the registry and public `verify()`, and records every stage through `GenerationRun`, including failed attempts.
3. **Then M2-F replay.**

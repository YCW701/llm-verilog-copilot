# M3-D Implementation Handoff R1: Repair Trajectory Storage, Limits and Inspection

**Date:** November 23, 2026
**Milestone and slice:** M3, slice M3-D (trajectory storage and limits), from [M3_PLAN §4, §6 and §7](../milestones/M3_PLAN.md)
**Implementer:** Claude Code
**Builds on:**
- the approved M3-A ([review R2](M3A_CONTRACTS_REVIEW_R2.md)), M3-B ([review R2](M3B_FEEDBACK_REVIEW_R2.md)) and M3-C ([review R1](M3C_SEQUENCES_REVIEW_R1.md)) slices;
- **M3A-R2-N1**, which this slice addresses: validate nested records before accepting persisted input.

**Status:** Implemented and tested. This is implementer evidence, not an independent review.
- M3-E has not started.
- The DECISIONS §9 proposals remain proposed.
- M3C-R1-N2 (optional `check_sequence` type hardening) was deliberately not included. It needs its own small claim.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | New. `RepairRun` writer, `build_repair_manifest`, the artifact-budget accounting, a strict typed loader and `inspect_repair_run`. |
| `tests/unit/test_repair_storage.py` | New. 63 test cases, 4 of them with real Icarus. |
| `docs/reviews/M3D_STORAGE_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3 status line. |
| `docs/ROADMAP.md` | My claim row only, now released. |

No other file was touched. The approved modules keep these hashes:

| File | SHA-256 prefix |
| --- | --- |
| `generation_storage.py` | `693bca88` |
| `repair_models.py` | `32b7427e` |
| `feedback.py` | `8837d918` |
| `repair_prompts.py` | `a22dea6a` |
| `repair_mock.py` | `9719fe1a` |
| `repair_sequences.py` | `3a40f08c` |
| `models.py` | `b3720363` |

`git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

`repair_storage` imports the approved M2 publication primitives `_write_bytes_exclusive`, `_json_bytes`, `_package_source_hashes` and `check_code_revision` from `generation_storage`. Some of these are private there. A test pins that module's hash so any change becomes visible. It also imports `repair_models._candidate_stage_problems`, which is private, to bind stage states when an attempt is closed.

## 2. Design

### Writer (`RepairRun`)

The layout follows M3_PLAN §6:
- run root: `manifest.json` and `public_task.json`;
- per attempt, `attempts/00k/`: `request.json`, plus `feedback.json` for repairs, then `response.json`, `candidate.json`, `candidate.v` and `verification/`;
- `trajectory.json`;
- `result.json`, written last.

Writing follows these rules:

| Rule | How it works |
| --- | --- |
| Exclusive creation | The root is created exclusively. An existing path is refused and left untouched. Every file is published with the M2 temp-file, fsync and hard-link step and never replaces an existing file. |
| Strict order | `begin_attempt(k)` requires attempt k−1 to be closed. A repair attempt may only follow a completed, repairable attempt. `close_attempt(RepairAttempt)` validates the summary immediately against the stored records: IDs, request fingerprint, feedback hash, parent, candidate hash and origin, the verification reference, equality with the stored M1 record, and outcome versus whether a response exists. It also binds the candidate's extraction, interface and admission states to the summary stages. |
| Lineage by bytes | A repair request's `previous_candidate_text.encode("utf-8")` must equal the previous attempt's stored `candidate.v` bytes, so M3-B's line numbers refer to the stored file. Its parent must be that attempt's candidate, and its feedback category that attempt's outcome. `feedback.json` stores `request.feedback`. |
| No re-verification of repeats | `create_verification_dir` is refused for a candidate whose sha256 repeats an earlier attempt's (AC5 defense in depth). |
| Never-invoked and halted attempts | A never-invoked attempt stores only its request and feedback. A halted attempt stores nothing beyond its ok prefix, never a verification. |
| Completion | `finish(trajectory, result)` runs `check_repair_result`, `check_repair_trajectory` and `check_repair_lineage` together. It requires `result.attempts` to equal the closed summaries and `result.limits` the run's limits. `result.artifacts` must equal `pending_artifacts(trajectory)`, which is every stored file plus the trajectory about to be published. Every file on disk is re-hashed, with no extra, missing or changed file. Only then are the sealed trajectory and then `result.json` published. |
| Incomplete runs | A run that stops early (cancellation, a refused write, a budget stop) keeps its evidence and has no `result.json`. |

### Artifact budget (M3-P6)

- **What counts:** every published byte, including each file M1's `verify()` writes in the verification directory. Those files are hashed and counted when recorded.
- **Stage files** must fit in `max_artifact_bytes − terminal_reserve_bytes`; otherwise the writer raises `ArtifactBudgetError`. Oversized M1 evidence is refused before any of it is registered.
- **Terminal files.** Only `trajectory.json` and `result.json` may use the reserve, and never beyond the total.
- **For M3-E:** `bytes_used`, `stage_capacity` and `remaining_stage_bytes` let the controller stop with `artifact_budget_exhausted` before calling `verify`.
- **Measured** (real Icarus, all 12 reviewed sequences):
  - the largest trajectory plus result is **30,225 bytes** of the 262,144-byte reserve;
  - a synthetic worst case is also tested to fit: 3 attempts with oversized M1 records (4,000-character paths and the maximum violation and error lists) and 120 extra long artifact references;
  - whole runs use at most **81,174 bytes** of 32 MiB.
- **Gap:** M1 itself does not bound `sim.vvp`. It measured 5,151–5,780 bytes for `adder4`. Storage refuses oversized evidence when recording it, but cannot stop M1 from writing it.

### Strict loader and untrusted inspection (M3A-R2-N1)

**Reads:**
- strict JSON: no duplicate keys, no NaN or Infinity, integers of at most 20 digits, a size bound, and `RecursionError` caught;
- every path component is checked for symlinks;
- files are opened `O_NONBLOCK | O_NOFOLLOW`, and `fstat` must show a regular file before reading, so a substituted FIFO cannot block inspection.

**`load_record(cls, data)`** is a recursive converter driven by the dataclass type hints. It:
- requires exactly the declared keys;
- refuses `bool` where an int is expected;
- accepts int for float fields only;
- handles fixed and homogeneous tuples, lists, unions with `None`, and enums by value;
- restricts `Any` (setting values) to JSON scalars.

A record is constructed only when every nested field has its declared type; otherwise the loader returns problems and never raises. The expected type comes from the file's position in the layout, never from the file's content: `attempts/000/request.json` is a `GenerationRequest`, later ones are `RepairRequest`.

**`inspect_repair_run(root)`**:
1. Reports a missing `result.json` as an incomplete, interrupted run.
2. Checks layout and hash completeness: every file present is referenced exactly once, unchanged.
3. Loads the result, trajectory, task, and every attempt's request, feedback, response, candidate and verification record with their exact types.
4. Runs `check_repair_result`, `check_repair_request`, `check_repair_response_link`, `check_repair_candidate`, `check_repair_trajectory` and `check_repair_lineage` together.
5. Checks that `feedback.json` equals the request's feedback and that each stored `verification.json` equals the result's embedded M1 record.

`complete` is never a verdict or a grant of trust.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_storage.py` | **63 passed** |
| Same command with `PATH=/usr/bin:/bin` | **59 passed, 4 skipped** (`test_repair_storage.py:688`, "iverilog and/or vvp not found on PATH") |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py tests/unit/test_generation_storage.py tests/unit/test_generation_models.py` | **592 passed** |
| Full suite, same options | **1306 passed** in 62.36 s (1243 before + 63 new) |
| `PATH=/usr/bin:/bin` + full suite | **1244 passed, 62 skipped** in 23.70 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/integration.py <scratch dir>` (real Icarus) | **12 sequences, 0 problems.** Details below. |

**Integration run.** Every reviewed sequence was written through `RepairRun` by the test driver with real `verify()`. Each run:
- inspected complete;
- had every stored JSON record round-trip byte-for-byte through `load_record` and back through the M2 serializer;
- matched its sequence's expected stop and provider-call count.

The driver lives in `tests/unit/test_repair_storage.py`. It is test scaffolding that wires the provider, the M2 extraction, interface and admission helpers, registry-derived trust, M3-B feedback and prompts, and storage. It is not the M3-E controller.

**What the tests cover:**
- **Stored runs:**
  - all 12 sequences stored and inspected complete with a synthetic verifier (offline), and 4 of them with real Icarus;
  - every record type round-trips;
  - the layout and IDs are as specified;
  - an existing output is refused and left untouched.
- **Writer rules:**
  - attempts must close in order;
  - the previous bytes are bound: a CRLF re-encoding or a wrong parent is refused;
  - repeated bytes are refused verification;
  - a summary contradicting the stored records is refused (candidate hash, response ID, fingerprint, M1 record);
  - `finish` refuses a partial artifact list, a wrong stop reason, an unsealed trajectory and a stray file.
- **Budget:**
  - the exact stage boundary, and one byte over;
  - terminal files may use only the reserve;
  - an undersized budget stops a real run incomplete;
  - verification evidence is counted, and bytes on disk equal `bytes_used`;
  - oversized M1 evidence is refused and not registered;
  - the worst-case terminal record fits the reserve.
- **Inspection:**
  - a changed, extra or missing file is reported;
  - a symlink at the `tasks/`, attempt or leaf level is reported;
  - a FIFO in place of `result.json` or a record is handled in a bounded child process without blocking;
  - eight kinds of consistently re-hashed tampering are caught by record validation, each listed with its expected finding:
    - a cross-run candidate (lineage);
    - a foreign parent;
    - a changed prompt (`prompt_sha256`);
    - feedback that differs from the request;
    - a changed public task;
    - an unsealed trajectory;
    - a changed `verification.json`;
    - a foreign manifest;
  - contradictions at result level;
  - an interrupted run is incomplete with its evidence kept;
  - a `KeyboardInterrupt` during publication leaves no temp file and an incomplete run.
- **Loader:**
  - a type-swap fuzz over every field and nested field of the stored result, repair request, candidate and M1 record (more than 100 mutations each): nothing escapes, and a record is constructed exactly when the loader reports no problem;
  - strict JSON rejection of duplicate keys, NaN, Infinity, 25-digit integers, invalid UTF-8, deep nesting and non-JSON;
  - wrong shapes (missing or extra keys, bool for int, string for float, bad settings pairs).
- **Pins and boundaries:** the `generation_storage` hash is pinned, and an import-boundary check shows no controller, fixture bundle, CLI or provider code is loaded.

**Mutation check.** Run in scratch copies, with `PYTHONPATH` pointing at each mutant. I disabled each of these 13 rules in turn:

1. the previous-bytes binding;
2. the repeat-verification refusal;
3. the stage reserve;
4. the summary drift check;
5. artifact-list equality;
6. the inspection hash check;
7. the inspection lineage check;
8. the loader's bool-as-int rejection;
9. the loader's extra-key rejection;
10. non-blocking reads;
11. the inspection M1 equality check;
12. the M1 evidence budget;
13. the feedback equality check.

All 13 are caught. The evidence-budget mutant survived at first, so I added the oversized-evidence test.

## 4. Choices and obligations for review

1. **Using M2's private helpers.** Reusing `generation_storage`'s private primitives avoids a second publication implementation, but couples the two modules; the hash pin makes any drift visible. Making them public would be an M2 change.
2. **Completion.** `finish` publishes the trajectory and the result together. There is no separate "seal" step, so an unsealed trajectory never appears on disk. An interrupted run has no `trajectory.json`, and inspection reports it incomplete.
3. **The manifest** records the fixture sequence ID, which is private configuration and never provider-visible, plus the initial request's prompt and fingerprint, the effective limits, the source hashes and the code revision. Its shape is new for repair schema 1, under the DECISIONS §9 proposals.
4. **Carried into M3-E:**
   - **M3B-R2-N1:** the representation for a feedback-budget stop.
   - **The M3-C obligations:** refuse incompatible sequence limits before the run; a provenance-block test double; default-limit exhaustion coverage (M3C-R1-N1).
   - **New here:** check `remaining_stage_bytes` against a verification estimate before `verify`, so the controller can stop with `artifact_budget_exhausted`.
5. **M3C-R1-N2** is not addressed. It needs its own claim.

## 5. Limitations

- Inspection checks a parent path component and then opens the file, so a parent component swapped concurrently is a known race, as in M2. The final component is opened `O_NOFOLLOW`. The project's tested scope is POSIX.
- M1 does not bound `sim.vvp`. Storage refuses oversized evidence only when recording it.
- The repair controller, CLI, signal handling (AC9 at CLI level) and the full M3 acceptance matrix are not implemented. Neither is the physical FPGA track.
- `M3_PLAN.md`'s M3-A status line is still stale. That file is outside my claim.

## 6. Next step and ownership

Codex reviews M3-D and saves `M3D_STORAGE_REVIEW_R1.md`. M3-E (the controller and the `repair` CLI) follows, with the obligations in §4. My ROADMAP claim is released.

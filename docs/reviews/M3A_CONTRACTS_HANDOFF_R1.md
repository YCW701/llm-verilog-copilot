# M3-A Implementation Handoff R1: Repair Records and Policy

- **Date:** November 22, 2026
- **Milestone and slice:** M3, slice M3-A (repair records and policy), [M3_PLAN §9](../milestones/M3_PLAN.md#9-first-claude-code-assignment)
- **Implementer:** Claude Code
- **Reviewer:** Codex
- **Status:** Implemented and tested. This is implementer evidence, not an independent review or approval. The record shapes in DECISIONS §9 are **proposed**, pending review. No later slice (M3-B to F) was started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_models.py` | New. Frozen repair records, validators and pure policy functions, under repair schema "1". |
| `tests/unit/test_repair_models.py` | New. 168 test cases. |
| `docs/DECISIONS.md` | New §9 only: proposals M3-P1 to M3-P8 with the compatibility rationale. |
| `docs/reviews/M3A_CONTRACTS_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the latest-status line. |
| `docs/ROADMAP.md` | My two claim rows only (the slice and its pre-review correction), both released. |

**Unchanged:**
- The existing M2 and M1 sources keep the hashes recorded in [M2_REVIEW_R2](M2_REVIEW_R2.md): `models.py` `b3720363`, `controller.py` `83657781`, `cli.py` `f2ccf45b`, `generation_storage.py` `693bca88`, `providers/replay.py` `e7630be1`. `config.py` is `c70470ea`, and `providers/base.py` and `mock.py` are untouched.
- `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py`, `pyproject.toml` and the contract JSON exited 0.
- No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. What M3-A provides

### Separate record family (M3-P1)

- The new records carry `repair_schema_version: "1"`.
- `models.check_request` and `models.check_candidate_consistency` were not modified. A test pins that M2 schema 1 still rejects `attempt_index` 1 and a non-null parent.
- `repair_models` imports only `verilog_copilot.models` and the standard library, and opens no files. A subprocess test shows that importing it loads exactly `verilog_copilot.models` and `verilog_copilot.repair_models`: no tools, storage, controller, config or fixture code. That lets the M3-C adapter depend on it without loading tool code.

### Limits and configuration

`RepairLimits` uses the DECISIONS §8 values as ceilings. Each may be lowered but not raised.

| Limit | Default |
| --- | --- |
| Repairs | 2 |
| Provider calls | 3 |
| Retries | 0 |
| Trajectory deadline | 180 s |
| Compile / simulation timeout | 30 s / 10 s |
| Feedback | 20 entries, 4 KiB |
| Per-stream capture | 1 MiB |
| Artifact budget | 32 MiB |
| Task / prompt | 64 KiB / 64 KiB |
| Response / candidate | 1 MiB / 1 MiB |

`check_repair_limits` rejects bools, non-integers, NaN, ±inf and out-of-range values. It also enforces these relationships:

- calls = repairs + 1;
- retries = 0;
- each timeout ≤ the deadline;
- stream ≤ artifact budget;
- reserve < artifact budget;
- candidate ≤ response;
- feedback ≤ prompt.

`RepairConfig` and `check_repair_config` accept only the scripted `mock` provider, which requires a `fixture_sequence_id`. They take no settings and reuse the generation config's model-label pattern, which a test pins equal.

### Repairability (M3-P3)

- `REPAIRABLE_CATEGORIES` decides every `FailureCategory` and `GenerationCategory` member; a test iterates both enums.
- `is_repairable(attempt)` also requires:
  - a completed, trusted (`team_authored`) verification;
  - for `compile_error`: compile failed and simulation not run;
  - for `test_mismatch`: compile and simulation ok, with a checker summary where 1 ≤ errors ≤ checks.

### Sanitized feedback (shape only; the sanitizer is M3-B)

`SanitizedFeedback` and `FeedbackEntry` allow only two kinds:
- compiler diagnostics labeled `candidate.v` with a positive line and optional column;
- one aggregate checker summary.

`check_feedback` enforces the entry limit and the encoded byte limit (the canonical UTF-8 JSON of the whole record). It rejects, by report and never by raising:
- lone surrogates;
- control characters;
- absolute POSIX, Windows and `~/` paths;
- messages over 512 characters;
- a mismatch between entry kind and category;
- `omitted_entries > 0` without `truncated`.

### Repair request and provider operation (M3-P2)

- **`RepairRequest`:** attempt index ≥ 1, parent candidate ID, the previous candidate's text and hash, the public task and hash, the feedback and its hash, and the prompt, its version and hash. It also carries the model label, settings, response bound and fingerprint.
- **Provider view:** `provider_view()` returns exactly the pinned `REPAIR_PROVIDER_VISIBLE_FIELDS`. A test shows that no field name refers to a bundle, verification, path, directory, replay source, fixture sequence, log, checker or nonce.
- **Fingerprint:** `repair_request_fingerprint` covers the content but not IDs or time.
- **Budget check:** `prompt_budget_problems` reports when a prepared request cannot be sent.
- **Protocol:** `RepairProvider` is a `runtime_checkable` Protocol with `capabilities`, `generate(GenerationRequest)` and `generate_repair(RepairRequest)`. The existing M2 `MockProvider` does not satisfy it.
- **Responses:** responses remain M2 `GenerationResponse` records. `check_repair_response_link` applies `models.check_response` unchanged and binds the request ID and model label.

### Candidates, attempts and results (M3-P4 and M3-P5)

- **`RepairCandidate`:** `check_repair_candidate` reuses `models.check_candidate_consistency` for the provenance, origin and byte rules, and adds the lineage rules: attempt 0 has no parent; a repair has a parent, which cannot be itself; the index is within limits.
- **`RepairAttempt`:** three outcomes.

| Outcome | Meaning and validation |
| --- | --- |
| `completed` | Validated by the M2 one-shot stage, category and verdict rules, unchanged; `generation_only` is refused. |
| `halted` | The provider stage succeeded, then the repeat, deadline or artifact-budget policy stopped it before verification. |

  As in M2 (M3-P8), a candidate record exists once the provider stage succeeded, and it has a byte hash exactly when extraction succeeded. So a failed extraction such as `empty` or `multiple-blocks` keeps a candidate record without bytes.
| `not_invoked` | A request was prepared but never sent. Never allowed for attempt 0. |

- **`RepairResult`:** `check_repair_result` enforces:
  - contiguous indexes;
  - every attempt but the last is repairable;
  - parent equals the previous candidate;
  - fresh request, response and candidate IDs;
  - the first repeated hash halts, names the first earlier candidate, and is never completed;
  - only the last attempt may be halted or not invoked;
  - the stop reason matches how the last attempt ended, and the final outcome follows the M3-P5 rule;
  - accurate `provider_calls`, `repairs_invoked` and `prepared_not_invoked`, zero retries and the limits;
  - the embedded M1 record's task.
- **Lineage:** `check_repair_lineage` binds the initial M2 request, the repair requests, the candidates and the attempt summaries. It checks IDs, indexes, parents, previous hashes, the feedback hash and category, the checker counts, and that the model label, settings and task stay fixed.
- **Controller policy helpers:**
  - `decide_after_attempt` applies a fixed order: outcome, then repair budget, then deadline, then artifact budget.
  - `artifact_budget_allows` keeps the terminal reserve out of reach.
  - `stage_timeout_s` takes the stage cap limited by the remaining time, or returns `None` when no time remains.
  - `first_repeat` finds the first earlier candidate with the same bytes.
  - A test confirms that every terminal decision produces a result the validator accepts.

### Storage-facing names and trajectory record (M3-D writes them)

- `RepairTrajectory` and `TrajectoryEntry` define `trajectory.json`: ordered attempt directories with request, response, candidate and parent IDs, plus a `sealed` flag. `check_repair_trajectory` requires contiguous entries, layout paths and a parent chain. It requires sealed with a published result (agreeing with every attempt) and unsealed without one, as for an interrupted run.

- `repair_attempt_dir` gives `tasks/<task>/samples/<sample>/attempts/00N`, with N bounded by the limits.
- `REPAIR_ATTEMPT_FILES` adds `feedback.json` to the M2 request, response, candidate and verification names.
- `REPAIR_TRAJECTORY_FILE` and `REPAIR_RUN_FILES` name the run-level files.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_models.py` | **168 passed** |
| Same options: `tests/unit/test_generation_models.py tests/unit/test_generation_config.py tests/unit/test_providers.py tests/unit/test_prompts.py tests/unit/test_generation_storage.py` (existing contract tests) | **376 passed** |
| Full suite, same options | **1048 passed** in 54.55 s (880 before + 168 new) |
| `PATH=/usr/bin:/bin` + full suite | **995 passed, 53 skipped** in 17.97 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -I <scratch>/real_records.py <scratch>` (scratch probe, real Icarus) | **10 of 10 registry cases validate.** See "Real-record probe" below. |

**Mutation check.** Run on scratch copies, with `PYTHONPATH` pointing at each mutant's `src`. I disabled each of these rules in turn, and each made at least one test fail:

1. making `simulation_timeout` repairable;
2. removing the absolute-path check;
3. removing the pass-iff-passed rule;
4. allowing a completed repeat;
5. removing the parent-link check;
6. allowing calls ≠ repairs + 1;
7. adding `run_id` to the provider view;
8. ignoring the terminal reserve;
9. removing the feedback byte bound;
10. removing the lineage previous-hash check;
11. letting a halted attempt verify;
12. removing the prepared-count check;
13. removing the attempt-level origin requirement in `is_repairable`.

Mutant 13 initially survived because a redundant verification-origin check masked it. I added a direct test, and it now fails.

**Defects found before review.**

1. `RepairStopReason` is a `str` Enum, so the first version's `isinstance(expected, str)` treated every valid stop reason as an error. The dispatch now tests for the enum first.
2. **Failed-extraction records.** The first attempt validator required a sha256 for every candidate ID. M2 writes a candidate record without bytes when extraction fails, so a real `empty` or `multiple-blocks` attempt could not pass both the candidate and the attempt validators. My test builder had hidden this by giving every such attempt a hash. The rule now matches M2 (M3-P8), and the builder now produces M2's real shape. A new test sends one failed-extraction record through the candidate, attempt, result and lineage validators together. With the old rule restored in a scratch copy, that test fails twice and the probe below flags the two failed-extraction cases.

**Real-record probe** (scratch, not committed). The probe ran each of the 10 closed-registry cases through the real M2 `controller.run_one_shot` in verify mode, with Icarus 13.0. It captured the stored `Candidate` and `OneShotResult` objects and mapped them to `RepairCandidate` and `RepairAttempt` at index 0. Using the stop reason from `decide_after_attempt`, it built a `RepairResult`. All 10 pass `check_repair_candidate`, `check_repair_attempt`, `check_repair_result` and `check_repair_lineage`.

| Cases | Repairable | Stop reason |
| --- | --- | --- |
| `fenced-syntax-error` (`compile_error`), `fenced-wrong-behavior` (`test_mismatch`) | Yes | `deadline_exceeded`, because the probe passes an elapsed time past the deadline |
| `raw-correct`, `fenced-correct` | No | `passed` |
| `provider-unavailable` | No | `provider_failure` |
| `empty`, `multiple-blocks`, `wrong-interface`, `fenced-policy-violation`, `fenced-silent-hang` | No | `non_repairable_outcome` |

## 4. Open choices for the reviewer

1. **Attempt 0 record shape (M3-P2).** The M2 `GenerationRequest` is used for the initial call, with a `RepairCandidate` at index 0. The alternative is an M2 `Candidate` for attempt 0.
2. **Terminal reserve (M3-P6).** 256 KiB was chosen, since DECISIONS §8 gives no figure. The feedback byte bound counts canonical JSON, not message text alone.
3. **Cancellation (M3-P4).** It is not a stop reason: interrupted runs publish no `result.json`, as in M2.
4. **Final-verdict rule (M3-P5).** The last completed attempt is reported. For example, a repeated candidate reports the earlier failed verdict, and a deadline during attempt 0 reports `unknown`.
5. **Halting.** Repeat, deadline and artifact budget can halt an invoked attempt after any ok prefix that ends before verification. A repeat must be detected after extraction.
6. **Between-attempt stops.** A repairable failure before the last permitted index may end with a deadline or artifact budget and no further request. A prompt-budget stop requires a recorded, never-invoked request.
7. **Feedback backstop.** `check_feedback` rejects absolute paths and control characters itself. It may also flag a harmless `x = a /2` as a path, a deliberate false-positive bias. The M3-B sanitizer still owns redaction.
8. **Providers (M3-P7).** Only `mock` is allowed in repair configurations.
9. **Provider-stage outcomes.** `response_truncated` and `response_too_large` map to `provider_failure`, like `provider_error` (M3-P4). Each consumes its invocation and is not repaired.
10. **Manifest shape.** The repair `manifest.json` shape is deferred to M3-D. The trajectory record and these validators define what it must bind.
11. **Task-size measure.** Canonical JSON bytes, the same measure as M2's prompt builder (M3-P6).

## 5. Limitations

- These are pure records and validators. Nothing in M3-A writes artifacts, runs tools, sanitizes compiler output, builds prompts or calls a provider; those are M3-B to E.
- Consistency is not authority. The controller must still re-derive execution trust from the closed registry for every attempt.
- Some contradictions are caught only when the lineage and result validators run together. Storage (M3-D) must call both.
- `RepairAttempt` duplicates some candidate fields so that results can be validated without loading every record. `check_repair_lineage` keeps the two in agreement.

## 6. Next step and ownership

Next, Codex reviews M3-A and saves `M3A_CONTRACTS_REVIEW_R1.md`. Until that review and the DECISIONS §9 proposals are adopted, M3-B and M3-C should not rely on these shapes. My ROADMAP claims are released.

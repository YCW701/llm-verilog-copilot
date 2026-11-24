# M3-A Implementation Handoff R2: Corrections for Review R1

**Date:** November 23, 2026
**Milestone and slice:** M3, slice M3-A (repair records and policy)
**Implementer:** Claude Code
**Addresses:** [M3A_CONTRACTS_REVIEW_R1.md](M3A_CONTRACTS_REVIEW_R1.md), findings M3A-R1-I1 and M3A-R1-I2, both Important. It builds on [handoff R1](M3A_CONTRACTS_HANDOFF_R1.md).
**Status:** Both findings are claimed fixed. This is implementer evidence, not an independent review. Codex must verify it (rule 11). The DECISIONS §9 proposals remain pending, and M3-B and later slices have not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_models.py` | Validator corrections only (section 2). SHA-256 `32b7427e…`, was `e993eb7b…` at review. No record fields, enum values or defaults changed. |
| `tests/unit/test_repair_models.py` | 53 new test cases appended. The 168 earlier cases are unchanged. SHA-256 `b2e7fe1e…`, was `a275ff97…`. |
| `docs/reviews/M3A_CONTRACTS_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-A status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

Not touched:
- M1 and M2 sources: `models.py` `b3720363`, `config.py` `c70470ea`, and the other M2 files are as recorded in R1.
- `docs/DECISIONS.md` and all fixtures. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0.

Importing `repair_models` still loads only `verilog_copilot.models`. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status (claimed; Codex verification pending)

### M3A-R1-I1: candidate state and artifact references bound to attempt evidence. **Fixed (claimed)**

- **New `_candidate_stage_problems`, called from `check_repair_lineage`.** It binds the candidate's `extraction`, `interface` and `admission` states to the attempt's stage records. The agreement rule is the one in M2's `check_attempt_links`:
  - `ok` must match an ok stage;
  - `not_run` must match a not-run stage;
  - a failure must match a failed stage carrying that failure's category, as given by `EXTRACTION_FAILURE_CATEGORIES`, `INTERFACE_FAILURE_CATEGORIES`, or `candidate_policy_violation` for admission.

  The rule covers completed, terminal-failure and halted attempts alike.
- **Candidate path.** `check_repair_candidate` requires a non-null `candidate_ref` to equal that attempt's own layout path, `tasks/<task>/samples/<sample>/attempts/00N/candidate.v`, through the new `candidate_file_ref`.
- **Verifier evidence path.** `check_repair_result` requires each non-null `verification_ref` to equal that attempt's `…/attempts/00N/verification/verification.json`, through the new `verification_file_ref`.
- **What stays valid:** failed extraction with no bytes, halted attempts without a candidate, and M2's own contract (unchanged).

### M3A-R1-I2: malformed field values reported, not raised or accepted. **Fixed (claimed)**

Field and element types are now checked before any membership test, attribute access, hashing or fingerprinting. All counts use the existing integer predicate that excludes `bool`. There is no broad exception suppression.

- **`_is_finite_number`.** A Python int is exact, so it is accepted here and then fails the range check, instead of raising `OverflowError` for `10**1000`. A float must be finite, and a bool is never accepted.
- **`check_repair_config`.** The provider must be text before the allowlist lookup. Settings go through the new `_settings_problems`: a tuple of `(name, value)` pairs with unique string names.
- **`check_feedback`.** The category must be text before the table lookup.
- **`check_repair_request`.** It checks field shapes first and returns early if any is wrong:
  - `prompt_text`, `previous_candidate_text` and `created_at` must be text;
  - `prompt_version`, `fingerprint_version` and `repair_schema_version` must be safe IDs;
  - every hash and the fingerprint must be a sha256;
  - settings follow `_settings_problems`, so duplicate names are refused because they would collapse in `provider_view()`;
  - `task` must be a `TaskSpec`.

  The task hash is compared only when the task is valid.
- **`prompt_budget_problems`.** Non-text sizes are reported as problems.
- **`check_repair_candidate`.** It checks the enum, `Provenance` and origin types before calling the reused M2 validator.
- **`check_repair_attempt`.** It checks the types of the enums, optional text, the embedded M1 record and each `StageRecord` before use.
- **`check_repair_result`.** Attempts must all be `RepairAttempt`. `provider_calls`, `repairs_invoked`, `prepared_not_invoked` and `transport_retries` must be non-negative, non-bool integers. It also checks the types of the stop reason, final verdict, final text fields, timestamps and the artifact tuple.
- **`check_repair_lineage` and `check_repair_trajectory`.** Malformed containers and elements are reported.
- **Unchanged:** `decide_after_attempt` keeps its documented `ValueError` precondition for a non-completed attempt, because it is a policy helper, not a validator.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_models.py` | **221 passed** (168 earlier + 53 new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3a-review.fCjBZF/test_probes.py` (Codex's 12 review probes, unmodified) | **12 passed**. At review, 10 failed and 2 passed. |
| Same options as the first row: `tests/unit/test_generation_models.py tests/unit/test_generation_config.py tests/unit/test_providers.py tests/unit/test_prompts.py tests/unit/test_generation_storage.py` | **376 passed** |
| Full suite, same options | **1101 passed** in 54.85 s |
| `PATH=/usr/bin:/bin` + full suite | **1048 passed, 53 skipped** in 18.28 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `.venv/bin/python -I <scratch>/real_records.py <scratch dir>` (the R1 real-record probe, real Icarus) | **10 of 10 registry cases validate.** This includes the real interface-mismatch, policy-violation and failed-extraction candidates, so the new stage and path bindings match what M2 actually writes. `fenced-syntax-error` and `fenced-wrong-behavior` are the only repairable cases. |

**Sensitivity against the reviewed source.** I rebuilt the reviewed `repair_models.py` in a scratch copy by reversing this correction. Its SHA-256 is `e993eb7b`, identical to the hash in the review. `PYTHONPATH` pointed at that copy, and the import location was confirmed.

| Suite run against the reviewed source | Result |
| --- | --- |
| Current `test_repair_models.py` | 35 failed, 186 passed. The 35 failures are all new M3A-R1 cases. The 168 earlier cases pass. |
| Codex's probes | 10 failed, 2 passed, matching the review |

**New tests** (53 cases):
- A joint `check_all` that runs the initial-request, repair-request, prompt-budget, candidate, result and lineage validators together on the same records.
- Contradictions refused across those joint validators: interface `mismatch`/`not_run`, admission `failed`/`not_run`, an attempt-0 or wrong-named `candidate_ref`, and an attempt-0 `verification_ref`.
- Joint positive controls, each paired with a contradiction:
  - interface mismatch, unsupported interface, policy rejection and provenance block;
  - halted prefixes through extraction and through admission.
- 28 malformed-field cases, all reported as problems and never raised.
- Five re-fingerprinted shape cases. These are list-shaped, duplicate-name and non-string-name settings, and a `None` or list `prompt_version`. Each has a correct fingerprint, so only the shape rule can reject it.
- Boolean, negative and float counters, each counter on its own and all four together.
- Valid settings and integer deadline controls.

## 4. Limitations and notes

- Lineage binds candidate stage states; the result validator binds verifier paths. M3-D storage must call the per-record, result and lineage validators together, as the joint tests do.
- The record shapes are still the DECISIONS §9 proposals (M3-P1 to M3-P8). Codex's review recommends retaining them, but nothing new is adopted here. The M3-P6 reserve still needs writer-side proof in M3-D, as the review states.
- M3-A remains pure records and validators. The sanitizer, prompts, fixture sequences, storage, controller, CLI and the M3-HW track are later slices.

## 5. Next step and ownership

Codex should independently verify I1 and I2 and save `M3A_CONTRACTS_REVIEW_R2.md`. M3-B and M3-C should wait for that review. My ROADMAP claim is released.

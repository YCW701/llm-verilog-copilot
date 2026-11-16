# M2-A Implementation Handoff — Contracts and Decisions (Round 1)

Date: **November 15, 2026**  
Milestone slice: **M2-A — Contracts and decisions** ([M2_PLAN §11](../milestones/M2_PLAN.md#11-implementation-slices-and-four-person-task-plan))  
Implements: M2_PLAN §5 (data contracts) and §6 (`models.py`, `config.py` responsibilities)  
Latest applicable M1 review read: [M1_REVIEW_R4.md](M1_REVIEW_R4.md) (and R3 for FU-M1-1/FU-M1-2)  
Implementer: **Claude Code**  
Document type: **implementation handoff. This is not an independent review, not technical approval, and not team adoption of any decision.**

**M2 is not complete.** This slice adds provider-neutral generation records, validated configuration, contract examples and offline tests, and nothing else. There is no provider adapter, prompt builder, extractor, interface checker, artifact storage, controller, `generate` CLI, repair, benchmark or synthesis code. Model-generated RTL execution remains blocked. Nothing was committed or pushed, and `m1-baseline` was not touched.

## 1. Summary

| Area | Result |
| --- | --- |
| Generation schema | Separate `GENERATION_SCHEMA_VERSION = "1"`. M1 `SCHEMA_VERSION` stays `"3"`, and embedded M1 records keep it. |
| Records (`models.py`, additive) | `PortSpec`, `TaskSpec`, `ProviderCapabilities`, `GenerationRequest` (with `provider_view()`), `ProviderError`, `Usage`, `ResponseSource`, `GenerationResponse`, `ExtractionResult`, `InterfaceCheck`, `AdmissionCheck`, `ReviewedFixtureEvidence`, `Provenance`, `Candidate`, `StageRecord`, `ArtifactRef`, `OneShotResult`. All are standard-library frozen dataclasses and enums. |
| Normalized outcomes | `GenerationStage` order; `GenerationCategory`, whose values are disjoint from M1 `FailureCategory`; tagged tables `GENERATION_OUTCOMES` (M2-P4), `ADMISSION_REJECTION_OUTCOME`, `EXTRACTION_FAILURE_CATEGORIES` and `INTERFACE_FAILURE_CATEGORIES`; `classify_response()`. Oversize responses and candidates are `unknown`, like M1's oversize candidate. |
| IDs, lineage, provenance | `new_id()` gives `run-`/`smp-`/`trj-`/`req-`/`rsp-`/`cand-` plus 32 hex digits. `is_safe_id` and `is_safe_relative_ref` reject non-canonical refs. Attempt 0 has no parent. Distinct IDs are kept for identical bytes. Provenance records reviewed-fixture evidence and the original source of a replay. |
| Hashes | `task_content_sha256` (versioned) and `request_fingerprint` (version 1; canonical JSON with `allow_nan=False`). Both are pinned by golden values. |
| Validation | `check_task_spec`, `check_port_spec`, `check_capabilities`, `unsupported_settings`, `check_request`, `check_response`, `check_extraction`, `check_candidate_consistency`, `check_one_shot_result`, and the cross-record `check_attempt_links`, which checks that IDs and references resolve and that candidate statuses agree with the result's stages. These are **consistency checks, not authority**; see §4. |
| Configuration (`config.py`, new) | `GenerationLimits`, `GenerationConfig`, `ConfigError`, `check_generation_config`, `validate_generation_config`, `load_generation_config`. The loader is strict: unknown keys and wrong types are rejected, there is no environment lookup, and there are no credential fields. |
| Examples | 12 JSON files plus a README in [docs/contracts/generation_v1/](../contracts/generation_v1/README.md): four coherent scenarios with distinct IDs, produced by a deterministic builder and checked byte-for-byte by a golden test. |
| FU-M1-2 | The `Verdict` docstring now says `fail` includes policy rejections, so callers must route on category. This is docstring only: no enum value or exit code changed. |

## 2. Decisions affecting this slice

| Decision | Status | Effect on M2-A |
| --- | --- | --- |
| **M2-P1** two-adapter gate | Proposed | Implemented as a draft: mock and replay are allowed, `live` is defined but rejected by configuration. **Recommend adopt.** |
| **M2-P2** provenance rule | Proposed | Draft consistency rules in `check_candidate_consistency`. **Recommend adopt**, and confirm the registry format and custodian before M2-C/E. |
| **M2-P3** extraction/interface subset | Proposed; **partly unresolved** | The status values are fixed. ANSI-only versus a bounded non-ANSI subset is **not decided**; it must be resolved before M2-C. M2-A does not depend on it. |
| **M2-P4** schema, fingerprint, categories, exit codes | Proposed | Draft tables are pinned. **Recommend adopt.** Open point: oversize responses and candidates (`response_too_large`, `candidate_too_large`) are `unknown`; the team may prefer `fail`. The exit mapping is documented for M2-E but not implemented. |
| **M2-P5** limits and settings | Proposed | The plan's defaults are implemented. Sizes may only be lowered, the call/retry/repair/sample policy is fixed, and no settings are supported. **Recommend adopt** for offline M2. |
| **M1-D2 / M1-D5 / M1-D6** | Proposed (pending) | The contract builds on them (verdict and categories, origin gate, schema 3). A team modification to any of them changes this contract. |
| M1-D1 / D3 / D4 | Proposed (pending) | Used as is (tooling, fixture pinning, restricted RTL subset). No change. |
| **C16** (Claude Messages API as first live provider) | Confirmed user choice (Codex recorded it during this slice) | No live adapter in M2-A. `ProviderKind.LIVE` and `ProvenancePolicy.MODEL_OUTPUT` let records describe live output, which is always model-generated. Q02 is unchanged. |

All of these are recorded as **proposed** in [DECISIONS §7](../DECISIONS.md#7-m2-a-generation-contract-choices-proposed-pending-team-adoption). Nothing has been marked confirmed. **This contract is a reviewable draft, not frozen.** It freezes only after team adoption and an independent review.

## 3. Contract examples

[docs/contracts/generation_v1/](../contracts/generation_v1/README.md) contains `task_spec.adder4.json`, `provider_capabilities.mock.json`, `generation_config.mock.json`, `generation_request.adder4.json`, `generation_response.ok.json`, `generation_response.provider_error.json`, `candidate.mock_reviewed.json`, `candidate.replayed_model.json`, and four `one_shot_result.*.json` files: `generation_only`, `interface_mismatch`, `provider_error` and `model_blocked`.

They form four scenarios, each a coherent attempt with its own IDs, and every scenario passes `check_attempt_links`:
1. a reviewed mock case run generation-only;
2. a provider error;
3. an interface mismatch;
4. a replay of recorded live-model output in verify mode. Its bytes equal `correct.v`, yet it stays `model_generated` and M1 blocks it.

These are illustrative records with fixed IDs and timestamps, **not run outputs**. The adder4 task text and the prompt are placeholders for M2-C and M2-B. The reviewed-candidate example uses the real bytes of `tests/fixtures/adder4/candidates/correct.v` (sha256 `a2aa7671…`). The model-blocked example embeds an M1 schema-3 record, and a test checks its shape against an actual public `verify(..., origin=MODEL_GENERATED)` call. That call runs no tools and leaves its run directory empty.

## 4. Security and boundary properties (what is and is not claimed)

- **Public/private split.**
  - `TaskSpec` and the provider-visible request field sets are pinned allowlists.
  - Config-only values (output directory, replay source, mock case, limits, simulation) have no field in `GenerationRequest`.
  - Tests confirm that the checker path, hash, source, nonce plusarg and output directory don't appear in the request or its provider view.
  - Passing a `VerificationBundle` as a task is rejected.
  - This is **contract support for M2-AC2**, not M2-AC2 itself: the prompt builder that fills requests is M2-B.
- **Consistency is not authority.**
  - `check_candidate_consistency` rejects a team-authored origin without matching reviewed-fixture evidence, and any team-authored claim on live or replayed-live output.
  - A forged record can still be internally consistent. The controller (M2-E) must re-derive origin from the closed reviewed-fixture registry (M2-C) and the exact bytes, and never read `Candidate.origin` back as authorization. This is stated in code and docs.
- **The generated-RTL gate is unchanged.** No new code path calls `verify()` with team-authored origin or imports `_verify_impl`.
- **Configuration.** No environment lookup, no implicit live fallback, no credential fields. Unknown keys such as `api_key`, and unsupported settings such as `temperature`, are rejected and never dropped.

## 5. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/models.py` | Module docstring; imports (`hashlib`, `json`, `re`, `uuid`, `PurePosixPath`); the `Verdict` docstring (FU-M1-2); generation records appended after `to_jsonable`. The diff's only removed lines are the old docstring text and the old `pathlib` import line. |
| `src/verilog_copilot/config.py` | New. |
| `tests/unit/test_generation_models.py` | New: 94 tests. |
| `tests/unit/test_generation_config.py` | New: 42 tests. |
| `tests/unit/generation_examples.py` | New: deterministic example builder (`--write` regenerates the examples). |
| `docs/contracts/generation_v1/*.json` (12 files) and `README.md` | New. |
| `docs/DECISIONS.md` | Section 7 appended only, after Codex released its claim on this file. The pre-existing content is byte-identical to the snapshot taken at release. |
| `docs/ROADMAP.md` | This slice's ledger row and the FU-M1-2 backlog state cell only. |
| `docs/reviews/M2A_CONTRACTS_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |

Not modified:
- `rtl.py`, `cli.py`, `storage.py`, `tools/*`, `benchmarks/*`;
- every fixture and the trusted checker (sha256 `0436fdfb2619…`, matches the pin);
- `pyproject.toml`, historical review reports, `AGENTS.md`/`CLAUDE.md`, and `runs/`.

No dependency was installed.

**Pre-existing uncommitted work was preserved**, checked against a snapshot taken before editing:
- `CONTRIBUTING.md`, `README.md`, `docs/SEMESTER_PLAN.md` and all three `docs/reports/*` files are byte-identical.
- All 7 non-blank lines the earlier uncommitted diff added to `CONTRIBUTING.md`, `README.md`, `DECISIONS.md` and `ROADMAP.md` are still present.
- `docs/milestones/M2_PLAN.md` and the C16/Q02 edits in DECISIONS were made by Codex under its own released claim, not by this slice.
- HEAD is `c67954f` and `m1-baseline` is `e2e1066`, both unchanged. There is no stash.

## 6. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, temporary directories under the session scratchpad.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_models.py` | **94 passed** |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_config.py` | **42 passed** |
| `.venv/bin/python -m pytest -p no:cacheprovider --basetemp <scratch>/pt-with2` | **423 passed**, 0 skipped, exit 0 (the 287 M1 tests plus 136 new) |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without2` | **375 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH` (grep found 0 other reasons). Skips are not passes. |
| `.venv/bin/python -m verilog_copilot verify --rtl tests/fixtures/adder4/candidates/{correct,wrong_behavior,nonce_forgery}.v --task adder4 --output <scratch>/cli-*` | `pass/none` exit 0; `fail/test_mismatch` exit 1; `fail/candidate_policy_violation` exit 1. `verification.json` schema is `"3"`. |
| `git diff --quiet HEAD -- tests/fixtures src/verilog_copilot/{rtl.py,cli.py,storage.py} src/verilog_copilot/{tools,benchmarks}` | No differences. |

Defects found and fixed before handoff:
- `is_safe_relative_ref` accepted non-canonical `a//b` and `./a`, because `PurePosixPath` normalizes them silently.
- `check_one_shot_result` accepted an M1 record attached to a `generation_only` result.
- **The first example set reused one set of IDs across contradictory scenarios.** The same candidate appeared as interface-ok, interface-mismatch and model-blocked. A pre-handoff review caught this. Each scenario now has distinct IDs, and the new `check_attempt_links` plus a distinct-ID test guard against it recurring.
- **Oversize was inconsistent.** An over-limit candidate (`too_large` extraction) mapped to `extraction_error` / `fail`, while an oversize response was `unknown`. It now maps to the new `candidate_too_large` / `unknown`, consistent with M1.

### Mutation checks

These ran on scratch copies under the session scratchpad. They are not part of the suite and were not independently rerun.

| Mutation | Tests failed |
| --- | --- |
| A: team-authored origin trusted without fixture evidence | 1 |
| B: unknown config keys ignored | 3 |
| C: fixed call/retry/repair/sample policy removed | 6 |
| D: `generation_only` mapped to `pass` | 3 |
| E: an extra field leaked into `provider_view()` | 1 |
| F: `check_attempt_links` ignores the interface status | 1 |

## 7. Limitations and open items

- **Draft, not frozen.** Pending M2-P1–P5 adoption (including the ANSI/non-ANSI decision) and independent review. Other slices should build on it only after that.
- **No deserialization yet.** There is no JSON-to-record parser. Replay (M2-F) must add strict parsing that validates schema version, types and hashes and treats every field as untrusted.
- **Path containment is deferred.** Output-directory collision and replay-source containment (traversal and symlinks) are file-system checks for M2-D and M2-F. `config.py` only validates shape.
- **Not validated:** timestamps (stored as UTC ISO strings but not format-checked) and `Usage` field names (`input_tokens`/`output_tokens`, chosen to fit a future live adapter; no live adapter exists).
- **Acceptance coverage.** M2-A gives contract support for M2-AC2 (public/private), M2-AC6 (IDs, lineage and record links, via `check_attempt_links`) and M2-AC9 (normalized outcomes). No M2 acceptance criterion is met end to end, because no producer of these records exists yet.
- **M1 run manifests.** Existing `runs/*/manifest.json` `code_sha256` values no longer match the source, because `models.py` changed and `config.py` was added. The M1 snapshot remains at tag `m1-baseline`. Existing runs were not regenerated, and `runs/` is untracked.
- **FU-M1-1** (same-basename version logs) is untouched and still open.
- The IDE reports cognitive-complexity and assertion-style warnings on the new code and tests; these were not refactored.

## 7a. Deviations from M2_PLAN §5 (for the reviewer)

| §5 wording | What M2-A implements | Rationale |
| --- | --- | --- |
| `TaskSpec` includes a task-content hash | `task_content_sha256(task)` computes it, and `GenerationRequest.task_sha256` stores it | A hash stored inside the record it hashes would be circular and could go stale. |
| `PortSpec` includes width | `width` is a derived property and is not serialized | It is always derivable from `msb`/`lsb`. The range orientation is what gets stored. |
| `ExtractionResult` holds candidate bytes or no candidate | A byte span into the raw response, plus sha256 and size | The records stay JSON-serializable. The span makes the "envelope only, no rewriting" rule checkable: `check_extraction` re-hashes the span. |
| `OneShotResult` has a terminal reason and a separate generation failure category | One `terminal_stage` plus a single `category` that holds either a generation category or the unchanged M1 category | The two category value sets are disjoint (tested). Each (stage, category) pair maps to a verdict through pinned tables. |
| Bounded response size | `check_response` checks hash and size consistency but not the bound. The bound is applied by `classify_response(response, max_response_bytes)` against the configured limit | The limit belongs to the run configuration, not to the response record. |
| Candidate holds request/response references | IDs (`request_id`, `response_id`) and a relative `candidate_ref`; artifact paths for request and response JSON are in `OneShotResult.artifacts` | IDs identify attempts and paths stay relative. Path containment is M2-D's job. |
| Generation-stage outcome for an over-limit candidate | Added `candidate_too_large` (`unknown`) | Consistent with M1's oversize handling; recorded as an open point under M2-P4. |

## 8. Released ownership and next bounded task

All M2-A editing claims are **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent review of this slice.** Suggested name: `M2A_CONTRACTS_REVIEW_R1.md`, or the team's chosen M2 round naming. Verify §4, the pinned tables, M1 compatibility and the preservation claims.
2. **The team records decisions** on M2-P1–P5, the ANSI/non-ANSI interface scope, and M1-D2/D5/D6 in DECISIONS §6–7.
3. **Then the smallest M2-B mock slice** (`providers/base.py`, `providers/mock.py`, `prompts.py` and their tests) against the adopted contract, under a new exact-file claim.

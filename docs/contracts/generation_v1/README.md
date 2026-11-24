# Generation contract examples — generation schema "1"

These JSON files illustrate the M2-A provider-neutral generation records defined in [`src/verilog_copilot/models.py`](../../../src/verilog_copilot/models.py) and the validated configuration in [`src/verilog_copilot/config.py`](../../../src/verilog_copilot/config.py).

**Status: adopted M2-A contract baseline**, November 16, 2026. The user accepted M2-P1–P5; see [DECISIONS §7](../../DECISIONS.md#7-m2-a-generation-contract-choices-adopted-november-16-2026). Changes require a recorded decision and compatibility/versioning review.

Current independent review: [M2A_CONTRACTS_REVIEW_R4](../../reviews/M2A_CONTRACTS_REVIEW_R4.md), November 16, 2026 — **APPROVED WITH NON-BLOCKING ISSUES** for the records/configuration slice. Original I1–I4/N1 and M2A-R3-I1 are verified fixed. Replay is single-hop from a consistent original mock/live source; the initial interface subset is ANSI-only. The illustrative JSON is preserved. Prompt/mock and the public registry are now implemented; extraction and ANSI interface checks are implemented and reviewed; orchestration remains future work.

**These are not run outputs.** They are built with fixed IDs and timestamps by [`tests/unit/generation_examples.py`](../../../tests/unit/generation_examples.py). The public adder4 task, reviewed registry, prompt builder and mock now exist. The extractor and ANSI interface checker passed independent re-review. [M2-C review R2](../../reviews/M2C_EXTRACTION_REVIEW_R2.md). The storage coordinator is implemented and reviewed. The controller and mock `generate` CLI passed independent review. Single-hop replay is implemented and awaits independent review. The examples here illustrate records. To replay, supply a `response.json` linked from a completed run. [M2-F handoff](../../reviews/M2F_REPLAY_HANDOFF_R1.md). [M2-D review R4](../../reviews/M2D_STORAGE_REVIEW_R4.md). These original fixed examples retain their illustrative prompt and are not regenerated as runtime evidence. [M2-B review R2](../../reviews/M2B_MOCK_REVIEW_R2.md) approves the delivered prompt/mock/registry slice with non-blocking issues; fixture-I/O normalization is verified fixed. Mock usage and cost are null by design.

The examples form **four coherent scenarios with distinct IDs**: (1) a reviewed mock case run generation-only, (2) a provider error, (3) an interface mismatch, and (4) a replay of live-model output in verify mode. Every scenario uses the same public request content, so all four share one request fingerprint.

`tests/unit/test_generation_models.py` regenerates every file in memory and requires byte equality. It runs each record through its `check_*` validator, and runs `check_attempt_links` over each scenario's request, response, candidate and result. After a deliberate, reviewed contract change, regenerate with:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/generation_examples.py --write
```

| File | Record | Shows |
| --- | --- | --- |
| `task_spec.adder4.json` | `TaskSpec` | Public task data only: ordered ports with the declared range orientation, empty parameters, no clock or reset. It has no checker or reference field. |
| `provider_capabilities.mock.json` | `ProviderCapabilities` | An offline mock with no supported sampling settings and the `reviewed_fixture_registry` provenance policy. |
| `generation_config.mock.json` | `GenerationConfig` | Scenario 1's private run configuration (generation-only): the fixed one call / zero retries / zero repairs / one sample policy, size limits, and M1 simulation limits. It is never sent to a provider. |
| `generation_request.adder4.json` | `GenerationRequest` | Scenario 1. IDs, task hash, prompt hash and request fingerprint. Only `provider_view()` reaches an adapter. |
| `generation_response.ok.json` | `GenerationResponse` | Scenario 1. The raw fenced response text and its hash. Usage is null. |
| `generation_response.provider_error.json` | `GenerationResponse` | Scenario 2. A normalized `ProviderError`; there is no raw text. |
| `candidate.mock_reviewed.json` | `Candidate` | Scenario 1. Attempt 0 with no parent. The candidate bytes are the reviewed `correct.v` fixture (its sha256 is pinned), and the provenance record carries reviewed-fixture evidence. |
| `candidate.replayed_model.json` | `Candidate` | Scenario 4. A replay of recorded live-model output whose bytes **equal** `correct.v`. It stays `model_generated`, because equal bytes don't confer team origin. |
| `one_shot_result.generation_only.json` | `OneShotResult` | Scenario 1. Generation succeeded but verification was not run, so the verdict is `unknown` / `generation_only` and never a pass. |
| `one_shot_result.interface_mismatch.json` | `OneShotResult` | Scenario 3. `fail` / `interface_mismatch` at the interface stage. Later stages are `not_run`. |
| `one_shot_result.provider_error.json` | `OneShotResult` | Scenario 2. `unknown` / `provider_error`, with no candidate record. |
| `one_shot_result.model_blocked.json` | `OneShotResult` | Scenario 4. Model-origin content in verify mode. M1's own schema-3 record is embedded unchanged as `unknown` / `execution_policy_blocked`; a test checks its shape against a real `verify()` call, which runs no tools. |

## Key rules

- **Separate schemas.** Generation documents carry `generation_schema_version: "1"`. Embedded M1 `VerificationResult` records keep `schema_version: "3"`, and their verdict and category are copied unchanged.
- **IDs versus hashes.** IDs identify attempts and hashes identify bytes. Identical bytes produced by different requests keep distinct candidate IDs.
- **Request fingerprint** (version 1). It is a canonical-JSON SHA-256 over the public task identity and content hash, the prompt version and hash, the model label, the settings and the output limit. It excludes IDs, timestamps, adapter identity and paths. It is a reproducibility key, not proof of authorship.
- **Consistency is not authority.** `check_candidate_consistency`, `check_one_shot_result` and `check_attempt_links` validate a record's internal consistency. A stored or replayed record never grants execution. The controller (M2-E) must re-derive origin from the closed reviewed-fixture registry (M2-C) and the exact candidate bytes. Model-generated RTL remains blocked (DECISIONS M1-D5, Q05).
- **Terminal outcomes** (adopted M2-P4) are pinned in `models.GENERATION_OUTCOMES`:
  - `fail`: `extraction_error`, `interface_mismatch`, and M1's `candidate_policy_violation` at the admission stage.
  - `unknown`: `provider_error`, `response_truncated`, `response_too_large`, `candidate_too_large`, `unsupported_interface`, `provenance_blocked`, `generation_only`. Oversize responses and candidates are harness bounds, so they are `unknown`, consistent with M1's handling of an oversize candidate.
  - Verification outcomes keep M1's verdict and category unchanged.

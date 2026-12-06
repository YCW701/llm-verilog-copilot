# Live demo contract examples: live schema "1", isolated schema "1"

These JSON files illustrate the live-demo L1 records defined in [`src/verilog_copilot/live_models.py`](../../../src/verilog_copilot/live_models.py). The plan is [M3_LIVE_DEMO_PLAN](../../milestones/M3_LIVE_DEMO_PLAN.md), and the proposals are in [DECISIONS §10](../../DECISIONS.md#10-live-software-demo-extension-proposed-november-23-2026).

**Current status (December 1, 2026):** the policy and profile registries enable exactly the LD-D5 single-Mac profile (reviewed in [M3L3_REGISTRY_REVIEW_R1](../../reviews/M3L3_REGISTRY_REVIEW_R1.md)), and the L4a writer implements the per-attempt layout below ([handoff](../../reviews/M3L4A_SERVICE_HANDOFF_R1.md), pending review). Q02 readiness is still open. The paragraph below is the historical L1 status.

**Historical L1 status: proposed L1 contract, November 23, 2026, revised after [review R1](../../reviews/M3L1_CONTRACTS_REVIEW_R1.md) (CHANGES REQUIRED) and awaiting re-review.** The corrections are described in the [R2 handoff](../../reviews/M3L1_CONTRACTS_HANDOFF_R2.md). It has not been adopted. Q02 (credentials, quota, data use and spend) and Q05 (isolation) are still open.

**These are not run outputs.** No API call, isolated worker or execution of model-generated RTL produced them. [`tests/unit/live_examples.py`](../../../tests/unit/live_examples.py) builds them with fixed IDs, timestamps and hashes:

- **Model text:** the response text is written by hand.
- **Usage:** `usage` is null everywhere. It is never invented.
- **Isolation records:** the execution profile, image digest, receipts and "pass" are placeholders. A passing isolated example is **not evidence that any isolation works**. The example profile is a placeholder and is not qualified; the only qualified profile is the LD-D5 Mac profile, which no example uses.
- **Spend:** the figures are the proposed LD-P5 values, not approved spend.

`tests/unit/test_live_models.py` regenerates every file in memory, requires byte equality, and runs each record through its validator. After a deliberate, reviewed contract change, regenerate with:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/live_examples.py --write
```

| File | Record (family) | Shows |
| --- | --- | --- |
| `live_config.generate_only.json` | `LiveRunConfig` (untagged; private) | Generate-only mode. It has no execution profile, no fixture sequence and no credential field. |
| `live_config.verify_isolated.json` | `LiveRunConfig` | Verify mode names a private execution profile. Naming a profile grants nothing. |
| `execution_profile.example.json` | `ExecutionProfile` (untagged; private) | The proposed worker targets: no network, read-only root, non-root user, dropped capabilities, no new privileges, runtime-default seccomp, 1 CPU, 512 MiB with no swap, 64 processes, 256 MiB scratch, three named mounts and no inherited environment. The image and runtime are placeholders. |
| `generation_request.live.json` | M2 `GenerationRequest` (generation "1") | The real `adder4` task and the versioned `rtl-oneshot-v1` prompt, with model `claude-opus-5-5`. Its settings are exactly `effort: high` and `max_output_tokens: 8192`, so the existing fingerprint covers them. |
| `generation_response.live.json` | M2 `GenerationResponse` | `provider_kind: live`, null usage and hand-written text that does not compile. |
| `candidate.live.json` | M3 `RepairCandidate` (repair "1") | `live_response` provenance and `model_generated` origin. The reused validator rejects a team-authored relabel. |
| `isolated_verification.blocked.json` | `IsolatedVerificationResult` (isolated "1") | `no_adopted_policy`, giving `unknown` / `execution_policy_blocked`. There is no process and no receipt. |
| `isolated_verification.compile_error.json` | `IsolatedVerificationResult` | A placeholder compile failure with a host receipt bound to the candidate bytes. |
| `isolated_verification.pass.json` | `IsolatedVerificationResult` | A placeholder pass: 256 checks, 0 errors, a receipt, completed cleanup. The origin stays `model_generated`. |
| `live_result.generate_only.json` | `LiveResult` (live "1") | Stop reason `generated_not_verified` with outcome `unknown` / `generation_only`. One inference call and one token-count call. |
| `live_result.execution_blocked.json` | `LiveResult` | Verify mode with the gate closed. Stop reason `execution_blocked`, outcome `unknown`. |
| `live_result.repaired.json` | `LiveResult` | A compile error, then a repair that passes, with lineage. It is consistent, but with the L1 registries `is_live_repairable` is false for its first attempt, so a controller could not yet make that repair. |

## Key rules

- **Separate families, one tag each.** `record_family` dispatches a stored JSON object on its single top-level tag. Missing, multiple or unsupported tags are refused.

  | Tag | Family | Supported version |
  | --- | --- | --- |
  | `schema_version` | M1 verification | `"3"` |
  | `generation_schema_version` | M2 generation | `"1"` |
  | `repair_schema_version` | M3 repair | `"1"` |
  | `live_schema_version` | live result | `"1"` |
  | `isolated_schema_version` | isolated verification and its receipt | `"1"` |

  Some stored files carry no tag: configuration and profile snapshots, `public_task.json` and `feedback.json`. L4's manifest will wrap the snapshots under the live tag. A run's family is therefore its **manifest's** family, not the family of each file. For example, an offline repair run also contains generation-family requests and responses, M1 verification records and untagged files. A reader checks the manifest family first, then expects a specific record for each file name. Applying `record_family` to the 49 JSON files of five fresh offline runs found no ambiguous or refused file (see the L1 handoff).
- **Profile.**
  - Model, effort and API are fixed by C16/C19, and any other value is rejected.
  - Settings are an allowlist, so sampling controls, thinking configuration and every other setting are rejected. L2 must re-check this list against the official documentation before the first call.
  - The key's environment variable name (`ANTHROPIC_API_KEY`) is the only credential detail in the contract. Configuration keys that look like credentials are refused without echoing their value, and `secret_like_problems` scans records for key-like text.
- **Limits.** `LiveLimits` is a separate type from the offline `RepairLimits`, and the offline 180 s defaults are unchanged.

  | Limit | Proposed ceiling |
  | --- | --- |
  | Inference calls | 3 (2 repairs), 0 retries |
  | Token-count preflight calls | 3, one per inference call, counted separately |
  | Input tokens per call | 16,384 |
  | Output tokens per call | 8,192, including thinking |
  | Time | 90 s per call, 600 s per trajectory |
  | Transport content | 2 MiB per response |

  The byte and evidence limits keep their offline values. Each value may be lowered, never raised.
- **Spend.** Values are integer micro-USD. At the dated $4 / $20 per Mtok rates the worst case is exactly **688,128 µUSD** (about US$0.69), which the proposed US$1 trajectory reservation covers. The estimate from reported usage is recorded separately and is null when usage is unavailable.
- **Execution gate.** `execution_gate` returns a blocked reason unless the policy version is adopted *and* the profile's digest is qualified. Both registries were empty in L1, so the result was always `no_adopted_policy`. Since the LD-D5 registry enablement (November 30, 2026; [handoff](../../reviews/M3L3_REGISTRY_HANDOFF_R1.md), approved with non-blocking issues in [review R1](../../reviews/M3L3_REGISTRY_REVIEW_R1.md)) they hold exactly policy `"1"` and the daemon-bound single-Mac profile `f7a96dc7…`; every other profile, including these examples' placeholder profile, is `profile_unqualified`. The examples above are unchanged and still show the L1 state.
  - A blocked result has no process, no receipt and no host fallback.
  - The M1 verifier's model-generated refusal is unchanged.
- **Isolated evidence.**
  - `IsolatedVerificationResult` reuses M1's `StageResult`, `CheckerSummary` and category meanings, but it is not a `VerificationResult`. The offline repair validators therefore reject it.
  - **Stage status follows the process facts, in M1's order.** A spawn or capture failure is `tool_error`; then a timeout is `timeout`; then any other signal is `tool_error`; then a non-zero exit is `failed`; otherwise the stage is `ok`. M1's "exited 0 but produced no output" is also `tool_error`. A `tool_error` stage is only ever `infrastructure_error`. Simulation runs only after a successful compile.
  - **The checker follows the trusted verdict rule.** A pass needs exactly one result marker (`result_lines == 1`), every expected check and zero errors. A mismatch needs a marker and at least one error. `expected_checks` is always positive. The host binds it to the trusted checker's count; for `adder4` that is 256.
  - **Canonical process records** follow the runner (`tools/process.run_process`). A normal exit is a non-negative `exit_code` with `signal` null. A killed process has `exit_code` null and a positive `signal`. A record never has both, never a raw negative return code, and never an empty `spawn_error`. A record with no exit code, signal, timeout or spawn error is rejected. So a definite `compile_error` always has a real non-zero normal exit ([review R2](../../reviews/M3L1_CONTRACTS_REVIEW_R2.md), M3L1-R2-I1).
  - **One log namespace.** A stage's process runs its tool (`iverilog` or `vvp`) and names `<stage>.stdout.log` and `<stage>.stderr.log`, where the stage is `compile` or `simulation`. The receipt imports exactly the logs of the stages that ran, and each stage's tool version equals the receipt's.
  - A pass, compile error or mismatch needs a host receipt covering the same bytes. A worker whose cleanup did not complete is `infrastructure_error`.
  - **Malformed values are problems, not exceptions.** Nested types are checked before any use, and text must be valid UTF-8, so a lone surrogate is rejected before hashing. Valid non-ASCII text is accepted.
- **Consistency is not authority.** A stored receipt grants nothing.
  - **`isolated_authority_problems(result, *, candidate_sha256, trusted_files, expected_checks, profile, …)`** binds a result to the host's own launch context: the staged bytes, the trusted-file hashes, the trusted checker count and the **profile the host selected**. The receipt's profile ID and digest, image digest, tool versions and enforced limits must equal that profile's values, and the registries must contain both the policy and the profile digest.
  - **`is_live_repairable`:** a model-generated compile error or mismatch with consistent receipt evidence that also passes `isolated_authority_problems` with the host context. It fails closed: without that context, or with the empty L1 registries, it is false.
  - **`has_repairable_live_evidence`:** the consistency half only, used to validate stored lineage.
  - **Offline `is_repairable`:** unchanged, and still rejects model-generated records.
- **Input-token preflight.** It is derived from each attempt's counts:

  | Count calls | Counted tokens | State | Possible stops |
  | --- | --- | --- | --- |
  | 0 | none | not counted | `prompt_budget_exceeded` (byte budget), `deadline_exceeded`, `artifact_budget_exhausted` |
  | 1 | none | count failed | `token_count_failed` |
  | 1 | over `max_input_tokens` | over limit | `prompt_budget_exceeded` |
  | 1 | within the limit | within limit | `deadline_exceeded`, `artifact_budget_exhausted` |

  Only a within-limit request may be sent. Attempt 0 may also be prepared and never sent, so a run can end with zero inference calls. Its usage totals are then 0 and its estimate 0. That is truthful, because nothing was invoked, and no inference is invented. `repairs_invoked` counts invoked attempts with index 1 or more. Token-count operations are not priced in the estimate, and the reservation is unchanged.
- **Identity and repeats.** Request, response and candidate IDs are unique across a trajectory.
  - Bytes already seen may appear again only as a halted `repeated_candidate` that names the earlier candidate with those bytes and has no verification. That attempt ends the trajectory.
  - A repeat that names a candidate with different bytes is rejected, as are a repeat of itself and completed verification of repeated bytes.
  - Extraction failures without bytes stay valid.

## Compatibility plan for L4 (L4a writer implemented; reader pending)

The L1 contract fixed these points. **L4a** (December 1, 2026; [handoff](../../reviews/M3L4A_SERVICE_HANDOFF_R1.md), pending review) implements the writer for both modes; the live reader and the legacy-reader refusal tests are **L4b**, under their own claim:

1. **Layout.** It mirrors the offline shape: `tasks/<task>/samples/<sample>/attempts/NNN/`.
   - **Each attempt directory holds:** `request.json` (M2 or M3 request), `response.json`, `candidate.json` (`RepairCandidate`), `candidate.v`, `feedback.json`, `isolated_verification.json` and, added in L2b (proposal LD-P17), `provider_calls.json`: the adapter's sanitized call records for that attempt's token count and inference. L2b writes the generate-only subset of this layout (`live_storage.py`); the full writer and the live reader remain L4 work.
   - **Imported worker logs** go under `isolated/`, never `verification/`. That directory holds M1 records in offline runs.
   - **As implemented in L4a** (`live_storage.py`): `feedback.json` exists only for repair attempts (index 1 and later), next to an M3 `RepairRequest`. `isolated_verification.json` and `isolated/<log>` exist only in `verify_isolated` runs, for attempts that reached verification; `isolated/` holds exactly the logs the host receipt lists, each checked against the receipt's hash, inside the attempt directory (`attempts/NNN/isolated/compile.stderr.log`, ...). A result the host could not bind to its own launch context is stored as the host's `unknown` / `infrastructure_error` record, with no receipt and no logs.
   - **Run files:** `manifest.json`, `public_task.json` and `result.json`.
2. **Manifest.**
   - Tagged `live_schema_version: "1"`. It embeds the `LiveRunConfig` snapshot, which contains no credential and no execution-profile body.
   - It records the Git state before any run file is written.
   - It also records the pricing date and the spend reservation.
3. **Readers dispatch by family.** The existing `inspect_run`/`inspect_repair_run` must refuse a live run, not reinterpret it, because its manifest family is live. A live inspector refuses offline runs the same way. A regression test should show both refusals when L4 adds the reader.
   - **As implemented in L4b** (`live_inspection.inspect_live_run`, [handoff](../../reviews/M3L4B_INSPECT_CLI_HANDOFF_R1.md), pending review): the live reader checks the manifest's family first and refuses an offline, untagged or ambiguous manifest before reading anything else. The offline readers are unchanged: they refuse a live run because its `result.json` is not their result family (`inspect_run`: not a generation-schema-1 result; `inspect_repair_run`: does not load as a `RepairResult`), before interpreting any record. `tests/unit/test_live_inspection.py` shows all three refusals. A complete live inspection is consistency only and grants no execution authority. After [review R1](../../reviews/M3L4B_INSPECT_CLI_REVIEW_R1.md) ([correction handoff](../../reviews/M3L4B_INSPECT_CLI_HANDOFF_R2.md), pending re-review) it also re-derives each candidate from its stored response with the pure extraction, interface and admission helpers, binds every request's task to `public_task.json`, checks the manifest's exact keys, types and layout version, rebuilds the recorded execution profile and requires its digest (stored consistency, without consulting the registries or today's runtime), and loads each call record as the adapter's exact `LiveCallRecord` with its operation, SDK-call count, outcome, preflight count and usage tied to the attempt. After [review R2](../../reviews/M3L4B_INSPECT_CLI_REVIEW_R2.md) ([correction handoff](../../reviews/M3L4B_INSPECT_CLI_HANDOFF_R3.md), pending re-review) it opens candidate bytes only at the attempt's own contained `candidate.v` layout path, checked before any read, and binds the inference record's outcome to the stored response: `ok` for a successful response, the failure kind's error code for an error response, with the service's `internal_error` normalization accepted.
4. **Old evidence keeps its meaning.**
   - M1 schema 3, M2 generation 1 and M3 repair 1 records are never rewritten or upgraded.
   - Replayed live output stays `model_generated` and needs a fresh isolated verification before any new execution claim.
5. **Shared code.** L4 extracts narrowly shared helpers only where needed (atomic writes, bounded reads). It does not copy the offline controller or storage.

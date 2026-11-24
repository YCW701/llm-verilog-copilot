# M3 Live Demo L1 Implementation Handoff R1: Live Contracts and Gate Design

**Date:** November 23, 2026
**Slice:** live demo L1, the first slice of [M3_LIVE_DEMO_PLAN](../milestones/M3_LIVE_DEMO_PLAN.md). It is an extension of M2/M3, not a new milestone.
**Implementer:** Claude Code
**Builds on:** [M3_REVIEW_R2](M3_REVIEW_R2.md), the offline software approval, and the plan's §3, §4, §5, §6 and §10.
**Status:**
- **This slice:** implemented and handed off. Independent verification by Codex is pending (rule 11), and nothing is adopted by the team.
- **Unchanged by this slice:** full M3 is still not complete. Physical FPGA AC13/AC14 (G1, Q11) and the Q02/Q05 questions remain open.

## 1. Scope and changed files

L1 is **additive**. It adds new files and narrow document entries, and edits no approved module. A before-and-after SHA-256 inventory of every file under `src/`, `tests/`, `pyproject.toml` and `docs/contracts/generation_v1/` shows the 96 earlier files byte-identical. The only additions are the three new code files below.

| File | Change |
| --- | --- |
| `src/verilog_copilot/live_models.py` | New. It holds pure records and validators and imports only `models` and `repair_models`. SHA-256 `448497f85bfb30f811ecad67d03ad5376449ff4d83e4faff63eb413a26dcfd9f`. |
| `tests/unit/test_live_models.py` | New, 177 tests. SHA-256 `4cefabf004261b47ee6ccf7cbf74fe2d23699d25d964ffac196b7f9f41ae1ca1`. |
| `tests/unit/live_examples.py` | New. It builds the examples deterministically and has a `--write` option. SHA-256 `d243726a56fe219f4f23d246817b8742df7d8e9f16afd979edc98f0852b60835`. |
| `docs/contracts/live_demo_v1/` | New: `README.md` (the rules and the L4 compatibility plan) plus 12 generated JSON examples. |
| `docs/DECISIONS.md` | One appended sub-block at the end of §10: LD-P7–LD-P12 plus the Q02/Q05 recommendations. Existing rows, including Q02 and Q05, are unchanged. |
| `docs/reviews/M3L1_CONTRACTS_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One status line and one handoff row. |
| `docs/ROADMAP.md` | My claim row (now released) and one dated status sentence. |

**Not changed:**
- **Approved modules:** `models.py`, `repair_models.py`, `config.py`, the controllers, storage, tools, CLI, `pyproject.toml`, the trusted fixtures, the registry and every earlier test.
- **Other documents:** README, the M3 plan, the live demo plan and every historical report.

**Not done:** no SDK or UI was added, nothing was installed, no API call was made, no model-generated RTL was executed, and nothing was committed or pushed.

**UI UX Pro Max:** this skill is for L5. It was not used in L1, which has no interface.

## 2. What L1 freezes, by the plan's required topics

**Mock-only configuration.**
- `LiveRunConfig` is a separate private configuration: task, mode, output directory, an optional execution-profile ID, profile, limits and spend.
- It has no fixture-sequence, mock-case, replay or credential field.
- The loader rejects `fixture_sequence_id`, `mock_case_id`, `replay_source` and `sequence` with a specific reason. It rejects credential-like keys at any nesting level without echoing the value.
- Offline `REPAIR_ALLOWED_PROVIDERS` (mock only) and `config.ALLOWED_PROVIDERS` (mock and replay) are unchanged, and a test pins both.
- The two config validators reject each other's types.

**Live identity and settings.**
- `LiveModelProfile` is fixed at `anthropic` / `messages` / `claude-opus-5-5` / `high` (C16/C19); any other value is rejected.
- Request `settings` are exactly `(("effort", "high"), ("max_output_tokens", <limit>))`. The unchanged M2/M3 fingerprints therefore cover them, and a test shows that changing the effort changes the fingerprint.
- Sampling controls, `thinking` and every other setting are rejected by an allowlist.
- `check_live_response` adds live identity to the M2 response rules: kind `live`, model label, no replay source, usage either the provider's report or null (never simulated), and output tokens within the cap.

**Live limits.**
- `LiveLimits` is a distinct type with the LD-P5 ceilings, which can be lowered but not raised:

  | Limit | Ceiling |
  | --- | --- |
  | Inference calls | 3, with 2 repairs and 0 retries |
  | Token-count calls | 3, one per inference call, counted separately |
  | Input tokens per call | 16,384 |
  | Output tokens per call | 8,192 |
  | Time | 90 s per call, 10 s per token count, 600 s per trajectory |
  | Transport content | 2 MiB |

- The offline byte and evidence limits are retained. A test pins them equal to `DEFAULT_REPAIR_LIMITS` and pins the offline 180 s deadline as unchanged.

**Spend.**
- `SpendPolicy` holds the proposed US$25 / US$5 / US$1 values in integer micro-USD, with a dated `PricingSnapshot` (US$4 / US$20 per Mtok, checked November 23).
- `worst_case_inference_microusd` gives exactly **688,128 µUSD**, about US$0.69; a test pins it. A reservation below that figure is rejected.
- These are proposals for Q02, not approved spend.

**Isolated permission.**
- `ExecutionProfile` encodes the plan §5 targets.
- `execution_gate` requires an adopted policy version *and* a qualified profile digest. Both registries are **empty** while Q05 is open, so the gate always returns `no_adopted_policy`.
- A blocked result is `unknown` / `execution_policy_blocked`, with a `blocked_reason`, no process, no receipt and no host fallback.
- `isolated_authority_problems` binds a result to the host's own staged hash, trusted-file hashes and the registries; the stored record is never trusted.

**Team-authored-only repairability.**
- Offline `is_repairable` is unchanged. A test shows it still rejects a model-generated M1 record.
- The separate `is_live_repairable` requires all of these:
  - a completed, model-generated compile error or mismatch;
  - a consistent isolated record and a receipt for the same bytes;
  - an adopted policy and a qualified profile.
- With the L1 registries it is always false.
- `has_repairable_live_evidence` is the consistency half, used to validate stored lineage.

**Schema-3 storage constraint.**
- `IsolatedVerificationResult` and `ExecutionReceipt` carry their own `isolated_schema_version: "1"`.
- They reuse M1's `StageResult`, `CheckerSummary` and category meanings, but are never `VerificationResult`s. A test shows the offline `check_repair_attempt` rejects one placed in its `verification` field.
- M1 schema 3 and the M1 model-generated refusal are untouched.
- A pass, compile error or mismatch requires a receipt, complete capture, no tool signal other than a timeout kill, and completed cleanup. Otherwise the outcome must be `infrastructure_error`.

**Legacy-reader compatibility.**
- `record_family` dispatches on exactly one top-level tag (M1 `"3"`, generation `"1"`, repair `"1"`, live `"1"`, isolated `"1"`). It refuses missing, ambiguous and unsupported tags. Real stored runs also hold untagged files (`public_task.json`, `feedback.json`), and repair runs hold generation-family files. A reader therefore dispatches on the manifest's family first, then on file names; see the evidence in §3.
- Every existing `generation_v1` example dispatches to its original family; the three untagged ones remain untagged.
- The live layout keeps isolated evidence in `isolated_verification.json` and `isolated/`, never in the offline `verification/` directory.
- The writer and reader, and the regression tests showing that old and new inspectors refuse each other's runs, are **L4**. The plan for them is in the contract README.

**Attempt and result envelope.**
- `LiveAttempt` and `LiveResult` (`live_schema_version: "1"`) cover lineage, per-attempt token-count calls and counted input tokens, provider usage (null when unavailable), totals, the reservation and a derived estimate.
- Stop reasons are the eight offline reasons plus `generated_not_verified` and `execution_blocked`. They are disjoint from every category value, and a test pins this.
- `check_live_result` also scans the result for credential-like text.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. The options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_live_models.py` | **177 passed** |
| Same, with `PATH=/usr/bin:/bin` | **177 passed**. No test needs Icarus. |
| Full suite | **1612 passed** in 100.03 s (1435 earlier + 177 new). It needs process-table access for the existing signal tests, as before. |
| `PATH=/usr/bin:/bin` + full suite | **1521 passed, 91 skipped** in 34.95 s (1344 + 177). Every skip is "iverilog and/or vvp not found on PATH"; there are no other skips. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/live_examples.py --write` | Wrote the 12 examples. The golden test requires byte equality with the builder. |
| SHA-256 inventory before and after | The 96 earlier files are identical; the 3 new files were added. |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

**Evidence type.** Every L1 test is pure and offline, so no test uses REAL execution.
- The isolated results are hand-built records, not executions.
- The tests that need a qualified profile pass explicit **test** registries through keyword arguments; the module's registries stay empty, and a test pins this.
- One test starts a Python subprocess only to confirm the import boundary.

**Sensitivity.** A scratch copy of `src`, `tests` and `docs/contracts` was used, with `PYTHONPATH` pointed at the copy and Icarus off the path. Each mutant changes one line of `live_models.py`.

| Mutant | Live-test result |
| --- | --- |
| Control (no change) | 177 passed |
| `execution_gate` ignores profile qualification | 1 failed |
| `is_live_repairable` ignores both registries | 1 failed |
| Settings accept names outside the allowlist | 5 failed |
| A pass is allowed without clean capture or cleanup | 3 failed |
| The loader skips the credential and fixture key screen | 6 failed |
| The policy registry is pre-adopted | 2 failed |
| The receipt-to-candidate hash binding is dropped | 1 failed |

**Two further mutants** were run separately, with their own control (177 passed):

| Mutant | Live-test result |
| --- | --- |
| `has_repairable_live_evidence` drops its `attempt.origin is not model_generated` line | **177 passed: the mutant survives.** The rule is still enforced. `has_repairable_live_evidence` first calls `check_live_attempt`, which rejects any origin other than `model_generated` and requires an origin whenever provenance succeeded. That line is redundant defence, so no test isolates it. |
| `check_live_result` skips the stop-reason consistency check (`elif result.stop_reason not in expected` becomes `elif False`) | **1 failed.** A test catches it directly; it is not masked. |

The mutation scripts are scratch only, not part of the repository:
- `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1/mutants.py`
- `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1/mutants_layered.py`

**`record_family` on real stored runs.** This is REAL evidence. I made five fresh offline runs into scratch directories with the approved commands:

| Run | Exit code |
| --- | --- |
| `generate --provider mock --case raw-correct --mode verify` | 0 |
| `generate --provider replay` of that response, `--mode generate-only` | 3 |
| `repair --sequence pass-first` | 0 |
| `repair --sequence wrong-behavior-then-correct` | 0 |
| `repair --sequence syntax-error-then-correct` | 0 |

A scan applied `record_family` to all **49** stored JSON files. **None was ambiguous or refused.** Each file mapped to exactly one family or was untagged:

| Run kind | File | Family |
| --- | --- | --- |
| generate | `manifest.json`, `result.json`, `trajectory.json`, and the attempt's `candidate.json`, `request.json`, `response.json` | generation |
| generate | `verification/verification.json` | M1 verification |
| generate | `public_task.json` | untagged |
| repair | `manifest.json`, `result.json`, `trajectory.json`, and every `candidate.json` | repair |
| repair | attempt `000/request.json` and every `response.json` | generation |
| repair | attempt `001/request.json` | repair |
| repair | every `verification/verification.json` | M1 verification |
| repair | `public_task.json` and `feedback.json` | untagged |

So the family of a single file is not the family of its run. A repair run legitimately contains generation-family requests and responses and untagged files. The contract README and LD-P12 now say this precisely: a reader first checks the run manifest's family, then expects specific records by file name. The scan script is scratch only: `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1/family_scan.py`.

## 4. Limitations and open items

- **Proposals only.** LD-P7 to LD-P12 and the profile targets await Codex review and team adoption.
- **Q02 is open:** account access, data use and spend. No paid call is authorized.
- **Q05 is open:** no runtime is qualified, and the registries are empty.
- **The settings allowlist has not been re-checked against the live documentation.** L2 must confirm the Opus 5.5 request parameters, including how effort and `max_tokens` map, before the first call. I did not fetch the documentation in this slice.
- **Untested enforcement.** The profile targets (1 CPU, 512 MiB, 64 processes, 256 MiB scratch, runtime-default seccomp) are qualification targets from the plan. Nothing here shows they are achievable or sufficient. That is L3.
- **Examples are illustrations.** The placeholder image digest, receipts and the "pass" are invented. They are not evidence of isolation, model quality or cost.
- **L4 work.** The writer, reader, manifest record, Git-state capture, spend ledger and run lock are specified as a plan only. In particular, the existing inspectors have not yet been shown to refuse a live run directory, because no live run directory exists.
- **Historical M1 records.** `record_family` accepts only the current versions, so an M1 schema "1" or "2" record is refused as unsupported rather than read. That is deliberate, but a historical reader would need its own dispatch.
- **Not exercised:** Linux, a clean install and any optional-dependency absence beyond "the SDK is never imported".
- **Carried from M3:** M3-P9 is proposed, M3C-R1-N2 is deferred, and the reservation, estimate and parent-path limits are unchanged. G1 (AC13/AC14) is open.

## 5. Next step and ownership

Codex reviews L1 and saves `M3L1_CONTRACTS_REVIEW_R1.md`. After approval, the plan allows L2 (adapter and generate-only path; paid calls only after Q02) and L3 (isolated worker qualification; execution only after Q05) under disjoint claims. My ROADMAP claim is released.

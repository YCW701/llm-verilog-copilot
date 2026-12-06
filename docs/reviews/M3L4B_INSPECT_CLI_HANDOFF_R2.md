# M3 Live Demo L4b Handoff R2: Inspector Corrections for Review R1

**Date:** December 1, 2026
**Addresses:** [M3L4B_INSPECT_CLI_REVIEW_R1](M3L4B_INSPECT_CLI_REVIEW_R1.md) (CHANGES REQUIRED): Important M3L4B-R1-I1, I2 and I3. Earlier handoff: [M3L4B_INSPECT_CLI_HANDOFF_R1](M3L4B_INSPECT_CLI_HANDOFF_R1.md).
**Implementer:** Claude Code
**Status:** corrections implemented and tested by Claude Code. Codex re-review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call, no real model output, no commit or push.
- No change to the writer, service, adapter, CLI, isolation backend or any offline module: `cli.py`, `live_service.py`, `live_storage.py`, `test_cli_live.py` and `test_live_verify_icarus.py` keep their R1 hashes. Every fix is in the reader. The stored run format is unchanged, so no layout or compatibility change is needed.
- The reader still runs no model, no HDL tool and no container, and consults neither the registries nor today's runtime.

## 1. Corrections

All three are in `live_inspection.py`. Each check compares records already stored in the run.

**M3L4B-R1-I1 — task, response, extraction, candidate and provenance.**
- **Derivation.** `_derivation_problems` re-derives each candidate from its stored response, using the reviewed pure helpers:
  - `classify_response`, then `extract_rtl` / `extracted_bytes`;
  - `validate_interface` against that request's task;
  - `screen_candidate_rtl`.

  The stored candidate must then be exactly that derivation: extraction status, sha256 and size; `candidate.v` equal to the extracted bytes; interface, admission and origin as those bytes give them. A provider-failure response must have no candidate and the recorded category.
- **Task.** Every request's task, repairs included, must equal `public_task.json`.
- **Candidate fields.** `candidate.json` must also match the result's trajectory and task. Its provenance must be exactly the live-response provenance of the manifest's adapter. `candidate.v`'s actual size must equal `candidate_size`.

**M3L4B-R1-I2 — manifest version, exact types and execution identity.**
- **Shape.** The manifest, `config`, `spend`, `adapter` and `execution` must each have exactly their field sets, and `layout_version` must be the supported `"1"`.
- **Exact types.** Comparisons use canonical JSON, so `2.0` is not `2` and `true` is not `1`. `expected_checks` must be a positive integer.
- **Config.** `config.execution_profile_id` must equal the recorded profile, and be null for generate-only.
- **Profile digest.** The recorded identity (profile ID, policy, runtime, engine, image, both tool versions) is rebuilt into an `ExecutionProfile` with the policy's fixed controls. It must pass `check_execution_profile` and **reproduce the recorded digest**.
- **Receipts.** Every receipt's profile ID and digest, policy, image, tool versions and trusted files must equal the manifest's. Its enforced limits must equal the rebuilt profile's.
- **No live lookup.** This is stored consistency only: a copied historical run from another host is judged by its own record, not by the registries or the current machine.
- **Other fields.** The adapter must be named, and every response must carry that adapter. Text fields, the timing numbers and the duplicated verification reserve are checked.

**M3L4B-R1-I3 — provider-call accounting.**
- **Exact type.** Each call record is loaded as the adapter's exact `LiveCallRecord`.
- **Operations.** An attempt holds exactly one `count_tokens` per preflight, then one `generate` (attempt 0) or `generate_repair` (repairs) when invoked, in that order.
- **Counts and outcome.** `sdk_calls` must be 0 or 1. A success made exactly one SDK request. The outcome must agree with the failure kind, and "interrupted" is refused in a completed run.
- **Preflight.** The count record's tokens and outcome must match the attempt's recorded preflight.
- **Usage.** The inference record's usage must equal the attempt's and response's when that usage is known.
- **Legitimate cases stay valid:** zero-SDK-call failures, unavailable usage, and failed or over-limit counts.

**Test double (Codex's "normalize/declare any fake-provider test shape").** In `tests/unit/test_live_service.py`, `FakeRecord` now builds the adapter's exact frozen `LiveCallRecord`; a token count without a count is a connection failure, as the adapter records it. One test that edited a record in place now uses `dataclasses.replace`. Both changes were named in the claim before editing. No assertion was weakened.

## 2. Changed files

| File | Change | SHA-256 (R1 → R2) |
| --- | --- | --- |
| `src/verilog_copilot/live_inspection.py` | I1–I3 checks | `c5aa9a4a…` → `5306450b68a343cc999221c76bf9e7a144040471cb1104ce33c695b6d33d8de1` |
| `tests/unit/test_live_inspection.py` | 22 contradiction regressions, the rebuilt-task-request regression, 6 controls (4 fake-provider edge cases, 2 with actual adapter records); one needle updated for the new call-record message | `2ebc3e8c…` → `f37f0ecb41f2a8fb647682b56082817166efa3159055b2f594c889c1597bd5a2` |
| `tests/unit/test_live_service.py` | `FakeRecord` → exact `LiveCallRecord`; one in-place edit → `replace` | `1e63dea4…` → `29c82cfaa610aef8520a14fb8f4b7763f121517044cde4ed5e73c3537d438748` |
| `docs/contracts/live_demo_v1/README.md` | The L4b reader item | — |
| `docs/DECISIONS.md` | One dated LD-P24 revision note | — |
| `docs/reviews/M3L4B_INSPECT_CLI_HANDOFF_R2.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — |

## 3. Evidence

**Environment:** as in R1. Nothing was installed, built or pulled.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l4br2`; logs in `$S/runs/`, runner `$S/runall.sh`.
- **Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs/<name>-tmp`, run one suite after another.

| Selection | Result |
| --- | --- |
| Whole suite, Docker and Icarus | **2214 passed** (2185 at R1 + 29 new: 22 contradictions, 1 rebuilt-task request, 6 controls) |
| Whole suite, `PATH=/usr/bin:/bin` | **2119 passed, 95 skipped**. Every skip is "iverilog and/or vvp not found on PATH" |
| Whole suite, SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2087 passed, 127 skipped**. Every skip is the missing optional SDK; the two new actual-adapter controls are among them |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2181 passed, 33 skipped**. Every skip is "isolation tests disabled" |
| After the runs | **0** labelled worker containers; no new `.pytest_cache` |

**The regressions fail against the reviewed inspector.** `$S/mut/old-inspector/src` is a copy of `src/` with the R1 `live_inspection.py` (`c5aa9a4a…`, hash-checked); `tests/` and `sandbox/` are symlinked in. It is run with `-o pythonpath=$S/mut/old-inspector/src tests/unit/test_live_inspection.py`, and gives **23 failed, 46 passed**:
- the 23 failures are exactly the 22 contradiction cases and the rebuilt-task request;
- the 46 passes include all 6 new controls and every R1 test.

The full Docker suite includes the unchanged combined real-adapter + real-worker test. It still asserts a complete inspection, so records written by the actual adapter pass the stricter call checks.

**Not run:** any live API call, `live-verify` with a real key, or real model output.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L4B-R1-I1 | **Claimed fixed** | 4 re-hashed contradictions (response without RTL, candidate size, candidate trajectory, provenance adapter) plus the rebuilt repair request for another task description each give `complete=False`; the last reports exactly that one problem. |
| M3L4B-R1-I2 | **Claimed fixed** | 10 contradictions: layout version, float limit, float checker count, image, policy, compiler, simulator, daemon, engine, configured profile. |
| M3L4B-R1-I3 | **Claimed fixed** | 8 contradictions: unknown operation, `generate` on a repair, `sdk_calls=7`, input usage, output usage, token count 601, outcome without failure kind, a boolean `sdk_calls`. Records written by the actual adapter (success, missing key) and by the combined real-adapter + real-worker run still inspect complete. |
| M3L4A-R1-N1 | Fixed (verified in R1) | The combined test is unchanged and still asserts a complete inspection. |

**Re-review acceptance:**
- Every targeted contradiction returns `complete=False` with no display result.
- No case raises, calls a model, runs an HDL tool or reads unbounded.
- Untouched runs keep inspecting complete: generate-only, repaired, budget, repeat, unknown, unbound, zero-SDK-call, unavailable usage, failed and over-limit counts, and actual adapter records.
- The family, symlink, inventory and CLI tests are unchanged and pass.

## 5. Limitations

- The rebuilt-profile check assumes the policy's fixed controls (the only controls a qualified profile can have). A future profile with different controls would need its controls recorded in the manifest, a writer change under its own claim.
- Usage cannot be cross-checked when the response's usage is unavailable. The record's own tokens are then accepted, as unknown usage must stay valid.
- The inspector still proves consistency, not origin: a run fabricated consistently from scratch would inspect complete. As the review notes, authenticating fabricated runs is out of scope, and inspection still grants nothing.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L4b R1 corrections" is **released**. Next is Codex's re-review (`M3L4B_INSPECT_CLI_REVIEW_R2.md`). L5 waits for it.

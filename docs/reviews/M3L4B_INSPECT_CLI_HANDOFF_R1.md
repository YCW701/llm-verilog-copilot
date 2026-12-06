# M3 Live Demo L4b Handoff R1: Live Inspector, Legacy-Reader Refusals and `live-verify`

**Date:** December 1, 2026
**Slice:** L4b, the second of two L4 parts.
**Implementer:** Claude Code
**Implements:** [M3L4A_SERVICE_REVIEW_R1](M3L4A_SERVICE_REVIEW_R1.md) §5, including its non-blocking M3L4A-R1-N1, within adopted LD-D4 and LD-D5.
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call.
- `live-verify` was never run with a key. Its tests replace the provider, or use the real adapter on mocked HTTP.
- No real model output was executed. The real-container tests run the **reviewed fixture texts**, from a fake provider or from the real adapter over a mock transport, labelled `model_generated` by the service.
- No commit, push, image build or pull.
- No change to `live_service.py`, `live_storage.py`, `live_feedback.py`, `live_models.py`, the isolation backend, `sandbox/` or any offline module. The L4a files keep their L4a handoff hashes; `generation_storage.py` and `repair_storage.py` are identical to HEAD `5d02350`.

## 1. What changed

**Live inspector (`live_inspection.py`, new).** `inspect_live_run(root) -> LiveInspection(complete, files, problems, result)`, read-only. It never raises for hostile content.

1. **Family first.** `manifest.json` must carry the live tag. An offline, untagged, ambiguous or unsupported manifest is refused before anything else is read.
2. **Inventory.** It refuses any symlink or non-regular object and any leftover temporary file. Every file must be listed exactly once in `result.json`, with an unchanged sha256, within the recorded artifact budget. A run without `result.json` is reported incomplete. Reads reuse `repair_storage`'s bounded, no-follow, strict-JSON, exact-type helpers.
3. **Result and bindings.** The result must pass `check_live_result`; an invalid result is not traversed. Then the stored records are bound to it:
   - **Manifest:** names the result's IDs, mode, model profile, limits, spend, and the attempt-0 prompt and fingerprint. In `verify_isolated` runs, its execution context (profile digest, trusted files, checker count) must match every receipt.
   - **Request:** its type, live identity, IDs and fingerprint; for a repair, also its parent and feedback hash.
   - **`feedback.json`:** equals the request's feedback.
   - **`provider_calls.json`:** belongs to the request, with one count per preflight and one inference per invoked request.
   - **Response and candidate:** match the attempt, and `candidate.v` has its hash.
   - **A repair's previous candidate:** is its parent's stored bytes.
   - **Isolated evidence:** the stored isolated record equals the result's, and `isolated/` holds exactly the receipt's logs and hashes.
4. **Never authority.** `result` is returned for display only. A complete inspection grants no pass, no repairability and no execution permission. For example, a stored unbound record inspects complete and `is_live_repairable` is still false.

**Legacy-reader refusals.** These are tests only; the offline readers are unchanged. For both a generate-only and a repaired `verify_isolated` run:
- `inspect_run` refuses with "not a generation-schema-1 result";
- `inspect_repair_run` refuses because the result does not load as a `RepairResult`.

Neither interprets any record. The live reader refuses a real offline `generate` run.

**`live-verify` command (`cli.py`).** `live-generate` and `live-verify` share one path into `run_live_demo` (`_cmd_live`), with no repair logic in the CLI. The order is:
1. Without `--allow-paid-call`, nothing happens.
2. The configuration's mode must match the command; each command refuses the other mode.
3. **`live-verify` measures the host** (`_host_verifier`: `find_docker`, then `proposed_profile` with its trusted versions probe), before any reservation.
4. The service refuses a closed gate with exit 2. A note says when no runtime or image was found.

The exit codes follow offline `repair`: 0 pass, 1 definite final failure, 3 unknown (or an unexpected host-side isolation error), 2 refused, and 130/143/129 when interrupted, with the reservation left open. The summary lists every attempt and the profile digest. `live-generate`'s behaviour and messages are unchanged, except that it now refuses a `verify_isolated` configuration by name.

**M3L4A-R1-N1 (combined regression).** `tests/integration/test_live_verify_icarus.py::test_the_real_adapter_and_the_real_worker_repair_a_compile_error` runs the actual `AnthropicProvider` and SDK over an `httpx2.MockTransport` (fake test key, nothing leaves the process) with the real qualified worker. It covers compile error → sanitized repair → pass. It asserts:
- exactly 2 token counts and 2 inferences;
- each with `claude-opus-5-5`, `max_tokens` 8192 and effort high;
- lineage, and host-bound receipts on the measured profile;
- the **actual outbound repair body** contains `candidate.v line 8` and none of the private terms, nor the key;
- a settled ledger, and an inspection that comes back complete.

It skips without the optional SDK or the qualified runtime.

## 2. Changed files

| File | Change | SHA-256 |
| --- | --- | --- |
| `src/verilog_copilot/live_inspection.py` | New | `c5aa9a4a6283f6dc1f8b285bdee745433f9b2efce74c91edd1c3d5f2c57710f0` |
| `src/verilog_copilot/cli.py` | `live-verify`, `_host_verifier`, the shared `_cmd_live`, docstring | `a752f37d…` → `daba05a9039b19897f3de1ede5ce69d6a292fa3544261538adcbfeccab3546d4` |
| `tests/unit/test_live_inspection.py` | New: 40 tests | `2ebc3e8c08ce8e48b8d86604250b34a720cf86a6f8414ffe88c968bc393702d5` |
| `tests/unit/test_cli_live.py` | 9 `live-verify` tests appended; the existing 20 are unchanged | `00faa829…` → `18192519f76bb562177ce9210822ecbcc1d30f9a088f3fbbbcf08f4686ba9abb` |
| `tests/integration/test_live_verify_icarus.py` | One appended test (M3L4A-R1-N1) | `a5a942e2…` → `c74b08b17d292b95731f57983d995377a989988e4894b0d833cc5b06f57b030e` |
| `docs/contracts/live_demo_v1/README.md` | The reader item of the L4 compatibility plan | — |
| `docs/DECISIONS.md` | One appended L4b sub-block: LD-P24, LD-P25 (proposed) | — |
| `docs/reviews/M3L4B_INSPECT_CLI_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — |

## 3. Evidence

**Environment:** as in L4a (macOS arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0, Docker Desktop 29.9.3, existing worker image). Nothing was installed, built or pulled.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l4b`; logs in `$S/runs/`, runner `$S/runall.sh`.
- **Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs/<name>-tmp`, run one suite after another.

| Selection | Result |
| --- | --- |
| Whole suite, Docker and Icarus | **2185 passed** (2135 after L4a + 50 new: 40 inspector, 9 CLI, 1 real-adapter + real-worker) |
| Whole suite, `PATH=/usr/bin:/bin` | **2090 passed, 95 skipped**. Every skip is "iverilog and/or vvp not found on PATH" |
| Whole suite, SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2060 passed, 125 skipped**. Every skip is the missing optional SDK; the new combined test is one of them |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2152 passed, 33 skipped**. Every skip is "isolation tests disabled"; the 5 L4 real-container tests are among them |
| After the runs | **0** labelled worker containers; no new `.pytest_cache` |

**The new tests discriminate.** Each mutant is a copy of `src/` with one change, run with `-o pythonpath=$S/mut/<name>/src` against `test_live_inspection.py` and `test_cli_live.py` (69 tests):

| Mutant (one change) | Result | Caught by |
| --- | --- | --- |
| `no-family-check`: skip the manifest family refusal | 5 failed | the offline-run refusal and the four foreign/untagged/ambiguous/unsupported manifests |
| `no-manifest-binding` | 3 failed | other limit, other profile digest, other checker count |
| `no-calls-check` | 2 failed | calls of another request, an extra inference record |
| `no-feedback-binding` | 1 failed | edited `feedback.json` (re-hashed) |
| `no-receipt-logs` | 1 failed | a swapped log with its hash updated |
| `no-parent-bytes` | 1 failed | a fully consistent forgery: the repair request rebuilt around other previous text, with a valid fingerprint and the result updated. Inspection then reports exactly that one problem |
| `cli-no-mode-check` | 1 failed | each command refusing the other mode |
| `cli-measure-before-flag` | 5 failed | the no-flag test and the measurement-count assertions |

**Not run:** any live API call, `live-verify` with a real key, or real model output.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L4A-R1-N1: no persistent real-adapter + real-worker regression | **Claimed fixed** | The integration test above runs in the full Docker suite and skips cleanly with the SDK hidden or the isolation tests off (§3). |
| M3L3-R2-N1, M3L3REG-R1-N1 | Fixed in L4a (verified by M3L4A_SERVICE_REVIEW_R1) | Files unchanged. |

**Mapping to the review's full-L4 checks:**
- **Reader:** strict schemas and bounded no-symlink reads (inventory and hostile-JSON tests). All the cross-bindings, each forged with a re-hashed file, in 13 binding tests, including the manifest/execution context and a fully consistent previous-candidate forgery. Lineage, inventory/hashes, incomplete runs, and the no-authority rule.
- **CLI:** configuration and mode checks; ordering (no measurement or reservation without the flag; no spend on a closed gate); exits 0/1/3/2/130; recorded stops; offline commands unchanged (all earlier CLI tests pass).

## 5. Limitations

- **No real inference evidence exists.** LD-AC11 stays open until an authorized `live-verify` run with Q02 readiness and an explicit budgeted assignment.
- **Host measurement runs one trusted container** (the versions probe) before the gate decision, even when the run is then refused. It runs no candidate.
- The offline readers refuse live runs through their own result checks, not an explicit manifest-family check. That refusal is tested but relies on the result families staying disjoint.
- The inspector checks consistency, not that the run happened on this machine. A copied run from another host inspects complete; the receipt and manifest still say which profile produced it.
- L5 (webpage) and L6 (rehearsal) remain, as do FPGA G1 and AC13/AC14.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L4b" is **released**. Next is Codex's review (`M3L4B_INSPECT_CLI_REVIEW_R1.md`) and, with L4a, its full-L4 assessment. L5 starts only after that, under the ui-ux-pro-max workflow and its own claim.

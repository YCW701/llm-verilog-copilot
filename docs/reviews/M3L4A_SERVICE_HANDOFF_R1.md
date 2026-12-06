# M3 Live Demo L4a Handoff R1: Isolated Verification and Live Repair Service

**Date:** December 1, 2026
**Slice:** L4a, the first of two L4 parts: the live service's `verify_isolated` mode with bounded live repair, its storage, repair feedback, and the M3L3-R2-N1 backend fix. **L4b** (the live inspector, legacy-reader refusals and the CLI command) follows after this review, under its own claim.
**Implementer:** Claude Code
**Implements:** [M3L3_REGISTRY_REVIEW_R1](M3L3_REGISTRY_REVIEW_R1.md) §5 ("Claude may proceed to L4 under its own exact-file claim") and plan row L4 of [M3_LIVE_DEMO_PLAN](../milestones/M3_LIVE_DEMO_PLAN.md), within adopted [LD-D4](../DECISIONS.md#ld-d4--initial-messages-api-spending-policy-adopted-november-23-2026) and [LD-D5](../DECISIONS.md#ld-d5--single-mac-q05-icarus-execution-policy-adopted-november-30-2026).
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call, and no live CLI path was run.
- No real model output was executed. The real-container tests run the **reviewed synthetic fixture texts**, delivered by a fake provider. The service labels them `model_generated`, as it labels all live output, so they pass through the production model gate.
- No commit, push, image build or pull, and no change to the worker image, `sandbox/`, `tools/isolation.py`, `cli.py` or any offline module.
- No live inspector and no CLI command. `live-generate` still runs generate-only only; a `verify_isolated` configuration is still refused, now because no host verifier is passed.
- No change to LD-D4 or LD-D5 values, the registries or the L1 contract types.

## 1. What changed

**Backend fix (M3L3-R2-N1, `tools/isolated_simulation.py`).** Writing an imported log now checks the open, the write and the close. A failure is a new `LogWriteError`; `_finish` records it as `infrastructure_error` with the message "an imported log could not be written on the host", never "envelope malformed". A stage is recorded as run only after both of its logs were written. The receipt lists each log with the hash of the bytes the host wrote, not a re-read, so the import loop has no failure path left, and a partial file left after a failure is never part of the evidence. Cancellation still propagates. The stale "registries are empty" docstring is corrected.

**Service (`live_service.py`), verify_isolated mode.** Generate-only behaviour is unchanged. For `verify_isolated`:

1. **Before anything is reserved**, the caller must pass a `HostVerifier`: the profile the host measured from its runtime, the runtime and the trusted bundle. `execution_profile_id` must name the measured profile. A closed gate (unqualified profile, missing runtime, any profile change) is refused with `LiveConfigError`, so no paid call is made for a candidate that cannot be verified (LD-P20).
2. **Per attempt**: the L2b preflight, plus time for the whole verification. A count starts only with 143 s left, and the inference timeout keeps 121 s for verification (LD-P21). At most one count and one inference per attempt, no retries; attempt 0 uses `generate`, repairs `generate_repair`.
3. Each admitted candidate is verified **as `model_generated`**, even when its bytes equal a reviewed qualification fixture, in a private temporary directory outside the run.
4. **Host binding** (LD-P22): each log the receipt lists is read back (bounded, regular file) and hash-checked; a pass, compile error or mismatch must also pass `isolated_authority_problems` with the bundle's pinned hashes, its checker count and the measured profile. Evidence that does not bind becomes the host's own `unknown` / `infrastructure_error` record, with no receipt and no logs, and is never a pass or repairable.
5. **Stops**: pass; execution blocked (a gate closing during a run); a non-repairable outcome; two repairs used; repeated bytes (halted before verification); too little time or artifact budget (halted before verification, or stopped before preparing a repair).
6. **Repair**: needs `is_live_repairable` with the host context. The feedback comes from `live_feedback.build_live_feedback`; the request is the unchanged M3 `RepairRequest` / `rtl-repair-v1` with the fixed live model, settings and response bound (LD-P23).

**Feedback (`live_feedback.py`, new).** It adapts an isolated record to the reviewed offline sanitizer without relabelling it. Compile errors keep only diagnostics naming the staged candidate with a line inside it, rewritten to `candidate.v`. Private terms come from the host bundle and the record's argv. Mismatches give aggregate counts only. It reads no file and imports no tool, storage or provider code.

**Storage (`live_storage.py`).** `write_request` takes the M3 `RepairRequest` for repair attempts and checks the live model, settings and response bound for both request types. New:
- `write_feedback` writes `feedback.json`, for repair attempts only.
- `write_isolated` writes exactly the receipt's logs, each with its hash, under `attempts/NNN/isolated/`, then `isolated_verification.json`.
- `remaining_bytes` reports the budget left.

The final disk inventory and the hard artifact budget are unchanged.

**What a real run produced.** In a scratch run outside the suite, the real worker printed this for `syntax_error.v`:

```
/work/candidate/candidate.v:8: syntax error
/work/candidate/candidate.v:7: error: syntax error in continuous assignment
/work/trusted/tb_adder4.v:11: error: 'a' has already been declared in this scope.
/work/candidate/candidate.v:3:      : It was declared here as a net.
...
```

The repair request carried exactly two entries: `candidate.v` line 8 "syntax error" and line 7 "error: syntax error in continuous assignment". Testbench lines and continuation lines were dropped.

## 2. Changed files

| File | Change | SHA-256 |
| --- | --- | --- |
| `src/verilog_copilot/tools/isolated_simulation.py` | M3L3-R2-N1 (`LogWriteError`, hashes of written bytes) and the stale docstring | `259e538c…` → `10bc00ae4bc60c782da80a677b6702fe10d4cf6e48adae1f763d9d4be6c1e65e` |
| `src/verilog_copilot/live_feedback.py` | New | `1d5e47d72b3db42d977620c655de88f4af84ee6947b5864d120052e91a583d30` |
| `src/verilog_copilot/live_storage.py` | Repair requests, feedback, isolated record and logs, `remaining_bytes`, docstring | `b789dd71…` → `8dc18b49cd1a79489d0b9153c87024ce4371f82eb9cb796bfc53c6e3997867e6` |
| `src/verilog_copilot/live_service.py` | `HostVerifier`, the verify_isolated trajectory, host binding, reserves | `cbb1e7c2…` → `94a2e03d71cceb602c88adf708634e7b9ac5ef23b0839f7066b0692495d33caa` |
| `src/verilog_copilot/live_models.py` | One stale docstring sentence only (M3L3REG-R1-N1) | `d84e2412…` → `263e11b7f1e9ab440add0b6606d6a898c9221d613ad674fe73025ddc8ee4352f` |
| `tests/unit/test_isolation.py` | The exclusive-write test expects `LogWriteError`; 6 new N1 tests | `322b9340…` → `46e0a2611d3a47f0b014600486fae984cf538a90b4e81a77001b6eedcd253b81` |
| `tests/unit/test_live_service.py` | `test_verify_isolated_is_refused_before_anything_is_reserved` replaced by `test_verify_isolated_without_a_host_verifier_is_refused_before_anything_is_reserved` (same assertions, new reason) | `a5063238…` → `1e63dea4d5bec026e980336a43ce891bfe875636ff1d71e69654a9100174b448` |
| `tests/unit/test_live_models.py` | One stale comment only | `36374462…` → `aed973d2056f53d38a370cd811c7163f765c1e5e897e448c4c7c0e0064dcf49f` |
| `tests/unit/test_live_verify.py` | New: 42 service tests (fake provider, real backend, fake launch) | `352926baa9b3bbf06c25ce5bdf0e8d307843672685c0e6084e4f8c8024fcb127` |
| `tests/unit/test_live_feedback.py` | New: 9 feedback tests | `1967462a16143220467c216ead13f0a20b4f36dff1c5eab86c5133c31307ea5a` |
| `tests/integration/test_isolated_icarus.py` | Module docstring only | `a06165c1…` → `e9657d2cc0b6d17380d3f32d4694781bdf8cd656396c25a4e3d5ef023e27f5f6` |
| `tests/integration/test_live_verify_icarus.py` | New: 4 real-container tests | `a5a942e2a676672626768ee24ed6cc73c5e653869ed7e3178728498281c52f83` |
| `docs/contracts/live_demo_v1/README.md` | Current status, the placeholder-profile sentence, the gate item's review link, the L4a layout | — |
| `docs/DECISIONS.md` | One appended L4a sub-block: LD-P20–LD-P23 (proposed) | — |
| `docs/reviews/M3L4A_SERVICE_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — |

**Unchanged and not claimed:** `cli.py`; `tools/isolation.py` (`cdbc8e04…`); `sandbox/worker.py` (`b9beacd9…`); `sandbox/Dockerfile` (`3a19411c…`). Identical to HEAD `5d02350`: `tools/simulation.py` (M1's gate), `feedback.py`, `repair_controller.py`, `repair_models.py` and `repair_prompts.py`.

## 3. Evidence

**Environment:** macOS 27.2.1 arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0, Docker Desktop 29.9.3 and the existing worker image. Nothing was installed, built or pulled.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l4a`. Logs are in `$S/runs/`.
- **Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs/<name>-tmp`, with each row's environment or selection. The suites ran one after another (`$S/runall.sh`).

| Selection | Result |
| --- | --- |
| Whole suite, Docker and Icarus | **2135 passed** (2074 before L4a + 61 new: 42 service, 9 feedback, 6 backend N1, 4 real-container) |
| Whole suite, `PATH=/usr/bin:/bin` (Docker still reachable) | **2040 passed, 95 skipped**. Every skip is "iverilog and/or vvp not found on PATH" |
| Whole suite, `PYTHONPATH=…/l2b/sdk-hidden` (SDK import fails) | **2011 passed, 124 skipped**. Every skip is the missing optional SDK |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2103 passed, 32 skipped**. Every skip is "isolation tests disabled"; the 4 new real-container tests are among them |
| L4a and L3 files (`test_isolation`, `test_live_verify`, `test_live_feedback`, `test_live_service`, `test_live_models`, both isolated integration files) | **515 passed** |
| After the runs | **0** labelled worker containers. The only `.pytest_cache` is the git-ignored one dated November 7, so none was created |

**The real-container tests** (`tests/integration/test_live_verify_icarus.py`, 4 tests, about 6 s) use fake-provider fixture texts on this Mac's measured profile:
- `correct` passes;
- `syntax_error` → real compile error → repair with real sanitized diagnostics → `correct` passes;
- `wrong_behavior` → real mismatch (256 checks) → the same bytes halt as `repeated_candidate`;
- an altered profile (`pids_limit=32`) on the real runtime is refused before any call.

No host `iverilog`/`vvp` process started (the guard asserts it).

**The new tests discriminate.** Each row copies `src/` to `$S/mut/<name>/src` with exactly one change; the repository's `tests/` and `sandbox/` are symlinked in. It runs `test_isolation.py`, `test_live_verify.py`, `test_live_feedback.py` and `test_live_service.py` with `-o pythonpath=$S/mut/<name>/src` (237 tests):

| Mutant (one change) | Result | Failing tests |
| --- | --- | --- |
| `n1-old-backend`: the reviewed L3 R2 `isolated_simulation.py` (`259e538c…`) | 7 failed | 4 backend write/close tests, 2 exclusive-write tests (they now expect `LogWriteError`), the service's late-log test |
| `no-authority`: skip `isolated_authority_problems` | 6 failed | other trusted files, profile or image, for both pass and compile error. The other 8 forgeries are still caught by the read-back and binding checks |
| `team-origin`: verify as `team_authored` | 12 failed | every path that should launch: fixture bytes then take the qualification-fixture path and keep a team origin |
| `no-gate-precheck`: no closed-gate refusal before the reservation | 4 failed | all 4 closed-gate cases |
| `no-private-terms`: the feedback's private-term set empty | 3 failed | `tb_adder4` reaches the provider view; the nonce enters no term set |
| `no-verify-reserve`: the inference timeout ignores verification | 1 failed | `test_the_inference_timeout_leaves_the_whole_verification` |
| `no-repeat-check` | 1 failed | `test_a_repeated_candidate_halts_before_verification` |
| `no-between-deadline` | 1 failed | `test_no_repair_is_prepared_without_time_for_a_whole_attempt` |

**Not run:** any live API call, the CLI with a `verify_isolated` configuration (L4b), and real model output in the worker.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L3-R2-N1: late imported-log write or close error escapes as a raw `OSError` | **Claimed fixed** (backend boundary) | Write and close failures in either stage become `infrastructure_error` with only fully written logs listed; cancellation propagates; the service then stops `non_repairable_outcome` and publishes only the listed logs. The reviewed L3 R2 file fails these tests (§3). |
| M3L3REG-R1-N1: stale empty-registry comments | **Claimed fixed** for each file named in the review | `tools/isolated_simulation.py:10`–11 docstring; `tests/integration/test_isolated_icarus.py:10`; `docs/contracts/live_demo_v1/README.md` placeholder-profile sentence (L1 status marked historical); `live_models.py:21`–22; `tests/unit/test_live_models.py:437`. Historical reports, `M3_LIVE_DEMO_PLAN.md` (Codex's file, not claimed) and the L1 JSON examples are unchanged. |
| M3L3-R1-C1/I1/I2/I3/N1 | Unchanged (fixed in L3 R2) | `tools/isolation.py` untouched; the backend's attach, identity, cleanup and envelope checks are unchanged; their tests pass. |

## 4a. Acceptance mapping (L4 review criteria, for L4a's part)

| Criterion | Where |
| --- | --- |
| Correct origin, exact profile/receipt/context binding | Every live candidate is verified as `model_generated`, also for fixture bytes (`test_a_first_time_pass…`, `team-origin` mutant). Host binding is checked against pinned hashes, checker count and the measured profile: 14 forgery cases (`test_unbound_evidence…`), and the `no-authority` mutant. |
| No extra inference or retries | One count and one inference per attempt, `generate` / `generate_repair` (`test_two_failed_repairs…`). |
| Refusal without execution on an unqualified runtime | 4 closed-gate cases are refused before the reservation, with no provider call, launch or process (LD-AC4 spy). A real-runtime altered profile is refused the same way. A gate closing mid-run gives `execution_blocked` with no launch. |
| Bounded repair, infrastructure/unknown stops | Exhaustion, repeat, deadline (3 places), artifact budget (2 places), 4 unknown outcomes, unbound evidence. |
| Late write/close errors recorded with partial artifacts | N1 tests (backend and service). |
| LD-AC8: no private material reaches the provider | Sentinel scan of the repair request's provider view, with a positive control, for scripted and real compiler output; mismatch feedback never carries the nonce. |
| Legacy reader / M1 isolation | M1 `verify` and the offline repair modules are unchanged; the existing refusal tests pass. The live reader is **L4b**. |
| Offline tests plus separately labelled live evidence | Offline: fake provider (§3). **No real inference evidence exists**; LD-AC11 remains open. |

## 5. Limitations

- **No live model has been verified.** Every candidate in this slice is a fake-provider text. A real generation, verified in the worker, needs Q02 readiness, an explicit assignment and the L4b command.
- **L4b is still needed:** the live inspector (reading a run back, refusing offline runs) and the CLI command for `verify_isolated`. Until then the mode is reachable only from Python.
- **Time:** three whole attempts fit 600 s only when earlier stages finish early; in slow runs the deadline stop is the expected end (LD-P21).
- **Artifact estimates** are pre-checks. A model response that encodes into much more JSON than its byte size (heavy escaping) could still exceed the hard budget at publication. That raises a storage error and leaves the run incomplete; it is never stored as a design outcome.
- **Unbound evidence** is replaced by the host's `infrastructure_error` record. The backend's original claim survives only in that record's message, not as a separate file.
- **Single host:** the enabled path runs only on the LD-D5 Mac. The L3 limits (shared VM kernel, default seccomp, process facts reported from inside the container) are unchanged.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L4a" is **released**. Next is Codex's review of L4a (`M3L4A_SERVICE_REVIEW_R1.md`). L4b (the live inspector, legacy-reader refusal tests and the CLI command) starts only after that review, under a new claim.

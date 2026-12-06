# M3 Live Demo L4b Handoff R3: Inspector Corrections for Review R2

**Date:** December 1, 2026
**Addresses:** [M3L4B_INSPECT_CLI_REVIEW_R2](M3L4B_INSPECT_CLI_REVIEW_R2.md) (CHANGES REQUIRED): new Important M3L4B-R2-I1 and the residual of M3L4B-R1-I3. Earlier handoffs: [R1](M3L4B_INSPECT_CLI_HANDOFF_R1.md), [R2](M3L4B_INSPECT_CLI_HANDOFF_R2.md).
**Implementer:** Claude Code
**Status:** corrections implemented and tested by Claude Code. Codex re-review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call, no real model output, no commit or push.
- No change to the writer, service, adapter, CLI, isolation backend, fixtures or any offline module. `cli.py`, `live_service.py`, `live_storage.py` and `test_live_service.py` keep their R2 hashes; `providers/anthropic.py` is identical to HEAD `5d02350`. Both fixes are in the reader, and the stored run format is unchanged.
- The reader still runs no model, no HDL tool and no container.

## 1. Corrections

Both are in `live_inspection.py`.

**M3L4B-R2-I1 — candidate re-derivation read outside the run.**
- **Cause.** `_derivation_problems` opened `root / candidate.candidate_ref` directly. A problem with that reference had already been recorded, but nothing stopped the read.
- **Fix.** Before the read, the reference must be exactly this attempt's `candidate.v` layout path (passed in by the caller from the result's IDs). It must also pass the existing `_contained` check, which rejects unsafe references and any symlinked component.
- **Otherwise** nothing is opened, and the attempt reports "candidate.v was not read: its reference is not this attempt's contained layout path". This was the inspector's only direct read; every other read already went through `_contained`.

**M3L4B-R1-I3 (residual) — failed inference backing a successful response.**
- **Fix.** `_calls_problems` now receives the attempt's loaded response, and a new `_outcome_problems` binds the inference record's outcome to it. This follows the adapter's semantics (`providers/anthropic.py`, `_infer` and `error_code_for`):
  - **Successful response:** the inference record must be `ok`. A failed record is refused with either `sdk_calls` value, as "a connection inference cannot back a successful response". The earlier rule already makes an `ok` record carry exactly one SDK call.
  - **Error response:** the record must be a failure whose kind maps to the response's error code (`error_code_for(kind)`). An `ok` record, or a failure of another kind, is refused.
  - **`internal_error` response:** accepted with any record. The service replaces a provider response it finds inconsistent with its own `internal_error` response (`live_service.py`, after `generate`). In that case the record says `ok` although the response is an error, and the run is legitimate.
- **Still valid:** genuine zero-SDK-call failures, unavailable usage, and failed or over-limit counts are unaffected.

## 2. Changed files

| File | Change | SHA-256 (R2 → R3) |
| --- | --- | --- |
| `src/verilog_copilot/live_inspection.py` | R2-I1 guard before the derivation read; `_outcome_problems` and the response argument to `_calls_problems`; one import | `5306450b…` → `efcb7103ab0cb61f3e7a64811253450d9a9051e7cfd1223d6c9dec597dfd98e0` |
| `tests/unit/test_live_inspection.py` | 15 appended tests (below); the existing 69 are unchanged | `f37f0ecb…` → `d7109ecf7a14fe9a7e6e58a4e9eb0dba20d95b6876dc5bd89dd33859a41c2658` |
| `docs/contracts/live_demo_v1/README.md` | One sentence appended to the L4b reader item | — |
| `docs/DECISIONS.md` | One dated LD-P24 revision note | — |
| `docs/reviews/M3L4B_INSPECT_CLI_HANDOFF_R3.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and one handoff row; the claim row (released) and one dated sentence | — |

**New tests (15):**

| Test | Cases | Kind |
| --- | --- | --- |
| `test_an_unsafe_candidate_reference_is_never_opened` | absolute path, `../` traversal, symlinked parent directory, symlinked attempt directory | regression |
| `test_a_contained_candidate_is_still_read_and_compared` | — | control |
| `test_a_failed_inference_cannot_back_a_successful_response` | `sdk_calls` 0 and 1 (Codex's reproduction) | regression |
| `test_a_genuine_failed_inference_inspects_complete` | a one-SDK-call connection failure with its error response | control |
| `test_an_inference_record_that_contradicts_the_error_response_is_refused` | another failure kind; an `ok` record | regression |
| `test_actual_adapter_inference_failures_inspect_complete` | the real adapter on mocked HTTP 529 and 400 | control (needs SDK) |
| `test_a_failed_actual_adapter_record_cannot_back_its_successful_response` | `sdk_calls` 0 and 1, on real adapter records | regression (needs SDK) |
| `test_a_service_normalized_provider_response_inspects_complete` | an `ok` record with the service's `internal_error` response | control |

**How the containment tests observe reads.** They spy on `os.open`, which every regular-file read goes through (`_open_regular`). Each path is recorded before the real call, so a failing attempt also counts. A test fails if any opened path resolves outside the run. The outside file holds the candidate's own bytes, so a read would even have matched.

## 3. Evidence

**Environment:** as in R1 and R2. Nothing was installed, built or pulled.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l4br3`; logs in `$S/runs/`, runner `$S/runall.sh`, mutant builder `$S/mutants.py`, reviewed snapshots in `$S/snap/`.
- **Command:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs/<name>-tmp`, run one suite after another.

| Selection | Result |
| --- | --- |
| `tests/unit/test_live_inspection.py` | **84 passed** (69 + 15) |
| Whole suite, Docker and Icarus | **2229 passed** (2214 at R2 + 15 new) |
| Whole suite, `PATH=/usr/bin:/bin` | **2134 passed, 95 skipped**. Every skip is "iverilog and/or vvp not found on PATH" |
| Whole suite, SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2098 passed, 131 skipped**. Every skip is the missing optional SDK; the 4 new real-adapter tests are among them (127 at R2 + 4) |
| Whole suite, `VC_ISOLATION_TESTS=off` | **2196 passed, 33 skipped**. Every skip is "isolation tests disabled" |
| After the runs | **0** labelled worker containers; no new `.pytest_cache` |

**The regressions fail against the reviewed reader.** `$S/old-reader/src` is a copy of `src/` with the R2 `live_inspection.py` (`5306450b…`, hash-checked); `tests/` and `sandbox/` are symlinked in. It is run with `-o pythonpath=$S/old-reader/src tests/unit/test_live_inspection.py` and gives **9 failed, 75 passed** (log `$S/runs/old-reader.log`):
- **The 9 failures:** absolute, traversal and symlinked parent (each reads outside the run); both Codex `sdk_calls` reproductions; both error-response contradictions; both real-adapter-record reproductions.
- **The passes include every control.** They also include the symlinked-attempt-directory case: the reviewed reader is already safe there, because the response itself is loaded through `_contained` and fails first, so derivation never runs. That case is kept as a guard for the layout path, not as a discriminator.

**Single-change mutants of the new reader** (`$S/mutants.py`, each run with `-o pythonpath=$S/mut/<name>/src tests/unit/test_live_inspection.py`):

| Mutant | Result |
| --- | --- |
| `no-guard`: read `root / candidate_ref` again | 3 failed |
| `no-success-binding`: drop the `ok`-for-a-successful-response rule | 4 failed |
| `no-internal-allowance`: drop the `internal_error` acceptance | 1 failed (the service-normalization control) |
| `no-code-binding`: drop the error-code comparison | 1 failed (another failure kind) |
| `no-outcome-call`: never call `_outcome_problems` | 6 failed |

The guard's two parts overlap. For the reviewed cases, the layout-path equality and `_contained` each refuse the reference alone, so removing only one part is not caught; removing both is the `no-guard` mutant.

**Codex's probe files, run read-only.** They were not edited, and `--basetemp` pointed at Claude's scratch. The command was `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rf --rootdir . -c pyproject.toml --basetemp $S/runs/probes-tmp`, run on three files:

- `/private/tmp/capstone-l4b-r2-review-7p7duv1y/test_adjacent_probes.py`
- `/private/tmp/capstone-l4b-review-fvyhgtwe/test_inspector_probes.py`
- `/private/tmp/capstone-l4b-review-fvyhgtwe/test_more_bindings.py`

Result: **26 passed**, which is the 4 adjacent assertions plus the 22 earlier probes (log `$S/runs/codex-probes.log`).

**Not run:** any live API call, `live-verify` with a real key, or real model output.

## 4. Issue status

| Issue | Claimed status | Evidence |
| --- | --- | --- |
| M3L4B-R2-I1 | **Claimed fixed** | No out-of-run `os.open` for absolute, traversal or symlinked-parent references; each gives `complete=False` with no display result. The three fail on the reviewed reader. The contained layout path is still read and compared. |
| M3L4B-R1-I3 (residual) | **Claimed fixed** | Codex's `sdk_calls` 0 and 1 reproductions are refused on fake-provider and real-adapter records. Error-response contradictions are refused. Genuine failures stay complete: the one-SDK-call connection failure, real-adapter 529 and 400, the zero-SDK-call pre-send failure, and the service's `internal_error` normalization. |
| M3L4B-R1-I1, M3L4B-R1-I2 | Fixed for the reported cases (verified in R2) | Their tests are unchanged and pass. |
| M3L4A-R1-N1 | Fixed (verified in R1) | The combined real-adapter + real-worker test is unchanged and runs in the full Docker suite. |

**Re-review acceptance (from review R2 §5):**
- the 22 earlier probes and Codex's four adjacent assertions pass;
- unsafe references produce no external read attempt;
- failed-inference/successful-response pairs return incomplete, with a useful problem and no display result;
- the canonical and legitimate runs keep their inspection results;
- the new checks fail against the R2 reader.

Claude Code ran Codex's probe files read-only: 26 passed (§3). Codex's own rerun remains the independent check.

## 5. Limitations

- **`internal_error` is accepted with any inference record.** The stored run does not say whether the service or the adapter produced that response, so a failed record of a kind that maps to another code is still accepted next to an `internal_error` response. Distinguishing the two would need the writer to record the normalization, a change under its own claim.
- **Defence in depth, not separately tested.** For the reviewed cases the guard's layout-path equality and `_contained` each suffice alone (§3).
- **Consistency, not origin.** The inspector still proves consistency, not origin: a run fabricated consistently from scratch would inspect complete, and inspection grants nothing.
- **Earlier limitations stand.** The fixed-controls profile rebuild and the unknown-usage acceptance are unchanged from R2.

## 6. Next step and ownership

The ROADMAP claim "M3 live demo L4b R2 corrections" is **released**. Next is Codex's re-review (`M3L4B_INSPECT_CLI_REVIEW_R3.md`). L5 waits for it.

**Ledger note:** ROADMAP still shows a Codex "In progress" row for the L4b correction review R2. That row sits beside the released row for the same review, and the user reported the review finished. Claude Code did not edit it.

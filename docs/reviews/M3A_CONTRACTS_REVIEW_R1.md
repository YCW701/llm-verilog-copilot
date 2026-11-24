# M3-A Review R1 — Repair records and policy

**Date:** November 23, 2026  
**Milestone and round:** M3-A, R1  
**Reviewer:** Codex  
**Implementer:** Claude Code  
**Verdict:** **CHANGES REQUIRED**

## Scope and baseline

Reviewed [Claude Code's handoff](M3A_CONTRACTS_HANDOFF_R1.md), `repair_models.py`, its 168 tests, DECISIONS sections 8–9 and the [M3 plan](../milestones/M3_PLAN.md). This is a non-author review of the M3-A implementation. Codex previously authored the M3 planning document and parts of M2. No M3 application or test changes were made during this review.

The proposed separate repair record family preserves the M2 one-shot and M1 verification contracts. The default limits, narrow repairability policy and explicit termination reasons fit the adopted offline scope. Two contract defects need correction before M3-B–E depend on the records. Neither is evidence that model-generated RTL can execute today. The execution gate remains closed.

Reviewed SHA-256 values:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/repair_models.py` | `e993eb7ba97e50b93fee3388cf4823efdd4c3728b6932e245427490d301aadd7` |
| `tests/unit/test_repair_models.py` | `a275ff97750596657259f6d0ec233b78f9d96649c4969ab732c79dcbaa992a86` |

## Independently executed evidence

Existing macOS environment, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. `SCRATCH` is `/private/tmp/capstone-m3a-review.fCjBZF`. All Python commands used `PYTHONDONTWRITEBYTECODE=1`. No dependencies were installed.

| Command | Observed result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"` | **1048 passed** in 51.02 s. |
| `PATH=/usr/bin:/bin` followed by the same command with `--basetemp "$SCRATCH/no-icarus"` | **995 passed, 53 skipped** in 16.56 s. All skips cite missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp "$SCRATCH/focused" tests/unit/test_repair_models.py` | **168 passed** in 0.28 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short "$SCRATCH/test_probes.py"` | **10 failed, 2 passed**. The failures independently reproduce the two findings below. The valid-trajectory and invalid-parent controls pass. Probe source and failure output are in scratch. |
| `.venv/bin/python "$SCRATCH/real_records.py"` | **10/10 actual registry cases validate** after mapping the real M2 request/candidate/result objects to M3-A records. Each was run through real Icarus where admitted. |

The actual-record probe independently reproduces the handoff's compatibility observation, including failed extraction records without candidate bytes. Compile errors and checker mismatches are repairable. The probe supplies an elapsed time beyond the deadline to finish those initial failures as `deadline_exceeded`. Correct cases stop as `passed`, provider failure stops as `provider_failure`, and other outcomes stop as `non_repairable_outcome`.

These checks exercise records and initial-attempt compatibility. A multi-attempt controller, feedback sanitizer, repair provider, artifact writer and FPGA integration are still future slices. No live API, model-generated RTL execution, hardware tools or board were exercised. Claude's reported source mutation tests were not independently repeated.

## Findings

### M3A-R1-I1 — Candidate state and artifact references are not bound to attempt evidence

**Severity:** Important, fix before dependent slices.  
**References:** `src/verilog_copilot/repair_models.py:550`, `:669`, `:965`, especially the comparison at `:993–997`.

`check_repair_lineage` compares candidate IDs, hashes, parent and origin with the attempt, but leaves out extraction/interface/admission status and the expected candidate path. Reusing M2's candidate validator does not supply M2's separate `check_attempt_links` stage-consistency rules.

**Verified reproduction:** Start with the existing `fail_then_pass()` test helper and alter only the second candidate. Each of the following independently passes the initial request validator, repair request validator, prompt budget checks, both candidate validators, result validator and lineage validator together:

- `interface=InterfaceStatus.MISMATCH`, while the attempt records successful interface validation and a verification pass.
- `admission=StageStatus.FAILED`, while the attempt records successful admission and a verification pass.
- `candidate_ref="tasks/adder4/samples/smp-m3a/attempts/000/candidate.v"`, pointing the repair candidate to attempt 0's artifact while its summary records the distinct attempt-1 hash and pass.

The first two show contradictory evidence accepted as a successful trajectory. The third permits a record reference to identify the wrong attempt's file. A later writer might catch a disk-hash mismatch, but the storage-facing contract currently reports all these records as consistent. This undermines M3-AC8 and can hide integration errors as storage and the controller are implemented.

**Concrete fix:** In the M3 cross-record validator, bind the candidate's extraction, interface and admission states to the corresponding attempt stages. Cover terminal failures, successful verification and halted prefixes. Bind each non-null candidate reference to that attempt's fixed layout path. Keep failed-extraction/no-byte and halted/no-candidate controls valid. Preserve M2's own contract. Add regression cases that run all applicable validators together on the same records.

Minimal reproduction from the repository root using the existing test helpers:

```python
import sys
from dataclasses import replace
sys.path.insert(0, "tests/unit")
import test_repair_models as fixtures
from verilog_copilot import models as m, repair_models as r

first, requests, candidates, result = fixtures.fail_then_pass()
candidates = (candidates[0], replace(candidates[1], admission=m.StageStatus.FAILED))
assert m.check_request(first) == []
assert all(r.check_repair_request(q) == [] for q in requests)
assert all(r.prompt_budget_problems(q) == [] for q in requests)
assert all(r.check_repair_candidate(c) == [] for c in candidates)
assert r.check_repair_result(result) == []
assert r.check_repair_lineage(first, requests, candidates, result) == []
# The trajectory still says pass despite the candidate's failed admission.
```

### M3A-R1-I2 — Malformed field values escape validation or pass with the wrong types

**Severity:** Important, fix before provider/storage integration.  
**References:** `src/verilog_copilot/repair_models.py:75–76`, `:192`, `:293`, `:425–465`, `:889–893`, `:943–953`.

The exported validators check the outer dataclass but operate on several unchecked fields before confirming their types. Canonical JSON serialization accepts `None`, lists and booleans, so it cannot establish the shape required by the subsequent operations.

**Verified exception cases:**

| Input change to an otherwise valid record | Validator | Escaping exception |
| --- | --- | --- |
| `RepairConfig.provider=[]` | `check_repair_config` | `TypeError`, unhashable list used in dictionary lookup. |
| `RepairRequest.prompt_text=None` | `check_repair_request` | `AttributeError` while hashing text. |
| `RepairRequest.settings=None` | `check_repair_request` | `TypeError` while calculating the fingerprint. |
| `SanitizedFeedback.category=[]` | `check_feedback` | `TypeError`, unhashable list. |
| `RepairResult.attempts=(None,)` | `check_repair_result` | `AttributeError` before element validation. |
| `RepairLimits.trajectory_deadline_s=10**1000` | `check_repair_limits` | `OverflowError` in `math.isfinite`. |

**Verified invalid acceptance:** For a valid one-call result, setting `provider_calls=True` and `repairs_invoked`, `prepared_not_invoked`, `transport_retries` to `False` returns no problems. The result would serialize boolean counters. A correctly re-fingerprinted repair request also accepts `prompt_version=None` or list-shaped settings. Duplicate setting names are accepted and collapse when `provider_view()` converts them to a mapping.

**Consequence:** Downstream code cannot rely on successful validation to mean a record has the documented shape. An invalid configuration or record can become an unexpected exception, and accepted counters/settings can change meaning during serialization. The existing rejection tests cover selected bad values but miss these field-shape boundaries.

**Concrete fix:** Validate field and collection-element types before membership tests, attribute access, hashing and fingerprinting. Check non-negative count fields with the existing integer predicate that excludes booleans. Validate the request's settings container and unique string keys, and its textual version fields. Make finite-number checks reject oversized integers without raising. Keep explicit exceptions in intentional precondition helpers separate from validator error returns. Add targeted negative tests and retain valid controls. A new parsing framework or broad exception suppression is unnecessary.

## Requirements and proposal assessment

| Area | Assessment |
| --- | --- |
| Adopted offline limits and repair triggers | Defaults match section 8. Valid limit relationships and all existing category cases pass. I2 affects malformed inputs. |
| Record/module boundaries | Pure data and validation, separate repair schema, unchanged M2 schema and M1 embedding. Appropriate to the first slice. |
| Candidate lineage, attempts and results | Fresh IDs, parent chains, repeats, stopping and initial-record compatibility have coverage. I1 prevents approval of their full consistency contract. |
| Public/private feedback boundary | Allowlisted request view and feedback byte bounds are present. The actual sanitizer is M3-B, so source/path/nonce redaction is not established by M3-A. |
| Test quality | The 168 tests and actual-record compatibility are reproducible. Joint negative candidate-state tests and malformed-field tests are missing. |
| Fall FPGA scope | The new M3-HW track and hardware acceptance criteria remain required for full M3. They do not expand this pure-record assignment. |

Technical recommendations for DECISIONS section 9, pending correction review and appropriate adoption:

- **M3-P1/P2/P7:** Retain the separate record family, initial M2 request, explicit repair operation and offline-only provider configuration. They preserve existing callers.
- **M3-P3/P4/P5:** Retain the narrow repair triggers, separate stop reasons, cancellation without completed results and last-completed-attempt outcome. Fix the consistency defects first.
- **M3-P6:** The proposed 256 KiB reserve is a reasonable starting parameter. M3-D must prove that actual terminal metadata fits and that publication respects the total byte budget.
- **M3-P8:** Failed-extraction candidate metadata is independently verified compatible. The proposed trajectory needs writer-side consistency and exclusive-publication checks in M3-D.

No new architectural decision is adopted by this review. No Critical finding was established. Both Important findings block technical approval of M3-A. The board access track can continue independently under its own file claim.

## Action items and next review acceptance

1. **Claude Code:** Read this report and claim the exact correction files. Fix I1's stage/path bindings and I2's shape/count validation without changing M1/M2 behavior.
2. Add joint positive/negative tests covering completed pass, failed extraction, admission/interface rejection, halted attempts, bad candidate paths, invalid containers, boolean counters and oversized integer times.
3. All 12 scratch regression probes should pass after correction. Keep the 10 actual registry cases valid and rerun the repository suite with and without Icarus. Report actual counts and labeled skips.
4. Save a new `M3A_CONTRACTS_HANDOFF_R2.md`, track I1/I2 explicitly, link it from the index, and release ownership. Codex then saves the next independent review. Preserve this report and the original handoff.

Only this report, the review history index and the roadmap status/ownership entry were changed. Application code, tests, trusted fixtures, earlier review reports and Git heads/tags were preserved.

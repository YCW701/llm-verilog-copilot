# M3-A Review R2 — Correction verification

**Date:** November 23, 2026  
**Milestone and round:** M3-A, R2  
**Reviewer:** Codex  
**Implementer:** Claude Code  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the pure repair-record and policy slice.

## Scope

Reviewed [correction handoff R2](M3A_CONTRACTS_HANDOFF_R2.md) against [review R1](M3A_CONTRACTS_REVIEW_R1.md), the M3 plan and DECISIONS sections 8–9. Codex did not author these implementation corrections. Both original findings are independently verified fixed for their reported cases. One residual nested-record validation boundary is recorded below. Feedback sanitization, repair providers, storage, the controller and the physical FPGA demonstration remain later work.

Current source SHA-256 is `32b7427e997d1f25292c4aa45b6f0b0ba4c158713409c163b525f3026c32af99`. Current test SHA-256 is `b2e7fe1ee058f6211c013a8166df48977ea7f80aeb032a875ba3874cf570d5e1`. The first 814 test-file lines have the original test hash `a275ff97750596657259f6d0ec233b78f9d96649c4969ab732c79dcbaa992a86`, confirming the original 168 cases were preserved. Fifty-three cases were added.

## Independently executed tests

Existing macOS environment, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. `SCRATCH` is `/private/tmp/capstone-m3a-r2-review.9XQNTF`. All Python invocations used `PYTHONDONTWRITEBYTECODE=1`. No installation or live API call was performed.

| Executed command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"` | **1101 passed** in 49.97 s. |
| `PATH=/usr/bin:/bin` followed by the same command with `--basetemp "$SCRATCH/no-icarus"` | **1048 passed, 53 skipped** in 16.42 s. All skips cite missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp "$SCRATCH/focused" tests/unit/test_repair_models.py` | **221 passed** in 0.34 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short --basetemp "$SCRATCH/probes" /private/tmp/capstone-m3a-review.fCjBZF/test_probes.py` | **12 passed** in 0.11 s. These are the unchanged R1 reviewer probes, which previously produced 10 failures and 2 passing controls. |
| `.venv/bin/python "$SCRATCH/real_records.py"` | **10/10 actual registry cases validate.** Reused the R1 reviewer script with fresh outputs, real Icarus and actual M2 records. |

The real-record probe retains failed extraction without byte hashes and valid terminal interface/admission failures. Only the actual compile-error and checker-mismatch cases are repairable. Correct candidates stop as passed. The probe deliberately supplies an elapsed time beyond the deadline to produce terminal repairable-failure results without implementing a repair loop.

Source and tests outside the correction file pair retain the hashes from the preceding review snapshot. Trusted fixtures, M1 storage/process code, package configuration and contract examples remain unchanged against HEAD. Source mutation testing reported by Claude was not repeated. No live repair loop, persisted-record loader, feedback sanitizer, board tools or physical hardware were tested.

## Earlier issue disposition

| ID | Status | Verified evidence |
| --- | --- | --- |
| **M3A-R1-I1** | **Fixed** | `repair_models.py:1056` adds `_candidate_stage_problems`, used by lineage validation. Candidate extraction/interface/admission states now agree with attempt stages and failure categories. `check_repair_candidate` at `:590` pins the candidate path to its own attempt. `check_repair_result` at `:941` pins verifier evidence to its own attempt. All earlier contradictions are rejected, and the joint failed-extraction, terminal-rejection and halted-prefix controls pass. |
| **M3A-R1-I2** | **Fixed for the reported field/container cases** | The original malformed provider, prompt, settings, feedback category and attempt-element cases return validation problems. Huge integer deadlines are rejected without overflow. Boolean counters are rejected. `check_repair_request` at `:447` checks text/version/hash/settings shapes before computing fingerprints. Added tests correctly re-fingerprint malformed request settings/version fields, so a stale hash cannot mask missing shape validation. The nested-record boundary below remains a follow-up. |

## Remaining finding

### M3A-R2-N1 — Nested inherited records still require validated construction

**Severity:** Minor in the current pure-record slice. Address before accepting untrusted persisted records.  
**References:** `src/verilog_copilot/repair_models.py:590–607`, `:723–753`, and the inherited M2 candidate checks in `src/verilog_copilot/models.py:936`.

The corrections check that provenance is a `Provenance` instance and verification is a `VerificationResult` instance. They do not recursively check all fields inside these inherited records. Two additional reviewer probes independently reproduced `AttributeError`:

```python
from dataclasses import replace
# c is an otherwise valid RepairCandidate and a a valid completed RepairAttempt.
check_repair_candidate(replace(c, provenance=replace(c.provenance, reviewed_fixture="invalid")))
check_repair_attempt(replace(a, verification=replace(a.verification, candidate_source=None)))
```

Normal pipeline-produced nested records remain compatible, including all ten real registry controls. A future JSON loader that simply constructs outer dataclasses could still let malformed nested values reach these attribute accesses. For M3-D, validate nested records before passing them to these checks, or add targeted nested-type guards. Document that lineage validation follows per-record validation. Broad exception suppression is unnecessary. Current technical approval covers internally constructed typed records; a general untrusted-record loader still needs its own review.

## Architecture and next acceptance

The separate repair schema, initial M2 request and explicit repair provider operation remain compatible with existing M2 callers. Retain the proposed M3-P1–P8 designs with the writer-side proof obligations already identified in R1. In particular, M3-D must call the per-record, result and lineage checks together and prove terminal metadata fits its reserve. This technical verdict does not record team or faculty approval of architectural proposals.

M3-B feedback/prompt work and M3-C reviewed response sequences can proceed under their own exact-file claims using the technically reviewed contracts. Their handoffs must preserve M2 behavior and demonstrate public/private separation and independently derived fixture trust. M3-D must address N1 before loading untrusted persisted records. The fall hardware track can proceed with board/tool qualification under a disjoint claim. Full M3 still requires its controller, integration evidence and physical FPGA acceptance criteria.

This review changed only this report, the review index and the roadmap status/ownership entry. Historical reviews and handoffs, application code, tests, fixtures and Git heads/tags were preserved.

# M3-D Independent Review R1 — Repair Storage and Inspection

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-D  
**Round:** R1  
**Reviewer:** Codex; implementation authored by Claude Code.  
**Verdict:** **CHANGES REQUIRED**

Reviewed handoff: [M3D_STORAGE_HANDOFF_R1.md](M3D_STORAGE_HANDOFF_R1.md). Contract: [M3_PLAN.md](../milestones/M3_PLAN.md) sections 4, 6–8, with shared specification, architecture, decisions, team roles and ownership rules. Earlier independent reviews: [M3-A R2](M3A_CONTRACTS_REVIEW_R2.md), [M3-B R2](M3B_FEEDBACK_REVIEW_R2.md) and [M3-C R1](M3C_SEQUENCES_REVIEW_R1.md).

Normal trajectories work, and the complete existing suite passes. Additional negative tests establish four important issues in persisted-run inspection and response binding, plus a minor filesystem-inventory issue. Correct these and obtain a re-review before M3-E relies on this storage. No critical execution-gate bypass or actual incorrect RTL receiving a functional pass was demonstrated. The successful-run contradictions below concern evidence integrity and classification.

## 1. Reviewed files and preservation

| File | SHA-256 at review |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | `c9adccf95be21b4e5f74049913eb2a83375c8e6624e4e6d8ae4c486e4be93924` |
| `tests/unit/test_repair_storage.py` | `6af0346a269b8a31751b21ea8367a9fb18df0dca28af233fd66cd493bec0e0fa` |

The implementation is additive: the source has 908 lines and the test file 710. Compared all pre-existing source/test hashes with the retained M3-C review snapshot: **none changed**. M1/M2, trusted fixtures/checkers, generation registry, M3-A/B/C and prior review reports are preserved.

The reviewer edits only this report, the review index and the required roadmap status/ownership entry. No application, test, fixture, dependency, commit, tag or remote change is part of this review. Source work remains assigned to Claude Code under its next exact-file claim.

Documentation checks passed: `git diff --check` and 154 local Markdown links/anchors across the three edited files. A before/after SHA-256 inventory confirmed the exact edit scope; Git heads/tags were unchanged.

## 2. Independently executed evidence

Environment: macOS, existing `.venv`, Python 3.14.6, pytest 9.2.0 and installed Icarus 13.0. Scratch evidence is under `/private/tmp/capstone-m3d-review.fpxuukc3/`; it is local review evidence, not a required repository dependency.

| Executed command | Result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-review.fpxuukc3/full-tmp` | **1306 passed**, 59.96 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-review.fpxuukc3/no-icarus-tmp` | **1244 passed, 62 skipped**, 22.48 s; `no-icarus.log`. All skips identify missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_storage.py --basetemp /private/tmp/capstone-m3d-review.fpxuukc3/focused` | **63 passed**, 5.39 s; `focused.log`. Includes four real-Icarus cases. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-review.fpxuukc3/test_review_probes.py --basetemp /private/tmp/capstone-m3d-review.fpxuukc3/probes-final` | **14 failed, 5 passed**, 0.79 s; `probes-final.log`. Failures demonstrate missing defenses; five controls pass. No repository tests were edited. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-review.fpxuukc3/integration_probe.py` | **12/12 real-Icarus stored sequences** inspect complete and match their expected stop/call count. All typed JSON records round-trip byte-for-byte. `real.log`, `real-sequences/summary.json`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-review.fpxuukc3/real_tamper_probe.py` | Independently reproduced I1, I2 and I3 against copies of a real-Icarus passing trajectory; `real-tamper.log`. |

The integration probe explicitly reuses the implementation's `drive` test scaffolding with `real_verify`; it is an independently executed integration check, not an independent repair-controller implementation. All 12 runs use reviewed fixtures. The largest measured run was 78,225 bytes, within the default 32 MiB cap. No live model was used.

The new negative tests use the same scaffolding to create a valid synthetic-verifier control, copy it, change one condition, and call the production inspector or writer. JSON edits update the corresponding artifact SHA-256 in `result.json`, so failures being sought are semantic, not merely stale hashes. Five controls confirm that an unchanged run passes, a foreign parent is rejected, malformed nested M1/evidence records are rejected, and an unrehashed file change is rejected. The real-Icarus tamper probe independently confirms the three main semantic findings without the synthetic verifier.

Claude's 13 mutation experiments and its exact maximum-reserve measurement were not independently rerun as separate experiments. The existing reserve test did execute in the suite. Passing ordinary examples and mutations reported by the implementer do not substitute for the adverse cases below.

## 3. Important findings — fix before storage approval

### M3D-R1-I1 — Semantically invalid attempt indexes escape inspection as exceptions

**Severity:** Important.  
**References:** `src/verilog_copilot/repair_storage.py:812`, `:828`, `:829` and `:850`–851.

**Verified reproduction:** in a completed run, set `result.json["attempts"][0]["attempt_index"]` to `-1` or `999`, leaving its JSON type as integer. `inspect_repair_run()` raises:

```text
ValueError: unsafe task/sample ID or attempt index outside the repair limits
```

Both negative tests fail with that exception. The negative-index case also reproduces against real Icarus evidence.

**Cause and consequence:** the strict loader correctly permits an integer field, and `check_repair_result` correctly reports its invalid value. Inspection then continues into `_record_problems`, which calls the path builder with that invalid index. Only `OSError` is caught at the outer boundary. An untrusted, corrupted run can crash a consumer instead of producing an incomplete inspection report. Strict field types do not establish valid field values.

**Recommended fix:** validate the result's semantic prerequisites before deriving any paths or indexing records. Return an incomplete inspection with those problems, or explicitly skip unsafe branches. Convert expected malformed-input errors into diagnostics without hiding unrelated programmer errors behind a blanket exception handler. Add negative/oversized index tests and analogous path-precondition cases to the permanent inspector tests.

### M3D-R1-I2 — Manifest validation omits most reproducibility fields and bindings

**Severity:** Important.  
**References:** `src/verilog_copilot/repair_storage.py:291`–299 and `:841`–846; contrast `build_repair_manifest` at `:124`–165.

**Verified reproduction:** independently change and re-hash `manifest.json` in an otherwise complete run:

| Changed field | Example | Inspector result |
| --- | --- | --- |
| `layout_version` | `"unsupported-v999"` | complete, no problems |
| `model_label` | `"different-model"` | complete, no problems |
| `provider` | `null` | complete, no problems |
| `code_revision` | `{"revision": "bad"}` | complete, no problems |
| `initial_request` | wrong prompt identity and all-zero fingerprint/hash | complete, no problems |
| `task` | different task/revision/hash | complete, no problems |

All six negative tests fail. A model/provider contradiction also reproduces on the real-Icarus run. The writer checks code revision and a few fields, but its manifest admission does not check the supported layout version either.

**Consequence:** inspection promises an internally consistent run but accepts incompatible layout metadata and false task/model/prompt/provider identity. This can misattribute experiments and makes future schema handling unsafe. Artifact hashes prove the file has the referenced bytes; they do not bind those bytes to other records or authenticate authorship.

**Recommended fix:** add explicit repair-manifest shape/value checks and reuse them at writer admission and inspection. Validate supported versions, nested provider/configuration fields, revision metadata and source-hash shapes; bind the recorded task, initial prompt/fingerprint, model/settings and limits to the actual loaded records and responses. Validate recorded source-hash syntax rather than requiring equality to today's checkout; historical runs must remain inspectable. Keep the helper local to M3 storage unless a separately claimed shared-interface change is justified. No new schema framework or cryptographic authentication is needed.

### M3D-R1-I3 — Stored responses are not fully bound to attempt outcomes or initial model identity

**Severity:** Important.  
**References:** `src/verilog_copilot/repair_storage.py:376`–389, `:475`–511 and `:868`–878.

**Verified reproductions:**

1. Replace attempt 1's successful `response.json` with a structurally valid normalized service error, retaining its request/response IDs and adapter/model identity. Set `status="error"`, `finish_reason="error"`, clear raw text/hash/size, and add a `service_unavailable` error. Re-hash that response in `result.json`. The inspector returns **complete with no problems**, although the same attempt still has a candidate and a verified pass. This reproduces with real-Icarus evidence as well as the synthetic control.
2. Change attempt 0's response model label, re-hash it, and inspect: **complete**. Repairs already check the response model label, but initial responses do not.
3. Wrap `RepairRun.write_response` in the scratch driver to supply a different model label on the initial response. The real writer accepts it, the driver completes its passing fixture, and the expected `RepairStorageError` is not raised. This writer probe uses the synthetic verifier; the response-binding defect occurs before verification.

**Consequence:** individually valid records can describe contradictory stages. The successful record in reproduction 1 was originally a real pass; this test does not demonstrate a failing RTL design becoming correct. It demonstrates that a stored pass can remain labeled internally consistent even when its recorded provider operation failed. Missing identity checks can also falsely attribute the response to the configured model.

**Recommended fix:** apply equivalent request/model/provider identity checks to initial and repair responses. At close/finish and inspection, classify each stored response under that request's effective limit and bind the classification to the provider stage, terminal category and whether downstream candidate/verification records are permitted. A provider-error response cannot coexist with a successful provider stage and verified candidate. Preserve valid halted/not-invoked cases. Reuse a small binding helper rather than broad M1/M2 refactoring.

### M3D-R1-I4 — Inspection checks individual artifact sizes but not the declared whole-run budget

**Severity:** Important.  
**References:** `src/verilog_copilot/repair_storage.py:820`–825; `_hash_regular` at `:613` returns a byte count that this caller discards.

**Verified reproduction:** take the valid two-attempt synthetic run, lower `max_artifact_bytes` consistently in both manifest and result, lower `max_stream_bytes` and terminal reserve to valid values, and re-hash the changed manifest. All field types and `check_repair_result` still validate. In the final probe:

```text
Actual stored bytes: 38,440
Declared artifact cap: 16,324
inspect_repair_run(...).complete: True
```

Each referenced artifact remains below the per-file bound, so every individual hash check succeeds.

**Consequence:** a run that could not have been retained under its declared budget can be reported complete. Inspection also cannot establish that stage evidence respected the terminal reserve. This matters when M3-E and later evaluation rely on recorded effective budgets.

**Recommended fix:** count actual regular-file bytes, including `result.json`, exactly once; check both the total cap and the stage allocation excluding the terminal files. Use the byte counts already returned by the safe hashing primitive, and stop bounded work once a validated budget is exceeded. Add exact-boundary and one-byte-over inspection tests. Preserve the existing writer accounting tests; they currently pass and do not cover this inspector gap.

## 4. Minor finding

### M3D-R1-N1 — Unreferenced FIFOs are invisible to the run inventory

**Severity:** Minor for the current trusted-writer scope.  
**References:** `src/verilog_copilot/repair_storage.py:552`–560 and `:802`–804.

**Verified evidence:** add `extra.pipe` with `os.mkfifo` to an otherwise complete run. Inspection returns complete and omits it from `files`. Injecting the same FIFO immediately before `finish` also allows the writer to publish a result. Both negative tests fail. The tests for a FIFO replacing a required record still pass and inspection does not hang in these new cases.

**Consequence:** the claim that the stored inventory contains no extra filesystem objects is too broad. A FIFO is neither a regular file nor a directory, and the current inventory silently skips it.

**Recommendation:** classify entries without following links and reject all non-directory, non-regular objects in both completion and inspection scans. Add an extra-FIFO regression alongside the existing required-record substitution tests. This can share the inventory work for I4 and does not require opening the FIFO.

## 5. What works and compatibility assessment

- The new writer keeps ordered attempts, binds parents and previous-candidate bytes, refuses repeated-candidate verification, uses exclusive publication and re-hashes recorded files before completion. Existing positive and negative tests for these rules pass.
- All 12 reviewed sequences stored through the test driver with actual Icarus inspect complete. Correct repairs, initial success, repeats, cycles, lowered-limit exhaustion, provider failure, timeout and pre-verification rejection preserve their expected outcomes.
- Nested record loading is a substantial improvement. Exact keys, enum values, tuple/list shapes and non-boolean integers are checked before constructing nested records. Missing `candidate_source` and a string in place of reviewed-fixture evidence are reported as load problems instead of escaping into the earlier validators.
- The module remains separate from provider transport, runtime controller and verifier execution. It imports approved private M2 publication helpers and the M3-A candidate-stage helper. That coupling is disclosed and acceptable for this bounded slice; a separate utility refactor is unnecessary for approval.
- M2 generation schema 1 and M1 verification schema 3 are unchanged. No provider SDK or dependency was added. Review-fixture provenance and the model-generated RTL execution gate remain unchanged.

The defects arise where independently valid records need joint semantic checks and where inspection continues after failed validation. The correction can stay in `repair_storage.py` and its tests, with documentation/handoff updates under a claim. Rewriting M1/M2, the repair records or the trusted checker is unnecessary.

## 6. Acceptance criteria assessment

| Storage requirement / related M3 criterion | Independent assessment |
| --- | --- |
| Multi-attempt layout, immutable publication, ordered IDs/parents; AC8 | Positive paths pass. Joint persisted-record acceptance is incomplete because of I1–I3. |
| Previous bytes and feedback binding; AC7/AC8 | Existing writer/lineage regressions pass. Prompt sanitization remains the approved M3-B component. |
| No repeat re-verification; AC5 | Writer refusal and real stored repeat/cycle sequences pass. |
| Artifact cap and terminal reserve; AC6 | Writer's ordinary accounting/boundary tests pass. Inspector budget validation fails I4. Runtime preflight and compiled-output bounds remain M3-E integration obligations. |
| Untrusted reads/strict loading; AC8 | Required-record FIFO, symlink, strict JSON and nested-type tests pass. Semantic invalid indexes still crash (I1); extra non-regular inventory is incomplete (N1). |
| Interruption/incomplete runs; AC9 | Existing incomplete/publication-interruption tests pass. Repair CLI SIGINT/SIGTERM evidence is still pending M3-E/F. |
| M1/M2 compatibility; AC10 | Existing source and tests unchanged. Full suites pass with and without Icarus. |
| Repair CLI, complete M3 acceptance and FPGA; AC11–AC14 | Not implemented or established by this slice. |

## 7. Prior issue disposition and remaining limitations

| Prior item | Status and evidence |
| --- | --- |
| M3A-R2-N1, validate nested persisted records before validators | **Fixed for nested construction** by the strict loader. The independent bad-M1 and bad-reviewed-evidence controls pass. This does not imply semantic inspection approval; I1–I3 are distinct newly verified gaps. |
| M3B-R2-N1, feedback-budget stop before request preparation | **Deferred, unresolved before M3-E.** No controller added here. Preserve prior evidence and avoid an extra provider call on that stop. |
| M3C-R1-N1, default-limit exhaustion coverage | **Deferred to M3-E/F.** The stored exhaustion example still lowers the repair limit to one. |
| M3C-R1-N2, malformed static sequence field types | **Deferred, unchanged.** Explicitly outside this handoff; remains non-blocking for the closed static registry. |

Further limits, distinguished from new verified defects:

- Parent-component check/open races are explicitly disclosed in the implementation handoff. This review did not perform a concurrent directory-substitution exploit. Safe final-component reads and the existing symlink tests do not prove race-free containment.
- M1 can create `sim.vvp` before storage measures it. Storage can reject oversized returned evidence but cannot retroactively prevent its creation. M3-E must make its preflight/resource policy concrete; a size estimate alone is not proof of a hard runtime disk cap. Current measured fixture sizes are not a general bound for generated RTL.
- `finish` publishes trajectory and result in separate calls at source lines 548–549. An interruption between them can leave a sealed trajectory without a result. The result file remains the completion marker, so inspection correctly treats missing result as incomplete. The handoff's statement that an interrupted run has no trajectory is stronger than the source guarantees; clarify it in the correction handoff. This interval was inspected in source, not fault-injected independently.
- Technical review does not adopt DECISIONS section 9 proposals or establish live API access, Q05 isolation or Q11 board access. Full M3 still requires the physical FPGA track.

## 8. Prioritized Claude Code corrections and re-review gate

1. **I1:** stop unsafe semantic traversal after invalid result/index/path prerequisites; return incomplete diagnostics without raising.
2. **I2/I3:** add shared local manifest and response/attempt binding checks used by writer and inspector. Reject every contradiction in the reproduction table, including normalized provider error plus candidate/pass, and initial wrong-model responses.
3. **I4:** check actual total and stage bytes against the recorded valid limits, including terminal metadata. Add boundary tests. Address **N1** during the same inventory work if practical.
4. Add permanent regressions, rerun full/focused suites with and without Icarus, repeat the 12 real-Icarus storage sequences and save a new uniquely named correction handoff. Preserve the original R1 handoff and this review.

Re-review acceptance: all four important findings must be independently closed; the 14 adverse probes should return safe rejection rather than accept contradictions or raise unexpectedly, with valid controls retained. N1 may be explicitly deferred if still unresolved; its two probes must then be identified as such. All existing tests must retain their executed pass/skip status, saved records must round-trip, earlier M3-A/B/C source must remain intact unless separately claimed, and no M1/M2 or fixture expectation change may be used to make tests pass. Obtain Codex's saved re-review before treating M3-D as technically approved or relying on it in M3-E.

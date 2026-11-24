# M3-D Independent Re-review R3 — Encoding Correction Verified

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-D  
**Round:** R3  
**Reviewer:** Codex; implementation and corrections authored by Claude Code.  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for repair trajectory storage and inspection in the documented offline fixture scope.

Reviewed [M3D_STORAGE_HANDOFF_R3.md](M3D_STORAGE_HANDOFF_R3.md) against [review R2](M3D_STORAGE_REVIEW_R2.md) and the governing [M3 plan](../milestones/M3_PLAN.md). M3D-R2-I1 is independently verified fixed. Original R1 I1–I4/N1 closures are retained and their probes still pass. No new critical or important finding was verified in this correction. M3-E may proceed under its own exact-file claim; full M3 remains incomplete.

## 1. Scope and preservation

Only the following application/test files changed from the R2-reviewed snapshot:

| File | Current SHA-256 |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | `e73462eccd490cce6bb9cd93083ae202869fc39a2a32d31ca2322c19e616fcf7` |
| `tests/unit/test_repair_storage.py` | `2f5179ea43fb1258ae0a42ae23bda2de7a732c1e8d02eacf31c30322fdf7abcd` |

The first 931 test-file lines reproduce the complete R2 test file's SHA-256 (`9ae64ec0a247fcd755b1424c6362861e7d405c3e832fc1f1145fe94c7bf18b36`). The previous 90 cases were preserved and 18 new cases appended. All other source/tests, trusted fixtures and registry pins are unchanged. Previously read shared instructions, specification, architecture, decisions, team roles and M3 plan were hash-checked unchanged.

The reviewer changes only this report, the review index and the required roadmap status/ownership entry. No application/test/fixture edits, dependency installation, live API calls, commits, tag changes or pushes are part of this review. Historical reports and handoffs are preserved.

Documentation verification passed: `git diff --check`, 164 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming that exact edit scope and unchanged Git heads/tags.

## 2. Independently executed checks

Environment: existing local `.venv`, macOS, Python 3.14.6, pytest 9.2.0 and installed Icarus 13.0. Local evidence directory: `/private/tmp/capstone-m3d-r3-review.4o9vcd6i/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-r3-review.4o9vcd6i/full` | **1351 passed**, 59.53 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-r3-review.4o9vcd6i/no-icarus` | **1289 passed, 62 skipped**, 24.50 s; `no-icarus.log`. All skips name missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_storage.py --basetemp /private/tmp/capstone-m3d-r3-review.4o9vcd6i/focused` | **108 passed**, 7.49 s; `focused.log`. Includes four real-Icarus cases. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-review.fpxuukc3/test_review_probes.py /private/tmp/capstone-m3d-r2-review.8w5coswb/test_additional.py --basetemp /private/tmp/capstone-m3d-r3-review.4o9vcd6i/original-probes` | **29 passed**, 0.88 s; `original-probes.log`. Both earlier reviewer test files are unmodified. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-r3-review.4o9vcd6i/integration_probe.py` | **12/12 real-Icarus stored sequences** inspect complete, retain expected outcomes/call counts and round-trip every typed JSON record byte-for-byte; `real.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-r3-review.4o9vcd6i/real_unicode_probe.py` | **3/3 formerly crashing real-evidence cases** now return incomplete with `public_task.json contains text that cannot be encoded as UTF-8`; no exceptions. `real-unicode.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-r3-review.4o9vcd6i/test_encoding_edges.py --basetemp /private/tmp/capstone-m3d-r3-review.4o9vcd6i/encoding-edges-final` | **5 passed**, 0.21 s; `encoding-edges-final.log`. Additional reviewer tests outside the repository. |

The five additional tests cover isolated low surrogates, invalid surrogate ordering, a surrogate embedded in ordinary text, valid astral Unicode decoded from an escaped surrogate pair alongside Chinese text, and writer refusal before publishing `public_task.json`. An initial scratch-test unpacking mistake was corrected before the final five-test run; it was not an application defect.

The integration probe reuses the earlier reviewer wrapper around Claude's test scaffolding with its actual Icarus verifier. These are independently executed reviewed-fixture results, not model results or an implemented repair controller. The historical R1 real-run compatibility control also remains passing. Claude's reported old-source sensitivity experiment was not independently rerun; it is not needed to claim the executed results above.

## 3. Findings and closure evidence

| Issue | Disposition | Evidence |
| --- | --- | --- |
| **M3D-R2-I1** — unencodable loaded task reaches hashing | **Fixed.** | `_encoding_problem` at `repair_storage.py:188`–198 checks canonical UTF-8 serialization and reports expected encoding/serialization failures. `_load_file` at `:938`–957 rejects unusable parsed records before typed construction or downstream hashing. All three original Unicode cases pass as safe rejections, including real-Icarus saved evidence. |
| Writer task boundary for R2-I1 | **Fixed.** | `write_public_task` at `:459`–469 checks encoding before task hashing/publication. The added independent writer probe confirms no task file is published on rejection. |
| Invalid loaded task passed to binding | **Fixed.** | `_record_problems` at `:1044`–1048 validates the task and makes an invalid task unavailable to dependent binding. Permanent regression passes. |
| **M3D-R1-I1** — invalid-index traversal | **Fixed; closure retained.** | Original index/path probes and current storage regressions pass. |
| **M3D-R1-I2** — manifest checks/bindings | **Fixed; closure retained.** | Original re-hashed contradiction probes and malformed-manifest controls pass. Historical source-hash values remain readable. |
| **M3D-R1-I3** — response/outcome/model consistency | **Fixed; closure retained.** | Service-error/pass contradiction and initial wrong-model writer/inspector probes pass as rejections. |
| **M3D-R1-I4** — total artifact-budget inspection | **Fixed; closure retained.** | Original over-budget probe and permanent exact/over total and stage-reserve boundary tests pass. |
| **M3D-R1-N1** — extra FIFO inventory | **Fixed; closure retained.** | Original writer and inspector probes pass as rejections without blocking. |

The correction uses the existing canonical serializer without changing task hashes, fingerprints or schemas. It preserves valid Unicode support and adds no broad exception handler around the entire inspector. The read-boundary check covers every loaded record type, avoiding a task-only workaround. Existing M1/M2 and M3-A/B/C contracts are unchanged. No new code defect is raised by this review.

## 4. Slice acceptance and remaining non-blocking obligations

For M3-D, the executed evidence establishes ordered multi-attempt storage, immutable publication, parent/previous-byte binding, repeat-verification refusal, actual writer accounting, total/stage inspection budgets, safe reported rejection of the reviewed malformed inputs, and incomplete-run distinction. It also retains the prior suite's regression coverage with and without Icarus. These address the storage portions of M3-AC5/AC6/AC8/AC9/AC10; they do not establish the full controller/CLI or hardware criteria.

The following items remain outside this slice's approval:

| Item | Current disposition / required action |
| --- | --- |
| **M3A-R2-N1**, validated nested persisted construction | **Fixed; retained.** Strict loading and malformed-nested-record controls continue to pass. |
| **M3B-R2-N1**, feedback budget can stop before request preparation | **Deferred to M3-E; unresolved.** Use a valid terminal representation or reject unsupported budgets before running. Preserve prior evidence and make no extra provider call. A contract change needs its own claim/review. |
| **M3C-R1-N1**, default-limit exhaustion | **Deferred to M3-E/F.** Test three distinct repairable failures under default limits; the current stored exhaustion sequence lowers the limit. |
| **M3C-R1-N2**, static sequence field-type checks | **Deferred; minor and non-blocking for the closed code-authored registry.** Requires its own claim if addressed. |
| M3-E sequence/provenance enforcement | Reject incompatible sequence limits before creating runs. Derive execution permission independently for each attempt, including negative tests with tampered or untrusted responses. Expectations are never runtime verdicts. |
| Runtime resources and interruption | Make stage/deadline/artifact preflight concrete, including tool probes and cleanup. M1 can create `sim.vvp` before storage measures it; post-execution rejection alone is not a proven runtime disk cap. Add controller/CLI cancellation evidence. |

The disclosed parent-component check/open race remains a limitation; this round did not independently exploit concurrent directory substitution. Required-record no-follow checks and ordinary symlink tests do not prove race-free containment. The result file remains the completion marker if publication stops between sealed trajectory and result.

Q02 live access/budget and Q05 generated-RTL isolation remain open gates. Q11 board/tool access and the physical FPGA demonstration remain part of full fall M3 acceptance. No benchmark, live-model performance, full repair CLI, complete M3 verdict or team adoption of pending architectural proposals is claimed.

## 5. Handoff and next acceptance gate

**Next bounded task: Claude Code implements M3-E, the repair controller and CLI, under its own exact-file claim.** Read this report and the carried M3-A/B/C reviews first. Resolve the feedback-budget terminal representation before relying on it, collect Git revision/dirty state before creating run artifacts, and record every attempted stage and failure through the reviewed storage.

M3-E review should require the actual CLI to demonstrate repaired mismatch/compile failures, immediate pass, repeat/cycle stops, default-limit exhaustion, terminal infrastructure/provider/policy outcomes, provenance denial, effective budgets and SIGINT/SIGTERM cleanup. Preserve M1/M2 behavior, the approved storage contract and trusted fixtures. Save a unique implementation handoff and obtain independent review; do not infer complete M3 approval from this storage verdict.

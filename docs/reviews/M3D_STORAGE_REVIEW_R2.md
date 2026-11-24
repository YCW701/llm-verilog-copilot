# M3-D Independent Re-review R2 — Storage Corrections

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-D  
**Round:** R2  
**Reviewer:** Codex; corrections authored by Claude Code.  
**Verdict:** **CHANGES REQUIRED**

Addresses [M3D_STORAGE_HANDOFF_R2.md](M3D_STORAGE_HANDOFF_R2.md), following [review R1](M3D_STORAGE_REVIEW_R1.md). All four original important findings and minor N1 are verified fixed for their reported reproductions. One additional important exception path in the new manifest binding prevents approval. The remaining fix is narrow and belongs in storage validation; no M1/M2 rewrite is needed.

## 1. Scope and preservation

Read the handoff, earlier review, ownership ledger and governing specification, architecture, decisions, team roles and [M3 plan](../milestones/M3_PLAN.md).

Compared source/test hashes against the R1 snapshot: only these two files changed:

| File | Current SHA-256 |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | `bf4f844354e056cf66a6097a34f007fc1577c8fda6c8628d677f58efae46c046` |
| `tests/unit/test_repair_storage.py` | `9ae64ec0a247fcd755b1424c6362861e7d405c3e832fc1f1145fe94c7bf18b36` |

The first 710 lines of the test file hash to `6af0346a269b8a31751b21ea8367a9fb18df0dca28af233fd66cd493bec0e0fa`, exactly the R1 test file. Earlier cases were preserved; the 27 new cases bring storage coverage to 90 tests. M1/M2, M3-A/B/C, fixtures and registry pins remain unchanged.

This is review-only. Only this new report, the review index and the required roadmap status/ownership entry are edited by Codex. No application/test edits, installation, live API call, commit or push is performed. Historical reviews and handoffs are preserved.

Documentation checks passed: `git diff --check`, all 160 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming the exact edit scope and unchanged application/tests, history, personal instructions and Git heads/tags.

## 2. Independently executed checks

Environment: existing local `.venv`, macOS, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. Local scratch evidence: `/private/tmp/capstone-m3d-r2-review.8w5coswb/`.

| Executed command | Result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-r2-review.8w5coswb/full` | **1333 passed**, 63.92 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3d-r2-review.8w5coswb/no-icarus` | **1271 passed, 62 skipped**, 26.00 s; `no-icarus.log`. All skips identify missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_storage.py --basetemp /private/tmp/capstone-m3d-r2-review.8w5coswb/focused` | **90 passed**, 6.31 s; `focused.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-review.fpxuukc3/test_review_probes.py --basetemp /private/tmp/capstone-m3d-r2-review.8w5coswb/original-probes` | **19 passed**, 0.52 s. The original reviewer probes are unmodified; previously 14 failed and 5 controls passed. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-r2-review.8w5coswb/integration_probe.py` | **12/12 real-Icarus stored sequences** inspect complete, match expected stops/call counts, and round-trip every typed JSON record byte-for-byte. `real.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-r2-review.8w5coswb/real_tamper_probe.py` | Original real-evidence invalid index, malformed manifest and error-response/pass contradictions now return incomplete with relevant diagnostics; **no exceptions**. `real-tamper.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-r2-review.8w5coswb/test_additional.py --basetemp /private/tmp/capstone-m3d-r2-review.8w5coswb/additional-final` | **3 failed, 7 passed**, 0.51 s. Three failures reproduce the new Unicode exception; controls include historical-run compatibility, malformed manifest shapes and valid non-ASCII task text. `additional-final.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3d-r2-review.8w5coswb/real_unicode_probe.py` | The same three Unicode exception cases reproduce against copies of a passing real-Icarus trajectory. `real-unicode.log`. |

The integration script is the earlier reviewer wrapper around the implementation's `drive` scaffolding with its actual `real_verify` operation. It is independently executed fixture evidence, not a finished application controller. No live model is involved. The additional negative tests use synthetic-verifier scaffolding to isolate the inspector; the separate real-evidence reproduction confirms the defect is not caused by that stand-in.

Claude's mutation and old-source sensitivity claims were not independently rerun as separate experiments. This verdict relies on the executed checks above and direct source inspection.

## 3. Prior finding disposition

| Original issue | Status | Independent evidence and current references |
| --- | --- | --- |
| **M3D-R1-I1** — invalid-index traversal | **Fixed for reported cases.** | Original negative/oversized index probes now return incomplete. At `repair_storage.py:956`–970 the result is semantically checked and invalid results skip record traversal. The extra path guard is at `:1030`–1035. New R2-I1 below concerns a different, nested task hashing path. |
| **M3D-R1-I2** — manifest validity/bindings | **Fixed for reported cases.** | Six original re-hashed contradictions are rejected; current permanent tests add settings, source paths, provider version and schema checks. `check_repair_manifest` at `:192`, admission at `:436`, and binding at `:246` and `:1079`–1080. Recorded source hashes are checked for syntax rather than equality to current code, preserving historical runs. |
| **M3D-R1-I3** — response/outcome/model binding | **Fixed.** | Original service-error-plus-pass and initial wrong-model probes reject safely. Writer checks model/adapter version at `:518`–534, `close_attempt` invokes the shared outcome helper at `:646`, and inspection invokes it at `:1057`–1058. The former real-Icarus contradiction is now reported incomplete. |
| **M3D-R1-I4** — aggregate artifact budget | **Fixed for reported cases.** | Original total-budget probe rejects; new exact-boundary/one-byte-over total and stage-reserve cases pass. `_hash_and_budget_problems` at `:976` uses actual hash byte counts, includes terminal metadata and checks the stage allocation. |
| **M3D-R1-N1** — invisible extra FIFO | **Fixed.** | Both original FIFO inventory probes pass. `_inventory` at `:295` uses `lstat`; writer completion at `:700` and inspection at `:948` reject non-regular objects without opening the FIFO. |
| R1 publication-interval clarification | **Fixed in handoff wording; behavior pinned.** | The new interruption test passes. A sealed trajectory may remain without `result.json`; inspection correctly reports it incomplete. The original report/handoff remain unchanged. |

These are meaningful corrections. The remaining issue does not invalidate their verified closure, but the complete inspector still fails its promised malformed-input behavior.

## 4. New finding: M3D-R2-I1 — Invalid Unicode in a loaded public task escapes manifest binding

**Severity:** Important; fix before M3-D approval and dependent M3-E integration.

**References:** `src/verilog_copilot/repair_storage.py:252`–253 and `:1076`–1080; the called UTF-8 conversion is `src/verilog_copilot/models.py:263`–266, via `:577`–579. The storage loader checks the field is a Python string but does not establish that it can be encoded for canonical hashing.

**Verified reproduction:** start with an otherwise complete `wrong-behavior-then-correct` run. Change one field of `public_task.json` as follows, then update that file's artifact hash in `result.json`:

| Field | JSON value | Actual result |
| --- | --- | --- |
| `description` | `"\ud800"` | `UnicodeEncodeError` escapes inspection |
| `revision` | `"\ud800"` | `UnicodeEncodeError` escapes inspection |
| `constraints` | `["\ud800"]` | `UnicodeEncodeError` escapes inspection |

The file itself contains ordinary ASCII JSON escape bytes and passes the strict UTF-8 file decoding/JSON parser. It is the decoded unpaired surrogate that cannot be encoded as canonical UTF-8. Each new test expects an incomplete inspection and instead fails with:

```text
UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800': surrogates not allowed
```

Exact exception positions vary by field. All three reproduce on real-Icarus saved evidence. An ordinary Chinese description passes through generation, storage and inspection in a positive control, so the required fix must retain valid Unicode support.

**Cause:** `_record_problems` has already noticed that the public task differs from the initial request, but still calls `manifest_binding_problems` because it guards only manifest problems and object presence. That helper computes `task_content_sha256(task)` without checking encodability or handling the expected input error. The outer inspector catches only `OSError`. Guarding invalid result indexes fixed the original exception, but did not make nested loaded records safe for every later operation.

**Consequence:** corrupt or adversarial saved task text can still crash a future inspector CLI or analysis consumer rather than return an incomplete run. This is a reproducible validation failure, not a demonstrated RTL execution or checker-integrity bypass.

**Concrete recommendation:** validate canonical task encodability before hashing/binding untrusted task records and report the expected encoding failure as an inspection problem. Respect prior validation failures before running helpers whose preconditions are not established. Keep the correction local to storage or its input boundary; do not change canonical fingerprints, reject all non-ASCII text, weaken trusted evidence checks, or add a blanket exception handler that hides unrelated bugs. Add permanent tests for these three escaped-surrogate cases and a valid non-ASCII control.

## 5. Compatibility, scope and remaining obligations

The ordinary M3-D requirements remain demonstrated: ordered immutable attempts, parent/previous-byte binding, repeated-candidate refusal, actual writer budget accounting and incomplete-run reporting. Existing cases are preserved. The new shared manifest, response and inventory helpers are appropriately scoped and avoid unnecessary M1/M2 refactoring.

An R1 real-Icarus run remains accepted by the corrected inspector, so this review found no backward-compatibility regression in that example. Full M1/M2 suites pass and their source/fixtures are unchanged. The approved M3-A/B/C contracts remain intact.

| Carried item | Disposition |
| --- | --- |
| M3A-R2-N1, nested persisted-record construction | **Fixed, retained.** The strict loader and prior malformed-nested-record controls pass. Encodable task content still needs R2-I1's semantic check. |
| M3B-R2-N1, pre-request feedback-budget result | **Deferred, unresolved before M3-E.** |
| M3C-R1-N1, default-limit exhaustion | **Deferred to M3-E/F.** |
| M3C-R1-N2, static sequence field-type checks | **Deferred, non-blocking for the current closed registry.** |

The disclosed parent-component check/open race and M1's unbounded `sim.vvp` creation remain limitations, not independently exploited in this round. M3-E must make stage preflight and resource behavior concrete; post-execution storage refusal is not proof of a runtime disk cap. No CLI repair loop, CLI-level signal acceptance, live provider integration or physical-board demonstration is established here. Q02/Q05/Q11 and the full [M3 acceptance matrix](../milestones/M3_PLAN.md#8-acceptance-matrix) retain their gates. Review approval does not adopt pending team decisions.

## 6. Action items and next re-review acceptance

1. Claude Code claims the storage source/tests and correction handoff paths, fixes **M3D-R2-I1**, and adds focused regression tests without changing existing fixtures or record fingerprints.
2. Re-run the 19 original probes, all storage tests and full suites with/without Icarus. Keep the 12 actual stored sequence outcomes and historical compatibility intact.
3. Require all three new negative cases to return `complete=False` with useful problems and no exception; retain the seven passing additional controls, especially valid non-ASCII text.
4. Save a unique next correction handoff, release ownership and obtain Codex's saved R3 verification before M3-D is considered technically approved.

Only this one important follow-up remains for the reviewed correction batch. Do not rewrite the implementation or begin dependent M3-E storage integration to work around it.

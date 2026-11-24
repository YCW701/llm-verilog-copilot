# M3-D Implementation Handoff R2: Corrections for Review R1

**Date:** November 23, 2026
**Slice:** M3, slice M3-D (repair trajectory storage, limits and inspection)
**Implementer:** Claude Code
**Addresses:** [M3D_STORAGE_REVIEW_R1.md](M3D_STORAGE_REVIEW_R1.md):
- Important findings **M3D-R1-I1, I2, I3 and I4**;
- Minor finding **N1**;
- the review's clarification about the interval between publishing the trajectory and the result.

It builds on [handoff R1](M3D_STORAGE_HANDOFF_R1.md).
**Status:** All findings are claimed fixed. This is implementer evidence, and Codex verification is pending (rule 11). M3-E has not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | Corrections. SHA-256 `bf4f8443…`; at review it was `c9adccf9…`. |
| `tests/unit/test_repair_storage.py` | 27 regression cases appended. The 63 earlier cases are unchanged. SHA-256 `9ae64ec0…`. |
| `docs/reviews/M3D_STORAGE_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-D status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

These are unchanged:

| File | SHA-256 prefix |
| --- | --- |
| `generation_storage.py` | `693bca88` |
| `repair_models.py` | `32b7427e` |
| `feedback.py` | `8837d918` |
| `repair_prompts.py` | `a22dea6a` |
| `repair_mock.py` | `9719fe1a` |
| `repair_sequences.py` | `3a40f08c` |
| `models.py` | `b3720363` |

Fixtures and DECISIONS are also unchanged, and `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status (claimed; Codex verification pending)

### M3D-R1-I1: an invalid result is reported, never traversed into an exception. **Fixed (claimed)**

`inspect_repair_run` validates the loaded result with `check_repair_result` first. If that fails:
- the hash and budget checks still run;
- the stored records are not traversed, and the problem "stored records were not inspected because result.json is invalid" is reported.

Inside the traversal, every derived attempt path is also guarded: a `ValueError` from `repair_attempt_dir` becomes a problem. There is no blanket exception handler.

### M3D-R1-I2: manifest validation and binding. **Fixed (claimed)**

New local `check_repair_manifest`, used both when the writer admits a manifest and during inspection. It checks:
- the exact key order;
- the schema and supported layout versions;
- non-empty text fields;
- a safe `run_id`;
- `code_revision` through the M2 `check_code_revision`;
- that `source_sha256` maps package module paths (such as `providers/__init__.py`) to sha256 values. This is a syntax check only, so historical runs remain inspectable;
- the task identity shape;
- that the initial request records a prompt identity and fingerprint;
- that the provider's name, kind and provenance policy agree, its adapter identity is safe, and a mock has a fixture-sequence ID;
- the model-label pattern;
- that settings are `[name, value]` pairs;
- that `limits` loads as valid `RepairLimits`.

New `manifest_binding_problems`, used at `finish` and in inspection, binds the manifest to:
- the stored public task (ID, revision, content hash);
- the initial request (prompt version and hash, fingerprint, model label, settings);
- the result's limits and `run_id`;
- every stored response's adapter ID, adapter version and kind.

### M3D-R1-I3: responses bound to attempt outcomes and model identity. **Fixed (claimed)**

- **Writer.** `write_response` for attempt 0 now requires the request's model label (repairs already did) and the manifest's adapter version as well as its adapter ID and kind.
- **New `response_outcome_problems`, applied by `close_attempt` and by inspection.** It enforces:
  - the response answers the request with its model label;
  - the provider stage is `ok` exactly when the response classifies as usable under that request's limit;
  - a failed provider stage is the attempt's terminal category, at the provider stage, with no candidate or verification;
  - a never-invoked attempt has no response.
- Valid halted and never-invoked cases remain accepted.

### M3D-R1-I4: the whole-run budget is checked on inspection. **Fixed (claimed)**

New `_hash_and_budget_problems`:
- uses the byte counts from the safe hashing primitive;
- counts every referenced file plus `result.json` exactly once;
- requires the total to be at most the recorded `max_artifact_bytes`, and stops hashing once it is exceeded;
- requires the stage bytes (everything except `trajectory.json` and `result.json`) to fit within `max_artifact_bytes − terminal_reserve_bytes`, when the recorded limits are valid.

### M3D-R1-N1: non-regular objects in the inventory. **Fixed (claimed)**

New `_inventory` classifies every entry with `os.lstat`, without following or opening anything. Symlinks and any non-regular, non-directory object (FIFO, socket, device) are reported. `finish` (through `_disk_problems`) and `inspect_repair_run` both use it, so an extra FIFO prevents completion and makes inspection report the run incomplete.

### The trajectory and result publication interval. **Clarified**

R1 said an interrupted run has no `trajectory.json`, which is too strong. `finish` publishes `trajectory.json` and then `result.json` in two steps, so an interruption between them leaves a sealed trajectory without a result. `result.json` is the completion marker, and inspection reports such a run as incomplete. A new fault-injection test pins this case.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_storage.py` | **90 passed** (63 earlier + 27 new) |
| Same command with `PATH=/usr/bin:/bin` | **86 passed, 4 skipped** (`test_repair_storage.py:688`, "iverilog and/or vvp not found on PATH") |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-review.fpxuukc3/test_review_probes.py` (Codex's 19 review probes, unmodified) | **19 passed**. The 14 adverse probes are now safely rejected, and the 5 controls still pass. At review: 14 failed, 5 passed. |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py tests/unit/test_generation_storage.py tests/unit/test_generation_models.py` | **592 passed** |
| Full suite, same options | **1333 passed** in 62.71 s |
| `PATH=/usr/bin:/bin` + full suite | **1271 passed, 62 skipped** in 24.73 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/integration.py <scratch dir>` (the R1 real-Icarus integration) | **12 sequences, 0 problems.** Every run inspects complete and every record round-trips. The largest trajectory plus result is 30,477 bytes; `sim.vvp` was 5,150–5,780 bytes. |
| Codex's `real_tamper_probe.py`, copied to my scratch and pointed at Codex's stored real-Icarus `wrong-behavior-then-correct` run | Invalid index: **incomplete**, with "attempt indexes must run 0, 1, 2…" and "not inspected". Manifest contradiction: **incomplete** ("manifest provider has the wrong shape"). Error response backing a pass: **incomplete** (the response classification disagrees with the provider stage). No exception in any case. |
| `inspect_repair_run(<Codex's stored run>)` | **complete**. That run was written by the R1 code, so the stricter checks still accept historical runs. |

**Sensitivity against the reviewed source.** I rebuilt the reviewed `repair_storage.py` exactly (SHA-256 `c9adccf9`) from an R1 mutation copy by reversing its single change, and pointed `PYTHONPATH` at it.

| Suite run against the reviewed source | Result |
| --- | --- |
| Current `test_repair_storage.py` | 20 failed, 68 passed |
| Codex's probes | 14 failed, 5 passed, as at review |

The new cases that also pass on the reviewed source are controls for behavior that already held:
- a boolean index, which the loader already rejected;
- an unsafe derived `verification_ref` or `sample_id`;
- a changed `repair_schema_version`;
- the close-attempt outcome case, which other R1 checks already caught;
- the trajectory-then-result interruption.

**Mutation check of the new rules.** Run in scratch copies, with `PYTHONPATH` pointing at each mutant. I disabled each of these 9 rules in turn:

1. skipping traversal of an invalid result;
2. the manifest binding;
3. the manifest layout check;
4. the inspection outcome binding;
5. the writer's initial-model check;
6. the total budget;
7. the stage budget;
8. the non-regular object check;
9. the provider-identity binding.

All 9 are caught. Two (rules 1 and 5) were at first covered only by a second, redundant layer: guarded path derivation for rule 1, and `close_attempt`'s outcome binding for rule 5. I added direct tests for each layer: an invalid result must produce the "not inspected" diagnostic, and `write_response` itself must refuse a wrong-model response.

**New tests (27):**
- **I1:** indexes −1, 999, 3 and `True`; unsafe derived paths; an invalid result is not traversed.
- **I2:** nine manifest fields rewritten with consistent hashes; provider identity bound to every response; the writer refuses invalid manifests.
- **I3:**
  - an error response cannot back a pass;
  - the initial response's model label is bound in inspection and in the writer, both through `drive` and directly at `write_response`;
  - `close_attempt` binds the response outcome.
- **I4:** the exact total-budget boundary and one byte over; the stage reserve boundary and one byte over. Both converge the rewritten limits to a stable stored byte count.
- **N1:** an extra FIFO makes inspection incomplete, and stops `finish`.
- **Interval:** an interruption between the trajectory and the result leaves a run that is incomplete.

## 4. Limitations and carried items

- **Concurrent races.** A parent path component swapped concurrently remains a disclosed race, as in M2. The final component is opened `O_NOFOLLOW`, and the inventory uses `lstat`.
- **`sim.vvp`.** M1 does not bound it; storage refuses oversized evidence only when recording it. M3-E must make its pre-verification resource policy concrete.
- **Carried into M3-E:**
  - M3B-R2-N1, the feedback-budget stop;
  - refusing incompatible sequence limits;
  - a provenance-block test double;
  - default-limit exhaustion (M3C-R1-N1);
  - the pre-verify check of `remaining_stage_bytes`.
- **M3C-R1-N2** is still deferred, under its own claim.
- `M3_PLAN.md`'s M3-A status line is outside my claim.

## 5. Next step and ownership

Codex should verify I1–I4 and N1 and save `M3D_STORAGE_REVIEW_R2.md`. M3-E follows after approval. My ROADMAP claim is released.

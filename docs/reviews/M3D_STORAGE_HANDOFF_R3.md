# M3-D Implementation Handoff R3: Correction for Review R2

**Date:** November 23, 2026
**Slice:** M3, slice M3-D (repair trajectory storage, limits and inspection)
**Implementer:** Claude Code
**Addresses:** finding **M3D-R2-I1** (Important) in [M3D_STORAGE_REVIEW_R2.md](M3D_STORAGE_REVIEW_R2.md). It builds on [handoff R2](M3D_STORAGE_HANDOFF_R2.md). Review R2 verified the R1 findings I1–I4 and N1 as fixed.
**Status:** Claimed fixed. This is implementer evidence; Codex verification is pending (rule 11). M3-E has not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_storage.py` | Narrow correction. SHA-256 `e73462ec…`; it was `bf4f8443…` at review. |
| `tests/unit/test_repair_storage.py` | 18 regression cases appended. The 90 earlier cases are unchanged. SHA-256 `2f5179ea…`. |
| `docs/reviews/M3D_STORAGE_HANDOFF_R3.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-D status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

Unchanged:
- `models.py` (`b3720363`), including canonical serialization and every fingerprint and task-hash rule;
- `generation_storage.py` (`693bca88`) and `repair_models.py` (`32b7427e`);
- the rest of M3-A/B/C, the fixtures and DECISIONS. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0.

No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status

### M3D-R2-I1: unencodable text in a loaded record. **Fixed (claimed)**

**The fix.** A new local helper, `_encoding_problem(record)`, reports when a record cannot be canonically serialized as UTF-8 JSON, using the same `models.canonical_json_bytes` that task hashes and fingerprints use. The usual cause is a decoded unpaired surrogate such as `"\ud800"`, which strict JSON parsing accepts as escaped ASCII. It is applied at two points:

1. **The inspection boundary (`_load_file`).** Every parsed file is checked before it is constructed or used: the result, manifest, public task, trajectory, and each request, feedback, response, candidate and verification record. An unencodable file is reported (for example, "public_task.json contains text that cannot be encoded as UTF-8") and treated as unusable. Later hashes, fingerprints and bindings therefore never see it.
2. **The writer (`write_public_task`).** An unencodable task is refused with `RepairStorageError` before it is hashed. Other writer inputs already pass `check_request`, `check_repair_request` or `check_response`, which report encoding problems.

**Prior validation is now respected.** Inspection runs `check_task_spec` on the loaded public task. When that fails, the problem is reported and the manifest binding, which hashes the task, is skipped, so a helper never runs without its precondition. The fix adds no blanket exception handler, changes no canonical fingerprint, and rejects no valid non-ASCII text.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_storage.py` | **108 passed** (90 earlier + 18 new) |
| Same command with `PATH=/usr/bin:/bin` | **104 passed, 4 skipped** (`test_repair_storage.py:688`, "iverilog and/or vvp not found on PATH") |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-r2-review.8w5coswb/test_additional.py` (Codex's R2 tests, unmodified) | **10 passed**; at review, 3 failed and 7 passed |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3d-review.fpxuukc3/test_review_probes.py` (Codex's R1 probes) | **19 passed** |
| Codex's `real_unicode_probe.py`, copied to my scratch and pointed at Codex's stored real-Icarus `wrong-behavior-then-correct` run | All three cases (`description`, `revision` and `constraints` set to `"\ud800"`) return **complete=False**, with the single problem "public_task.json contains text that cannot be encoded as UTF-8". No exception. |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py tests/unit/test_generation_storage.py tests/unit/test_generation_models.py` | **592 passed** |
| Full suite, same options | **1351 passed** in 70.12 s |
| `PATH=/usr/bin:/bin` + full suite | **1289 passed, 62 skipped** in 26.40 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/integration.py <scratch dir>` (real Icarus) | **12 sequences, 0 problems.** Every run inspects complete and every record round-trips; the largest trajectory plus result is 30,474 bytes. |

**Sensitivity against the reviewed source.** I rebuilt the reviewed `repair_storage.py` exactly (SHA-256 `bf4f8443`) by reversing this correction, and pointed `PYTHONPATH` at it.

- **Current storage tests:** 11 failed and 97 passed. The 11 failures are:
  - the three surrogate cases in the public task;
  - six cases in other records (repair prompt, feedback category, response timestamp, candidate provenance basis, manifest platform, trajectory run ID). Some of these raised on the old code; others were reported, but without an encoding diagnostic;
  - one in a result timestamp;
  - the writer refusing an unencodable task.
- **Controls:** the non-ASCII control, the malformed-manifest types and the invalid-task binding skip pass on both versions.
- **Codex's R2 tests:** 3 failed, matching the review.

**New tests (18):**
- **Surrogates:** in three public-task fields; in six other stored record types; and in `result.json`, each reported, never raised.
- **Writer:** it refuses an unencodable public task.
- **Codex's malformed-manifest type cases:** `task`, `initial_request`, `limits`, `provider.name` and `source_sha256`.
- **Valid non-ASCII control:** a full two-attempt run with Chinese and German text and `≤` in the task description stores and inspects complete, and the stored task round-trips.
- **Invalid loaded task:** reported, with the dependent bindings skipped.

## 4. Limitations and carried items

These are unchanged from R2:
- the disclosed race when a parent path component is swapped;
- `sim.vvp` is not bounded by M1;
- the M3-E obligations: M3B-R2-N1, refusing incompatible sequence limits, a provenance-block test double, M3C-R1-N1, and the pre-verify budget check;
- M3C-R1-N2, deferred;
- `M3_PLAN.md`'s M3-A status line, outside my claim.

## 5. Next step and ownership

Codex should verify M3D-R2-I1 and save `M3D_STORAGE_REVIEW_R3.md`. M3-E follows after approval. My ROADMAP claim is released.

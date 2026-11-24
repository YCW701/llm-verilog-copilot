# M2-D Generation Storage Re-review — Round 2

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-D, one-shot generation artifact storage  
**Reviewer** Codex  
**Verdict** **CHANGES REQUIRED**  
**Evidence** [R1 findings](M2D_STORAGE_REVIEW_R1.md) and [R2 correction handoff](M2D_STORAGE_HANDOFF_R2.md)

All eight original probes now pass. The coordinator also saved and inspected a complete run using a real Icarus pass on the exact reviewed `adder4` fixture, including the verifier's candidate copy and logs. Two related gaps remain in the R1 evidence and manifest checks. A result can contradict the manifest's run mode, and inspection can accept a missing RTL file if its result reference is also missing while the candidate record still names it. Both affect the completeness or reproducibility guarantees M2-E will rely on. No Critical finding was established.

## Prior findings

| Finding | Severity | Status and evidence |
| --- | --- | --- |
| M2D-R1-I1 · Incomplete references and cached hashes | Important | **Partially fixed.** Finalization refuses omissions, duplicate paths, extra or missing files, and on-disk changes to recorded evidence. The original manifest-only, changed-candidate and missing-trajectory probes pass. Inspection still misses the candidate dependency described below. `generation_storage.py:461`, `:538`. |
| M2D-R1-I2 · Inspection follows a symlinked result | Important | **Fixed.** The original symlink probe passes. Permanent tests demonstrate early symlink refusal, hard-bounded result reading and incomplete status for read/hash `OSError`. `generation_storage.py:530`, `:552`. |
| M2D-R1-I3 · Premature trajectory | Important | **Fixed.** A successful provider outcome requires candidate metadata before sealing. A started verifier requires its record. The no-candidate provider-error control still completes, and late records are refused. The independent probe accepts refusal at the earlier sealing step. `generation_storage.py:427`. |
| M2D-R1-I4 · Manifest drift | Important | **Partially fixed.** The original 512-byte budget mismatch now fails validation as intended. Task content, prompt, fingerprint, model/settings, budget, and adapter identity checks are covered by the current tests. The result's mode still needs to be bound to the manifest. `generation_storage.py:301`, `:323`, `:344`, `:461`. |
| M2D-R1-I5 · Fallible hash after publication | Important | **Fixed.** Publication hashes the serialized payload before linking. The old post-publication read-fault probe passes, and the suite verifies artifact rehash errors before finalization. Cleanup failure after publishing is reported through `GenerationRun.warnings` and a leftover temp file is visible to inspection. `generation_storage.py:113`, `:272`. |
| FU-M1-1 · Version logs for same-basename tool wrappers | Minor | **Deferred.** Existing M1 follow-up remains applicable before using such wrappers. |

The M2-C approved source hashes still match its re-review. The prior M2-B I/O normalization and M2-C range parsing, escaped names, duplicate scanning and Unicode validators retain their passing regressions in the full suite.

## Remaining findings and acceptance checks

### I1 follow-up — Inspection misses RTL required by the candidate record

**Important. Independently reproduced.** The inspector's minimum set includes `candidate.json` when `candidate_id` is present. It never checks the relative `candidate_ref` and successful extraction recorded in that metadata. I stored the reviewed generation-only example in a scratch run. I removed the generated `candidate.v` copy and its entry in `result.json`, leaving `candidate.json` and its reference unchanged. `inspect_run()` returned `complete=True` with no problems despite the unresolved candidate link. The writer correctly rejects the equivalent incomplete publication when it still holds the original evidence set. This residual gap is in inspection of on-disk evidence. [Required-path and inspection code](../../src/verilog_copilot/generation_storage.py) at lines 538–605.

**Fix and regression.** For a result that names a candidate, read the contained `candidate.json` under a bound and check the small set of fields needed for completeness. A successful extraction must name the fixed attempt `candidate.v`, with a corresponding result reference and matching file hash. A failed extraction can complete with candidate metadata alone. Keep a provider-error run with no candidate valid. Retest the deleted file and reference case. Strict record reconstruction remains part of replay.

### I4 follow-up — Final result can contradict the manifest's run mode

**Important. Independently reproduced.** `write_result` validates the result internally and against the attempt records, but it never compares `result.mode` to the immutable manifest. I wrote a `verify` manifest with the approved reviewed mock example's request and candidate. I then finalized its existing `generate_only` result through the public storage API. Storage published it, leaving the manifest and result describing different requested run modes. This can record a verification request as generation-only even with internally valid stage and artifact records. [Manifest and finalization](../../src/verilog_copilot/generation_storage.py) at lines 205–220 and 461–491.

**Fix and regression.** Require the terminal result to use the manifest mode before publishing `result.json`. Test the `verify` manifest with a generation-only result, and assert that rejection leaves the run incomplete. Keep valid generate-only and verify cases, including normalized failures, working.

The two targeted regressions above are the re-review gate. Preserve existing corrections, the trusted-verifier boundary, and the runnable fixture-pass and provider-error controls. The handoff documents a return-type change for `write_verification`. M2-E should take the `verification.json` reference from the returned list and use `run.written` for the final artifact set. No model or schema redesign is needed for the two fixes.

## Independently executed checks

macOS with Python 3.14.6, pytest 9.2.0, and Icarus Verilog 13.0. Commands used the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1` and cache disabled. `$review_tmp` refers to `/private/tmp/capstone-m2d-r2.CS20mL`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/full"` | **799 passed** in 39.00 s. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/no-icarus"` | **751 passed, 48 skipped** in 7.48 s. Each skip identified missing Icarus tools. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py --basetemp "$review_tmp/focused"` | **79 passed** in 1.06 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q "$review_tmp/test_prior.py" --basetemp "$review_tmp/prior"` | **8 passed** in 0.21 s. The trajectory probe was adjusted to accept refusal at sealing, before the late candidate write. The other seven probes were retained. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q "$review_tmp/test_remaining.py" --basetemp "$review_tmp/additional"` | **2 failed, 2 passed** in 0.30 s. The manifest-mode and missing-RTL probes failed. A deeply nested JSON input was reported incomplete, and a trusted `adder4` Icarus verification pass produced complete stored evidence. |

The correction changed only `generation_storage.py` and its tests among application/test paths since the R1 snapshot. Their inspected SHA-256 values are `a9fedaf2e532e3a08837c92cb4b958e33b18407673330d55b19296ea5f96fd79` and `66f5683b77aa18af58f1ecc12c809c4ae46099d840e9d8bc767c5f3b3da4c29a`. The M1 source, original fixtures, policy tests, package configuration and contract examples match HEAD. Claude's mutation and pre-fix sensitivity results are recorded in the handoff. This review did not independently rerun those experiments. M2-E, M2-F, live inference and simulation of model-generated RTL were outside the executed checks.

## Next work

1. Correct the I1 and I4 follow-ups, add the two regressions, and release the storage handoff for an independent re-review. M2-AC6 and AC10 have component evidence and the remaining gaps above.
2. After storage approval, M2-E collects the full Git revision and dirty state through the bounded runner **before creating run artifacts**. It records a reason and source hashes when revision collection is unavailable. Persist each reached stage and terminal result through `GenerationRun`, including normalized provider failures and skipped later stages. Retain partial evidence when publication is interrupted.
3. M2-F replay follows controller and CLI integration. Keep the existing execution-origin gate in force and validate replay records and provenance before use.

The review and status updates passed 130 local link and anchor checks, `git diff --check`, and file-hash and Git-ref preservation checks. The documentation claim is released in ROADMAP.

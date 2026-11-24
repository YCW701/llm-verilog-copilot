# M2-D Generation Storage Re-review — Round 3

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-D, one-shot generation artifact storage  
**Reviewer** Codex  
**Verdict** **CHANGES REQUIRED** for on-disk inspection  
**Evidence** [R2 review](M2D_STORAGE_REVIEW_R2.md) and [R3 correction handoff](M2D_STORAGE_HANDOFF_R3.md)

Both R2 follow-ups are independently verified fixed. The writer now rejects a result whose mode differs from the manifest. Inspection detects a missing extracted candidate, an inconsistent candidate hash, and a mismatched candidate ID. All 12 prior independent probes pass. Two Important defects introduced by the new candidate inspection remain. They affect reads of existing runs. The storage writer passed the independently stored real Icarus `adder4` fixture run, including the generated result and verification evidence.

## Prior findings

| Finding | Severity | Disposition |
| --- | --- | --- |
| M2D-R1-I1 and R2 follow-up · Missing or changed evidence | Important | **Fixed** for the reported cases. Finalization checks the evidence set and on-disk hashes. The inspector rejects omitted RTL while the candidate record still names it, and checks the candidate ID and RTL hash. Failed extraction still completes with metadata alone. See `generation_storage.py:555` and tests at `test_generation_storage.py:770`. |
| M2D-R1-I2 · Symlinked result and read bounds | Important | **Original fix retained.** A symlinked `result.json` is refused before reading, and bounded reads and the I/O failure regressions pass. The new candidate read has a separate gap below. |
| M2D-R1-I3 · Premature trajectory | Important | **Fixed, retained.** Sealing and provider-error completion probes pass. |
| M2D-R1-I4 and R2 follow-up · Manifest drift | Important | **Fixed** for the reported cases. Request budget and identity checks pass, and the finalizer refuses mismatched run modes before result publication. See `generation_storage.py:475` and `test_generation_storage.py:831`. |
| M2D-R1-I5 · Failure after result publication | Important | **Fixed, retained.** The original post-publication read-fault probe passes. Temporary cleanup warnings remain visible. |
| FU-M1-1 · Same-basename tool version logs | Minor | **Deferred.** Resolve before relying on explicit tool wrappers with the same basename. |

## New findings and acceptance criteria

### M2D-R3-I1 — Candidate inspection can attempt an out-of-run read

**Important. Verified using a read spy.** `_candidate_problems` checks whether `candidate.json` is itself a symlink but does not check its resolved path before reading. The inspection inventory can flag a symlinked parent and still continue to this helper. In a temporary fixture run, I moved the attempt directory to a sibling directory and put a directory symlink in its place. A spy at `_read_bounded` recorded an attempted read of the out-of-run `candidate.json` and intercepted it before opening the file. Inspection reported incomplete. The containment check in the later artifact loop runs after the candidate helper. No external or private file was read. [Storage source](../../src/verilog_copilot/generation_storage.py) at lines 555–567 and 597–633.

**Fix and acceptance.** Refuse a symlinked or out-of-root candidate path before opening it, including symlinks in parent directories. A regression with a temporary sibling and a read spy should verify no candidate read is attempted outside the run. Keep the normal candidate, failed-extraction and provider-error controls passing.

### M2D-R3-I2 — Non-string artifact paths can escape inspection as `TypeError`

**Important. Verified.** Candidate inspection builds a path-to-hash dictionary before the existing path-type validation loop. With one extra artifact whose `path` is a JSON array, `inspect_run` raises `TypeError: cannot use 'list' as a dict key` instead of reporting incomplete. The other records in the scratch run remained valid. A JSON object as a path is also unhashable by inspection of this code. [Storage source](../../src/verilog_copilot/generation_storage.py) at lines 613–636.

**Fix and acceptance.** Validate artifact paths with `is_safe_relative_ref` before indexing or opening them. Reject malformed references with a diagnostic and an incomplete result. Add an array-path regression to a run that names a candidate. Reuse the same validated references for both candidate-link checks and file verification. Full record reconstruction remains M2-F work.

These fixes are confined to the inspection path. No new writer blocker was found in this round. M2-E work on the separate controller and CLI files can use the reviewed writer contract while inspection is corrected. Complete the inspection fixes and their re-review before treating M2-D as fully approved or relying on inspection of existing runs. No Critical issue or false functional verification verdict was observed.

## Independently executed checks

macOS, Python 3.14.6, pytest 9.2.0 and Icarus Verilog 13.0. Commands used the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1` and cache disabled. `$review_tmp` refers to `/private/tmp/capstone-m2d-r3.KA39Uv`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/full"` | **805 passed** in 40.22 s with Icarus. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/no-icarus"` | **757 passed, 48 skipped** in 7.61 s. Each skip identified missing Icarus tools. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py --basetemp "$review_tmp/focused"` | **85 passed** in 1.26 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2d-r2.CS20mL/test_prior.py /private/tmp/capstone-m2d-r2.CS20mL/test_remaining.py --basetemp "$review_tmp/prior"` | **12 passed** in 0.37 s, including both R2 reproductions and the stored trusted `adder4` Icarus pass. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q "$review_tmp/test_inspection_boundary.py" --basetemp "$review_tmp/boundary"` | **2 failed** in 0.14 s, reproducing both new findings. |
| `.venv/bin/python -m pytest -p no:cacheprovider --noconftest -o pythonpath="$review_tmp/r2-source" -q tests/unit/test_generation_storage.py -k test_r2_ --basetemp "$review_tmp/old-tests"` | **4 expected failures, 2 controls passed** in 0.34 s on the hash-matched R2 source in scratch. The four failures reproduce behavior. |

The current storage source SHA-256 is `ffc7aec58c37ea649e43708c823fa0a77b7ac44e54f84a5b8a9ec3927db70296`. The reviewed test SHA-256 is `28983056596ff5af2abc6df99145e763b99ede970b7c32ff0b257760a36b9557`. The reconstructed R2 source matched `a9fedaf2e532e3a08837c92cb4b958e33b18407673330d55b19296ea5f96fd79`. Only storage and its tests changed among the application and test files since the R2 snapshot. The M1 runner, CLI, storage, fixtures and policy tests and the approved JSON examples passed the HEAD preservation diff. Mutation runs reported in the handoff were not independently repeated. The executed verification covers storage and trusted fixtures. The M2-E CLI, M2-F replay and live inference remain outside that evidence.

## Handoff

1. Close M2D-R3-I1 and I2 with two focused inspector regressions. Retain the R2 candidate-link and finalization checks. M2-AC6 has component evidence. M2-AC10 still has an inspection containment gap.
2. In M2-E, collect full Git revision and dirty state through the bounded runner **before creating any run files**. Record a reason and source hashes when the revision is unavailable. Save every reached stage and terminal outcome through `GenerationRun`, including normalized failed attempts and later stages marked `not_run`. Use the verification record reference and `run.written` when finalizing. Preserve partial evidence when the run is interrupted or storage cannot publish the result.
3. Follow the controller and CLI with M2-F replay. Enforce record and provenance validation at ingestion and keep the existing model-generated RTL execution gate.

The review and status updates passed 134 local link and anchor checks, `git diff --check`, and file-hash and Git-ref preservation checks. The documentation claim is released in ROADMAP.

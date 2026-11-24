# M2-D Inspection Re-review — Round 4

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-D, one-shot generation artifact storage  
**Reviewer** Codex  
**Verdict** **APPROVED WITH NON-BLOCKING ISSUES**  
**Evidence** [R3 review](M2D_STORAGE_REVIEW_R3.md) and [R4 correction handoff](M2D_STORAGE_HANDOFF_R4.md)

Both R3 inspection findings are independently verified fixed. The reviewed writer is byte-identical to the R2 writer plus the R3 mode guard. The trusted `adder4` fixture still verifies with real Icarus and produces a complete record with linked verifier evidence. M2-D is ready for the controller integration.

| Finding | Severity | Disposition |
| --- | --- | --- |
| M2D-R3-I1 · Candidate read through a symlinked parent | Important | **Fixed.** The original read spy observes no candidate read outside the run. `_contained_file` checks each path component, containment and regular-file status before use. The suite also covers an in-run parent symlink and an artifact hash spy. `generation_storage.py:555`. |
| M2D-R3-I2 · Malformed artifact path raises | Important | **Fixed.** References are validated before they become dictionary keys or paths. The array-path probe returns incomplete with a diagnostic. Permanent tests include objects, numbers, nulls, and unsafe strings. `generation_storage.py:629`. |
| M2D-R1-I1–I5 and R2 follow-ups | Important | **Fixed, retained.** The original storage and result-mode probes, metadata-only failed extraction, normalized provider error, and trusted fixture pass remain covered. |
| FU-M1-1 · Same-basename tool version logs | Minor | **Deferred.** This affects explicit wrapper paths with the same basename. |

The inspector can now be used for completeness checks on stable existing runs. Its evidence checks cover the run layout, references and hashes. Concurrent replacement between a check and open is outside the reviewed scope. Strict replay record reconstruction and provenance validation remain M2-F work.

## Independent verification

macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0. Commands used `PYTHONDONTWRITEBYTECODE=1` and cache disabled. `$review_tmp` is `/private/tmp/capstone-m2d-r4.VztWCU`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/full"` | **816 passed** in 39.94 s. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/no-icarus"` | **768 passed, 48 skipped** in 8.22 s. Each skip identified missing Icarus tools. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_generation_storage.py --basetemp "$review_tmp/focused"` | **96 passed**. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2d-r2.CS20mL/test_prior.py /private/tmp/capstone-m2d-r2.CS20mL/test_remaining.py "$review_tmp/test_boundary.py" --basetemp "$review_tmp/prior-qualified"` | **14 passed**. The R3 malformed-path probe's expected text was updated from `unsafe artifact reference` to `unsafe or malformed artifact reference`. Its incomplete-result assertion remained unchanged. The initial run had 13 passes and one diagnostic-text assertion failure. |

The reviewed storage SHA-256 is `4aa84e1b84f40869e7d67cb0e5e44c89a06bfda210f3646adaaf50e4f37f408e`. The reviewed test SHA-256 is `d3c54ac45424dbd7b5751abc72e64376ff1f29682501cbf80bd2133cca13336b`. The preservation diff passed for M1, trusted fixtures, contract examples and package configuration. The handoff's mutation runs were reviewed as implementer evidence and were not rerun in this round.

## Next work

Claim M2-E controller, CLI and tests separately. Collect Git revision and dirty state before creating run files. Persist each stage and normalized failed attempt through the reviewed writer. Use the reference for `verification.json` and `run.written` for finalization. After independent controller/CLI review, the replay adapter follows.

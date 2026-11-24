# M2-D Generation Storage Review — Round 1

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-D, one-shot generation artifact storage  
**Reviewer** Codex  
**Verdict** **CHANGES REQUIRED**  
**Evidence** [M2-D implementation handoff](M2D_STORAGE_HANDOFF_R1.md) and [M2-C approval](M2C_EXTRACTION_REVIEW_R2.md)

The storage coordinator successfully writes the four example scenarios, including a provider error with no candidate. Five Important findings affect what M2-E can rely on when it records an attempt. The current writer can publish a result with missing or changed evidence, an inconsistent trajectory, or a manifest that describes a different request budget. Inspection follows a symlinked result file. A read error after publication also leaves the completion marker in place while the API reports a failed write.

## Findings

### M2D-R1-I1 — Completion checks trust an incomplete list and cached hashes

**Important. Verified.** `write_result` requires `manifest.json` and checks only supplied references against cached `_written` values. It accepts a result containing only the manifest reference even after writing request, response, and candidate files. It also accepts a result after on-disk `candidate.v` bytes have changed. Separately, the ordinary test helper omits public task and trajectory references, so deleting the trajectory from a completed provider-error run leaves `inspect_run().complete` true. No functional verdict was fabricated by these probes. [Result writer](../../src/verilog_copilot/generation_storage.py) at lines 366–396 and [test helper](../../tests/unit/test_generation_storage.py) at lines 66–85.

**Fix.** Derive the required run-relative evidence paths from the fixed layout and the records that exist for the outcome. Include the manifest, public task, request, response, and trajectory in every finished result. Include candidate metadata, RTL bytes, and linked verification evidence when produced. Reject missing or duplicate references and verify current file hashes before publishing the result. Inspection should require the same minimum layout and outcome-dependent evidence before reporting completion. The four old examples can remain illustrative. The test helper should supply complete runtime references.

### M2D-R1-I2 — Inspection follows a symlinked result file

**Important. Verified containment gap.** `inspect_run` checks `result.json` with `is_file()`, `stat()`, and `read_bytes()` without first refusing a symlink or validating that resolved target. Moving an ordinary test result to a separate temporary directory and symlinking to the copy still gives `complete=True`. This exercised only synthetic local artifacts. The stat check followed by `read_bytes()` also lacks a hard read bound if the file grows between those operations. Artifact open/hash errors fall outside the inspection error handler. These latter two conditions are source findings, without a concurrent replacement or hash-I/O reproduction. [Inspector](../../src/verilog_copilot/generation_storage.py) at lines 420–455.

**Fix.** Apply the run containment checks to `result.json` before opening it. Read at most the configured ceiling plus one byte. Convert ordinary read or hash failures into an incomplete inspection with a diagnostic. Retain rejection of out-of-root references. Add a regression using a temporary local copy, a bounded-read check, and a hash/read fault test. General concurrent filesystem isolation remains outside this slice.

### M2D-R1-I3 — A trajectory can be finalized before its candidate

**Important. Verified.** `write_trajectory()` can run immediately after `write_response()`. Later candidate and result writes are still accepted. An approved generation-only scenario saved in this order produces `trajectory.json` with a null `candidate_id` and `result.json` with a non-null `candidate_id`. Both files are published, leaving contradictory lineage. [Candidate writer and trajectory finalization](../../src/verilog_copilot/generation_storage.py) at lines 298–323 and 347–396.

**Fix.** Treat trajectory writing as sealing the attempt's records or build it during finalization. Require the matching candidate when the provider succeeded and a verification record when finalizing a result that references one. Keep the no-candidate provider-error path working. Test the out-of-order sequence and assert that accepted trajectories agree with terminal results.

### M2D-R1-I4 — The manifest can disagree with the effective request

**Important. Verified.** The manifest records response limits from `GenerationConfig`. `write_request()` only binds the request's run, task ID, and sample to the storage instance. In the probe, a valid manifest was written for the 1 MiB configuration, followed by an otherwise valid request with a 512-byte limit and a recomputed fingerprint. Storage accepted both. The immutable manifest then gives a different response budget and fingerprint from the stored request. The writer also tracks the public task with a Boolean, which cannot enforce content equality for two versions sharing the same task ID. That related gap is visible in the code and was not separately reproduced. [Manifest and request binding](../../src/verilog_copilot/generation_storage.py) at lines 147–183 and 261–289.

**Fix.** Bind the stored task and request to the manifest. Compare at least task content hash, prompt hash and version, fingerprint, model label, settings, and effective response budget. Reject contradictory inputs before publication. Keep Git collection in M2-E and have storage validate and record the supplied revision consistently.

### M2D-R1-I5 — Result publication has a fallible read after the commit point

**Important. Verified.** `_publish()` links the final artifact and then reopens it to compute a hash. Injecting an `OSError` on the `result.json` hash read raises `GenerationStorageError` with `result.json` already present. This contradicts the documented guarantee that a failed result write leaves the run incomplete. A caller may show a failed storage write while a later inspector sees completion. [Publication and final result](../../src/verilog_copilot/generation_storage.py) at lines 235–250 and 393–396.

**Fix.** Compute the digest from the serialized bytes or the prepared temporary file before atomic publication. Make publication the explicit completion point and define cleanup-failure behavior after that point. Add the post-publication fault regression alongside existing link/fsync tests. Preserve collision refusal and earlier evidence. An interrupted run or a filesystem that cannot store the result may still have partial evidence.

## Independently executed verification

macOS, existing Python 3.14.6 virtual environment, pytest 9.2.0 and Icarus Verilog 13.0. Commands ran with `PYTHONDONTWRITEBYTECODE=1` and cache disabled. `$review_tmp` below refers to `/private/tmp/capstone-m2d-r1.i5lVXj`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/full"` | **776 passed** in 39.69 s with real Icarus fixture checks. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/without-icarus"` | **728 passed, 48 skipped** in 7.06 s. Each skip identified missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_storage.py --basetemp "$review_tmp/focused"` | **56 passed** in 0.68 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q "$review_tmp/test_review_storage.py" --basetemp "$review_tmp/probes"` | **7 failed, 1 passed** in 0.25 s. Failed probes cover omitted references, candidate modification, missing trajectory, symlinked result, trajectory ordering, manifest drift, and the post-publication read failure. The complete provider-error control passed. |

The review used local source at HEAD `726ceafc5b09e4ed8ba352a556ca60731f4b93bc` with uncommitted M2 work. The reviewed SHA-256 is `de9b3417a93981fb488b1125ead3f941eecae9f8cb90d54f54158d60391c4ab3` for `generation_storage.py` and `8ae26d7b977b9d612ebdfa03c29b5026bbb375beeed86a9b3c6d7bcede9f8c84` for its test module. Preservation checks confirmed the existing M1 runner, CLI, storage, original fixtures, policy tests, contract JSON and example builder match HEAD. The handoff's mutation tests were reported by Claude and were not independently rerun. M2-E/F, live API, and model-generated execution are outside the executed checks.

## Acceptance and handoff

- **M2-AC6 is partial.** ID and schema checks pass in ordinary scenarios. I3 and I4 leave lineage and request metadata inconsistent in accepted runs.
- **M2-AC10 is partial.** Exclusive publication, output collision refusal, exact-byte storage, and existing incomplete-run tests pass. I1, I2, and I5 block reliable completion and evidence reporting.
- **Previously reviewed fixes.** The M2-B fixture-I/O fix and the M2-C range, escaped-top, duplicate-scan, and surrogate-validation fixes stay closed. Permanent regressions passed. FU-M1-1 remains deferred for same-basename tool wrappers. No Critical issue was established in this storage review.
- **Correction first.** Add focused regressions for I1–I5 and retain the provider-error success control. Retest the four example scenarios with complete evidence references and resume independent re-review after the correction handoff.
- **M2-E follows storage approval.** The controller/CLI should collect the full current Git revision and dirty state through the bounded runner before creating output artifacts. If Git information is unavailable, store a reason alongside source hashes. Use storage for every reached stage and terminal result, including normalized provider failures and skipped later stages. Preserve partial evidence when a failure prevents final publication. Keep model-generated verification blocked by Q05. **M2-F replay** follows integration and needs strict record loading and independent provenance checks.

The review and status updates passed 130 local link and anchor checks, `git diff --check`, and file-hash and Git-ref preservation checks. The documentation claim is released in ROADMAP.

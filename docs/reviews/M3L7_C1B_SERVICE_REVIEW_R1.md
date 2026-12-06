# M3 Live Demo L7 — C1b Service, Storage and Inspection Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7, slice C1b custom generate-only service and evidence inspection  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED — C1b only**  
**Reviewed handoff:** [M3L7_C1B_SERVICE_HANDOFF_R1.md](M3L7_C1B_SERVICE_HANDOFF_R1.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)  
**Previous review:** [C1a records/prompt R1](M3L7_C1A_RECORDS_REVIEW_R1.md)

## 1. Conclusion

The service implements the custom pairing, boundary revalidation, prompt selection and source metadata without opening an HDL execution or repair path. The full reported suite is independently reproduced: **2573 passed, no skips**. New registry bindings, legacy stored-run compatibility and the prior C1a follow-ups are verified.

One **Important** contract gap prevents C1b approval: inspection accepts hash-listed feedback and orphan attempt/isolated files in a custom generate-only run, then reports the run complete. Contract §6.4 explicitly excludes feedback/repair/isolated evidence and limits the run to attempt 0. The new rule checks the result's attempt objects but does not close the on-disk artifact layout. This is an evidence-consistency defect, **not** an observed execution-gate bypass, false functional PASS or paid-call leak. Fix it before C1c/C2 depend on this inspection path.

Earlier fixed-task, M1/M2, offline repair, qualified-host isolation and one-shot live approvals remain scoped and unchanged. Full M3, actual live repair evidence, the custom CLI/webpage and physical FPGA acceptance are not completed by this review.

## 2. Scope and preservation

Read the shared project rules, architecture, decisions/implementation authorization, roadmap ownership ledger, roles, contract, C1a review and current handoff. Claude's exact-file claim is released. Reviewed the working tree at unchanged HEAD `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

Compared against the C1a review's saved `after.json` inventory:

- Changed only `live_models.py`, `live_service.py`, `live_inspection.py`, their three test files, the largest-prompt test, custom contract, review index and roadmap; added the C1b handoff. No removed file.
- Independently verified the full previous test bytes are preserved as prefixes: 54,066 bytes in `test_live_models.py`, 35,538 in `test_live_service.py`, and 28,904 in `test_live_inspection.py`.
- `custom_spec.py`, `prompts.py`, CLI, demo, storage writer, provider adapters, RTL/execution gates and trusted fixtures retain their C1a inventory hashes. No application or test file was edited by this review.
- New registry manifests intentionally add `task_source: {"kind": "registry"}` as required by contract §6.1. The handoff's interpretation of §4.2's “unchanged” registry path as preserving task/request/prompt/fingerprint/behavior is reasonable; this required metadata addition is not an implementation violation.
- No paid API request, installation, image build/pull, FPGA work, commit, push or tag update was performed. Regression worker tests execute reviewed fixtures with mocked providers, not newly obtained model output.

## 3. Independently executed validation

Scratch evidence: `S=/private/tmp/capstone-c1b-review-e47i3vbr`. Existing local virtual environment; API key removed and bytecode/cache writes disabled.

### Focused suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_live_models.py tests/unit/test_live_service.py \
tests/unit/test_live_inspection.py tests/unit/test_prompts.py tests/unit/test_custom_spec.py
```

**635 passed, no skips, 23.16 s.** Per-file counts agree with the handoff: 262 / 77 / 117 / 20 / 159.

### Full regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-qualified-tmp" --junitxml="$S/full-qualified.xml"
```

**2573 passed, no failures/errors/skips, 223.49 s.** Executed with the localhost, process-table and Docker access required by existing integration tests. The 33 existing isolated/live worker integration cases ran; some are refusal tests and launch nothing. No real inference was requested.

An earlier restricted-sandbox invocation used `--basetemp "$S/full-tmp" --junitxml="$S/full.xml"` and was deliberately interrupted after environmental failures: **69 failed, 1151 passed, 33 skipped, 12 errors**, exit 2. Its traces include localhost `PermissionError`; the sandbox could not inspect processes or access the worker image. Those partial results are retained in `full.log/xml`, not presented as a successful suite or application regression. The complete qualified rerun above passed without any source changes.

After the qualified suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**: no labelled workers remained.

### Independent reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/probes-final-tmp" --junitxml="$S/probes-final.xml" \
"$S/test_review_probes.py"
```

**35 passed / 4 failed, no skips, 4.78 s.** All four failures reproduce I1 below. Passing cases independently cover:

- Directly constructed invalid specs (canonical text, credentials, surrogate/control text, reserved names, ports/types/roles), refused before provider calls or ledger/output creation.
- Custom verify/profile/verifier, mismatched-id, trailing-newline-id and invalid-mode refusals with no reservation.
- Valid ASCII/Unicode/tab descriptions round-trip through actual service/storage/inspection; each stored file is scanned for the repository's credential patterns.
- Four coherently rewritten prompt/version substitutions, covering registry and custom runs: request digest/fingerprint, manifest and result fingerprint are updated together, and the new source binding alone rejects each substitution.
- Hostile source values, full-hash suffix disagreement despite the same 16-character id, and unsupported interface classification as UNKNOWN without HDL tools.
- The actual Anthropic adapter/SDK using mocked HTTP for a custom request: count + inference operations, generated-not-verified result and complete inspection, with network/HDL guards active. This is not an actual API call or model result.
- An orphan isolated record under attempt 000 is rejected by the existing guard, providing a refusal control for the accepted orphan cases.

**Reviewer-harness corrections:** the first probe run had three wrong configurations: the imported helper defaults to the vector spec's id, so a different spec needs an explicit matching config. Corrected the scratch harness; the service correctly refused those mismatches. Also corrected a new artifact reference to include the required `name` field before relying on the artifact test. Initial/corrected logs remain in `probes.*` and `probes-corrected.*`; final evidence is `probes-final.*`. No repository code/tests were changed to obtain these results.

### Legacy evidence compatibility

Copied the four current `runs/demo` directories to scratch and used their appropriate readers. All **three live copies inspect complete**, retaining UNKNOWN / PASS / PASS respectively; the offline repair-family copy also remains complete. No existing run was rewritten. `compatibility.json` records the results. An initial scratch summary assumed `RepairInspection.result` existed; corrected the summary to report completeness only for that reader, without changing any run or reader.

No separate no-host-Icarus or SDK-hidden full suite, browser walkthrough, actual custom API request, paid repair or hardware demonstration was run for this backend-only review. Claude's mutation checks were read but not independently rerun; the coherent-tamper probes above are separate executed evidence.

## 4. Findings

### M3L7-C1B-R1-I1 — Important: custom inspection accepts forbidden/orphan artifacts

**Status:** verified, unresolved. Must fix before C1c/C2 rely on complete custom inspections.

**References:** [live_inspection.py:322](../../src/verilog_copilot/live_inspection.py#L322) (`_custom_problems`, especially 331–334); [live_inspection.py:425](../../src/verilog_copilot/live_inspection.py#L425) (only recorded attempts are traversed); [live_inspection.py:635](../../src/verilog_copilot/live_inspection.py#L635) (isolated-file guard only for each recorded attempt); [test_live_inspection.py:692](../../tests/unit/test_live_inspection.py#L692) (new rule test changes objects, not the file inventory). [Contract §6.4](../contracts/custom_spec_v1/README.md#64-custom-runs) requires exactly attempt 0 and no isolated record, repair request or feedback file.

**Reproduction:** start with a complete custom generate-only run produced by the real service/writer and a fake provider. Add one of these files, independently in a fresh run:

```text
tasks/<custom-id>/samples/<sample-id>/attempts/000/feedback.json
tasks/<custom-id>/samples/<sample-id>/attempts/001/request.json
tasks/<custom-id>/samples/<sample-id>/attempts/001/isolated_verification.json
tasks/<custom-id>/samples/<sample-id>/attempts/001/isolated/simulation.stdout.log
```

Write the harmless bytes `{}\n`. Append a correctly shaped `ArtifactRef` (`name`, `path`, correct `sha256`) to `result.json.artifacts`. Keep the valid result's single attempt and other records unchanged. Call the public `inspect_live_run`.

**Actual:** every case returns `complete=True`, empty problems and a non-null result. **Expected:** `complete=False`, `result=None`, and a bounded problem explaining the forbidden/custom-layout evidence. The failing assertions and full run trees are preserved under `$S/probes-final-tmp/test_extra_feedback*`; clean-run and current-attempt isolated-file refusal controls pass.

**Cause:** inventory/hash checks ensure files are referenced and unchanged, but do not establish that every referenced path belongs to this custom run's allowed layout. `_custom_problems` checks `result.attempts` and their `isolated` fields only. `_record_problems` and `_isolated_problems` never visit the unrecorded attempt 001; no check rejects attempt-0 feedback. Consequently the reported “no feedback/repair/isolated evidence” invariant is weaker than the actual file evidence accepted.

**Consequence:** an edited custom run with forbidden repair/verification evidence is labelled complete and exposed to consumers as consistent. This does not grant execution authority or demonstrate that any tool ran; final verdict remains UNKNOWN in these reproductions. It nevertheless violates the explicit inspector contract and undermines the consistency check intended for the forthcoming custom UI.

**Concrete fix:** close the artifact layout **for custom runs only**. Permit the existing run-level records and the defined generate-only files under exactly attempt 000; retain conditional requirements for response/candidate files. Reject feedback, isolated records/logs, repair/extra attempt paths and other out-of-layout artifacts even when their hashes and inventory entries agree. Inspect paths/metadata, not the contents of forbidden extra files. Reuse the layout constants; no schema change, new framework or registry/legacy behavior change is needed.

**Missing regression:** use actual on-disk runs and the public inspector, updating the hashes so a generic mismatch cannot satisfy the test. Assert `complete=False`, `result=None` and the intended layout problem for the four cases above. Keep clean custom success/rejection/preflight cases and existing legacy/repaired registry histories complete. The existing direct `_custom_problems` test remains useful but cannot establish file-layout enforcement by itself.

No Critical finding or additional Important finding was established. Do not broaden this correction into a generic storage rewrite.

## 5. Previous issue tracking and remaining limitations

| Prior issue / obligation | Status | Independently verified evidence |
| --- | --- | --- |
| C1A-R1-N1: maximum prompt label | **Fixed** | The focused test pins unsigned maximum 8286 bytes, signed example 8226, and that fixture's task size 8562. Contract §2.5 is corrected. |
| C1A-R1-N2: no-tool wording | **Fixed through correction note** | Current handoff §3 explicitly distinguishes existing fixture integration execution from standalone/new model execution; old handoff remains unchanged. |
| C1a review §6: revalidate custom objects and pairing before reservation | **Fixed / fulfilled for C1b** | Boundary read plus refusal probes; no ledger/output/call effects. |
| C1a review §6: task/source/prompt/full-hash and registry bindings | **Fixed / fulfilled, except I1 layout qualification** | Source table, coherent prompt substitutions, full-hash mismatch, custom/legacy compatibility. |
| C1c CLI and C2 webpage contracts | **Deferred to their assigned slices** | Not implemented in this slice; custom webpage input must not be claimed ready. |

Custom output is still **generation only**, without a trusted custom checker, simulation result, repair or functional PASS. Inspection establishes consistency, not authenticity or execution authority. The qualified isolation policy remains host-specific. No newly selected board, actual live repair or complete M3 approval is established.

Before a custom CLI can write runs displayed by the current demo, coordinate C1c with C2's source-aware presentation: current fixed-task views must not label a custom admission rejection as simulated functional FAIL. This is a recorded downstream sequencing obligation, not another C1b finding. Keep the unchanged spending/credential/cancellation restrictions.

## 6. Claude Code action items and re-review acceptance

1. Read this report; claim the custom-inspection correction and appended regression tests under exact-file ownership. Fix **M3L7-C1B-R1-I1** only, preserving other approved service behavior and historical reports.
2. Add real-file, rehashed-inventory regressions for forbidden feedback, extra repair request/attempt and orphan isolated evidence; include valid generated/rejected/not-invoked custom controls and legacy repaired-registry controls.
3. Run the focused affected suite and full offline regression with required integration permissions; report all failures/skips honestly and verify worker cleanup. Save a new uniquely named handoff and release ownership.
4. Codex re-review must reproduce the four original failures as refusals, verify the permanent tests detect the reviewed R1 source, retain clean/legacy compatibility and confirm no new custom execution path. C1c/C2 may depend on C1b after that approval; paid rehearsal C3 still needs separate authorization.

Review documentation created/updated: this report, `docs/reviews/README.md` and the required `docs/ROADMAP.md` status/ownership entries only. Historical reports, implementation, tests, fixtures, run evidence and Git refs are preserved.

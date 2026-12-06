# M3 Live Demo L4b — Independent Correction Review R3

**Date:** December 1, 2026  
**Milestone / round:** M3 live demo L4b reader corrections, R3  
**Reviewer:** Codex, independent of this implementation and submitted tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — L4b and the combined L4 software implementation, within the tested offline/mock-API and qualified-fixture scope.**

**Both remaining Important findings are independently verified fixed:** M3L4B-R2-I1 containment and the residual M3L4B-R1-I3 inference-outcome binding. All **26 prior reviewer assertions pass**. No new blocking defect was found in this bounded correction review. This is technical approval of the code path, **not actual live-model evidence, completion of all live-demo acceptance criteria, or full M3 approval**.

Reviewed [handoff R3](M3L4B_INSPECT_CLI_HANDOFF_R3.md), [review R2](M3L4B_INSPECT_CLI_REVIEW_R2.md), linked R1/L4a evidence, the shared project contracts, [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md) and current decision/ownership records. Only this report, its index and required roadmap entries were edited. No application/test/fixture edits, installation, image build/pull, actual API key, paid request, real model output, commit, push or tag change occurred. Historical reports/handoffs remain unchanged.

## 1. Snapshot and change boundaries

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review covers the uncommitted correction snapshot.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_inspection.py` | `efcb7103ab0cb61f3e7a64811253450d9a9051e7cfd1223d6c9dec597dfd98e0` |
| `tests/unit/test_live_inspection.py` | `d7109ecf7a14fe9a7e6e58a4e9eb0dba20d95b6876dc5bd89dd33859a41c2658` |

Inventory comparison with the previous independent snapshot matches the handoff: only the reader, its tests and claimed documentation changed. Pre-R3 reader/test snapshots were hash-verified against R2 before diffing. The service, writer, adapter, CLI, ledger, live models, isolation backend/launcher, worker, trusted fixtures, offline readers and other test files retain their reviewed hashes. No layout change or execution-gate expansion occurred.

One stale duplicate R2 ownership row still said “In progress” despite the immutable completed R2 report and released row. This review reconciled that duplicate to released status with a pointer to the completed evidence; neither the R2 report nor its verdict was rewritten.

## 2. Findings and acceptance disposition

| Issue | Independent status | Evidence |
| --- | --- | --- |
| M3L4B-R2-I1 — candidate read outside run | **Fixed** | `live_inspection.py:431`–441 requires the exact attempt layout reference and a successful `_contained` check **before** the direct read. Original absolute/parent-symlink probes pass. New `os.open`-spy regressions reject absolute, traversal and parent/attempt-directory symlinks without any external open; a valid layout candidate is still read and compared. |
| M3L4B-R1-I3 — failed inference backing successful response | **Fixed for the reported/residual cases** | `_calls_problems` receives the loaded response (`:459`); `_outcome_problems` (`:514`) rejects failed records for `ResponseStatus.OK`. The earlier one-SDK-call rule remains in force for successful records. Both zero-/one-SDK-call reproductions pass on fake-provider and full actual-adapter records. Error-code mismatch tests also pass. |
| M3L4B-R1-I1 — original task/response/candidate/provenance bindings | **Fixed, closure retained** | All earlier deterministic derivation, task, size, identity and provenance probes pass. |
| M3L4B-R1-I2 — manifest layout/types/profile identity | **Fixed, closure retained for the supported fixed-control policy** | Earlier manifest/type/digest contradictions are rejected; no current-runtime lookup was added to inspection. |
| M3L4A-R1-N1 — persistent combined adapter/worker test | **Fixed, closure retained** | The unchanged real-adapter/mock-HTTP/qualified-worker compile-error → repair → pass test executes in the full independent suite. |
| Earlier L3/L4a corrections and M1/offline boundaries | **Retained for their reviewed scopes** | Source hashes unchanged; existing regression suites pass. |

The containment correction addresses the side effect itself: recording an invalid-reference problem no longer permits an external read. The caller derives the permitted path from the validated result's task/sample/attempt layout. The new outcome check retains genuine connection/HTTP failures and service normalization rather than rejecting all unknown/error runs. No model/tool call was introduced into inspection.

The submitted tests are meaningful: the exact old reader fails **9** new assertions while **75** controls/earlier cases pass. The symlinked-attempt-directory case already passed on R2 because its response cannot load through that symlink; it is useful retained coverage, not claimed as a newly discriminating defect test. Layout equality and containment overlap for the reported static escapes; independent necessity of each layer is not claimed.

## 3. Independently executed checks

Scratch evidence: `/private/tmp/capstone-l4b-r3-review-fjl8ygmw` (`S`). It contains inventories/ref snapshots, diffs, logs/XML, original probe results, additional control source, an isolated old-reader package, archived actual-adapter closure checks and final preservation/cleanup evidence. These are local scratch files, not committed run evidence.

Existing environment: macOS arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0 and the adopted Docker Desktop/worker image. Nothing was installed, built or downloaded. Docker-enabled suites were serialized; the Docker-disabled suite could overlap. Necessary sandbox exceptions allowed local Docker and existing process-cleanup tests. Docker verification uses reviewed fixture RTL, including model-labelled bytes delivered by fake providers or mocked HTTP, never actual generated model output.

Common pytest command, with selections/environment below:

```sh
S=/private/tmp/capstone-l4b-r3-review-fjl8ygmw
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching logs.

| Selection / environment | Independent result | Evidence |
| --- | --- | --- |
| Full suite, Docker and host Icarus | **2229 passed**, 157.77 s | `full.log/xml` |
| Full suite, `VC_ISOLATION_TESTS=off` | **2196 passed, 33 skipped**, 120.55 s; skips identify disabled isolation tests | `docker-off.log/xml` |
| Full suite, `PATH=/usr/bin:/bin`; Docker remains available | **2134 passed, 95 skipped**, 93.33 s; all skips identify missing host Icarus | `no-icarus.log/xml` |
| `tests/unit/test_live_inspection.py tests/unit/test_cli_live.py`, SDK hidden via scratch `anthropic` module raising `ImportError` | **107 passed, 6 skipped**, 10.35 s; skips identify missing optional SDK | `hidden.log/xml` |
| Three unchanged R1/R2 reviewer probe files | **26 passed**, 5.79 s | `prior.log/xml` |
| `$S/test_controls.py` | **6 passed**, 2.74 s | `controls.log/xml` |
| `tests/unit/test_live_inspection.py` with exact hash-verified R2 reader in scratch package | **9 expected failures, 75 passed**, 8.58 s | `old-reader.log/xml` |

The previous probe files are `test_inspector_probes.py`, `test_more_bindings.py` in `/private/tmp/capstone-l4b-review-fvyhgtwe`, plus `test_adjacent_probes.py` in `/private/tmp/capstone-l4b-r2-review-7p7duv1y`. Their assertions were not edited. The full suite includes all 84 current inspector tests; 84 was not separately rerun as an additional current-source selection. The old-reader command explicitly uses `-o pythonpath="$S/old-src"`; only the reader is replaced with the R2 module whose hash matches `5306450b…`. No repository source was reverted.

The six additional controls exercise actual adapter/SDK with **mock HTTP** for token-limit truncation, refusal, empty model text, served-model mismatch and authentication failure. Each legitimate terminal run still inspects complete with an unknown final verdict. A sixth control constructs a consistent portable archive with a different recorded daemon and recomputed digest: it inspects complete, while that profile stays unqualified and the result grants no live repair authority. This confirms stored consistency was not coupled to today's registry/host.

The two archived actual-adapter failure/success counterexamples from R2 now return incomplete, no display result, and the specific failure-outcome problem; the unchanged actual-adapter archive still passes. Evidence: `actual-sdk-outcome-closure.json`. These are metadata-only reads of offline run copies, not fresh provider calls.

The final actual-host metadata check reproduces the adopted `f7a96dc7…` profile, and the labelled-container listing is empty (`cleanup.json`).

Claude's entire SDK-hidden suite and five mutant runs were read but **not independently rerun**; independent SDK absence coverage is the 113 focused cases above. Mocked usage/cost fields are test inputs, not actual API charges. No live inference, benchmark result, other-host qualification, minimum-Python-version run or physical FPGA evidence is claimed.

## 4. Non-blocking limitations

No new blocking code finding is raised by this re-review. Retain these explicit limits:

1. **Ambiguous `internal_error` provenance.** `_outcome_problems` permits any otherwise-valid inference record beside an `internal_error` response. The service legitimately replaces inconsistent provider responses with this code; the current stored format cannot distinguish that replacement from an adapter-originated internal error. The preserved normalization control passes. This allowance stays on an error/unknown outcome and does **not** allow a failed inference to back an OK response/pass. Treat such records as ambiguous diagnostics; if future reporting needs exact error attribution, record an explicit normalization cause under its own writer/service claim and review. No format expansion is required for this demo slice.
2. **Fixed-control profile reconstruction.** The reader rebuilds the currently supported policy's profile with its fixed controls. A future profile with other controls needs explicit stored-profile/compatibility work, not silent acceptance.
3. **Unknown usage and evidence authority.** Unavailable response usage cannot be fully cross-checked; preserve unknown accounting. Inspection proves consistency, not that a run occurred, and never grants execution permission or substitutes for host-issued verification.
4. **Platform and live qualification.** Existing Docker Desktop shared-VM/default-seccomp and single-host limits remain. This review is offline/mocked-API evidence, not a successful real-model baseline, account readiness or faculty approval.

## 5. Next bounded task and gates

**L5 may begin under a new exact-file claim and the plan's UI UX Pro Max workflow:** a thin localhost interface over the reviewed shared service, one active run, explicit submission, server-side key handling, escaped output and allowlisted public downloads. Keep real calls opt-in; refresh, navigation and downloads must not trigger inference. Preserve the CLI, offline operation and reviewed reader/backend boundaries. Do not start a separate repair engine in the webpage or publicly host it by assumption.

L4a plus L4b are now **technically approved as software within their tested scope**. Actual live verification evidence/LD-AC11 remains pending; do not mark every L4/live-demo acceptance item complete. Q02 account/quota/data readiness and an explicit budgeted assignment still precede a real API run. LD-D4 spending and LD-D5 isolation adoption are unchanged; technical review does not adopt unrelated pending technical/UI proposals. L6 rehearsal, the webpage's independent rendered review and mandatory FPGA G1/AC13–AC14 remain due. Full M3 is not approved.

Follow-up review should retain the 26 prior assertions, new containment/outcome controls, strict manifest/record bindings and real-adapter/mock-HTTP/worker regression. Material reader/layout/policy changes require a fresh handoff and independent review. Historical reports remain immutable.

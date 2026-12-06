# M3 Live Demo L2b Independent Follow-up Review R3

**Date:** November 30, 2026  
**Milestone / round:** M3 live demo, L2b generate-only follow-ups, R3  
**Reviewer:** Codex; independent of these changes and submitted tests  
**Verdict: APPROVED — reviewed L2b generate-only code and corrections on the tested macOS/Python 3.14 environment.**

Both remaining code findings, **M3L2B-R2-N1 and N2, are independently verified fixed** within the scope below. Original R1-I1/I2/N1 closures remain intact. No new Critical, Important or Minor code finding was identified. Approval does not complete the real-model smoke requirement, qualify isolation, adopt team proposals or satisfy FPGA acceptance.

Reviewed [handoff R3](M3L2B_GENERATE_HANDOFF_R3.md), [review R2](M3L2B_GENERATE_REVIEW_R2.md), earlier applicable reviews and the shared contracts/live-demo plan. Only review documentation, its index and required roadmap entries changed. No application/test/configuration/fixture or historical report was edited; no installation, real credential, paid API call, model-RTL execution, commit, push or tag change occurred.

## 1. Snapshot and preservation

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. The review applies to the uncommitted working-tree files; their hashes match the handoff:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_storage.py` | `b789dd71fa5158f8be740210e233e796a993d1f401bc2fde3547da144045eaea` |
| `src/verilog_copilot/live_service.py` | `cbb1e7c2653c0ccd2ad11462a938703d030df3c824766bcdc52e4977429cd575` |
| `src/verilog_copilot/cli.py` | `a752f37df2257b727024769671c1bb53e22d46e220fa65fed66aed2aacf143c9` |

The comparison with R2's saved inventory shows only these source files, two L2b test files, index/roadmap changes and the new handoff. No file was removed. The ledger, adapter, runner, L1 contracts/examples, `repair_storage.py`, trusted fixtures, offline implementation, dependency metadata, DECISIONS and historical reports remain unchanged. The outcome adds an optional `storage_warning`; stored result schemas and budget amounts do not change.

Evidence directory: **`/private/tmp/capstone-m3l2b-r3-review.ssv3frr2`**, called `S` below. It holds inventories/ref snapshots, logs/XML, runtime inventory and independent warning-contract probes. These are local evidence, not committed artifacts.

## 2. Independently executed checks

Existing macOS environment: Python 3.14.6, pytest 9.2.0, Anthropic SDK 2.13.0, httpx2/httpcore2 2.16.2 and available Icarus tools. No installation or other-runtime/platform compatibility claim is made.

All pytest commands use literal options with selection/environment variants below:

```sh
S=/private/tmp/capstone-m3l2b-r3-review.ssv3frr2
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching `<name>.log`. Full-suite execution used the process-table permission required by existing signal/cleanup tests.

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite, no selection argument | **1921 passed**, 107.20 s | `full` |
| Entire suite with `PATH=/usr/bin:/bin` | **1830 passed, 91 skipped**, 48.07 s; every skip identifies missing Icarus tools | `no-icarus` |
| `tests/unit/test_live_service.py tests/unit/test_live_ledger.py tests/unit/test_cli_live.py` | **103 passed**, 6.07 s | `focused` |
| Same three files with `PYTHONPATH="$S/sdk-hidden"`, a scratch `anthropic/__init__.py` raising `ImportError` | **87 passed, 16 skipped**, 3.17 s; all skips identify the absent optional SDK | `hidden` |
| Unchanged original `/private/tmp/capstone-m3l2b-review.ektlt2v_/test_review_probes.py` | **13 passed**, 3.40 s | `prior-probes` |
| Unchanged R2 `/private/tmp/capstone-m3l2b-r2-review.lznzb9kq/test_extra_probes.py` | **4 passed, 1 strict-inventory assertion failed**, 2.33 s; explained in section 3 | `r2-extra` |
| `$S/test_warning_contract.py` | **3 passed**, 2.01 s; independently tests the permitted explicit-warning alternative | `warning-contract` |

R2 extra-probe SHA-256: `a374455b913b1003a3d899abe4e273e5fb69f240dd363dab49aa63b6e6a16877`. The original probe file and R2 extra file were not edited. No overlapping runs are added together as unique tests.

Claude's full SDK-hidden suite, old-source failure matrix and four safeguard reverts were read but **not independently rerun**. This review's SDK-hidden execution covers the three L2b files. No actual Python 3.10 run, live provider response, paid usage, Linux or clean installation was tested.

## 3. Findings tracked to closure

### M3L2B-R2-N1 — Fixed through the accepted explicit-warning alternative

**Severity at identification:** Minor. **Current status:** fixed, with a documented degraded-directory condition.

**References:** `live_storage.py:239`–240 records a failed temporary unlink; `live_service.py:238`–242 returns `storage_warning`; `cli.py:434`–436 prints both storage and ledger warnings.

The R2 review explicitly allowed reporting terminal cleanup failure while preserving the already-published result. Claude implemented that option. If unlinking `.result.json.<random>.tmp` fails, the file remains visible and its run-relative name is returned/printed in a warning. The result record remains published, the verdict remains unknown, and ledger settlement follows its normal independent outcome. A nonterminal leftover still prevents result publication through the final inventory check. Collision refusal is retained; the writer does not replace an existing completion file to avoid the extra link.

**Why the old assertion still fails:** R2's extra test asserts that the directory has no extra files at all. That selects the stricter no-leftover alternative and never checks whether a warning was emitted. It therefore fails even though the implemented behavior is no longer silent. This is not a remaining code finding. The historical test/report are preserved; approval uses the originally permitted warning contract, not a requirement to remove a file after unlink has deliberately been made to fail.

**Independent replacement checks, all passing:**

1. Fail only terminal-temp unlink. Confirm exactly one extra temporary name, that the service warning names it, that its bytes equal published `result.json`, that `check_live_result` passes, that the final verdict is unknown and that the ledger settled normally.
2. Fail nonterminal request-temp unlink. Confirm the final inventory raises `LiveStorageError` and no result is published.
3. Combine terminal unlink failure with a real settlement-replace failure. Confirm CLI exit 3, **both warnings** are printed, the published result is retained and the actual ledger remains reserved.

The published result record is valid, but a directory with an extra file is **degraded**, not a clean strict-inventory run. L4's future reader must continue to reject/report such extras until explicitly handled; it must not silently whitelist arbitrary temporary files. No reader implementation or automatic cleanup procedure is approved here. The warning is returned by the live service and CLI, not added by rewriting the immutable result.

### M3L2B-R2-N2 — Fixed for absence of the exception-notes capability

**Severity at identification:** Minor. **Current status:** fixed; minimum-version runtime qualification remains untested.

**Reference:** `live_service.py:229`–231 now uses `getattr(exc, "add_note", None)` and calls it only when callable. The original exception still propagates if notes are unavailable. The submitted test simulates a noncallable notes attribute; the independent unchanged R2 probe simulates an absent attribute. Both pass while retaining the original storage error and conservative reservation state. The existing notes assertion is conditional on the runtime's capability/version.

This closes the demonstrated compatibility defect without changing the minimum Python version. It is **not evidence that Python 3.10 itself was executed or generally qualified**. The source/API explanation and primary documentation link remain in R2; the present review verifies the capability guard on Python 3.14.

### Earlier findings and carried obligations

| Finding / obligation | Status in this review |
| --- | --- |
| M3L2B-R1-I1 safe file reads | **Fixed, retained.** Original FIFO/symlink/regular-file probes and permanent tests pass; bounded-read helper and ledger are unchanged. |
| M3L2B-R1-I2 OS failure handling / truthful ledger state | **Fixed, retained.** Original low-level I/O, error-preservation and post-rename durability probes pass. |
| M3L2B-R1-N1 saved-state interruption reporting | **Fixed, retained.** Original post-publication interruption probe passes. |
| L2a original I1–I4 | **Fixed within earlier approved scope, retained.** Adapter and tests remain unchanged; full regression suite passes. |
| Final-host cleanup allowance qualification | **Deferred.** No new cross-platform or loaded-host qualification performed. |
| Canonical ledger/session convention and provider billing controls | **Still pending operational decisions.** Existing application limits are not account/team-wide synchronization. |

No new code finding was identified. The submitted regressions exercise warning content, retained files, normal no-warning behavior, earlier-leftover rejection, CLI reporting and missing exception-note capability. Our independent combined-failure check also confirms the two warning channels coexist.

## 4. Architecture, remaining limits and next step

This is a small compatible follow-up: an optional in-memory outcome warning and capability-guarded annotation. No stored schema, provider profile, pricing, reservation amount, security gate, SDK adapter, runner or offline path changed. No framework or infrastructure was introduced. `model_generated` provenance and the ban on HDL execution in generate-only mode remain intact. Technical approval does not adopt pending LD-P16–LD-P18 or change the adopted LD-D4 spending policy.

**L2b code is technically approved for the reviewed environment.** The larger L2 acceptance still includes a separately authorized live text-only smoke run and Q02 account/quota/data readiness; neither is satisfied by offline SDK/fake-provider tests. Q05 isolation and physical FPGA G1/AC13–AC14 remain open. This is not a real-model end-to-end baseline or completion of M3.

**Next engineering work: L3 isolated Icarus qualification.** Read-only local inventory found no `docker`, `podman`, `colima`, `lima` or `limactl` on the current PATH, and no Docker, Podman Desktop or OrbStack bundle at their standard `/Applications` paths. That is a bounded inventory, not an exhaustive claim about every possible location or remote runtime. No runtime was installed or launched. Select an available/authorized runtime and record a concrete candidate isolation policy before actual host qualification; adopt/validate Q05 before any production model-RTL execution. Pure planning is distinct from installing or qualifying that runtime.

For L4, preserve strict inspection of degraded directories and the service's separate storage/accounting warnings. For any later cleanup or compatibility changes, retain the original 13 probe passes, the warning-contract checks, fixed profile/budget values and closed model-RTL gate; save a unique handoff and request review of affected behavior. No further L2b code correction is required by this review.

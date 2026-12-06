# M3 Live Demo L4b — Independent Inspector and CLI Review R1

**Date:** December 1, 2026  
**Milestone / round:** M3 live demo L4b, live inspection and CLI, R1  
**Reviewer:** Codex, independent of the implementation and submitted tests  
**Verdict: CHANGES REQUIRED.**

The reported **2185 passing tests are independently reproduced**, and the prior combined-regression finding is fixed. However, the live inspector accepts internally contradictory stored evidence as `complete=True` with no problems. Twenty targeted negative assertions fail, grouped into three **Important** findings below. These block L4b/full-L4 approval and reliance on inspection for the next demo slice. No Critical execution-isolation bypass or actual API overspend was demonstrated; the previously reviewed service, backend and ledger are unchanged.

Reviewed [handoff R1](M3L4B_INSPECT_CLI_HANDOFF_R1.md), [L4a review R1](M3L4A_SERVICE_REVIEW_R1.md), shared project contracts, the [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), and LD-D4/LD-D5/LD-P20–LD-P25 in [DECISIONS](../DECISIONS.md). This is review-only: only this report, the review index and roadmap ownership/status are edited. Historical reports and handoffs remain unchanged. No application/test/fixture changes, installation, image build/pull, real API credentials, paid call, real model output, commit, push or tag change occurred.

## 1. Snapshot and scope

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review applies to the submitted uncommitted working tree.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_inspection.py` | `c5aa9a4a6283f6dc1f8b285bdee745433f9b2efce74c91edd1c3d5f2c57710f0` |
| `src/verilog_copilot/cli.py` | `daba05a9039b19897f3de1ede5ce69d6a292fa3544261538adcbfeccab3546d4` |
| `tests/unit/test_live_inspection.py` | `2ebc3e8c08ce8e48b8d86604250b34a720cf86a6f8414ffe88c968bc393702d5` |
| `tests/unit/test_cli_live.py` | `18192519f76bb562177ce9210822ecbcc1d30f9a088f3fbbbcf08f4686ba9abb` |
| `tests/integration/test_live_verify_icarus.py` | `c74b08b17d292b95731f57983d995377a989988e4894b0d833cc5b06f57b030e` |

The preceding independent inventory and hash-verified pre-L4b copies confirm the handoff scope. Existing CLI/integration test functions retain identical ASTs; imports/new tests were added. The service, writer, feedback, live models, launcher, isolated backend, worker, offline readers and trusted assets retain their previously reviewed hashes. The registry still names only LD-D5's exact single-host profile.

## 2. Independently executed tests and checks

Evidence directory: `/private/tmp/capstone-l4b-review-fvyhgtwe` (`S`). It holds before/after inventories and refs, diffs, pytest logs/XML, probe source, re-hashed synthetic runs, actual-SDK call-record reproductions, CLI smoke output and final cleanup evidence. These are local scratch files, not committed artifacts.

Existing environment: macOS arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0 and the previously qualified Docker Desktop/worker image. Real Docker tests use reviewed fixture RTL through fake providers or actual SDK/mock HTTP, never actual model output. No real key or API request is needed. Docker-enabled suites were serialized; the Docker-disabled suite could overlap. Necessary sandbox exceptions allowed Docker/socket and existing process-cleanup checks.

Common pytest command, with the variants/selections below:

```sh
S=/private/tmp/capstone-l4b-review-fvyhgtwe
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching logs.

| Selection / environment | Independent result | Evidence |
| --- | --- | --- |
| Full suite, Docker and host Icarus available | **2185 passed**, 150.32 s | `full.log/xml` |
| Full suite, `PATH=/usr/bin:/bin`; Docker still available | **2090 passed, 95 skipped**, 84.99 s; all skips identify missing host Icarus | `no-icarus.log/xml` |
| Full suite, `VC_ISOLATION_TESTS=off` | **2152 passed, 33 skipped**, 116.69 s; all skips identify deliberately disabled isolation tests | `docker-off.log/xml` |
| `tests/unit/test_live_inspection.py tests/unit/test_cli_live.py`, SDK hidden through a scratch `anthropic` module raising `ImportError` | **69 passed**, 6.77 s | `hidden.log/xml` |
| `$S/test_inspector_probes.py` | **14 failed, 2 passed**, 4.55 s; negative assertions expose accepted contradictions | `probes.log/xml` |
| `$S/test_more_bindings.py` | **6 failed**, 2.83 s; six further accepted contradictions | `extra.log/xml` |

The two passing probe controls are an untouched complete run and rejection of a checker-count edit from 256 to `true`. Every failed probe expected the inspector to reject a contradiction; the observed result was `complete=True`, `problems=()`. No probe failed because of a crash, missing tool, setup error or timeout. These failures are **additional reviewer probes**, not failures in the submitted 2185-test suite.

The whole-suite SDK-hidden run and eight mutation runs in Claude's handoff were read but **not independently rerun**. The full Docker suite includes the new real-adapter/mock-HTTP/real-worker regression and it did not skip. No actual live inference, performance benchmark, other-host qualification or FPGA evidence is claimed.

**Public CLI smokes:** invoked `.venv/bin/python -m verilog_copilot live-verify --help` (exit **0**) and `live-verify --config <missing-file> --session review --ledger-dir <scratch>` without the paid flag (exit **2**, no ledger created). Subprocesses received a minimal environment with no credential. Evidence: `cli-smokes.json`, `help.*`, `no-flag.*`. An initial smoke harness incorrectly resolved the venv interpreter symlink to system Python, which could not import the package; it was corrected to invoke the venv path and is not counted as an application failure.

**Stronger call-record reproduction:** the unchanged combined SDK/worker test produced a complete run using actual adapter call records, mocked HTTP and reviewed RTL. Copies of that run with one re-hashed repair-call edit each—unknown operation, `sdk_calls=7`, input usage `999999`, or output usage `999999`—all still inspect complete, with no problems. This confirms I3 is not an artifact of minimal fake-provider records. Evidence: `actual-sdk-call-tampering.json` and `actual-sdk-*` copies.

## 3. Findings

All findings below are **verified Important issues**. There is no newly verified Critical issue. Hash consistency alone does not establish cross-record consistency: the probes deliberately update each edited file's artifact hash, leaving a contradiction to its unchanged peers. This is not a demand to authenticate a fully fabricated run; it is a requirement to reject evidence that disagrees with itself, as the inspector contract promises.

### M3L4B-R1-I1 — Important: task, response and candidate evidence are not fully linked

**References:** `live_inspection.py:225`–240 (request/task/parent checks), `:242`–266 (response and candidate checks), `:268`–269 (only the initial task is compared to `public_task.json`).

**Verified reproductions (five failing assertions):**

1. Replace the passing repair response's `raw_text` with `This response contains no RTL at all.`, update `raw_sha256`, `raw_bytes` and its artifact hash. The saved passing `candidate.v` stays unchanged. Inspection still returns complete.
2. Change `candidate.json.candidate_size` to **1** while keeping the actual file and its hash unchanged. Inspection still returns complete.
3. Change `candidate.json.trajectory_id` to another safe ID. It is omitted from the tuple binding to the attempt/result, so inspection still returns complete.
4. Rebuild the repair request with the legitimate request builder around a **different task description with the same task ID**, preserving parent bytes and feedback. Update the request artifact hash and the result's request fingerprint. The public task and initial request remain unchanged; inspection still returns complete.
5. Change the candidate's provenance `adapter_id` to a different provider. Inspection still returns complete despite the unchanged response/manifest adapter.

**Cause/consequence:** request/response/candidate records are individually validated and compared mainly by IDs/hashes. The response is never deterministically linked to the actual extracted bytes; candidate size, trajectory and adapter provenance are not all bound; repair task content is not compared with the canonical task. A passing stored candidate can therefore be displayed as complete evidence of a response or specification that did not produce it. This compromises reproducibility and later evaluation evidence, without bypassing the execution gate.

**Concrete fix:** bind **every** request's full task to the canonical stored task; check all shared candidate identity/provenance fields and the actual candidate byte size; deterministically verify the candidate bytes/extraction outcome against its response using the supported recorded extraction policy and existing extraction helpers. Tie candidate stage outcomes to the recorded attempt as appropriate. Do not invoke a model or HDL tool while inspecting and do not change the trusted checker. Reuse existing validators/helpers rather than introducing a new framework.

### M3L4B-R1-I2 — Important: manifest version, exact types and execution identity can contradict the evidence

**References:** `live_inspection.py:84`–88 (family check only), `:154`–190 (`_manifest_problems`).

**Verified reproductions (nine failing assertions):** after editing/re-hashing `manifest.json`, inspection still returns complete for each of:

- Unsupported `layout_version="999"`.
- `config.limits.max_repairs=2.0` in place of integer 2.
- `execution.expected_checks=256.0` in place of integer 256.
- An execution image digest different from the receipts' image.
- A different recorded policy version.
- Different recorded compiler or simulator versions.
- A different recorded Docker daemon or engine/platform string while retaining the old profile digest.

**Cause/consequence:** the manifest is an untyped dictionary compared with ordinary Python equality, so floats can equal integers. Its layout version is not checked. Receipt comparison covers profile ID/digest and trusted files, but omits other identity fields. Consequently unsupported layouts and contradictory toolchain/isolation metadata appear complete, undermining historical interpretation and reproduction.

**Concrete fix:** validate the supported manifest/layout version and exact field types, preferably through the existing typed-load/config checks. Bind configuration profile ID and all overlapping execution/receipt fields, including policy/image/tool versions and positive integer checker count. Verify that recorded runtime/profile details reproduce the recorded profile digest: reconstruct the supported profile from recorded identity/controls or persist a full profile snapshot if needed under an explicit file claim. **Do not require inspection to run Docker, consult today's machine as authority, or reject a valid copied historical run merely because it is from another host.** This is stored consistency validation, not fresh host qualification. Preserve compatibility explicitly when changing the recorded layout.

### M3L4B-R1-I3 — Important: provider-call accounting accepts impossible or contradictory records

**Reference:** `live_inspection.py:275`–289 (`_calls_problems`). Adapter contract: `providers/anthropic.py:177`–203 (`LiveCallRecord`, including `sdk_calls` 0 or 1).

**Verified reproductions (six failing assertions):** the inspector accepts a re-hashed call file with any of:

- Unknown inference operation.
- `generate` recorded for a repair rather than `generate_repair`.
- `sdk_calls=7` despite zero retries and a result claiming one inference for the attempt.
- Input or output usage `999999`, contradicting the unchanged response/attempt usage.
- Token-count input `601`, contradicting the attempt's recorded preflight count of 600.

Four variants are additionally reproduced on complete **actual adapter** records from mocked HTTP, not just on fake records.

**Cause/consequence:** every operation other than `count_tokens` is counted as inference, and only record counts/request IDs are checked. Individual operation, SDK-call count, token usage and preflight/result relationships are ignored. Inspection can therefore certify contradictory request/retry/usage evidence as complete. This does not demonstrate that the actual ledger spent extra money; it demonstrates that the reader cannot substantiate its accounting claim.

**Concrete fix:** validate the supported sanitized call-record shape with exact scalar types and an operation allowlist; enforce initial `generate` versus repair `generate_repair`, valid `sdk_calls` bounds, and applicable preflight/usage links to the attempt and response. Retain legitimate zero-SDK-call failures, unknown usage and ambiguous/cancelled accounting semantics; do not invent token usage or force failed calls to look successful. Normalize/declare any fake-provider test shape explicitly instead of accepting arbitrary dictionaries. Keep SDK execution in the adapter.

## 4. Existing work verified and prior issue status

| Prior item | Status | Evidence |
| --- | --- | --- |
| M3L4A-R1-N1 — persist combined adapter/worker regression | **Fixed** | `tests/integration/test_live_verify_icarus.py:208` persists actual adapter/SDK + mocked HTTP + qualified real worker compile-error → sanitized repair → pass. Full independent suite executes it, including fixed model/effort, request count, lineage, receipts and outbound privacy assertions. |
| M3L3-R2-N1 — late imported-log I/O | **Fixed, closure retained** | L4a backend/service hashes unchanged; existing regressions pass. |
| M3L3REG-R1-N1 — named stale-state statements | **Fixed, closure retained** | Referenced L4a corrections unchanged. |
| Earlier L3 isolation and L4a service approval | **Retained for their reviewed scopes** | No launcher/backend/service/ledger policy change; normal real-worker and existing fault tests pass. New findings are reader consistency gaps. |

Positive evidence: manifest family separation, non-regular/symlink refusal, hash inventory, incomplete-run reporting, parent-byte forgery detection, common record-ID mismatches, log/receipt hash checks and invalid-result early return all have passing submitted tests. Offline readers remain unchanged and their live-run refusal tests pass. The CLI shares service logic, refuses missing paid flag/wrong mode/closed gate, measures host context and returns the tested pass/fail/unknown/refusal/interruption exits. No additional CLI blocker was found in this review. These strengths do not close I1–I3.

## 5. Action items and next re-review acceptance

**Prioritized handoff to Claude Code:**

1. **I1:** finish task/response/extraction/candidate identity, byte-size and provenance bindings.
2. **I2:** validate supported manifest/layout/exact types and complete stored execution/profile identity.
3. **I3:** validate call operations/counts/usage and their relationships to the recorded attempt.
4. Add permanent regressions for all verified cases, retain untampered generate-only/repaired/unbound/incomplete controls, run the relevant tests and save a unique correction handoff. Claim every actual file before editing; a manifest change may require a separate service/writer claim. Do not broaden the isolation gate or rewrite the application.

**Re-review acceptance:** every targeted contradiction must return `complete=False` with useful problems and no trusted display result, exception, model call, HDL execution or unbounded read. Untouched runs—including zero-SDK-call failures, unavailable usage, generate-only, repaired, repeat/budget stop and consistent unknown/unbound evidence—must retain their proper inspection results. Keep family refusal, no-symlink/regular-file and inventory controls, the persisted combined regression, CLI exit/order checks and offline commands intact. Demonstrate that regressions fail against this reviewed inspector and pass after the fixes.

**Hold L4b/full-L4 technical approval and dependent reliance on inspection until fixes are independently verified.** LD-P24 needs modification to meet its promised consistency contract. No new blocker was found in the LD-P25 CLI approach, but its proposal status is not silently changed by review. Team adoption of pending proposals, Q02 account/quota/data readiness, explicitly assigned live inference, L5/L6 and mandatory physical FPGA G1/AC13–AC14 remain separate. No live-model demo or full M3 completion is claimed.

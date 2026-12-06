# M3 Live Demo L4b — Independent Correction Review R2

**Date:** December 1, 2026  
**Milestone / round:** M3 live demo L4b inspector corrections, R2  
**Reviewer:** Codex, independent of the implementation and submitted tests  
**Verdict: CHANGES REQUIRED.**

Claude's changes fix the original reported reproductions: **all 22 previous reviewer probes now pass**, and the four previous actual-adapter call-record substitutions are rejected. The normal suite passes **2214 tests**. However, four additional assertions demonstrate two remaining **Important** problems: the new re-derivation path reads candidate files outside the run, and call failure outcomes are not bound to successful responses. The latter is a residual of **M3L4B-R1-I3**; the containment issue is new **M3L4B-R2-I1**. Fix and independently re-review before L4b/full-L4 approval or dependent inspection use.

Reviewed [handoff R2](M3L4B_INSPECT_CLI_HANDOFF_R2.md), [review R1](M3L4B_INSPECT_CLI_REVIEW_R1.md), the shared project contracts, [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md) and the current decision/ownership records. This review changes only this report, its index and roadmap status/ownership. Historical reports and handoffs remain unchanged. No application/test/fixture edits, installation, image build/pull, real API key, paid request, actual model output, commit, push or tag change occurred. Docker tests execute reviewed fixture RTL, including through actual SDK with mocked HTTP, not real generated model output.

## 1. Snapshot and change scope

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; the reviewed changes are uncommitted.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_inspection.py` | `5306450b68a343cc999221c76bf9e7a144040471cb1104ce33c695b6d33d8de1` |
| `tests/unit/test_live_inspection.py` | `f37f0ecb41f2a8fb647682b56082817166efa3159055b2f594c889c1597bd5a2` |
| `tests/unit/test_live_service.py` | `29c82cfaa610aef8520a14fb8f4b7763f121517044cde4ed5e73c3537d438748` |

Before/after inventories and hash-verified pre-R2 copies confirm the handoff scope. The application's only correction is the reader. The test `FakeRecord` now produces the exact frozen adapter record, and the old in-place test edit uses `replace`; this is appropriate normalization rather than relaxing a check. The service, writer, adapter, CLI, live models, ledger, isolation backend/launcher, worker, trusted fixtures and offline readers keep their R1 hashes. Earlier scoped execution/service approvals are retained.

## 2. Independently executed evidence

Local scratch evidence: `/private/tmp/capstone-l4b-r2-review-7p7duv1y` (`S`). This contains inventories/Git refs, source diffs, logs/XML, original and adjacent probe results, actual-adapter run copies, an isolated old-reader package and cleanup evidence. These are local files, not committed results.

Existing environment: macOS arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0 and the adopted Docker Desktop/worker image. Nothing was installed, built or pulled. Docker-enabled suites were serialized; the Docker-disabled suite could overlap. Necessary sandbox exceptions allowed Docker and existing process-cleanup checks.

Common pytest command, with the selections/environment below:

```sh
S=/private/tmp/capstone-l4b-r2-review-7p7duv1y
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching logs.

| Selection / environment | Independent result | Evidence |
| --- | --- | --- |
| Full suite, Docker and host Icarus | **2214 passed**, 157.48 s | `full.log/xml` |
| Full suite, `VC_ISOLATION_TESTS=off` | **2181 passed, 33 skipped**, 123.73 s; skips identify deliberately disabled isolation tests | `docker-off.log/xml` |
| Full suite, `PATH=/usr/bin:/bin`; Docker still available | **2119 passed, 95 skipped**, 93.14 s; all skips identify missing host Icarus | `no-icarus.log/xml` |
| `tests/unit/test_live_inspection.py tests/unit/test_cli_live.py`, optional SDK hidden through a scratch `anthropic` module raising `ImportError` | **96 passed, 2 skipped**, 9.35 s; skips identify missing optional SDK | `hidden.log/xml` |
| Both unchanged reviewer probe files from R1 | **22 passed**, 5.33 s | `prior.log/xml` |
| `$S/test_adjacent_probes.py` | **4 failed**, 3.07 s; verified findings below | `adjacent.log/xml` |
| Updated `tests/unit/test_live_inspection.py`, exact hash-verified old R1 reader substituted in a scratch package | **23 expected failures, 46 passed**, 6.93 s | `old-reader.log/xml` |

The R1 reviewer files are `/private/tmp/capstone-l4b-review-fvyhgtwe/test_inspector_probes.py` and `test_more_bindings.py`. Their assertions are unchanged. As at R1, they use submitted fixture/provider/launcher helpers for input, while their rejection assertions are independent. The helpers now emit the declared full call-record shape.

The old-reader command adds `-o pythonpath="$S/old-src"` so pytest actually imports the isolated previous module. Its SHA matches R1 (`c5aa9a4a…`); only that module was replaced. All 23 submitted new negatives fail on it; the 46 controls/earlier tests still pass. No repository source was reverted. The handoff's whole-suite SDK-hidden run was read but **not independently rerun**; independent SDK absence coverage is the 98 focused tests above.

**Actual-adapter record checks:** current inspection rejects all four R1 copies with unknown operation, `sdk_calls=7` or conflicting usage, and accepts the unchanged historical mock-HTTP/real-worker run. Two additional copies of that full adapter-record run, with a repair inference changed to `outcome="connection"`, `failure_kind="connection"`, and `sdk_calls=0` or `1`, both still inspect complete with no problems despite the unchanged successful response/pass. These are disk-only edits of offline evidence; no SDK request is sent. Evidence: `prior-actual-sdk-probes.json`, `actual-sdk-outcome-probes.json`, `actual-sdk-failed-call-*`.

Final local Docker metadata still reproduces the adopted `f7a96dc7…` profile, and no labelled test containers remain (`cleanup.json`). No actual inference, benchmark, other-host qualification, minimum-Python-version run or FPGA result is claimed. Passing submitted tests do not negate the four new behavioral failures.

## 3. Prior finding status

| Issue | Independently verified status | Evidence |
| --- | --- | --- |
| M3L4B-R1-I1 — task/response/extraction/candidate/provenance | **Fixed for the reported contradictions** | Original derivation, size, trajectory, rebuilt-task and adapter probes pass. The new containment defect in that derivation code is tracked separately as R2-I1. |
| M3L4B-R1-I2 — manifest version/types/execution identity | **Fixed for the reported cases** | Original manifest probes pass; reader validates shape/layout, canonical exact-value comparisons, reconstructs the fixed-policy profile digest and compares receipt identity/controls without consulting today's runtime. Fixed-controls reconstruction is a recorded compatibility limit, not general support for future profiles. |
| M3L4B-R1-I3 — provider-call accounting | **Partially fixed; unresolved residual** | Original operation/count/usage probes and four full-adapter substitutions are rejected; exact call loading is present. Failure outcome remains unbound to successful response/candidate evidence (section 4). |
| M3L4A-R1-N1 — combined adapter/worker regression | **Fixed, closure retained** | Persistent combined actual-adapter/mock-HTTP/real-worker test remains unchanged and passes in the independent full suite. |
| Earlier L3/L4a fixes and isolation/ledger policies | **Retained for their scopes** | Source hashes unchanged and submitted backend/service regressions pass. Neither new finding demonstrates an execution-gate bypass or actual API spending. |

## 4. Remaining findings

### M3L4B-R2-I1 — Important: new candidate re-derivation reads outside the run

**Reference:** `live_inspection.py:405`–433, especially **line 429**:

```python
stored = _read_regular(root / candidate.candidate_ref, limits.max_candidate_bytes)
```

The reader records candidate validation problems earlier but still calls `_derivation_problems` on the invalid candidate. This new read bypasses the `_contained` check used by the other stored-record reads. `_read_regular` checks that the final object is regular and does not follow a final symlink; it does not make an absolute path relative to the run or reject a symlink in a parent directory.

**Verified reproduction (two failing assertions):** create an ordinary complete synthetic repaired run and a benign sentinel outside that run, still inside reviewer scratch. Change/re-hash the repair candidate record so `candidate_ref` is either the sentinel's absolute path or `escape/candidate.v`, where `escape` is a directory symlink to the sentinel's parent. A read spy delegates to the real `_read_regular` and observes the sentinel being opened/read. Inspection eventually returns incomplete, but only **after** that external read. `adjacent.log` records the actual outside paths; no real secret file was used.

**Impact:** a stored run can cause reads of host files outside its declared boundary even when the final verdict rejects the run. This violates the documented contained-read contract. The demonstrated read remains bounded, writes nothing and does not return a complete/pass result. Direct secret disclosure or model execution was not demonstrated; nevertheless rejection after the read is not sufficient containment.

**Concrete fix:** validate/contain the candidate reference **before every read**, using `_contained` or an equivalent existing guarded helper, and refuse/skip derivation reads for unsafe or invalid references. Do not rely on a recorded problem, catching an eventual OS exception, a hash comparison or `O_NOFOLLOW` on only the final component. No new filesystem framework is needed. Add regressions for absolute references, traversal and symlinked parents that assert **no out-of-run read attempt**, as well as `complete=False` and no display result.

### M3L4B-R1-I3 — Important, residual: failed inference can still back a successful response

**References:** `live_inspection.py:372`, `:450`–495, especially `:480`–495. The `_calls_problems` interface checks the call's own outcome/failure-kind pair and token usage, but receives no response and does not bind an inference failure to the attempt's provider outcome. Relevant adapter semantics: `providers/anthropic.py:580`–614; a caught connection failure records a failure and returns an error response, while successful response creation records an `ok` inference.

**Verified reproduction (two failing assertions):** in a normal repaired run whose second response is `status="ok"` and whose candidate passes, edit/re-hash the repair inference record to:

```json
{"outcome": "connection", "failure_kind": "connection", "sdk_calls": 0}
```

Leave all other full record fields, response, usage, candidate and result unchanged. The reader returns `complete=True`, `problems=()`. `sdk_calls=1` with the same failed outcome is accepted too. Both also reproduce on the actual adapter's full mocked-HTTP run records, not just a fake-provider record shape.

**Impact:** the reader still certifies contradictory provider evidence as complete, including successful output supposedly obtained from a connection failure before any SDK request. The zero-request failure cases that must remain valid have **error/unknown outcomes**, not a successful live response and passing candidate. This is an evidence/accounting inconsistency; it does not prove the actual ledger overspent or the provider made a real request.

**Concrete fix:** bind the inference call to the corresponding response/provider-stage outcome. Successful response/provider output must have a successful one-SDK-call inference, while legitimate pre-send failures, failed counts, unavailable usage and transport-success-but-service-normalized-error distinctions remain supported. Passing only usage checks is insufficient. Carry the necessary response/attempt context into the existing helper or perform the check at the caller; do not duplicate the service or make a live call. Add regressions for both zero- and one-SDK-call failure records paired with successful responses, plus genuine zero-call failure controls.

No newly verified Critical finding is claimed. Both Important corrections are small reader-boundary changes and need not alter the writer, service, adapter, CLI, trusted fixtures or execution gate.

## 5. Next bounded handoff and re-review acceptance

1. **Fix R2-I1 containment first:** never read a candidate reference outside the run or through a disallowed parent, even if some earlier validation already failed.
2. **Complete R1-I3:** bind inference outcomes to the response/provider stage and retain genuine failed/unknown controls.
3. Add permanent regressions, run the focused and appropriate regression suites, save a new uniquely named correction handoff, and release the exact file claim for Codex re-review. Preserve both prior reports and handoffs.

**Acceptance:** all 22 previous probes and the four new assertions pass; unsafe references produce no external read attempt; failed-inference/successful-response pairs return incomplete with useful problems and no display result. Canonical generate-only/repaired/halted/unknown/unbound records, missing credentials, zero-SDK-call failures, failed or over-limit counts, unknown usage and actual-adapter mock-HTTP records retain their proper inspection results. Preserve family/manifest/digest/hash/regular-file controls and the combined SDK/worker regression. The corrected checks must be shown to fail against this reviewed R2 reader.

**L4b and full-L4 approval remain on hold; L5 must not rely on this inspector yet.** L4a and earlier execution qualifications retain their limited approvals. Pending proposal adoption, Q02 account/quota/data readiness, explicitly assigned paid inference, L5/L6 and required FPGA G1/AC13–AC14 remain separate; no actual live-model demonstration or full M3 completion is claimed.

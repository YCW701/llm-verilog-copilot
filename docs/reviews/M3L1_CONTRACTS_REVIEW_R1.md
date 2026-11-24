# M3 Live Demo L1 Independent Contracts Review R1

**Date:** November 23, 2026  
**Milestone / slice:** M3 extension, live demo L1 — live contracts and gate design  
**Round:** R1  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED** before L1 is approved for dependent implementation.

Reviewed [Claude's handoff](M3L1_CONTRACTS_HANDOFF_R1.md), [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), [contract examples and compatibility plan](../contracts/live_demo_v1/README.md), new source/tests and shared project rules. The earlier [offline software approval](M3_REVIEW_R2.md) remains intact. This report does not adopt LD-P7–LD-P12, approve Q02 spending, qualify Q05 isolation or close the physical FPGA gate.

## 1. Outcome and scope

Claude reproduced the requested additive architecture: separate live configuration/limits, fixed Opus 5.5/high identity, provider-neutral request settings, micro-USD accounting, separate isolated evidence, closed execution registries and explicit live/offline schema families. There is no SDK, live adapter, sandbox worker or UI implementation. Those boundaries are appropriate for L1.

The repository suite passes, but independent negative tests establish **five Important contract findings**. They concern acceptance of contradictory verification evidence, receipt/log identity, malformed nested data, the first token-preflight rejection and repeat/ID invariants. Correct these before freezing the live interface. Small validator/model corrections and meaningful regressions are appropriate; no controller rewrite or new framework is requested.

**Risk boundary:** no current production execution bypass was demonstrated. Both execution registries are empty, and M1 still refuses model-generated RTL. Cases exercising an accepted profile use explicitly injected **test registries**, not actual qualification. The findings block trusting these contracts in L2–L4; they do not revoke the preserved offline M3 approval.

## 2. Independently executed evidence

Existing local `.venv`, macOS and Icarus environment; no dependencies installed. Scratch directory: `/private/tmp/capstone-m3l1-review.7446vc8x/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-review.7446vc8x/full --junitxml /private/tmp/capstone-m3l1-review.7446vc8x/full.xml` | **1612 passed**, 90.20 s. Required process-table access was authorized for the existing simulator signal-cleanup tests. Logs/XML saved. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-review.7446vc8x/no-icarus --junitxml /private/tmp/capstone-m3l1-review.7446vc8x/no-icarus.xml` | **1521 passed, 91 skipped**, 33.23 s. Every skip reports missing `iverilog` and/or `vvp`. Logs/XML saved. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3l1-review.7446vc8x/test_review_probes.py --basetemp /private/tmp/capstone-m3l1-review.7446vc8x/probes --junitxml /private/tmp/capstone-m3l1-review.7446vc8x/probes.xml` | **17 failed, 1 passed**, 0.24 s. These are reviewer-authored expected-behavior tests: failures reproduce the findings below, not failures in the shipped suite. Saved source, log and XML. |

Independent JUnit parsing confirms that **all 177 new L1 tests pass in each full run**. These are subsets of those executions, not separate focused-suite runs. The one reviewer control validates the original example/profile/result, test-qualified authority and the closed default execution/repair gates. The 17 failing cases group as I1: five, I2: four, I3: four, I4: one, I5: three; they are not 17 unrelated production defects.

Examples were checked through the executed golden/validator tests; **the example writer was not run**, avoiding changes during review. Claude's separate mutation experiments and five-run/49-file family scan were inspected as reported evidence but were **not independently rerun**. No paid API call, isolated-worker execution, new privacy campaign or physical-board test occurred.

Compared source/tests with the saved pre-L1 review inventory: every previously inventoried file is unchanged; only `live_models.py`, `test_live_models.py` and `live_examples.py` are added. The three SHA-256 values match the handoff (`448497f8…`, `4cefabf0…`, `d243726a…`). Trusted fixtures, registry and existing application behavior are preserved. Reviewer edits are confined to this report, the index and required roadmap entries; history is not rewritten.

## 3. Verified findings

All findings below are **Important / blocking L1 contract approval**. There is no Critical current-runtime finding because the production gate is closed.

### M3L1-R1-I1 — Contradictory process/checker evidence can validate as a pass

**References:** `src/verilog_copilot/live_models.py:832` (`_process_problems`), `:897` (checker rules), `:933` (definite-outcome rule); `tests/unit/test_live_models.py:372` (current negative cases).

Starting with `live_examples.isolated_pass()`, each mutation below is accepted by both `check_isolated_result` and `isolated_authority_problems` when the latter is given the example's test-qualified profile, actual expected candidate hash and expected trusted-file tuple:

| Mutation | Observed validation |
| --- | --- |
| Compile process exit code becomes 7 while compile status remains `ok` | Both return `[]`. |
| Simulation exit code becomes 1 while simulation status remains `ok` | Both return `[]`. |
| Simulation has `timed_out=True`, signal 9 and no exit code, while status/verdict remain `ok/pass` | Both return `[]`. |
| Passing checker has `marker_count=0` | Both return `[]`. |
| Passing checker reports 0 checks, 0 expected checks and no marker | Both return `[]` when no external expected-count argument is supplied. The authority helper has no expected-count argument. |

**Cause:** `_process_problems` checks only process presence, capture errors and signals; a signal is considered clean whenever `timed_out` is truthy. It does not bind exit/timeout facts to stage status. The pass checker rule omits the marker and accepts self-declared zero expectations. An optional `expected_checks=256` catches the last mutation at the standalone validator, but the normal authority helper never supplies it.

**Consequence:** future code could rely on internally inconsistent evidence as a functional pass or definite repairable failure. This is a pure-record reproduction, not evidence of an actual simulator false pass.

**Fix:** validate typed process facts and their relationship to status/category. Successful stages require a normal zero exit and no timeout/signal; compile failure requires an appropriate nonzero normal exit; timeouts/signals/capture and cleanup failures retain their proper unknown/infrastructure classifications. A functional pass needs the trusted checker's required marker and positive externally bound expected count, not an expectation supplied by the same result. Keep the host authority API supplied with the trusted checker policy, including the adder's 256 checks. Add positive cases for legitimate compile failure, mismatch, timeout and inconclusive outcomes as well as the five negatives.

**Minimal reproduction** from the repository root, without editing files:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python - <<'PY'
from dataclasses import replace as R
import live_examples as ex
from verilog_copilot import live_models as L
v = ex.isolated_pass()
v = R(v, simulation=R(v.simulation, process=R(v.simulation.process, exit_code=1)))
print(L.check_isolated_result(v, expected_checks=256))  # observed: []
print(L.isolated_authority_problems(
    v, candidate_sha256=v.candidate_sha256, trusted_files=ex.TRUSTED,
    adopted_policies=frozenset({L.EXECUTION_POLICY_VERSION}),
    qualified_profiles=frozenset({ex.PROFILE_SHA256})))  # observed: []
PY
```

### M3L1-R1-I2 — Qualified profile and imported logs are not bound to the receipt's evidence

**References:** `src/verilog_copilot/live_models.py:717`–760 (receipt/file checks), `:939`–961 (host authority); `tests/unit/live_examples.py:133`–149 and `:174`–184.

**Verified mutations:** preserve the receipt's qualified profile digest but replace `image_digest` with another valid SHA-256, replace its compiler version with another label, remove every imported log, or change the simulation stdout path to `../../outside.log`. Standalone validation and test-qualified host authority accept all four (`[]`). The authority API receives only qualified digest strings, not the expected profile fields needed to check the image/tool claims against that digest.

The original passing example also illustrates the missing log binding: its process references **`simulate.stdout.log` / `simulate.stderr.log`**, while its receipt imports **`simulation.stdout.log` / `simulation.stderr.log`**. Golden equality tests preserve this contradiction rather than detecting it.

**Consequence:** a claimed profile digest does not establish that the record used that profile's image/tools, and a pass can lack the logs its process record names. This weakens future provenance/inspection and qualification checks. It does not demonstrate actual runtime escape or authenticate forged JSON; the host must still create evidence from its own launch.

**Fix:** bind receipt metadata and observed limits to the host's selected qualified profile/launch context, not only a declared digest. Check process tool identity against the receipt. Require the expected bounded regular log files for stages that ran, using one consistent relative namespace and hashed import references; reject absent, mismatched and escaping paths. Keep physical file/hash checks in L3/L4, while defining enforceable record relationships now. Correct only the new illustrative examples/builder where needed; preserve trusted Verilog fixtures. No signature service or new infrastructure is requested.

### M3L1-R1-I3 — Nested validation can raise exceptions rather than return problems

**References:** `src/verilog_copilot/live_models.py:99` (`_is_label`), `:647`–671 (profile hashing/gate), `:717`–726 (file records), `:832`–843 (process access), `:924`–925 (receipt access).

Independent probes establish:

| Malformed value | Observed outcome |
| --- | --- |
| `receipt={}` in an isolated result | `AttributeError` after `check_execution_receipt` reports the type problem and the caller dereferences it anyway. |
| `compile.process={}` inside a valid `StageResult` | `AttributeError` on `capture_errors`. |
| `FileRecord(path=[], sha256="0" * 64)` in trusted files | `TypeError` from building a set of unvalidated paths. |
| A lone surrogate in `ExecutionProfile.runtime` | `check_execution_profile` accepts it; `execution_gate` with test-adopted policy raises `UnicodeEncodeError` while hashing. |

**Consequence:** the new validators cannot yet serve as dependable boundaries for a loader, inspector or malformed adapter/worker evidence. This is not an exploit through a present live reader; that reader is unimplemented.

**Fix:** validate nested object/field types before hashing, set construction, indexing or dereferencing, and return after invalid nested shapes. Require canonical UTF-8-serializable text at the record boundary. Check the relevant stage/process/checker/receipt fields rather than trusting dataclass annotations. Add the four regressions plus valid non-ASCII controls. Apply the same guard pattern to dependent entry points so they return problems/false/blocked outcomes according to their contract without broadly swallowing interrupts or unrelated programming errors.

### M3L1-R1-I4 — The initial token-preflight rejection has no valid zero-inference result

**References:** `src/verilog_copilot/live_models.py:1086`–1096 (initial `NOT_INVOKED` rejection), `:1248`–1260 (stop reasons), `:1332`–1336 (invocation accounting); live-demo plan section 4.

**Reproduction:** represent attempt 0 after one input-token count returned `max_input_tokens + 1`: all generation stages `not_run`, no response/candidate/verification, `outcome=NOT_INVOKED`; result stop `prompt_budget_exceeded`, verdict unknown, **0 inference calls, 0 repairs, 1 prepared-not-invoked**. `check_live_result` rejects it with `attempt 0: the initial request is always invoked`.

Removing that one restriction alone is insufficient: the result formula currently requires `repairs_invoked = len(invoked) - 1`, which would require **-1** repairs when nothing was invoked.

**Consequence:** L2 cannot truthfully record an initial token-cap stop under this envelope. It must either omit a real preflight operation, invent an inference call/response or fail publication. Initial token-count transport failures also need an explicit representation; those failures were not independently exercised because no adapter exists yet.

**Fix:** define an initial prepared-but-not-invoked/preflight outcome, or a separately explicit preflight result. Record the token-count operation and its failure/over-limit reason without inventing a model invocation. Count actual invoked repair requests by attempt index, including the zero-inference case. Specify usage/reservation treatment and stop reasons for a failed count before initial or repair inference. Add initial and later over-limit, count-error and pre-invocation deadline tests.

### M3L1-R1-I5 — Repeat and candidate-ID invariants are absent from result validation

**References:** `src/verilog_copilot/live_models.py:1118`–1136 (halted attempts), `:1300`–1306 (joint lineage); `tests/unit/test_live_models.py:528`–554 (current repeat example).

The following complete result records all validate with `[]`:

1. A `repeated_candidate` halt names the earlier candidate ID but has **different bytes/hash**. The existing shipped repeat test also retains the repaired candidate's different hash and expects this record to validate.
2. The repaired candidate reuses the initial candidate's ID; its parent points to that same ID, and final ID is changed accordingly. This creates ambiguous/self-referential identity despite nominal attempt indexes.
3. A completed, verified repair has the **same candidate hash as the earlier compile-error attempt**, with isolated receipt hashes adjusted consistently; the trajectory ends as passed instead of stopping on the repeated bytes.

**Consequence:** the new envelope cannot enforce the adopted first-repeat stopping policy or unique candidate identity. A future inspector could accept contradictory lineage and repeated verification even when each local record is shaped correctly.

**Fix:** validate unique invocation/candidate identities at the joint-result boundary. Track candidate hashes in order: a repeated halt must name a real earlier matching-hash candidate, use a fresh ID, have no verification and end the trajectory; repeated bytes cannot complete another verification. Keep missing-hash extraction failures valid. Add negatives for false repeat targets, different hashes, duplicate IDs and completed repeated candidates, plus valid immediate-repeat and longer-cycle controls. No third RTL fixture is needed.

## 4. L1 acceptance and decision assessment

| L1 topic from the plan | Disposition |
| --- | --- |
| Additive records and preserved approved modules | **Met.** Source/fixture preservation independently checked; existing suite passes. |
| Fixed provider identity/settings and offline import boundary | **Met for this pure contract slice.** Official live parameter/SDK validation still belongs to L2. |
| Separate live limits, counted-token fields and micro-USD reservation | **Partially met.** The proposed default arithmetic is covered by passing tests; zero-inference/preflight accounting needs I4. Q02 spending is not adopted. |
| Closed gate and model-generated origin | **Met for current defaults.** Both registries remain empty and offline gates unchanged. This is no actual-host qualification. |
| Isolated verification/host receipt and repairability | **Not met for freezing.** I1–I3 require evidence/type/binding corrections. Passing shape checks are not execution authority. |
| Result/stopping/lineage contract | **Partially met.** I4/I5 require corrected transitions and invariants. |
| Examples and planned legacy-reader separation | **Partially met.** Family dispatch and golden equality pass; I2/I5 expose inconsistent examples. Actual cross-reader rejection remains properly deferred to L4. |
| Handoff, proposal labels and ownership release | **Met.** Implementation is disclosed, proposals remain proposals and ownership is released. |

**Recommended decisions:** retain the separate live/isolated families and explicit blocked state; retain fixed C16/C19 model identity and the empty adoption/qualification registries. Modify the proposed evidence, preflight and lineage contracts as described. Defer SDK request mapping, actual isolation enforcement and reader implementation to their assigned slices after these contracts are reviewed. Do not mark LD-P7–LD-P12 team-confirmed solely because code or tests exist.

## 5. Prior issues and remaining limits

- **M3-R1-N1: fixed, retained.** The permanent inconclusive-checker regression remains unchanged and passes in both full suites.
- **M3-R1-G1: unresolved.** Physical FPGA AC13/AC14 are not demonstrated; the user's software-first priority changes order, not the required gate.
- Earlier offline M3 issue closures in [M3_REVIEW_R2](M3_REVIEW_R2.md) remain supported by unchanged implementation and regressions. No new per-issue adversarial reproduction is claimed.
- **M3C-R1-N2: deferred**, unchanged. Other offline reservation/artifact/path qualifications remain recorded in prior reviews.
- Q02 access/data/spend and Q05 actual-host isolation remain unresolved. No API, model performance, enforced sandbox, UI or full-M3 approval is claimed.

This first L1 review introduces I1–I5; the handoff's statements are implementer claims, not prior independently verified issue closures. UI UX Pro Max is appropriately unused in this non-visual slice and remains assigned to L5.

## 6. Prioritized handoff and re-review acceptance

Claude Code should read this report and linked plan, claim exact files, then:

1. Fix **I1/I2**: process/checker truth, trusted expectation/profile binding and evidence/log identity.
2. Fix **I3**: nested type/encoding guards with normal validation results on malformed input.
3. Fix **I4**: truthful initial/repair preflight states and zero-call accounting.
4. Fix **I5**: unique identity and first-repeat/cycle invariants.
5. Update only the new illustrative examples and proposal notes needed by the revised contract, add targeted permanent regressions, execute relevant/full with/without-tool checks, and save a unique `M3L1_CONTRACTS_HANDOFF_R2.md`. Release ownership for Codex re-review. Keep the SDK, live calls, execution changes and UI outside this fix batch.

For approval, all **18 reviewer tests** should pass under the corrected interface (adapt call sites explicitly if a justified contract change requires it). Add positive controls for valid Unicode, ordinary failure/mismatch, unknown checker, zero-inference stop, immediate repeat and cycle. Each shipped regression should fail against the corresponding reviewed defect where practical; golden self-consistency alone is insufficient. No candidate/testbench changes, blanket exception suppression, fake inference accounting or team-authored relabeling are acceptable fixes. Preserve all offline code/evidence and leave Q02/Q05 closed pending their actual decisions.

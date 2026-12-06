# M3 Demo v1 — V1-C1 Independent Records Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-C1 pure records, task predicate, prompts and interface reader  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — V1-C1 only**  
**Handoff:** [V1-C1 handoff R1](M3_DEMO_V1C1_RECORDS_HANDOFF_R1.md)  
**Contract:** [demo_v1 §2–§5](../contracts/demo_v1/README.md)  
**Previous reviews:** [V1-B R1](M3_DEMO_V1B_BUDGET_REVIEW_R1.md), [V1-A R1](M3_DEMO_V1A_CONTRACT_REVIEW_R1.md)

## 1. Verdict and boundary

No new Critical, Important or Minor implementation defect was established in this slice. The contract's pure components are implemented and independently verified. Splitting V1-C into C1 and C2 is reasonable; the work order explicitly allows a split.

The non-blocking qualifications are carried issues: **V1-A-N1's contract/reader portion is addressed, but its persisted-message inspection check remains unimplemented until V1-C2**; navigation/native follow-ups remain for D/E. This is not approval of a completed v2 generation pipeline or the redesigned webpage.

**Next: Claude V1-C2**, under a new exact-file claim, connecting the service, manifest, inspector, CLI and job spec file. V1-C2 needs its own review before V1-D. Version "2" is currently parsed into a record but deliberately refused by the unchanged service. No real API call is authorized by this review.

## 2. Actual changes and preservation

Read the shared project requirements/boundaries, current decisions/ownership, demo-v1 plan and contract, applicable reviews, handoff and changed implementation/tests. Claude released its claim.

Compared against the independent inventory captured during V1-B review at `/private/tmp/capstone-demo-v1b-review-escjghe4/before.json`. Verified Claude's C1 pre-edit copies against those independent hashes before using them for diffs. Git diff alone would be insufficient because this checkout contains earlier uncommitted and untracked work.

- `models.py`: one shared keyword set/custom-id pattern, `u2` open-interface predicate, and only `check_task_spec` changed among existing functions/classes. Other M1/M2 record definitions and validators retain their ASTs.
- `live_models.py`: shared custom-id pattern/delegation only. The independently approved US$20 policy remains intact.
- `custom_spec.py`: v2 dataclass, validators/form adapter, deterministic derived identifiers, version dispatch, and shared module-name validation. `is_custom_task_id` is re-exported from models rather than duplicated. Existing v1 tests are byte-identical.
- `prompts.py`: shared custom prompt builder, version-specific validation and new model-selected rules. Declared v2 text equals v1; registry/open-task refusal is explicit.
- `rtl.py`: module scanning extracted without changing legacy behavior; new observer and bounded input subset; `validate_interface` explicitly refuses an open task. No M1 lexical admission-screen change.
- Existing CLI test adjustments preserve refusal/no-side-effect assertions, update the expected malformed-v2 message, and add an unknown-version control plus the v2-not-runnable case.
- The AST guard exempts **only `validate_interface`**. That exception is justified by the required behavior change and independent differential checks below; every other guarded definition remains compared. This is not permission to exempt the M1 admission screen.
- Contract changes make the observer version/port-list guarantee explicit and mark the inspector half as future C2 work.

The source differences are confined to the five claimed Python modules, two existing test files, the new v2 test file and the declared documentation. Service, storage, ledger, CLI implementation, demo application/jobs/views, fixtures and example JSON files retain their V1-B hashes. Earlier reports are immutable. Reviewer changes are only this report, index and required roadmap coordination text. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 3. Independently executed validation

Existing virtual environment; no dependencies installed. API key removed. No paid API call, image build/pull, original-run edit, ledger reset, FPGA action or Git publication. Full regression includes real host Icarus and real approved Docker-worker tests on reviewed synthetic fixtures; providers are fake. These are not live-model results.

Scratch evidence:

```sh
S=/private/tmp/capstone-demo-v1c1-review-u8ja74by
```

### Full suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests > "$S/full.log" 2>&1
```

**2,987 passed, zero failures/errors/skips, exit 0, 380.65 seconds.** Independently reproduces the handoff total, including all **160 new v2 cases** and **33 real-worker cases** (28 isolated-Icarus, five live-verify-worker). The increase from the approved 2,825 is 160 new v2 cases plus two added CLI cases, with no removed original test function. Existing integrations received required localhost/process/runtime access.

### Focused suite without host Icarus

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-no-icarus-tmp" --junitxml="$S/focused-no-icarus.xml" \
tests/unit/test_custom_spec_v2.py tests/unit/test_custom_spec.py tests/unit/test_prompts.py \
tests/unit/test_rtl_generation.py tests/unit/test_generation_models.py \
tests/unit/test_live_models.py tests/unit/test_cli_live.py > "$S/focused-no-icarus.log" 2>&1
```

**954 passed, zero failures/errors/skips, exit 0, 9.66 seconds.** This is the focused contract/parser/model/CLI suite without host Icarus, not a claim of a second full-suite matrix.

### Independent legacy differential and adversarial checks

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/independent_checks.py"
```

Exit 0; reviewer-authored corpus and assertions, separate from Claude's reported 912-pair differential:

| Check | Independent result |
| --- | --- |
| Exact pre-C1 versus current `validate_interface`, four declared tasks, generated header/body variations and existing Verilog files | **2,120 identical complete `InterfaceCheck` results**: 1,349 mismatch, 742 unsupported, 29 OK |
| Every model-selected OK in this candidate corpus can be represented by the v2 declared form and matches the declared checker | **24 successful round trips** |
| Both v2 example records, each field replaced with representative JSON scalar/container values | **252 mutations** return a valid result or structured `CustomSpecError`; no unhandled Python type error |
| Maximum 32-port reading with long names | All ports present in the OK diagnostic; **2,824 characters**, no truncation |
| Excessive JSON nesting | Controlled `CustomSpecError` |

Additional inline Python validation enumerated Unicode `Cc` values and exercised **all 65 Cc characters, all 12 specified bidi controls and two lone-surrogate cases** in labels: all 79 were refused with the expected label `unsafe_text` error. This was a pure validator check, not a browser observation.

The differential uses the hash-verified old `rtl.py` loaded under a separate module name, with current shared record classes. It excludes the intentionally new open-task behavior by using declared tasks. It compares all returned fields, including diagnostics and observed ports, rather than only status. It does not prove compatibility for every possible Verilog program.

Claude's larger harvested-input differential was inspected but not rerun; the independent 2,120-pair result above is the compatibility evidence used here. New-function tests on a source without those functions would only demonstrate missing names; no such misleading old-source control was counted.

### Saved runs and cleanup

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
```

**Nine existing US$25 live runs independently inspect complete with zero problems.** Real ledger hash still matches the pre-Claude baseline. Final preservation checks confirm all 362 original run files, Git refs, prior reports and application/test files were unchanged by the reviewer. The read-only worker query returned no containers, exit 0:

```sh
/Users/ycw/.docker/bin/docker ps --all \
--filter label=verilog-copilot.isolated-worker --format '{{.ID}}'
```

No native browser, real custom-generation API call, v2 service success path or full no-host-Icarus matrix was executed. The new success path does not exist yet. Documentation file/line links and scoped whitespace checks passed.

## 4. Acceptance assessment

| C1 requirement | Result / evidence |
| --- | --- |
| Exact v2 shape, hashes and public-task derivation | **Pass.** Both normative vectors, canonical bytes/nulls and full public-task example are pinned; identity is frozen before inference. |
| Label/description rules, `derive-1`, origin and timing rules | **Pass.** Boundary/credential/control tests, vectors, collision suffix, independent Unicode checks and malformed-field probes. Typed invalid module names remain errors; names are not silently substituted. |
| Narrow empty-port acceptance | **Pass.** [models.py](../../src/verilog_copilot/models.py:260) requires exact custom id, `u2`, empty tuple and no clock/reset; remaining task checks still apply. Negative cases and request validation pass. |
| Prompt versions and public-only content | **Pass.** [v2 renderer](../../src/verilog_copilot/prompts.py:108), declared-v1 byte equality and pinned model-selected prompt; no extra model-planning call is introduced by a pure renderer. |
| Observer subset, statuses and diagnostic | **Pass.** [observer](../../src/verilog_copilot/rtl.py:662), outcome/port-list tests and independent round trips. An OK reading is an interface reading, never behavioral verification. |
| Legacy parsing/admission compatibility | **Pass within tested corpus.** 2,120 identical legacy results; existing suites unchanged apart from the declared guard exemption. Admission screen remains unchanged. |
| v2 remains blocked until C2 | **Pass.** Full-suite CLI/service refusal tests verify no provider operation, reservation or run publication. These are refusals, not evidence of an integrated v2 success path. |

The five handoff choices are reasonable for this slice: blank whitespace-only ports mean model-selected; field messages use the UI term “name”; a derived-name mismatch belongs to `top_module`; the existing C0/DEL/C1 test covers Unicode Cc; callers must check status before displaying observed ports from an unsupported reading. No additional team decision was identified by this review. Major proposal adoption remains distinct from technical review.

## 5. Findings and previous issue tracking

**New findings:** none established at Critical, Important or Minor severity. Carried items explain the qualified verdict.

| Prior issue | Status | Evidence / remaining acceptance |
| --- | --- | --- |
| **M3-V1A-R1-N1**, status-only observer binding promise | **Unresolved overall; contract/pure-reader portion fixed** | Revised contract pins `observe-1`; diagnostic lists every port, with status/port-list regressions and the full-size check. **C2 must still write and independently compare the stored interface stage message plus status**, including tamper tests. Do not close the end-to-end issue before that review. |
| **M3-V1B-R1-N1**, inaccurate fake-child/no-Docker evidence description | **Fixed** | C1 handoff §2 explicitly corrects the old description without overwriting R1; §3 distinguishes fake providers/children from real host/isolated fixture tests. Independent JUnit confirms that classification. |
| **M3-V1A-R1-N2**, navigation wording/Browser Back evidence | **Deferred / open** | No navigation change in C1; D/E must qualify the redirect wording and test no-repeat behavior. |
| Native History/result-link focus follow-up | **Deferred / open** | No new native walkthrough; consolidate with D/E. |
| Software-closeout R1 N1/N2 wording | **Deferred / open** | Remains for E. |
| M3-HISTORY-R1-I1/N1 | **Fixed; retained** | Demo source unchanged since B, with full regression passing. |

Using a diagnostic as the canonical observed-port representation is adequate for this small fixed schema if C2 stores it in full and checks it exactly. It is a consistency binding, not independent verification. Any change to observer semantics/format needs an explicit checker-version and historical-read policy; shared-parser refactors are included in that obligation.

## 6. V1-C2 handoff acceptance

1. **Service:** revalidate v2 objects at the boundary; select the correct prompt/checker from the validated task. One count plus one inference, no hidden planning/retry/repair. Custom output remains model-generated and generation-only.
2. **Storage:** embed the exact nine-key v2 record in manifest `task_source`; bind full spec hash, task id, public task, origin and prompt. Preserve v1 files, hashes, layout and original evidence.
3. **Inspection:** implement the revised §5.4 rule, including status **and full message** comparison for model-selected OK readings. Test changed port names/direction/range/signedness despite an unchanged OK status; rehash tampered artifacts so cross-bindings, not merely inventory hashes, must catch them. Reject wrong versions, label/origin/hash/task/prompt mismatches with no fallback.
4. **CLI/jobs:** accept v1 and v2 through strict bounded/non-following file reads, with appropriate dispatch and unchanged v1 behavior. Generate only; no added path to simulation or repair for a custom task.
5. **Limits/partial evidence:** maximum spec, encoded form, manifest/message and artifact-budget fixtures; validated metadata for incomplete-run names. Do not display a raw unvalidated manifest label.
6. **Offline isolation:** explicitly test registry/offline generation and repair paths still refuse custom ids. No trusted checker/reference text enters prompts, and no model/provider assertion supplies execution authority.
7. Save a unique C2 handoff, release exact-file ownership and request independent review. Three-tab UI/result navigation follows in D. No paid call, image build/pull, FPGA work or Git publication is authorized by this review.

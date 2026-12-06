# M3 Software Status Review R1 — Remaining Work Excluding FPGA

**Date:** December 5, 2026 (America/New_York)  
**Milestone / round:** M3 software and live-demo closeout, status review R1  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — previously reviewed software scopes retained**  
**Latest implementation handoff:** [C2b correction R3](M3L7_C2B_DISPLAY_HANDOFF_R3.md)  
**Latest applicable review:** [C2a/C2b native walkthrough R4](M3L7_C2B_DISPLAY_REVIEW_R4.md)

## 1. What changed since the last review

**No new implementation, handoff or repository run evidence was found since R4.** Independently compared the current tracked/nonignored file inventory (plus local agent instructions) with the reviewer's R4 SHA-256 snapshot: zero changed, added or removed files before this review's documentation edits. Separately compared all original `runs/` file hashes: zero changed, added or removed files. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

The dirty/untracked Git state includes earlier reviewed live-demo work; it is not a new Claude change by itself. The last implementation remains the one-sentence provider-failure correction with three appended tests. Previous approvals and their limitations are retained. This is a status/evidence audit, not a fresh whole-codebase approval or a claim to have found unsaved work in another editor/session.

Read the current review index, roadmap, shared project rules/architecture/roles, decisions, live-demo acceptance matrix, custom contract, demo documentation and relevant prior reviews. No application, test, fixture or contract edit was made.

## 2. Verification and test results

**Executed this round:** independent repository/file/run SHA-256 comparisons described above; checked the local acceptance/status documents against the saved review evidence; verified new review links, allowed-file changes, whitespace, historical-file preservation and Git refs before completion. Scratch evidence: `/private/tmp/capstone-m3-software-status-2h385yol`.

**No pytest suite, API request, browser session, worker launch or HDL execution was repeated this round.** Source/tests and original run evidence are unchanged; repeating a previously passing suite would not establish missing real-model or manual-browser evidence.

| Evidence | Latest result and attribution |
| --- | --- |
| Source-wording regressions | **15 permanent cases + 10 independent probes passed**, independently executed in [C2b R3](M3L7_C2B_DISPLAY_REVIEW_R3.md); old R2 app gave three expected failures/12 passes. Not rerun here. |
| Full suite | Latest independently executed full suite: **2771 passed, no skips**, [C2b R2](M3L7_C2B_DISPLAY_REVIEW_R2.md). Current **2774 passed** is Claude-reported in handoff R3, not independently repeated here. |
| Custom native input/results | [R4](M3L7_C2B_DISPLAY_REVIEW_R4.md): over-limit refusal; legal native mixed-Unicode submission; generated/rejected presentation; visible mode/form focus; copy/paste; candidate/summary downloads; Recorded labels. Two native-created fake-provider runs inspect complete and preserve 2000 characters/3998 bytes exactly. |
| Real API evidence | One prior authorized real `adder4` generation passed its trusted 256-check verifier in the qualified isolated worker, with **zero repairs**. See [live-run R2](M3L6_LIVE_RUN_REVIEW_R2.md) and [follow-up R3](M3L6_LIVE_RUN_REVIEW_R3.md). Not a custom-prompt trial or benchmark score. |
| Offline M3 | AC1–AC12 approved in the documented fixture scope, [M3 R2](M3_REVIEW_R2.md). That approval does not establish actual live-model repair. |

## 3. Findings and prior-issue status

### M3-STATUS-R1-N1 — Minor: active status guidance lags the latest review

**Verified references:**

- [demo/README.md:141](../../demo/README.md#L141) still says rendering was checked only by the implementer and independent review is required; line 142 still says the native walkthrough is pending.
- [custom_spec_v1/README.md:3](../contracts/custom_spec_v1/README.md#L3) still says C2b awaits review.
- [DECISIONS.md:552](../DECISIONS.md#L552) retains the dated contract-proposal snapshot saying awaiting review/not implemented. Its later authorization note helps, but it needs a clear subsequent current-status annotation for readers.

**Consequence:** teammates may repeat completed work or confuse technical review, user implementation authorization, team adoption and real-model evidence. No application false pass or execution-policy bypass is established.

**Recommendation:** under a separate exact-file documentation claim, reconcile the active demo/contract status with C2b R3/R4 and append an accurate subsequent status note to dated decision history. Preserve proposal labels until actually adopted, all historical reviews and original snapshots; do not claim a real custom run or live repair. Review the final L6/LD-AC12 closeout against actual commands and evidence rather than copying a single slice verdict.

| Previously tracked item | Status in this audit |
| --- | --- |
| C2B-R2-N1 pre-dispatch send claim | **Fixed; closure retained**, unchanged R3 source/test hashes. No new test execution claimed. |
| C2B-R1-N1 zero-inference model-output claim | **Fixed; closure retained**, unchanged reviewed source/evidence. |
| C2A-R2-N1 core native walkthrough | **Fixed / scoped closure retained**, as independently executed in R4. Do not list the original paste/results/download checks as still unexecuted. |
| Intermittent blank browser content/capture failures | **Unresolved, non-blocking qualification risk.** R4 records the observations; cause is unverified. A clean manual demo-host rehearsal remains appropriate. No code change requested without reproduction. Final Guest-window cleanup was not confirmed; the fake server was confirmed stopped. |
| Actual custom-model generation | **Not demonstrated; optional C3.** Existing custom evidence is fake-provider/mocked transport only. |
| Actual live-model repair | **Not demonstrated.** The accepted real sample passed initially. Tested repair mechanics remain distinct from an actual model repairing an actual failed candidate. |
| Full L6 acceptance closeout | **Not yet recorded as one final reviewed closeout.** Individual slices and one real sample are reviewed; LD-AC1–12 should be consolidated with evidence and remaining limits. |

No new Critical or Important application-code finding was established. Missing optional evidence and proposal adoption are not silently converted into code defects.

## 4. Remaining non-FPGA work, in order

1. **Clean manual browser rehearsal before presenting.** Repeat navigation, one fake generated result and one fake rejected result on the actual demo browser without CUA; confirm no blank-page symptom. No API key or spending is needed. Capture a concrete reproduction/console/server evidence if it recurs, then assign only the affected fix. This qualifies uninterrupted demo usability, rather than repeating the already-closed core R4 assertions.
2. **Documentation and software closeout.** Address N1, then have Claude save a unique L6/software acceptance handoff mapping LD-AC1–12 to existing reviewed evidence, commands, versions, limitations and any genuinely missing checks. Codex reviews that final matrix. Do not automatically launch a new paid trajectory or a redundant full regression campaign just to change a status label.
3. **Optional real custom prompt rehearsal, if desired for the demonstration.** C3 is explicitly optional in the [custom contract, slice table](../contracts/custom_spec_v1/README.md#10-implementation-slices-each-claimed-handed-off-and-reviewed-separately). It needs a separate explicit budgeted assignment, public/non-sensitive prompt and preserved inspected evidence. Its success still means **generated, not verified**: no custom RTL execution, repair or correctness claim is authorized by that mode.
4. **Real repair evidence only if claiming a live repair demonstration.** Live-plan [section 7](../milestones/M3_LIVE_DEMO_PLAN.md#7-demo-experience-and-honest-evidence) and LD-AC11 distinguish controlled repair tests from actual model repair. A live repair claim needs an actual failed candidate, sanitized feedback, actual repair response and qualified verification. Do not force a failure by modifying a trusted checker or mislabeling a team-authored bug as model output. Any separately labeled seeded mode requires its own reviewed contract; it is optional new work, not already implemented. Otherwise show the reviewed offline repair demo and label it honestly.
5. **Team/release housekeeping.** Named student owners remain Q01; implemented live/custom proposals retain their recorded adoption status. Confirm consequential team choices without pretending technical approval is team approval. The reviewed working-tree changes also remain local at the current HEAD; any final commit/push should be a separately authorized publication task, preserving secrets exclusions and existing tags/history.

**Not non-FPGA M3 blockers:** VerilogEval/RTLLM campaigns and pass@k reporting (M4), synthesis area/timing (M5), and controlled comparison campaigns (M6) remain later engineering work. General custom-spec verification/repair, public website hosting, a second provider and automatic FPGA programming are not silently added to this closeout.

The existing M1/M2/offline-M3 approvals remain valid in their documented scope. LD-AC11's one-real-generation requirement has prior verified evidence; **a real repair is not an unconditional additional LD-AC11 completion requirement**, but its claim remains pending. Full M3 still has its separately required hardware acceptance; excluding it from this question does not waive it.

## 5. Next review acceptance and review-only handoff

- Correct active status text while preserving historical reports and proposal/approval distinctions.
- Provide the final software acceptance matrix with exact evidence links; explicitly distinguish previously executed results, new executions and untested risks.
- Record a clean manual demo-host rehearsal, or retain the intermittent-browser risk with a concrete reproduction and bounded corrective assignment.
- Label optional paid custom evidence and actual live-repair evidence accurately; no spending or execution-policy change is authorized by this review.

**Files edited by this audit:** this new report; review index current status/new row; roadmap ownership row only. Ownership released on completion. Application/tests, trusted assets, original run evidence, previous reports and Git refs are preserved. No paid request, runtime installation, image change, FPGA work, commit, push or tag modification.

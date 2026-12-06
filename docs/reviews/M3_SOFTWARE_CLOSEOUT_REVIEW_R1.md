# M3 Non-FPGA Software Closeout — Independent Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / round:** M3 software / L6–L7 closeout R1  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — software closeout in the documented scope**  
**Handoff:** [M3_SOFTWARE_CLOSEOUT_HANDOFF_R1.md](M3_SOFTWARE_CLOSEOUT_HANDOFF_R1.md)  
**Previous status review:** [M3_SOFTWARE_STATUS_REVIEW_R1.md](M3_SOFTWARE_STATUS_REVIEW_R1.md)

## 1. Conclusion

**M3-STATUS-R1-N1 is independently verified fixed at its reported locations.** The active documentation now reflects the completed custom input/result slices, independent native walkthrough, generation-only restrictions and absence of actual custom-model evidence. DECISIONS adds a subsequent status note without rewriting its dated proposal history or inventing team adoption.

The LD-AC1–LD-AC12 mapping is accepted with its explicit dated/controlled-test qualifications and the two Minor corrections below. **No Critical or Important application finding was established.** The current no-host-Icarus suite is independently reproduced: **2677 passed, 97 skipped**, with every skip identifying missing host Icarus tools. The previously reviewed real one-generation `adder4` result still inspects complete and has zero repairs.

This accepts the software closeout evidence; it does not establish uninterrupted manual browser reliability, an actual custom-model result, actual live repair, benchmark performance, team adoption or complete M3. Required physical FPGA evidence remains outside this review and is not waived. No additional application feature is required by this closeout verdict.

## 2. Change inspection and preservation

Read the handoff, preceding status/native reviews, relevant component reviews, live-demo acceptance criteria and shared project contracts/ownership rules. Claude released its claim. Compared actual files against the previous independent status inventory.

Exactly seven existing Markdown files changed: root README, demo README, DECISIONS, ROADMAP, custom-contract README, live-demo runbook and review index. One handoff was added; no file was removed. **Application code, tests, JSON contracts, trusted fixtures and previous reports are byte-identical to the prior reviewed snapshot.** Original root `runs/` hashes also match.

Independently reconstructed and hash-checked three especially consequential edits against the previous inventory:

- DECISIONS differs only by the appended current-status note; its earlier content is intact.
- The custom contract differs only in its status line; normative record/transport/execution rules are unchanged.
- The runbook differs only by its new Describe a circuit table row. This confirms the source of the residual broad wording noted below.

The remaining changed status prose was read against its cited evidence. Review edits are restricted to this report, index and required roadmap entries. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this is a working-tree review, not a publication claim.

## 3. Independently executed verification

Existing environment; no installation, image build/pull or actual API request. Scratch:

```sh
S=/private/tmp/capstone-m3-closeout-review-mvdjb249
```

### Current-tree no-host-Icarus regression suite

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/noicarus-tmp" --junitxml="$S/noicarus.xml" \
> "$S/noicarus.log" 2>&1
```

**2677 passed, 97 skipped, exit 0, 238.40 s.** Parsed JUnit independently: 2774 total cases, zero failures/errors, 97 skips. Every skipped case reports `iverilog and/or vvp not found on PATH` (some with the existing `SKIPPED:` prefix). This hides host tools; it does not disable the existing Docker worker tests. Worker executions use controlled fixture text/fake providers, not new actual model output.

**Initial reviewer command error, disclosed separately:** the first attempt named a different, nonexistent scratch parent, `/private/tmp/capstone-m3-closeout-review-m9uvfrit`. It produced **1630 passed / 89 skipped / 1055 setup errors**, exit 1. All 1055 error traces were independently checked to contain the same `FileNotFoundError` for that missing pytest base directory. After correcting the reviewer command to the existing `$S`, the full result above passed. No application/test fix was made, and the setup failures are not attributed to the product. The initial XML remains at that other scratch path.

After the successful run:

```sh
docker ps --all --filter label=verilog-copilot.isolated-worker --quiet
```

**Exit 0, empty output:** no labelled workers remain.

### CLI, documentation and saved real evidence

Executed each with `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`:

```sh
.venv/bin/python -m verilog_copilot live-generate --help
.venv/bin/python -m verilog_copilot live-verify --help
.venv/bin/python -m demo.app --help
```

**All exit 0.** Help matches the documented `--spec`, `--config`, `--session`, `--ledger-dir`, paid opt-in, server port and default run location. Read the actual shared CLI branch and `JobManager.start_custom`: profile measurement is conditional on `VERIFY_ISOLATED`, while custom jobs use `live-generate --spec`. No invocation above starts inference, reserves spend or launches RTL tools.

- Verified **194 local relative links** across the five edited content documents and the new handoff: zero missing paths. This is a path-existence check, not a claim to have tested every external URL or fragment.
- Scoped `git diff --check` passed.
- Re-inspected existing `runs/demo/live-20261204-233813-f68b8f` through `inspect_live_run`: complete, `passed`, final `pass`, one inference, zero repairs, estimate **3076 microusd**. No new API request, execution or ledger write. The full original run inventory remains unchanged.
- Original live-run review records `end_turn` and a successful response, not a model refusal. This matters for the attribution correction below.

**Not repeated:** normal host-Icarus full suite, SDK-hidden/Docker-disabled variants, fresh installation, browser session or explicit worker profile requalification. The latest independent normal full-suite result remains **2771 passed** at C2b R2, followed by the independently passing relevant 25 cases at R3. Claude's **2774 normal-suite passes** remain implementer-reported. The new independently reproduced no-host result covers the current 2774 collected cases with labelled skips; do not merge these different runs into a fabricated normal-suite result.

## 4. Acceptance assessment

Evidence is accepted from the cited dated independent reviews, with a new current regression/inspection check where stated. It is not a fresh requalification of every environment.

| Criteria | Independent disposition |
| --- | --- |
| **LD-AC1** regression preservation | Accepted in scope. Source/assets unchanged; new independent **2677/97** result matches Claude. Normal-suite attribution remains explicit above. |
| **LD-AC2–AC3** adapter/configuration/error bounds | Prior reviewed controlled-transport coverage retained; current suite passes. Keyword counts are navigation, not coverage proof. Actual refusal is not demonstrated by the one successful real sample (N2). |
| **LD-AC4–AC5** gated execution / qualified worker | Prior exact-host qualification and fail-closed controls retained. Current tests do not broaden the adopted profile. Custom generation has no worker/profile measurement. Other hosts remain unqualified for verified execution. |
| **LD-AC6–AC7** outcomes / bounded controlled repair | Prior real-worker fixture and mocked-SDK integration evidence accepted with existing artifact-budget/cleanup qualifications. Controlled repair is not actual live-model repair. |
| **LD-AC8** public-only provider view | Prior sentinel/positive-control evidence and the linked public prompt checks retained. Heuristic secret scans are not a universal non-disclosure guarantee; no real repair request exists. |
| **LD-AC9–AC10** UI orchestration, integrity and downloads | Prior automated/native evidence accepted. C2a/C2b core native checks closed in R4; uninterrupted manual demo-host browser reliability remains open. No actual API cancellation claim added. |
| **LD-AC11** real initial generation | Explicit one-generation requirement retains verified evidence. Existing real run re-inspects complete here; zero repairs. Optional real custom C3 and actual repair remain separately unexecuted. |
| **LD-AC12** instructions and reviewed handoff | Accepted with Minor runbook clarification N1. New handoff gives attributed evidence/limits and preserves history; CLI help and relative paths checked. Fresh installation was not repeated. |

## 5. Findings, severity and actions

### M3-CLOSEOUT-R1-N1 — Minor: remaining runbook generalizations include custom generation

**Verified references:** [LIVE_DEMO.md:27](../demo/LIVE_DEMO.md#L27), [line 32](../demo/LIVE_DEMO.md#L32), and setup items at lines 41–42. The new custom row is correct, but nearby prose still says every live run on an unqualified machine is refused, lists Docker/image prerequisites for “live runs,” and gives a general PASS/FAIL/UNKNOWN/NO VERDICT display rule.

**Evidence:** `cli.py:497` selects host verification only for `VERIFY_ISOLATED`; `jobs.py:176` starts custom jobs with `live-generate`. Custom results deliberately have generation/unusable headlines instead of functional verdict badges. The corrected demo README already explains this distinction.

**Consequence:** a teammate could unnecessarily require Docker for custom text generation or expect the wrong custom result label. This is a documentation inconsistency, not an execution bypass or a new cross-platform compatibility finding.

**Recommendation:** on the next small documentation update, scope the single-Mac Docker/image rule to **verified Live Claude** runs; state that custom mode is generate-only and does not measure that profile. Qualify the verdict-display rule by mode. Do not imply Windows/other-host portability has been tested, remove execution gates, or change source/tests. No additional API test is needed for this clarification.

### M3-CLOSEOUT-R1-N2 — Minor: AC2 wording implies real refusal evidence

**Verified reference:** [handoff R1:62](M3_SOFTWARE_CLOSEOUT_HANDOFF_R1.md#L62), LD-AC2 Remaining limits: “Real model identity, refusal and usage formats are seen only in the single real run.”

**Evidence:** the accepted real run ended normally with `end_turn`, verified pass and zero repairs; [live-run review R2](M3L6_LIVE_RUN_REVIEW_R2.md) records it explicitly. Refusal handling is supported by mocked adapter tests, not that successful run. Earlier authentication failure is also not a model refusal.

**Consequence:** the sentence overstates one category of actual provider evidence, although AC3 and the rest of the matrix distinguish mocked tests and real evidence correctly.

**Recommendation:** read/adopt the matrix with this correction: **real model identity and successful usage/response shape have one sample; refusal/error handling remains controlled-test evidence.** Preserve the historical handoff. Put any later correction in a new linked note/handoff rather than rewriting it. Do not spend money trying to provoke a refusal merely to repair this sentence. This issue does not block software closeout.

### Previous findings and open obligations

| Item | Status |
| --- | --- |
| **M3-STATUS-R1-N1**, stale active implementation/review status | **Fixed** at reported locations; current content and appended history note verified. New narrower runbook issue is tracked separately as N1 above. |
| C2B-R1-N1 / C2B-R2-N1 source wording | **Fixed; closures retained.** App/tests unchanged; current no-host suite passes. |
| C2A-R2-N1 original core native checks | **Fixed / scoped closure retained** from R4; not rerun in this documentation review. |
| Manual browser reliability / Guest cleanup qualification | **Unresolved / non-blocking.** No new browser evidence; cause of earlier blank content/tool errors remains unknown. |
| Final software acceptance matrix | **Accepted with qualifications/N1–N2 in this review.** Not waiting for additional application implementation. |
| Actual custom C3 / actual live repair | **Not demonstrated; separate scope/claims.** Neither is fabricated as completed. C3 optional; a live-repair claim needs real failed-candidate → feedback → actual repair evidence. |
| Named owners / team proposal adoption / publication | **Separate team/release housekeeping.** No assignment/adoption/publication performed here. |

## 6. Next bounded action and acceptance

The main software implementation and submitted closeout can proceed under this scoped approval. **Rehearse the actual demo browser manually before presenting**, using the fake provider if no paid run is assigned; record/reproduce any blank page before asking for code changes. Minor runbook/evidence clarifications can be folded into the next exact-file documentation claim; no broad refactor or new application feature is requested.

If fixes are submitted, preserve prior reports, current source/fixtures/gates and original evidence; distinguish previously executed results from new checks. Correct mode-specific guidance and refusal attribution without adding invented live results. Optional actual custom testing or a real-repair demonstration needs its own explicit budgeted assignment; full M3 still requires the separate FPGA criteria. Benchmarking/synthesis/experiments remain later milestones.

**Review-only files:** this report, review index and required roadmap current-status/ownership entries. No application/test edits, actual API request, installation, image build/pull, FPGA work, commit, push or tag change. Historical reports, original run evidence and Git refs preserved; ownership released on completion.

# M3 Live Demo L6 — Refusal Accounting Review R3

**Date:** December 3, 2026 (America/New_York)  
**Scope:** L6 readiness, refusal display and runbook corrections  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — readiness only**  
**Reviewed handoff:** [M3L6_READINESS_HANDOFF_R3.md](M3L6_READINESS_HANDOFF_R3.md)  
**Previous review:** [M3L6_READINESS_REVIEW_R2.md](M3L6_READINESS_REVIEW_R2.md)

## 1. Conclusion

The remaining runbook finding **M3L6-R1-N1** and the bold-headline finding **M3L6-R2-N1** are independently verified fixed. The new notice makes no promise that an exit-2 run left no reservation, and the runbook now covers both successful and failed reservation cleanup after a directory race. Preflight coverage limits remain accurate.

One **Minor** presentation issue remains outside the corrected bold notice: the job status caption and status metadata still describe exit 2 as “refused before any request.” This is not always true for a later artifact collision. It does not block the readiness software approval, change accounting or create a false design pass; the concrete follow-up is in section 4.

Read the applicable shared contract, architecture, decisions, roadmap, team responsibilities, runbook and handoff. Hash comparison with the independent R2 inventory confirms only `demo/app.py`, `tests/unit/test_demo_app.py`, the runbook and review/navigation files changed. Reconstructing the old notice produces the exact independently saved app hash; its diff confirms the application change is limited to refusal text/selection and its comment. Production `src/`, job manager, readers, worker, static assets, other tests, trusted fixtures and earlier reports are unchanged. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review covers the working tree.

No new blocking code finding was established. This approval covers **readiness and tested offline software only**, not actual API operation, complete L6/LD-AC11, academic-checkpoint completion or physical FPGA acceptance.

## 2. Independently executed checks

Existing Python 3.14.6 environment, host Icarus and existing Docker runtime/image. Scratch: `S=/private/tmp/capstone-l6-r3-u6ac_jl5`. Commands used `PYTHONDONTWRITEBYTECODE=1` and these common flags, with logs captured in `$S/<name>.log`:

```sh
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
  -W error::SyntaxWarning --basetemp "$S/<name>-tmp" \
  --junitxml="$S/<name>.xml" <selection>
```

| Check | Independent result |
| --- | --- |
| `full`: entire suite | **2294 passed, no skips**, 346.61 s |
| `focused`: `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **65 passed**, 51.86 s: 57 unit, 6 real-server-process, 2 real offline CLI/host-Icarus cases |
| `old`: current unit file, `-k 'retained_reservation or mock_refusal or refused_live_run'`, against exact prior app source | **3 expected failures, 54 deselected**, 6.14 s |
| `caption`: independent full-page status-caption probe | **1 failure**, 3.88 s; reproduces Minor R3-N1 below |
| Post-response artifact collision | Expected **exit 2**, scripted provider already answered, scratch ledger settled with its synthetic usage estimate, no result published; details below |
| Runbook local links and trailing whitespace | **9 links valid**, **0 trailing-whitespace lines** |

Full-suite JUnit confirms all **33 real-worker cases passed**, including the actual adapter + mocked HTTP + real worker regression. Final `docker ps -a --filter label=verilog-copilot.isolated-worker -q` exited 0 with empty output: **0 labelled worker leftovers**.

For old-source sensitivity, restored only the previous refusal block in a scratch `demo/` copy and verified its hash against R2's independently saved `demo/app.py`. Ran from `$S/old` with `PYTHONPATH="$S/old:/Users/ycw/Desktop/Capstone/src"` and checked the imported package path before pytest. All three targeted assertions fail on the old notice and pass in the current focused/full suites. No source or test was edited in the repository for these controls.

**Not rerun:** full no-host-Icarus, SDK-hidden or isolation-disabled matrices, a browser rehearsal or another keyless normal preflight. Prior dated evidence remains applicable within its stated scope; it is not a new R3 result. This round checks server-rendered HTML through actual HTTP tests; it does not claim a new visual/accessibility qualification. No dependency install, image build/pull, real provider request, synthesis or FPGA execution occurred.

## 3. Additional artifact-collision evidence

The handoff notes, from source inspection, that `artifact already exists` can follow a provider operation. Independently exercised this using `$S/check_post_response_collision.py`:

- All Anthropic environment variables removed; Python connection/name-lookup tripwire installed.
- Real `live-verify` CLI, service, profile measurement and scratch ledger.
- Scripted provider from the reviewed live-verification tests, returning reviewed fixture text. **No actual SDK or HTTP dispatch.**
- Immediately before the real `LiveRun.write_response`, created its response target file to reproduce a publication race after the provider answered. The real writer then refused to overwrite it.

Observed:

```text
provider operations: count_tokens, generate (scripted)
CLI exit:            2
message:             artifact already exists: .../attempts/000/response.json
ledger:              settled
synthetic estimate:  728 microusd
network attempts:    0
result.json:         absent
```

The estimate is computed from scripted usage, **not actual API spend or a measured model cost**. No candidate reached RTL execution. This independently supports the revised runbook's instruction to retain evidence and inspect the actual ledger rather than infer request/accounting history from exit 2. A first harness attempt used a generate-only double, which failed the repair-capability pre-check before ledger creation; only the corrected repair-capable run above is collision evidence.

The partial run is correctly not treated as a design pass. No change to existing CLI exit codes or ledger behavior was requested or made by this review.

## 4. Findings and closure

| Previous issue | Status | Independent basis |
| --- | --- | --- |
| **M3L6-R1-N1 — Minor: reservation guidance** | **Fixed** | [LIVE_DEMO.md:164](../demo/LIVE_DEMO.md#L164) directs the operator to message and ledger before retrying; line 175 explicitly covers the late directory race and failed close; lines 179–184 distinguish settled charges, full reserved/ambiguous amounts and conservative unreadable state. The previously reproduced race scenarios are no longer contradicted. |
| **M3L6-R2-N1 — Minor: bold exit-2 headline** | **Fixed for the identified notice** | [app.py:328](../../demo/app.py#L328) selects neutral text for live/mock refusals; live notices point at reservation state. The retained-reservation test uses a real scratch reservation and checks the budget panel; the mock case avoids unnecessary ledger wording. Both distinguish the old code. The separate status-caption issue below remains. |
| **M3L6-R1-N2 — Minor: preflight coverage** | **Fixed; closure retained** | The unchanged section 3 still distinguishes local token-count attempt from zero SDK/HTTP dispatch and excludes client construction, inference, worker launch, account/network/model readiness. |
| Earlier L5 findings | **Fixed; closures retained** | Their implementation is unchanged except for the new refusal notice; focused/full regressions pass. |

### M3L6-R3-N1 — Minor: secondary exit-2 caption still assumes no request occurred

**Status:** verified, non-blocking follow-up. **References:** [demo/jobs.py:48](../../demo/jobs.py#L48), [demo/jobs.py:275](../../demo/jobs.py#L275), [demo/app.py:342](../../demo/app.py#L342).

`EXIT_MEANINGS[2]` remains `refused before any request`. The snapshot exposes this as `exit_meaning`, and the first status paragraph renders it even though the corrected bold notice is neutral. A complete-page HTTP probe (`$S/test_status_caption.py`) starts a harmless fake child that exits 2, waits for completion and requests the actual page. Its assertion that the page must not contain `refused before any request` fails with:

```text
... exit status 2 (refused before any request) ...
```

The scripted post-response collision above establishes why this universal timing description is inaccurate. The new regressions correctly test the bold notice and reservation guidance, but do not reject this separate caption. No spending guard, verdict calculation or tool execution is bypassed.

**Recommendation:** use a neutral exit-2 meaning such as `command stopped` in the job metadata/status caption; retain the detailed CLI message, ledger guidance and evidence-derived verdicts. Add one focused full-page/status-metadata regression that rejects the old pre-request claim. This needs a small separate claim covering the display-label source and its test; it does not require a ledger/controller rewrite or a new framework. Existing behavior that cleanup notes are not printed remains a documented limitation, not an unreported fix.

## 5. Next bounded task and acceptance limits

No blocking correction remains in this submitted batch. Optionally finish the small caption cleanup under its own claim; targeted HTTP/status tests and relevant regressions are sufficient for a label-only change. A new unchanged worker-qualification campaign is not required merely for that text correction.

Continue remaining **Q02 account/quota/data readiness**, then obtain a separately assigned actual live trajectory under the already adopted US$1 reservation / US$5 session / US$25 aggregate policy. This review does not make or authorize a paid request. A later live handoff must identify actual request/response, usage, ledger state and qualified isolated verification; only claim repair if a real repair operation occurred. Keep offline/recorded fallback explicitly labelled.

**Follow-up acceptance for R3-N1:** neither the rendered refusal page nor its status metadata universally labels exit 2 as pre-request; detailed errors and conservative ledger instructions remain visible; no outcome, provenance, execution gate or spend limit changes.

Actual API/LD-AC11 evidence, complete L6, physical FPGA G1/AC13–AC14 and full M3 remain pending. The qualified single-Mac Icarus profile does not qualify another host or synthesis/FPGA tools, and technical review does not substitute for team/faculty acceptance.

**Review edits:** this new report, review-index current status/new row and roadmap current-next-work/ownership entry only. Application/tests/trusted assets, historical reports/handoffs, personal instructions, real spend ledger and Git refs are preserved. No install, image build/pull, actual model generation, paid call, commit, push or tag change.

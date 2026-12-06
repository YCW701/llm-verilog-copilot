# M3 Live Demo L6 — Simplified Webpage Correction Review R2

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** M3 live demo L6 UI redesign; review R2
**Reviewer:** Codex
**Verdict:** **APPROVED — fixed-task UI corrections only**
**Reviewed handoff:** [M3L6_UI_REDESIGN_HANDOFF_R2.md](M3L6_UI_REDESIGN_HANDOFF_R2.md)
**Previous review:** [M3L6_UI_REDESIGN_REVIEW_R1.md](M3L6_UI_REDESIGN_REVIEW_R1.md)

## 1. Conclusion

**M3L6-UI-R1-I1, I2 and N1 are independently verified fixed for the submitted fixed-task page.** Code rendering is plain escaped text and no longer makes repeated regex searches; the page is a restrained single-column layout with advanced material collapsed; active progress and Cancel precede the disabled form in DOM and visual order. No new blocking or non-blocking defect was established in this correction.

The user's broader request is **not entirely finished apart from FPGA**. Custom circuit descriptions remain unsupported. Actual live repair has not been demonstrated; the offline repair engine is implemented/tested and the independently reviewed live sample passed on its first attempt. This is an evidence distinction, not a claim that the repair engine is unimplemented. Benchmarking, synthesis/timing and controlled experiments remain later milestones.

This report approves the correction batch, retains prior software and LD-AC11 one-shot evidence, and does not declare complete M3, a full live-demo closeout, custom-input functionality, a real live-repair result or physical FPGA acceptance.

## 2. Inspected scope and preservation

Read the applicable project/collaboration rules, architecture, decisions, roadmap, roles, previous review, new handoff and M3/live-demo acceptance definitions. Compared the current inventory with the independent R1 snapshot. Changed implementation files are only `demo/app.py`, `demo/static/app.css`, `tests/unit/test_demo_app.py` and the demo README layout bullet, plus review navigation/ownership and new handoff/screenshots. No files were removed; historical R1 screenshots/reports are intact.

Exact source comparisons with the independently saved pre-redesign `demo/app.py` confirm unchanged `DemoApp`, `Handler`, `DemoServer`, `main`, `icon`, `badge` and `verdict_badge`. HTTP protections, nonce/origin checks, paid confirmation, single-job dispatch, cancellation, security headers and restricted downloads retain their reviewed paths. `demo/jobs.py`, `demo/views.py`, all `src/`, trusted fixtures, worker/gates and ledger arithmetic are unchanged. JS is byte-identical to R1.

The 73 pre-redesign unit cases remain byte-identical, before R1's appended section. The two changed R1 tests are presentation-specific: replacing highlighting-class assertions with plain escaped-text assertions, and reading native select options instead of radios. Their hostile-markup/round-trip checks and complete reviewed-sequence/default checks remain. Eight new cases cover the fixes. No security/trust expectation was weakened.

Original live/preflight artifacts and real ledger match the previous independent hashes; snapshotted current run evidence for end-of-review preservation. No real key or server process environment was read. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; review covers the working tree.

## 3. Independently executed checks

Scratch: `S=/private/tmp/capstone-m3-latest-review-bxge9gpb`. Existing local environment; no dependency installation.

### Focused demo suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/tests-tmp" --junitxml="$S/tests.xml" \
tests/unit/test_demo_app.py \
tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py
```

**108 passed, no skips, 55.15 s**: 100 unit/HTTP cases and 8 integration cases. The integration cases use actual server processes and reviewed offline fixtures/host Icarus, not model output. API key removed, scratch ledgers only; localhost/process access used sandbox escalation. All eight new regressions pass, including the actual-page order, disabled form and pathological-preview checks.

### Original independent slow-rendering reproduction

Reran the **unchanged original reviewer probe**, through real generate-only storage/inspection and the actual result renderer:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -s -rs \
-W error::SyntaxWarning --basetemp "$S/original-tmp" --junitxml="$S/original.xml" \
/private/tmp/capstone-demo-redesign-review-rx_bcdt0/test_highlight_reachability.py
```

**1 probe passed, 1.89 s**. A 72,192-byte full candidate with a valid long block comment produces a 65,536-byte preview that ends before the closing delimiter. The stored run inspects complete as `generated_not_verified`. Result rendering now takes **0.000360 s**, compared with **4.4098 s recorded independently in R1**. That is the earlier measured comparator, not a new R1-source run this round. The probe's ordinary-escape comparator is 0.000247 s. Its log field retains the old name `highlight_seconds`, but current code performs plain escaping.

The probe uses a fake provider with network/name-lookup/HDL-launch guards. No real model call, compiler, simulator or worker launches. The production correction is a direct split/escape/join, with no lexer or parsing dependency. Regressions preserve exact displayed text and escaping for truncated comments, malformed strings and long lines.

### Visual, source and documentation checks

Inspected current source and the implementer's desktop, narrow idle and narrow running screenshots in `docs/demo/screenshots/ui-r2/`. The new first screen exposes one primary action, compact evidence/cost/confirmation and collapsed disclosures; there is no large idle job panel. Running Cancel is before the form. These are **implementer-produced captures**, not an independently launched new browser session. Independent HTTP/source tests confirm the DOM order and absence of CSS `order` reordering; no new Safari, screen-reader, clipboard or viewport-coordinate measurement is claimed.

The ui-ux-pro-max approach is applied proportionally: task-first hierarchy and visual restraint, preserving explicit paid decisions and meaningful evidence/status. No new framework or design-system artifact was added by review. Earlier search results for progressive disclosure were off-topic and are not relied on as authority.

Verified the changed demo README's 4 local links, changed source/test/doc whitespace, review-document links, file/ref preservation and original run/ledger hashes.

**Full-suite distinction:** Claude reports **2337 passed, no skips**. The full suite and optional-dependency/tool matrices were **not independently rerun in this round**; this round establishes 108 focused passes plus the original reviewer probe. Source outside rendering/CSS is unchanged, so another worker-qualification/full-backend campaign was unnecessary.

**Not done:** paid/API request, new live trajectory, generated-RTL execution, Docker build/pull, installation, synthesis, FPGA programming or Git publication.

## 4. Issue disposition

| Prior finding | Status | Independent evidence |
| --- | --- | --- |
| **M3L6-UI-R1-I1 — Important: quadratic highlighting** | **Fixed** | [demo/app.py:514](../../demo/app.py#L514) replaces regex highlighting with plain per-line escaping; regex/keywords/import removed. Unchanged reviewer probe now renders in about 0.00036 s; five new long/malformed-render cases pass, including result-page integration. |
| **M3L6-UI-R1-I2 — Important: dense dashboard versus simpler direction** | **Fixed for the fixed-task UI** | [demo/app.py:283](../../demo/app.py#L283), [mode panel](../../demo/app.py#L319), [index](../../demo/app.py#L562), stylesheet and screenshots show compact task-first layout, no idle panel and collapsed settings/ports/help/history details. Primary action appears in the implementer's first-viewport captures. No custom-input feature is implied. |
| **M3L6-UI-R1-N1 — Minor: mobile focus/visual order mismatch** | **Fixed in source and tested DOM order** | Active job/Cancel now precedes the form in DOM at every width; CSS reordering removed. Independent running-job HTTP regression passes. Actual assistive-technology qualification remains untested. |
| Custom prompt capability discussed in R1 §5 | **Unresolved; separate requested feature** | [demo/jobs.py:40](../../demo/jobs.py#L40) still pins `adder4`; page explicitly states custom circuit descriptions are unsupported. No decorative textbox or ignored input was shipped. Deferral was permitted by R1's staged acceptance; it does not mean the broader feature is complete. |
| Live-run R2 N1/N2/N3 (money/status/sharing) | **Fixed; prior closures retained** | Exact formatter/backend unchanged; relevant regressions and explicit fixed-task labels remain. |
| CLI cleanup notes not printed | **Deferred documented limitation** | No relevant change or fix claimed; no blocking regression established. |
| Prior one-shot LD-AC11 evidence | **Approval retained** | Accepted live generation and independent isolated pass are unchanged. No new model result claimed here. |

No further correction is requested for I1/I2/N1. Do not reopen an approved correction solely to repeat unchanged test campaigns.

## 5. What is complete, and what remains besides FPGA?

| Scope | Evidence-backed status | Remaining boundary |
| --- | --- | --- |
| M1 verification foundation | Implemented and independently approved for its trusted-fixture scope. | Does not authorize arbitrary host RTL execution. |
| M2 offline generation/provider path | Implemented and reviewed within its documented mock/replay/adder4 scope. | Not a general-purpose custom-prompt webpage by itself. |
| M3 offline bounded repair, AC1–AC12 | Previously independently approved in [M3_REVIEW_R2](M3_REVIEW_R2.md); implementation preserved. | Scripted responses demonstrate mechanics, not model repair efficacy. |
| Real Claude generation → qualified isolated verification | At least one one-shot `adder4` sample independently approved; LD-AC11's explicit one-generation requirement met. | One sample establishes no benchmark pass rate, future quota guarantee or actual repair request. |
| Simplified fixed-task webpage | **This correction approved.** | Restart server to load code/static assets; browser-specific checks remain scoped as reported. |
| User's own prompt/specification | **Not implemented.** | Next bounded contract/implementation slice; plan is in [UI review R1 §5](M3L6_UI_REDESIGN_REVIEW_R1.md#5-why-there-is-no-prompt-box-and-the-next-custom-input-slice). Start with generation-only and honest not-verified status. |
| Actual live-model repair demonstration | **Not demonstrated.** | Existing reviewed live output passed first time. A repair claim needs an actual failed candidate, approved feedback and real repair response under a separately authorized bounded trajectory. Offline tests do not substitute for this claim. |
| Live-demo L6 final closeout | **Not granted by this scoped UI report.** | Consolidate applicable LD-AC1–LD-AC12 evidence and limitations if requesting final closeout; reuse valid dated prior reviews, rerunning only checks invalidated or still missing. Missing real repair leaves that claim pending; do not invent a new requirement that LD-AC11 demands every live run fail first. |
| Required physical FPGA, M3 AC13/AC14 | **Still incomplete.** | Board/tool qualification, known-good smoke test, then identified simulation-passing copilot core built/programmed and physically checked with linked evidence. |
| M4 benchmark evaluation | Planned later work, not established. | Pinned VerilogEval/RTLLM, pass@1/pass@k and repair evaluation. |
| M5 synthesis/timing | Planned later work, not established. | Reproducible mapped area and constrained timing. |
| M6 controlled experiments | Planned later work, not established. | One-shot versus repair comparisons, fair budgets and analysis. |

Thus the **fixed-task software is largely implemented**, but “everything except FPGA is finished” is too broad. The newly requested custom-input feature and real-repair demonstration remain open; later research/evaluation milestones are separate from the fall M3 target. Technical review is not advisor or academic-checkpoint approval.

## 6. Next bounded handoff and acceptance

1. Restart the local server to use the corrected page. Opening a recorded result or an offline rehearsal needs no extra API spend.
2. Next proposed implementation slice: custom-specification **generation-only contracts**, followed by the functional input path and minimal UI. Bound and preserve the exact public input; ensure different descriptions reach corresponding requests/artifacts. Define the top/port/interface policy rather than silently treating every input as `adder4`.
3. Retain model-generated provenance and **Generated — not verified** for custom output until a suitable trusted checker exists. Preserve credential, confirmation, budget, nonce/origin, single-job, cancellation, storage and isolation boundaries. No host execution fallback.
4. Separately assign any desired real live-repair demonstration, with fresh explicit paid authorization under the existing US$1 reservation / US$5 session / US$25 aggregate policy. Do not fake a failure, weaken the trusted checker or equate a seeded integration test with one-shot accuracy.
5. Progress physical FPGA qualification alongside remaining software work; full fall M3 cannot be declared complete without AC13/AC14 evidence.

**Future re-review acceptance:** original I1/I2/N1 stay fixed; any custom description is actually propagated/stored and cannot yield false PASS against the fixed checker; mocked versus real repair evidence stays explicit; final closeout links executed evidence rather than assuming handoff totals; physical demonstration remains separately evidenced.

**Review edits / ownership:** this new report, review-index current redesign status/new row and roadmap next-work/ownership entry only. Ownership released on completion. Application/tests, original/current runs, real ledger, screenshot assets, personal instructions, trusted fixtures, historical reviews/handoffs and Git refs preserved. No API call, install, image build/pull, generated-RTL execution, commit, push or tag change.

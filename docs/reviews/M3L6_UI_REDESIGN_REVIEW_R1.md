# M3 Live Demo L6 — Webpage Redesign Review R1

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** M3 live demo L6 UI redesign; review R1
**Reviewer:** Codex
**Verdict:** **CHANGES REQUIRED — rendering performance and the user's updated simpler-page direction**
**Reviewed handoff:** [M3L6_UI_REDESIGN_HANDOFF_R1.md](M3L6_UI_REDESIGN_HANDOFF_R1.md)
**Prior approval retained:** [M3L6_LIVE_RUN_REVIEW_R3.md](M3L6_LIVE_RUN_REVIEW_R3.md)

## 1. Conclusion and request clarification

Claude implemented a presentation redesign that preserves the tested backend protections. All **100 focused tests pass**, and the earlier 81 tests are unchanged. However, the new highlighter has a reproducible rendering-performance problem, and the dashboard does not match the user's newly clarified preference for a simple, Apple-inspired page with much less information visible at once.

There is **no custom prompt input because the existing application intentionally runs the registered `adder4` task**, and the earlier redesign assignment explicitly excluded arbitrary task submission and new backend features. This is not a missing HTML control accidentally omitted from an otherwise general-purpose backend. The user's new request expands the intended product behavior. A textbox must be connected to a real custom-specification contract; it must not silently run the fixed `adder4` request/checker regardless of what the user types.

Recommended next direction: a restrained light page whose main interaction is **describe a circuit → Generate → read/copy/download the Verilog**. Keep result status concise; move technical settings, attempt history, logs, workflow explanations and provenance detail under Details/Help. Retain a small, explicit paid-run notice and confirmation. Start custom specifications with **generation-only, clearly labelled not verified**, while retaining the qualified `adder4` generation/verification/repair example separately. Custom verification needs a suitable trusted checker/interface, not a generic PASS label.

No application code was changed by this review. This does not revoke earlier CLI/backend, real one-shot LD-AC11 or follow-up approvals, and it does not approve full M3 or FPGA acceptance.

## 2. Actual changes and preserved boundaries

Read the applicable project/collaboration rules, existing architecture, decisions, roadmap, roles, demo instructions, handoff and prior reviews. Compared against the independent live-run R3 file inventory. Implementer changed `demo/app.py`, CSS, JS, appended tests, one demo README bullet and review-navigation/ownership documents; added the handoff and 40 screenshot PNGs. No files were removed. Source under `src/`, `demo/jobs.py`, `demo/views.py`, fixtures, contracts and execution/spend gates are unchanged. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

Verified a preserved prior `demo/app.py` copy against the independent pre-redesign hash. Exact source comparisons confirm unchanged `DemoApp`, `Handler`, `DemoServer`, `main`, `icon`, `badge` and `verdict_badge`. The HTTP handlers still implement Host/origin/token/nonce checks, confirmation, one-job dispatch, guarded downloads and security headers. The status-polling JS suffix is byte-identical; new JS adds clipboard controls using DOM creation/textContent, with no new POST or evaluation. The new token highlighter escapes each emitted token; existing hostile-text and round-trip regressions pass.

All earlier test bytes are preserved before the 19 appended cases. No test assertion was weakened. This is useful functional evidence, but does not establish the desired visual simplicity or bounded rendering time.

## 3. Independently executed checks

Scratch: `S=/private/tmp/capstone-demo-redesign-review-rx_bcdt0`. Used the existing environment; no install, image build/pull or paid request.

### Focused suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/tests-tmp" --junitxml="$S/tests.xml" \
tests/unit/test_demo_app.py \
tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py
```

**100 passed, no skips, 53.68 s**, including the 19 new rendering cases, existing HTTP/CSRF/nonce/spend/escaping controls, server lifecycle checks and two real offline CLI/host-Icarus tests. Localhost/process access used sandbox escalation. Fixtures and scratch ledgers only; no real key or API request.

**Not independently rerun:** Claude's reported full **2329-pass** suite, alternate dependency/tool matrices, contrast calculation, clipboard interaction or complete twelve-sequence visual campaign. They remain implementer-reported this round.

### Rendering-performance reproduction

Ran `$S/probe_highlight.py` in bounded child processes, with the real key removed. It calls only `verilog_html()` on repeated `/*x` text, with each child capped at five seconds. No RTL is compiled or executed.

| Display input bytes | Measured highlighting time |
| --- | --- |
| 4095 | 0.0181 s |
| 8190 | 0.0701 s |
| 16383 | 0.2780 s |
| 32766 | 1.1025 s |
| 65535 | 4.4394 s |

Doubling input increases the cost about fourfold. The helper's `/*.*?*/` branch repeatedly searches for a missing closing delimiter.

Then independently demonstrated reachability through the real storage/reader/rendering path:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -s -rs \
-W error::SyntaxWarning --basetemp "$S/reachability-tmp" \
--junitxml="$S/reachability.xml" "$S/test_highlight_reachability.py"
```

**1 functional probe passed, 6.74 s**. This probe records the slowdown rather than asserting it should already be fixed. It uses a fake provider and real generate-only service/storage, with network/name-lookup/HDL-launch guards:

- A **72,192-byte candidate** contains one long valid leading block comment with repeated `/*x`, followed by a normal reviewed adder module. The comment does close in the full file.
- The full candidate passes the generate-only path and inspects complete, `generated_not_verified`; no RTL execution occurs.
- `demo/views.py` correctly truncates its displayed prefix to **65,536 bytes**, which ends before the comment's closing delimiter.
- `run_body()` takes **4.4098 s** with the new highlighter; temporarily substituting ordinary `html.escape` in the scratch process takes **0.000167 s** for the same view. Repository code and original evidence are unchanged.

Thus this is not restricted to impossible malformed records: a valid bounded candidate becomes a pathological highlighter input when its preview is truncated. Logs/JUnit and the child-size measurements are retained under `$S`.

### Visual and evidence checks

Visually inspected Claude's saved full-page desktop-light and narrow screenshots (`01-live-idle-desktop-light.png`, `01-live-idle-narrow.png`) and compared them with current source. These are **implementer-produced screenshots**, not an independent new browser rehearsal. They directly show the large always-open workflow/legend, task/configuration/budget cards and distant primary action. No claim of fresh Safari, clipboard or screen-reader qualification is made.

The ui-ux-pro-max targeted searches for progressive disclosure returned unrelated heading-line guidance, so no verified database match was adopted. The simpler layout recommendation follows the user's explicit preference and task-first usability reasoning, not that off-topic search result. No design system was persisted or framework introduced by review.

Original approved live-run/preflight artifact hashes remain unchanged. The real ledger now contains a **fifth settled entry** with a second 3076-microusd charge; its recorded creation time is **after the redesign handoff's filesystem modification time**. This is later workspace activity, not evidence that the redesign or review made an API call. The handoff's four-entry statement describes an earlier snapshot. The later run is not independently approved by this UI review. Snapshotted the current ledger and all current demo-run files for preservation across this review; none was modified.

## 4. Findings, severity and recommended fixes

### M3L6-UI-R1-I1 — Important: quadratic syntax highlighting makes valid previews slow

**References:** [demo/app.py:221](../../demo/app.py#L221), [demo/app.py:512](../../demo/app.py#L512), [demo/app.py:553](../../demo/app.py#L553), [demo/views.py:279](../../demo/views.py#L279).

The regex attempts `/\*.*?\*/` at repeated opening delimiters, scanning the rest of the line each time when the preview lacks the closing delimiter. A 64 KiB preview costs about 4.4 s per rendering even though the full stored RTL comment is valid. Refreshing/reopening the result repeats that CPU cost. Existing escaping/text-round-trip tests do not cover this behavior.

**Fix:** keep rendering approximately linear in the existing preview bound. The simplest acceptable fix is escaped plain code, which also fits the user's minimal style. Alternatively use a small linear token scanner or deterministic plain-text fallback for long/pathological lines. Do not expand the renderer into a Verilog parser or alter backend candidate/checker rules. Add a regression using a valid long comment whose displayed prefix is truncated; cover malformed comments/strings too, while preserving exact displayed text, safe escaping and usable downloads.

### M3L6-UI-R1-I2 — Important for the updated UI acceptance: default page is too dense

**References:** [demo/app.py:271](../../demo/app.py#L271), [demo/app.py:298](../../demo/app.py#L298), [demo/app.py:345](../../demo/app.py#L345), [demo/app.py:572](../../demo/app.py#L572); saved desktop/narrow screenshots under `docs/demo/screenshots/ui-r1/`.

The default page presents four workflow explanations, four verdict definitions, mode descriptions, a port table, configuration, budget details, multi-step confirmation guidance and a large idle panel. On a narrow screen the actual primary action appears after substantial scrolling. This fulfills much of the earlier **engineering dashboard** brief, but not the user's new **simple, Apple-inspired** direction. Passing HTML tests does not resolve that product mismatch.

**Fix:** make the primary task the first visual focus, with restrained light surfaces, generous spacing, one main action and compact result/code. Put model settings, port tables, workflow/legend, logs and attempt details in collapsed Details/Help or secondary views. Keep meaningful status/provenance labels, a concise cost/reservation notice and explicit paid confirmation visible where the decision is made. Show progress and Cancel only when relevant; do not occupy half the idle page with an empty job panel. Do not remove backend controls or weaken evidence labels to obtain a cleaner look.

### M3L6-UI-R1-N1 — Minor: mobile visual order differs from focus order

**References:** [demo/static/app.css:459](../../demo/static/app.css#L459), [demo/app.py:572](../../demo/app.py#L572); implementer acknowledges this limitation.

When a job runs below 1100 px, CSS moves the result/status column ahead of the form, but keyboard order still follows the original DOM. This is source-verified; it was not independently exercised with assistive technology in this round.

**Fix:** as part of the simplified layout, use a coherent DOM/visual order with active progress and Cancel near the primary task. Avoid relying solely on CSS `order` to rearrange interactive regions. Verify keyboard Start/Cancel and focus visibility at desktop/narrow widths.

No Critical execution or credential bypass was established. These findings do not change existing compiler, verifier or spend-policy approval.

## 5. Why there is no prompt box, and the next custom-input slice

**Verified current behavior:** [demo/jobs.py:40](../../demo/jobs.py#L40) pins `TASK_ID = "adder4"`; [demo/jobs.py:81](../../demo/jobs.py#L81) creates the fixed `verify_isolated` configuration. The live POST handler calls `start_live()` without a specification argument. Task information is rendered read-only. Changing only HTML cannot make that backend support arbitrary specifications.

**Scope disposition:** absence of a free-form prompt is not a regression against the earlier redesign assignment, which prohibited arbitrary task submission. The user's new message requests a broader interaction. The following is a **recommended next implementation plan**, not an already adopted contract or implemented feature:

1. **Define the custom-specification contract first.** Bounded UTF-8 description; clear top/port/interface policy (user-declared or explicitly model-inferred); stored public specification/version/hash; provider-visible request derived from that same input. Do not reuse `--task adder4` while claiming the user's different circuit was requested.
2. **Implement custom generation-only through the shared service.** Reuse provider adaptation, deadline/token/spend limits, safe extraction, evidence storage and server-side credentials. Start a distinct, explicitly labelled custom run with a real input path. Show **Generated — not verified**; do not give PASS merely because a module was returned or compiled. Preserve the fixed, qualified example flow for actual checker-backed verification/repair.
3. **Build the minimal functional page around that path.** A visible labelled description field, one Generate action and code/result area; small Examples/History links; advanced details collapsed. Until the custom path exists, label the existing action honestly as running the fixed `adder4` example. Do not ship a decorative textbox whose contents are ignored.
4. **Retain execution policy.** Generating/storing custom text does not authorize host compilation/simulation. Verification of another design requires a suitable qualified trusted checker and declared interface. Model-written testbenches are not independent proof; never run custom designs through the adder4 checker and generalize its result. Any compiler/simulator launch remains under the adopted qualified isolation gate, with no fallback.
5. **Test before real spend.** Two different input descriptions must reach different corresponding saved/provider-visible requests; empty/oversized/invalid inputs rejected; UTF-8 and hostile HTML safely preserved/escaped; limits, confirmation, token/nonce, one-job behavior, cancellation, immutable artifacts and genuine not-verified status maintained. No paid test or additional provider dependency is authorized by this review.

Claim exact files and review the contract before implementing new request/storage semantics; do not silently extend the approved records or task registry. Keep modules interchangeable and avoid a frontend framework for this small local tool.

## 6. Prior issues and acceptance for re-review

| Previous issue / gate | Status |
| --- | --- |
| Live-run R2 N1/N2/N3 (exact spending, current status, immutable sharing) | **Fixed; prior closures retained.** `demo/views.py` and original artifacts are unchanged; no backend/accounting regression established. |
| LD-AC11 one actual generation + qualified isolated verification | **Prior approval retained.** This UI review does not repeat or expand that model-evidence review. |
| Earlier CSRF/nonce/cancellation and escape controls | **Prior closures retained in tested scope.** Handler/job code unchanged; focused regressions pass. |
| Actual live-repair claim, full L6 closeout, physical FPGA G1/AC13–AC14/full M3 | **Unresolved/not granted here.** No new such evidence supplied by this redesign. |

**Re-review acceptance:**

- I1 fixed with a bounded/linear rendering approach and a regression for a truncated long valid comment; exact text, escaping and download behavior preserved.
- I2 revised to the user's minimal, task-first direction: no always-open documentation dashboard; primary task/action is discoverable on desktop and narrow viewports, with relevant cost/confirmation/status still clear.
- N1 keyboard and visual order checked during that revision; no hidden or offscreen active Cancel control.
- Tests focus on behavioral/security invariants rather than forcing long explanations to stay visible. Presentation-specific assertions may evolve when the layout changes; security and trust assertions must not be weakened.
- A functional custom-input feature is either implemented under its explicitly reviewed contract, or the revision clearly remains a fixed-task example while the separately identified custom-input slice is pending. No false claim that a missing textbox was the only required change.
- Fresh handoff includes scoped diffs, tests, rendering/keyboard evidence, limitations and released ownership. New real API calls require their own explicit assignment.

**Review changes:** this new report, review-index current redesign status/new review row and roadmap current-next-work/ownership entry only. Application/tests, screenshot assets, originals and current real ledger, personal instructions, trusted fixtures, historical reports/handoffs and Git refs preserved. No paid request, generated-RTL execution, install, image build/pull, commit, push or tag change.

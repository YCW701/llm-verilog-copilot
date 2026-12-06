# M3 Live Demo L7 — C2a/C2b Native Walkthrough Review R4

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2a/C2b, fake-child native-browser walkthrough  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested offline UI scope**  
**Previous review:** [C2b R3](M3L7_C2B_DISPLAY_REVIEW_R3.md)  
**Open obligation addressed:** M3L7-C2A-R2-N1, carried forward from [C2a R2](M3L7_C2A_INPUT_REVIEW_R2.md)  
**Implementation handoff:** [C2b handoff R3](M3L7_C2B_DISPLAY_HANDOFF_R3.md)

## 1. Conclusion

The requested core native-browser checks are now independently executed. **M3L7-C2A-R2-N1 is fixed/closed for the listed input, result, interaction and download checks**, subject to the browser-tooling qualification below. A legal mixed-Unicode paste reached both stored runs byte-for-byte; the over-limit paste was refused; generated and interface-rejected outcomes displayed correctly. Code copy/paste, candidate download, summary download and Recorded labels worked.

No new Critical or Important code finding was established. There was an **intermittent blank-page/capture limitation during this native session**, documented rather than dismissed or attributed to application code without evidence. Fresh Guest windows allowed the remaining checks to finish. A clean manual rehearsal on the actual demo browser is recommended before an audience or any separately authorized paid demonstration. No application fix is requested without a reproducible cause.

This is offline UI evidence using a fake child/provider. It establishes no actual custom-model result, live repair, FPGA result, full M3 completion or authorization to spend.

## 2. Isolation and exact execution

Read `serve.py`, its `fake-python` wrapper and `fakechild.py` before starting anything. The server sets only a dummy key to expose the custom form and configures `JobManager.python` to the fake wrapper. The child explicitly replaces `cli._live_provider` with the existing test suite's `FakeProvider(text=COUNTER)` before invoking the real CLI. The real API key was removed from the starting environment. The fake child does not create an Anthropic client. No real provider request, paid inference or RTL compilation/simulation occurred.

Copied the inspected rehearsal launcher/wrapper/child into a fresh scratch directory, avoiding the implementer's earlier runs. The copied wrapper still points to the same inspected original fake child; its target was not changed.

```sh
S=/private/tmp/capstone-c2b-browser-r4-b61yep3n
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/serve.py" "$S" 8799
```

Visited `http://127.0.0.1:8799/?mode=custom` through **native Google Chrome Guest windows**, using CUA accessibility actions, native paste/key input and screenshots. Browser-host/DOM automation was unavailable; it was not substituted for native interaction. Existing personal Chrome profiles were not selected or modified.

Used the exact requested strings via native paste:

- Legal: `"a" * 1334 + "😀" * 666`: **2000 Unicode characters / 3998 UTF-8 bytes / 2666 UTF-16 code units**.
- Over-limit: `"a" * 1334 + "😀" * 667`: **2001 Unicode characters / 4002 UTF-8 bytes**. This exceeds both server limits, so two field messages are appropriate.

Ports were `input clk`, `input rst`, `input en`, `output [3:0] q`; clock `clk`, reset `rst`. Module names were `counter4` for generated and `counter8` for interface rejection. After successful submission the form intentionally clears; fields were re-entered for the second run. The mixed description and interface were identical between runs apart from the module name.

The UI's paid-run confirmation was ticked only against this inspected fake server. Its scratch ledger records synthetic usage/settlement (US$0.000728 per fake run); these values are **not actual API spending** and must not be presented as model pricing or live results.

## 3. Native observations, separate from storage checks

| Walkthrough item | Independently observed native result |
| --- | --- |
| Open custom form | Description/module/ports/clock/reset inputs, confirmation and Generate button appeared. |
| Over-limit paste and submission | Page returned “The form has problems, so nothing was started,” with Description messages for more than 2000 characters and more than 4000 UTF-8 bytes. Other fields retained their values; confirmation reset. Server log records POST 422. No job/result appeared. |
| Replace with legal mixed-Unicode text and submit | Native select-all/paste replaced the description. POST started one job; the running form disabled further submission. Last job showed **exit status 3**, **GENERATED — NOT VERIFIED**, description, declared ports and `counter4` code with the explicit not-compiled/simulated/checked note. |
| Keyboard/focus | Tab navigation visibly focused Skip to content, brand link and all four mode links. Native Tab/Shift-Tab also reached Description, Module name, Ports, Clock, Reset, confirmation checkbox and Generate button with visible blue focus outlines. The code container also showed a focus ring. This is a scoped walkthrough, not a complete accessibility certification. |
| Copy code | Clicking Copy code displayed “Copied.” Native Cmd+V into the local Description textarea pasted the complete `counter4` module, including line breaks and without displayed line numbers. This temporary text was replaced before submitting the second run. |
| Candidate download | Clicking Download candidate.v opened the native Save panel. Saved into scratch; Chrome reported **202 B — Done**. Subsequent file check proved exact equality to stored `candidate.v`. |
| Reject mismatched module | Submitting `counter8` with the same description/interface gave **exit status 1**, **NO USABLE CANDIDATE** and “The module does not match your declared name or ports.” Attempt details exposed **Rejected output (not usable)** and its candidate download link. |
| Recorded tab | Both run entries were present with **Custom · Live Claude** and their corresponding generated/unusable labels. Neither entry was assigned a PASS/FAIL/UNKNOWN badge. Generic explanatory text elsewhere may mention verdict names; Run details intentionally identifies the stored admission-check outcome separately. |
| Public summary download | Opened Run details and clicked Download public summary (JSON) for the rejected run; saved it through the native Save panel into scratch. File content matched the inspector-derived public summary. |
| Stop server | Ctrl-C returned **`stopped.`**, process exit **0**. |

Native screenshot/accessibility observations are in this review's tool transcript. They were not exported as permanent image files, and implementer headless screenshots are not being relabeled as independent native evidence.

### Native tooling qualification / unresolved risk

During some navigations Chrome showed an empty content area/accessibility tree even though the local server continued returning HTTP 200 with the expected HTML. A fresh Guest window loaded the same route and allowed checks to continue. An attempted scroll/capture returned ScreenCaptureKit **-3812**, and final Guest-window-close verification returned CUA **`timeoutReached`**. Guest cleanup was attempted, but final closure of every Guest window could not be confirmed; server shutdown was independently confirmed.

**Verified:** those observations and tool errors happened. **Not established:** whether blank rendering came from CUA/window selection, Chrome rendering or the application. There is insufficient evidence to classify an application defect or prescribe a code change. The successful checks above stand, but this was not a clean uninterrupted browser rehearsal. Before the real demonstration, manually repeat navigation and the two outcome paths on the actual browser. If blank rendering reproduces without CUA, record browser/version, route, server log and console details and investigate under its own file claim. Do not weaken validation or execution gates to work around it.

The earlier requested native input/result checks are therefore closed; uninterrupted demo-host browser reliability remains a **non-blocking qualification follow-up**, not a claimed pass across all browser environments.

## 4. Independently executed stored-evidence checks

After the browser actions, ran a scratch-only assertion script against the actual files produced by those actions:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/verify_walkthrough.py" > "$S/storage-verification.json"
```

**Result: exit 0, both runs pass the assertions.**

| Native-created run | Inspection | Description | Stored admission outcome | UI headline |
| --- | --- | --- | --- | --- |
| `custom-20261205-090201-9f0cd5` / `counter4` | Complete, no problems | 2000 characters / 3998 bytes, exact | `unknown / generation_only` | GENERATED — NOT VERIFIED |
| `custom-20261205-090438-7e1de8` / `counter8` | Complete, no problems | 2000 characters / 3998 bytes, exact | `fail / interface_mismatch` | NO USABLE CANDIDATE |

For each run, `public_task.json`, the inspected view and public summary preserve the exact expected description; both `browser-work/*/custom_spec.json` inputs also preserve it. Description UTF-8 SHA-256:

```text
2ea041f2909ad2ee6ebe65148dccb4732601e644a9d83070395a777d48ae5e34
```

The native-downloaded candidate is byte-identical to the stored candidate (**202 bytes**). The native-downloaded rejected-run summary equals `demo.views.summary(load_view(...))`, including its admission-check caveat. Exactly two jobs/runs exist: the initial over-limit submission created no extra job. No repair-attempt, feedback or verification artifact is present in either run.

**Reviewer harness correction:** the first script execution incorrectly compared the summary's machine headline key with its rendered display label. It stopped on that assertion. The schema uses `generated` / `unusable`; after correcting those two scratch assertions, all checks passed. No application/test file was changed, and that harness error is not reported as a product defect.

No pytest suite was repeated during this browser-only round; application/test hashes remain unchanged from R3. The latest independent relevant regression evidence remains **15 permanent cases + 10 independent probes passed** in [R3](M3L7_C2B_DISPLAY_REVIEW_R3.md); the latest independently executed full suite remains **2771 passed** in R2. Claude's current **2774** full-suite count remains implementer-reported. No paid custom inference, live repair or physical FPGA check was run.

## 5. Prior issue tracking and next acceptance

| Issue / obligation | Status | Evidence / action |
| --- | --- | --- |
| **M3L7-C2A-R2-N1**, native paste/input/result walkthrough | **Fixed / scoped closure** | The original required native actions and independent stored-file checks now executed above. Browser reliability qualification is explicitly retained. |
| **M3L7-C2B-R2-N1**, misleading send claim before dispatch | **Fixed; closure retained** | App unchanged from R3; no new provider-failure test run this round. R3 independently verified both original probes and new adapter regressions. |
| **M3L7-C2B-R1-N1**, zero-inference false output | **Fixed; closure retained** | Source/tests unchanged from R3 and its passing original probes; not relabeled as newly tested here. |
| Native browser reliability / cleanup qualification | **Unresolved, non-blocking; root cause unverified** | Repeat a clean manual navigation rehearsal before audience/paid demo; investigate only if reproducible. Server is stopped; Guest-window closure could not be fully confirmed. |
| Actual custom C3 output / actual live repair / FPGA acceptance | **Separate / not demonstrated** | Fake provider results do not satisfy these obligations. Preserve separate budgeted authorization and hardware acceptance. |

No application implementation assignment follows from this review. The next bounded action is a clean manual demo-host browser rehearsal; if it reproduces a defect, save a concrete reproduction and unique handoff for independent review. Optional actual custom C3 testing requires its own explicit budgeted assignment. Keep custom mode generation-only and retain the execution/security boundaries.

**Review-only changed files:** this new report, `docs/reviews/README.md`, and required `docs/ROADMAP.md` current-status/ownership entries. Historical reports, application/tests, trusted fixtures, existing root run evidence and Git refs remain unchanged. No install, image build/pull, FPGA work, commit, push or tag change.

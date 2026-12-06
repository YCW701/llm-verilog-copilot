# M3 Live Demo L7 — C2b Custom Display Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2b custom results, recorded entries, downloads and documentation  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested offline C2b software scope**  
**Handoff:** [M3L7_C2B_DISPLAY_HANDOFF_R1.md](M3L7_C2B_DISPLAY_HANDOFF_R1.md)  
**Previous review:** [C2a correction R2](M3L7_C2A_INPUT_REVIEW_R2.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

C2b replaces the interim guard with the contract's generation-only headlines, specification/ports, generated code, labelled rejected output, recorded entries and downloads. It fails closed for incomplete or unsupported stored outcomes, preserves the trusted inspection boundary and does not introduce custom RTL execution. The full suite independently passes **2759 tests, no skips**; the focused demo suite passes **223**.

No Critical or Important defect was established. Two non-blocking items remain:

- **M3L7-C2B-R1-N1 — Minor:** the custom result's source sentence claims “Real Claude Messages API output” even when the run records zero inference calls. Correct the source wording; the headline, recorded counts and no-generation reason are already accurate.
- **M3L7-C2A-R2-N1 — verification follow-up, partially verified and still open:** native Chrome keyboard navigation and an over-limit 422 submission worked, but the full mixed-Unicode native paste/submit and complete final browser walkthrough were not established. Independent HTTP → real CLI/fake provider → storage → page/download tests do pass for generated and rejected cases. Those tests are not a replacement for a native paste test or actual API evidence.

The custom form/result flow is implemented and tested offline, with the limitations above. This approval does not establish actual custom-model output, actual live repair, physical FPGA/full M3 or permission for paid C3. There is no need for another architecture rewrite or framework.

## 2. Source scope, preservation and handoff choices

Read the handoff, contract matrix/display rules, prior findings and ownership entries. Shared project rules/specification/architecture/decisions remain unchanged from the previous independent inventory. Claude released the claim. Reviewer edits are only the report/index/required roadmap entries.

Compared against the C2a R2 snapshot. Changed only `demo/views.py`, `demo/app.py`, CSS, `demo/README.md`, the declared test replacements/additions, contract status line and navigation/ownership documents; added the handoff, no removed file. Independently checked all supplied pre-edit file hashes against that reviewer inventory before diffing. Other source, jobs, JavaScript, CLI, service, inspector, models, fixtures and gates retain their prior hashes.

Verified the test preservation boundaries: everything before the C1c interim block is identical; the entire previous C2a section, including its correction regressions, is preserved verbatim. Only the explicitly claimed interim block is replaced and the C2b section appended. The removed five cases pinned intentionally obsolete “do not display custom” behavior; the registry control remains and now checks `custom is None`. This replacement is appropriate.

Relevant code:

- [views.py:53](../../demo/views.py#L53), strict `(verdict, category, stop, attempt outcome)` matrix; [views.py:296](../../demo/views.py#L296), specification reconstruction after inspection. Complete inspection plus this closed mapping is required before displaying a custom result. Candidate downloads retain fresh inspection, contained regular-file reading and hash checking.
- [app.py:692](../../demo/app.py#L692), custom body: description/ports, explicit unverified result, generated code up front; rejected output only in folded attempt details. Escaped rendering and the existing bounded plain-text code preview are reused.
- [views.py:471](../../demo/views.py#L471), summary keeps stored record fields and adds a custom context block.

**Decisions raised in the handoff:**

| Choice | Assessment |
| --- | --- |
| Per-stage categories remain in collapsed attempt diagnostics | Accept. These describe admission stages; they do not add functional verdict badges. The stored final outcome pair is labelled separately once in run details. |
| Summary retains top-level stored verdict/category with an explicit custom admission-only note | Accept for this compatible evidence export. It is not a benchmark metric or proof of functional failure. The custom block and no-authority note explain the interpretation. Future evaluation must not count custom generation-only admissions as verified benchmark outcomes. |
| Child exit 0 labelled inconsistent while inspected custom evidence remains displayed | Accept. The established UI treats child exit status separately from stored evidence. No exit status is promoted into a pass. |
| Incomplete custom runs retain a generic Live Claude source badge and NO VERDICT | Non-blocking disclosed limitation. They receive no custom success/failure claim or download. This label does not assert the fixed adder4 checker ran. |

Historical reports, original runs and Git refs are preserved; HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. No application/test edits, dependency installation, image build/pull, real key handling, paid/API request, FPGA work or Git publication by review.

## 3. Independently executed validation

Existing environment; `S=/private/tmp/capstone-c2b-review-5xgfdkcb`. API key removed, bytecode/cache writes disabled. Existing local HTTP/process/Docker tests used required permissions. Providers/children are fake or mocked; no real inference occurred.

### Full regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2759 passed, no failures/errors/skips, 307.17 s.** Matches 2745 − 5 obsolete interim cases + 19 new. Existing real worker tests execute reviewed fixtures with mocked providers; they are not new real-model trajectories.

### Focused demo suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" tests/unit/test_demo_app.py
```

**223 passed, no skips, 111.54 s.** Twelve stored service outcomes, strict mapping, changed specification refusal, interrupted evidence, escaping, job panel, recorded entries and download cases pass with the current implementation. The theoretically mapped but unreachable generate-only artifact-budget row is tested through the mapping helper, not misreported as a real CLI trajectory.

### Additional independent probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/probes-final-tmp" --junitxml="$S/probes-final.xml" \
"$S/test_review_probes.py"
```

**6 passed / 2 failed, no skips, 7.26 s.** Both failures reproduce Minor N1 below. Passing cases independently verify:

- rejected output is folded, downloadable and explicitly admission-only in its summary;
- changed bytes, a symlink or a FIFO substituted for `candidate.v` cause incomplete/no generated claim and a refused download;
- a changed valid spec supplied after inspection is refused, including both downloads;
- HTML/Unicode description escaping and exact summary text retention, without starting a job.

An initial eight-case run also had 6 passes/2 failures, but failed earlier at a case-sensitive assertion for a sentence capitalized by the renderer. Corrected that reviewer assertion to compare lowercase text; the final failures reach the actual incorrect source sentence. No product code/test changed. Initial and final logs/XML remain in `probes.*` and `probes-final.*`. A preservation-check script also needed its comment marker updated for the declared interim-block rename; the corrected byte comparisons pass.

### Independent HTTP → real CLI → evidence → display integration

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python "$S/end_to_end.py"
```

**Exit 0, two cases passed**, with real local HTTP/server/job manager and the actual CLI executed in a child. The child wrapper allows only `live-generate` and replaces the provider factory with `FakeProvider(text=COUNTER)` before calling the CLI. A dummy non-credential server value enables the form; no API can be contacted by this wrapper.

| Input | Child/result evidence | Page and downloads |
| --- | --- | --- |
| `counter4`, full 2000-code-point/3998-byte mixed description | Exit 3; complete custom generation-only evidence | GENERATED — NOT VERIFIED; summary description exactly unchanged; candidate 200. |
| `counter8`, description with HTML and `&`; fake reply still names counter4 | Exit 1; complete interface-rejection evidence | NO USABLE CANDIDATE; summary description unchanged; labelled rejected candidate 200. |

Recorded pages read successfully, no verdict badges appeared, and exactly two children were launched. The nonzero estimates in the scratch ledger come solely from fake token counts; actual API calls/spend are zero. Evidence: `end_to_end.log`, `http-e2e/evidence.json`, corresponding scratch runs/work/ledger. Server closed in `finally`.

### Browser/visual evidence and prior N1

Continued the previously applied UI/UX Pro Max workflow with the targeted `status badge meaning --domain ux` search; returned guidance concerned contextual status announcements and submit feedback. Reviewed the implementer's generated/mismatch PNGs: readable custom headline, specification table, code warning and rejected-code folding. Those images are **implementer-produced, fake-data, light-mode evidence**, not independently captured screenshots or model results.

For independent native interaction, created a temporary Chrome Guest window and separate scratch preview with the same fake-provider-only child wrapper. Verified:

- Tab moved from description to module name, through ports, clock/reset, confirmation and submit.
- A pasted 2001-ASCII-character description reached the server and returned the expected 422 error; safe module/ports/clock/reset values were retained. No child was launched.
- Attempted replacement with the full legal mixed-Unicode value did **not establish a successful paste**: the accessibility value still reflected the earlier over-limit text; another submit returned 422. Subsequent blank/incomplete content observations prevented a trustworthy completion check. Do not attribute this to a product defect or claim the mixed value reached storage.

The preview's saved launch record confirms **zero native-browser child launches**. A permitted direct HTTP check returned 200 with a complete body before stopping the server; no server-failure claim is made from the unreliable native UI observations. Closed the review's Guest window and stopped the temporary server (exit 0). No account/profile settings or personal project server changed. No final native Copy/Download, responsive/dark-mode or complete generated/rejected walkthrough is claimed.

Thus **M3L7-C2A-R2-N1 is partially verified, still open**. The independent HTTP integration establishes the full mixed-input/software flow, while native paste/final visual evidence remains separate.

After the full suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**. No worker containers remain. Claude's nine mutation checks were read but not independently rerun; no separate SDK-hidden/no-host-Icarus suite, actual model request or FPGA test was performed here.

## 4. Findings

### M3L7-C2B-R1-N1 — Minor: source sentence claims output on zero-inference outcomes

**Status:** verified, unresolved; non-blocking copy correction.  
**References:** [app.py:151](../../demo/app.py#L151) (`CUSTOM_SOURCE`) and [app.py:727](../../demo/app.py#L727) (`custom_run_body` unconditionally includes its description).

**Reproduction:** create a complete custom run through the real service with a fake token-count failure (`counted=None`) or over-limit count (`counted=20000`). Both record `inference_calls == 0` and are mapped to NO USABLE CANDIDATE with the correct “No generation request was sent” reason. Fetch its run page.

**Actual:** the same result box also says “Real Claude Messages API output for a described circuit.” No inference response exists in either run. The source sentence is therefore inaccurate even though the reason, counts and no-hardware-result interpretation are correct. Tests reproduce this over real local HTTP; no actual API call was made.

**Recommendation:** describe the **provider/request path** neutrally, for example “Claude Messages API path for a described circuit,” or choose source wording from whether inference produced a response. Keep the short “Custom · Live Claude” badge. Add a zero-inference display regression and retain generated/provider-failure controls. A constant-copy correction is sufficient; no storage/schema/metrics change needed.

**Severity rationale:** this is a contradictory sentence, not fabricated stored usage, a false functional verdict, an execution permission or a hidden request. Clear NO USABLE CANDIDATE/no-generation messaging already appears beside it. It does not block the tested C2b integration, but should be corrected before relying on the page's source copy in the professor demonstration.

No Critical or Important finding was established. The prior browser follow-up is tracked separately below rather than recast as a verified application bug.

## 5. Previous issue tracking and next actions

| Issue / obligation | Status | Evidence / next action |
| --- | --- | --- |
| M3L7-C2A-R1-I1 malformed percent and I2 client Unicode ceiling | **Fixed; closure retained** | Their corrected source hunks and permanent tests remain; full suite passes. Independent complete mixed-input HTTP/CLI integration also passes. |
| M3L7-C2A-R2-N1 native browser walkthrough | **Partially verified, unresolved** | Native keyboard/basic over-limit rejection worked; full Unicode paste/final interaction remains unestablished. Complete with fake children using usable browser tooling, explicitly recording what ran. |
| C1c temporary guard | **Replaced as assigned** | Closed custom outcome mapping and complete-inspection checks replace the guard; obsolete tests changed only within the authorized block. |
| C2b result/code/recorded/download contract | **Implemented and tested offline** | Full/demo suites and independent two-case actual-CLI/fake-provider integration pass. Minor source sentence N1 remains. |
| Actual custom-model paid rehearsal C3 | **Not executed; separately authorized scope** | Every custom result here is fake-provider evidence. No paid call is authorized by this review. |
| Actual live repair and FPGA/full M3 | **Separate, still incomplete evidence** | No new actual repair or board result was produced. |

**Recommended next bounded work:** correct Minor M3L7-C2B-R1-N1 under its own claim, and finish the existing fake-child browser follow-up. Preserve the field/transport/privacy guards and generation-only boundaries. Save a new handoff with executed checks and released ownership; independently verify the copy change without repeating unrelated architecture work. A later actual custom C3 test requires an explicit budgeted assignment and must be labelled as real model evidence only after it ran.

For follow-up acceptance, both zero-inference probes should pass, generated/rejected pages and exports must remain correct, and the browser evidence must distinguish native actions from HTTP tests/headless implementer screenshots. Do not alter trusted RTL/checkers, gate policy or budgets for these UI follow-ups. Technical approval does not replace team adoption or establish full M3 completion.

Reviewer documentation only: this report, `docs/reviews/README.md` and required `docs/ROADMAP.md` status/ownership entries. No application/test edits or Git publication.

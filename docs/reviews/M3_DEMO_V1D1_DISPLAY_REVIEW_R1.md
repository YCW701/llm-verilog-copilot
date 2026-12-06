# M3 Demo v1 — V1-D1 Independent Display Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-D1 v2 result display and named History  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED**  
**Handoff:** [V1-D1 handoff R1](M3_DEMO_V1D1_DISPLAY_HANDOFF_R1.md)  
**Previous review:** [V1-C2 R1](M3_DEMO_V1C2_WIRING_REVIEW_R1.md)  
**Contract:** [demo_v1 §5.3, §8.5 and §9](../contracts/demo_v1/README.md)

## 1. Verdict and priority

The evidence/display boundaries are sound in the executed checks, and the submitted **3,097 tests pass**. However, a valid long name causes substantial horizontal overflow on the new result page. This **Important I1** needs a small layout correction before D1 approval. A separate **Minor N1** leaves same-name/same-outcome History rows indistinguishable within one minute.

The independent edge probes produce **2 failures / 6 passes**. A scratch-only wrapping control removes I1 without changing application files. No backend, execution-policy or false-PASS defect was established. This does not call for a redesign or framework change.

**Next:** Claude should make a bounded D1 correction and hand it back for re-review. Address N1 in the same small batch if practical, or explicitly carry it to D2 before final UI acceptance. V1-D2's tabs/Describe/progress/routes and V1-E's native rehearsal remain separate; they are not implemented or approved by this handoff.

## 2. Actual scope and preservation

Read the shared project contract, current ownership, demo-v1 plan/contract, C2 findings and latest handoff. Claude released its claim. Compared against the independent C2 inventory and hash-verified the applicable pre-edit source/test/demo/contract copies before diffing.

Actual implementation differences are confined to `demo/views.py`, `demo/app.py` and the small CSS change. Existing test differences are the declared History assertions and C2 doc/display-gap assertions, plus the new 32-case display module. Contract/status/review coordination documentation changed as declared. All `src/`, jobs, existing JavaScript, trusted fixtures and contract examples retain their C2 hashes.

Positive findings:

- v2 label/spec is revalidated and rebound to the inspected task/public task; unbound records claim nothing.
- Displayed model-selected ports come from a fresh reading of hash-verified candidate bytes and require both stored and page-side OK. The stored diagnostic is not used as a fallback port table.
- Custom results retain the generated/not-verified meaning and no verdict badge. Declared/model-selected wording remains distinct; no-code and unreadable-interface cases are separated.
- History inspects only the bounded newest window, uses validated partial labels and fixed registry names, and leaves older rows unopened. Time text is parsed, converted to UTC or safely replaced; raw hostile text is not echoed.
- Labels are escaped in headings, breadcrumbs, titles and History. Exit codes are attributed only to this server's matching latest finished command.
- Old v1 rendering/summary keys and source trust boundaries are preserved.

Reviewer edits are restricted to this new report, index and required roadmap coordination/current-next-work text. No application/test/contract fix was made. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; original run evidence, real ledger, historical reviews and Git refs are preserved.

## 3. Executed validation

Existing virtual environment and installed Chrome; no dependencies installed. API key removed from validation commands. Scratch generation uses fake providers; page requests use loopback/fake-child fixtures and start no job. Full regression also exercises existing real host Icarus and the approved real Docker worker on reviewed fixtures. No paid API call, image build/pull, original-run rewrite, ledger reset, FPGA work or Git publication.

```sh
S=/private/tmp/capstone-demo-v1d1-review-jwvfm98b
```

### Full regression

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests > "$S/full.log" 2>&1
```

**3,097 passed, zero failures/errors/skips, exit 0, 415.91 seconds.** Matches the reported total. This includes the new 32-case display module and the existing real-worker integrations. Localhost/process/runtime access was enabled for those existing integrations.

### Changed display/guard modules without host Icarus

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-no-icarus-tmp" --junitxml="$S/focused-no-icarus.xml" \
tests/unit/test_demo_v1_display.py tests/unit/test_custom_v2_runs.py \
> "$S/focused-no-icarus.log" 2>&1
```

**108 passed, zero skips, exit 0, 28.27 seconds.** This focused check is not a second full-suite matrix. Claude's separate 587-case focused selection and 12 mutation controls were inspected as handoff claims, not independently rerun.

### Independent HTTP and layout probes

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=.:tests/unit PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-corrected-tmp" --junitxml="$S/probes-corrected.xml" \
"$S/test_reviewer_display.py" > "$S/probes-corrected.log" 2>&1
```

**2 failed / 6 passed, exit 1, 7.54 seconds.** Failures are I1 and N1 below. Passing controls cover three label cases (markup, 80 unbroken characters, non-ASCII), generated-not-verified/no-verdict behavior, validated incomplete-label rejection, independent page-side port-reading refusal and the corrected Docker-launch test guard. HTTP reads start no job.

The initial probe run was 3 failed / 5 passed: one reviewer assertion incorrectly compared an unescaped apostrophe against escaped HTML. Correcting that expectation closes the false alarm; the two product findings remain. Logs for both runs are retained. The initial standalone layout preparation also needed `PYTHONPATH=.` to import `demo`; that harness setup error was corrected before rendering and is not an application failure.

### Headless layout reproduction and control

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/prepare_layout.py"
```

This writes a real inspected v2 result with label `A` repeated 80 times using a fake provider, renders it through `A.run_page`, and saves the resulting HTML. For the layout snapshot only, the existing CSS is embedded and a measurement script added; application files are untouched. A control snapshot adds only:

```css
#run-view-h, .crumbs [aria-current="page"], .spec .small code {
  overflow-wrap: anywhere;
}
```

Installed headless Chrome was run on both local snapshots with fresh scratch profiles, these common flags, and the source/control paths respectively:

```sh
env -u ANTHROPIC_API_KEY \
'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
--headless --no-first-run --no-default-browser-check --disable-extensions \
--disable-background-networking --disable-component-update --disable-gpu \
--user-data-dir="$S/chrome-source-500-profile" --window-size=500,844 \
--force-device-scale-factor=1 --virtual-time-budget=1000 \
--screenshot="$S/source-500.png" --dump-dom "file://$S/layout-probe.html" \
> "$S/source-500-dom.html" 2> "$S/source-500.log"
```

The control uses `chrome-control-500-profile`, `control-500.png`, `layout-control.html`, `control-500-dom.html` and `control-500.log`, with all other flags identical. Both exit 0. Measurements are saved in `layout-measurements.json`; both screenshots were visually inspected:

| Measured CSS pixels | Current stylesheet | Scratch wrapping control |
| --- | --- | --- |
| Actual viewport | 500 | 500 |
| Document width | **1,183** | **500** |
| Heading client width | 434 | 434 |
| Heading scroll width | **1,150** | **434** |

An earlier 390-wide screenshot request yielded a measured 500-pixel Chrome viewport. The final source/control captures explicitly request 500; this review does **not** claim a true 390-pixel layout measurement. These are automated headless snapshots, not a native keyboard/copy/download rehearsal or an actual online generation demonstration.

UI/UX Pro Max was applied to this existing HTML/CSS review. Its targeted searches did not find verified duplicate-name/link-purpose guidance; that finding relies on project requirements and direct HTTP evidence. The returned text-reflow guidance applies to I1. No new design system, package or framework was introduced, and no formal accessibility-conformance claim is made.

## 4. Findings

### M3-V1D1-R1-I1 — Valid long names overflow the result page (Important; blocks D1 approval)

**Files:** [result heading/breadcrumb](../../demo/app.py:977), [heading CSS](../../demo/static/app.css:78), [breadcrumb CSS](../../demo/static/app.css:348).

**Verified reproduction:** create a valid model-selected v2 specification whose label is `"A" * 80`, store a fake-provider generated run, and open `/runs/<name>`. The label is accepted by the contract and is correctly escaped. However, the new heading and current breadcrumb lack long-token wrapping. At a measured 500-pixel viewport, the document expands to 1,183 pixels and the heading text spans 1,150 pixels inside a 434-pixel box. Screenshot `source-500.png` shows the name running off the page. This is not an XSS finding or a backend failure.

**Consequence:** accepted names can cause horizontal scrolling/clipping and make the result page unsuitable at narrow widths. The current tests only assert that the long label is present/escaped; they do not measure its layout.

**Recommended fix:** allow long dynamic names to wrap in the result heading, breadcrumb and relevant inline identifiers. Keep full text available; do not mask overflow by clipping the page or hiding text. The localized scratch rule above is a successful control, not an application edit or a mandate to use exactly those selectors. Preserve code-block scrolling and Copy/Download behavior.

**Re-review acceptance:** a fresh capture with the same valid name and actual 500-pixel viewport shows no document overflow attributable to it, and the heading fits/wraps within its box. Include long unbroken names in the later true-phone-width/native rehearsal. Use the installed browser or existing test tools; no new browser framework is required for this fix.

### M3-V1D1-R1-N1 — Same-minute attempts can have identical visible History rows (Minor)

**Files:** [history_time](../../demo/views.py:434), [History rendering](../../demo/app.py:605), [repeated-label tests](../../tests/unit/test_demo_v1_display.py:340).

**Verified reproduction:** two actual fake-provider runs have label `Counter`, the same generated-not-verified outcome, and different `finished_at` values `2026-12-05T12:30:01+00:00` and `2026-12-05T12:30:40+00:00`. The History HTTP response gives both **exactly the same row content** after the differing link target: `Counter`, `Dec 5, 2026 12:30 UTC`, identical source/outcome badges. The implementation truncates display precision to minutes. The handoff §8 acknowledges this limitation; it has not been adopted as a change to the requirement that repeats are told apart by time/outcome.

**Consequence:** quick reruns are difficult to identify without opening folded technical IDs, contrary to the purpose of replacing opaque IDs with useful names. Ordering helps identify the newest item, but does not provide the missing visible time distinction. This is not a formal screen-reader-conformance finding.

**Recommendation:** show seconds or another compact human-readable disambiguator. If visible name/time/outcome can still collide, a small attempt ordinal is an option; a database, renamed folders or exposed opaque IDs are unnecessary. Extend the existing repeated-label test to cover different seconds within the same minute and one outcome, rather than only different minutes or different outcomes.

**Acceptance:** the two reproduced rows become visibly distinguishable while IDs remain technical/link-target data. Prefer fixing this in the small D1 correction; an explicit D2 disposition is acceptable because it is non-blocking by itself.

## 5. Previously identified issues and retained guarantees

| Prior issue | Status | Evidence / disposition |
| --- | --- | --- |
| **M3-V1C2-R1-N1**, overstated shared guard | **Fixed** | C2 module docstring now states the actual guard limits. The new display module adds an explicit Docker/host-tool veto and tests it; the independent fake-Docker probe raises `Blocked` before launch. |
| **M3-V1A-R1-N1**, observed-interface binding | **Fixed; retained** | All `src/` bytes unchanged; complete v2 records pass the same inspector, and the view additionally re-reads candidate bytes before displaying ports. |
| **M3-V1A-R1-N2**, Browser Back/every-POST-redirect wording | **Deferred / open for D2/E** | No new routes/form/job navigation in D1. Back is deliberately “Back to workspace” until Describe exists. |
| Native History/result-link focus follow-up | **Deferred / open for E** | Headless layout snapshots are new automated evidence, not completion of native interaction checks. |
| Software-closeout R1 N1/N2 wording | **Deferred / open for E** | Not changed by the display slice. |
| Earlier History warning/notice findings | **Fixed; retained** | Existing full demo regression passes; no change to job completion warning policy. |

The result/History trust and escaping checks pass. No new generation, simulation, repair, budget reset or execution authority was introduced by this display slice. The original backend approvals remain scoped and intact; D1's display approval is withheld for I1.

## 6. Preservation, limitations and next handoff

Independent read-only checks re-inspect all nine historical US$25 live runs complete with zero problems. All 362 original run files and the real ledger retain their hashes; Git refs are unchanged. A read-only labeled-worker query returned no containers, exit 0. Final report file/line-link and scoped whitespace checks pass. Old reports were not overwritten.

No real custom API run, native keyboard/screen-reader/copy/download walkthrough or full no-host-Icarus matrix was performed. The headless probe embeds the repository stylesheet into a local snapshot, so it is layout evidence rather than proof of live-server CSP/JavaScript behavior. HTTP tests separately exercise real routes and display binding.

**Claude's next bounded task:**

1. Claim the exact CSS/page/test files needed for I1 and, preferably, the time-format/test files for N1. Make the small fixes without redesigning the application or changing backend/trusted assets.
2. Add the same-minute/same-outcome History case. Reproduce long-name layout with fresh captures; retain escaping, no-verdict, bounded reads and the fixed guard.
3. Save a uniquely named correction handoff with issue-by-issue evidence, exact changed files, tests and released ownership. Codex re-reviews D1 before approval.
4. Then continue V1-D2's tabs, Name + Description/Advanced, progress/result navigation and form-size checks; E completes the native rehearsal and documentation. No paid API call or publication is authorized by this review.

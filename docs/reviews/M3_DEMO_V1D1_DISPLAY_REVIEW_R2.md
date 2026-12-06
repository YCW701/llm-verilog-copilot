# M3 Demo v1 — V1-D1 Independent Correction Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-D1 display corrections  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — corrected D1 scope**  
**Handoff:** [correction handoff R2](M3_DEMO_V1D1_DISPLAY_HANDOFF_R2.md)  
**Previous review:** [display review R1](M3_DEMO_V1D1_DISPLAY_REVIEW_R1.md)  
**Contract:** [demo_v1](../contracts/demo_v1/README.md)

## 1. Conclusion

**M3-V1D1-R1-I1 and the original M3-V1D1-R1-N1 reproduction are independently verified fixed.** The valid 80-character name wraps instead of widening the result page, and different finishing seconds within one minute now distinguish otherwise identical History rows. All eight original reviewer probes pass, with their assertions unchanged.

No new blocking or non-blocking implementation defect was established. The qualified verdict retains known limits: identical names/outcomes within the same second can still collide visibly, and true phone-width/native interaction checks remain for E. Seconds solve the reviewed case; they are not a unique run identifier.

**Claude may proceed to V1-D2** under a new exact-file claim: three tabs, Describe form, progress/result navigation, routes/legacy URLs, form-body bounds and V1A-N2. D1 approval does not mean those features, real custom API evidence, full M3 or FPGA acceptance are complete.

## 2. Inspected correction and preservation

Read R1's findings/acceptance, R2 handoff, current shared contract and released ownership. Verified the pre-edit source/test/demo copies against the independent R1 inventory before diffing. The actual implementation change is small:

- [CSS](../../demo/static/app.css:350): `overflow-wrap: anywhere` for the result heading, breadcrumbs, relevant inline identifiers and generated-module heading; the flex heading can shrink with `min-width: 0`. Nothing clips/hides long names. Code blocks/port tables retain their own scrolling and copy/download code is unchanged.
- [history_time](../../demo/views.py:434): display format adds seconds. AST comparison finds no other existing function/class changed in `views.py`.
- The display module adds two cases and updates its expected time strings. Existing assertion changes reflect the extra precision, not removed checks. All other tests, `demo/app.py`, jobs, JavaScript, `src/`, trusted fixtures, example files and contract retain their R1 hashes.

The wrapping also applies to long legacy breadcrumbs/module identifiers, as declared in the handoff. This is a reasonable local correction rather than a separate architecture change.

Reviewed SHA-256:

| File | SHA-256 |
| --- | --- |
| `demo/static/app.css` | `2f364fd21d290b9c1027f28f90a2ba152761da52b1631125c13c904d399e3297` |
| `demo/views.py` | `380d3e023274fd8219be598aaf825c386cfe4a02c1c0ecf5f1841b561c5d23a6` |

Reviewer changes are only this new report, index and required roadmap coordination/current-next-work text. Previous reports are immutable. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; refs, original run files and real ledger are preserved.

## 3. Independently executed evidence

Existing environment and installed Chrome; no dependencies installed. API key removed. Fake providers/children, loopback HTTP and local headless snapshots only; no paid call, worker-image build/pull, FPGA action or Git publication. No application code was changed for review.

```sh
S=/private/tmp/capstone-demo-v1d1-r2-review-83nkoadb
```

### Focused display/demo regression without host Icarus

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py \
tests/unit/test_custom_v2_runs.py > "$S/focused.log" 2>&1
```

**373 passed, zero failures/errors/skips, exit 0, 181.38 seconds.** Covers the two new cases, updated timestamps, escaping, port display, History-window bounds, unchanged demo routes/warnings and the retained launch guard.

This review did **not** rerun the full backend/container suite for this CSS/time-format-only patch. Claude reports **3,099 full-suite passes**; that is an attributed handoff result, not an independently executed result here. R1 independently ran 3,097 full tests before these two cases; backend bytes are unchanged. Focused coverage plus the original probes and fresh layout measurements provide this correction's approval evidence.

### Original reviewer probes

Copied the R1 scratch probes with only scratch artifact paths updated; assertions and input cases remain unchanged. Generated a fresh page and captured its current layout before running:

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=.:tests/unit PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/original-probes-tmp" --junitxml="$S/original-probes.xml" \
"$S/test_reviewer_display.py" > "$S/original-probes.log" 2>&1
```

**8 passed, zero skips, exit 0, 7.22 seconds**, compared with R1's corrected harness result of two product failures/six passes. This independently closes both exact reproductions and retains positive controls for markup/non-ASCII escaping, generated-not-verified display, bound incomplete labels, page-side interface refusal and Docker-launch veto.

### Fresh layout and old-style control

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/prepare_layout.py"
```

The script creates a new fake-provider run with label `A` repeated 80 times and renders the actual page into a local snapshot with repository CSS embedded. Measurement JavaScript is added only to that scratch snapshot. A second snapshot substitutes the hash-verified R1 stylesheet, leaving the markup/data identical. No source file is swapped or patched.

Installed headless Chrome ran both local files with fresh scratch profiles, no account/key, a requested **500×844** window and scale factor 1:

```sh
env -u ANTHROPIC_API_KEY \
'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
--headless --no-first-run --no-default-browser-check --disable-extensions \
--disable-background-networking --disable-component-update --disable-gpu \
--user-data-dir="$S/chrome-corrected-profile" --window-size=500,844 \
--force-device-scale-factor=1 --virtual-time-budget=1000 \
--screenshot="$S/corrected-500.png" --dump-dom "file://$S/layout-probe.html" \
> "$S/chrome-dom.html" 2> "$S/corrected.log"
```

The old-style invocation uses `chrome-old-css-profile`, `old-css-500.png`, `layout-old-css.html`, `old-css-dom.html` and `old-css.log`, with all other flags identical. Both exit 0. Current screenshot was visually inspected; DOM measurements are retained in `layout-measurements.json`:

| CSS pixels | Corrected stylesheet | Exact R1 stylesheet control |
| --- | --- | --- |
| Actual viewport | 500 | 500 |
| Document width | **500** | **1,183** |
| Heading client width | 434 | 434 |
| Heading scroll width | **434** | **1,150** |

The current heading/breadcrumb wrap, and the old style reproduces the original overflow. No global clipping rule masks the result. This independently tests R1's exact case; Claude's additional page measurements were not rerun. A true 390-pixel viewport and native keyboard/copy/download checks remain unexecuted here.

### Timestamp control and saved evidence

```sh
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/history_control.py"
env -u ANTHROPIC_API_KEY PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
```

Both exit 0. The history control loads the hash-verified R1 `views.py` under a separate module name: `12:30:01` and `12:30:40` both formerly showed `12:30 UTC`; the current function shows distinct seconds. The original HTTP probe also verifies actual stored-run rows, not just this formatting helper.

All **nine historical US$25 live runs independently inspect complete with zero problems**, and the real ledger hash matches the baseline. Final preservation checks confirm all 362 original run files, ledger, refs and reviewer-read source/tests unchanged by review. Report file/line links and scoped whitespace checks pass. No Docker worker was needed for this focused correction; no full-runtime cleanup claim is inferred from that absence.

## 4. Issue tracking

| Issue | Independent disposition | Evidence / remaining scope |
| --- | --- | --- |
| **M3-V1D1-R1-I1**, long-name overflow | **Fixed** | Fresh current page fits actual 500-pixel viewport; heading wraps within its box. Old stylesheet independently reproduces 1,183-pixel overflow. Original failed layout probe now passes. |
| **M3-V1D1-R1-N1**, same-minute duplicate rows | **Fixed for the reviewed different-seconds case** | Original actual-run/HTTP probe passes and exact old formatter reproduces the collision. Seconds remain visible rather than opaque ids. Same-second ties remain a declared limitation, not a unique-id guarantee. |
| **M3-V1C2-R1-N1**, guard/doc claim | **Fixed; retained** | No regression in guard implementation/documentation; original launch-veto probe and focused tests pass. |
| **M3-V1A-R1-N1**, observed-interface binding | **Fixed; retained** | Backend bytes unchanged; existing inspection/data boundaries remain, including historical-run checks. |
| **M3-V1A-R1-N2**, Browser Back/every-POST-redirect wording | **Deferred / open for D2/E** | No route/form/navigation change in this correction. |
| Native History/result-link focus and true phone-width checks | **Deferred / open for E** | Headless 500-pixel snapshots do not replace native interaction/reflow evidence. Include long names in that rehearsal. |
| Software-closeout R1 N1/N2 wording | **Deferred / open for E** | Not affected by this correction. |

No new Critical, Important or Minor implementation finding was established. Do not reinterpret approval of timestamp precision as proof that every pair of runs has a unique visible name/time/outcome. If same-second duplicates become common, add a small human-readable tie-breaker under a separate bounded task; no registry/storage migration is required.

## 5. Next handoff

Proceed to **V1-D2** with exact-file ownership and the existing work order: Describe/Mock/History tabs, Name + Description/optional Advanced, separate progress/result navigation and Back, legacy URL handling, nonces/consent/no-repeat checks and the form-size re-pin. Preserve these fixes, generated-not-verified wording, bounded validated History reads, the US$20 budget and backend execution restrictions.

Resolve V1A-N2's wording and test actual HTTP behavior, including the deliberate 422 field-error route; do not claim every POST redirects. V1-E then completes documentation and native rehearsal. Each slice needs a new handoff and independent review. No paid API request, FPGA work or publication is authorized by this review.

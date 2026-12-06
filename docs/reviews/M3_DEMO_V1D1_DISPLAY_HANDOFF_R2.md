# M3 Demo v1 — Slice V1-D1 Display Corrections Handoff R2

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3_DEMO_V1D1_DISPLAY_REVIEW_R1](M3_DEMO_V1D1_DISPLAY_REVIEW_R1.md) (CHANGES REQUIRED): **M3-V1D1-R1-I1** (Important) and **M3-V1D1-R1-N1** (Minor).
**Builds on:** [V1-D1 handoff R1](M3_DEMO_V1D1_DISPLAY_HANDOFF_R1.md) (unchanged; this file does not replace it).
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, image build or pull, FPGA work, commit or push.**
**Status:** corrections implemented and tested offline. Awaits Codex re-review; this is not an approval. V1-D2 has not started.

## 1. Issue by issue

| Issue | Claimed status | Change | Evidence |
| --- | --- | --- | --- |
| **M3-V1D1-R1-I1**: a valid 80-character unbroken name overflows the result page | **Fixed (claimed)** | `demo/static/app.css`: one rule lets user-chosen names wrap anywhere: `#run-view-h, .crumbs, .spec .small code, .latest-head h3 { overflow-wrap: anywhere; }`, plus `.latest-head h3 { min-width: 0; }` so the flex item can shrink. `.spec .small code` is the module-identifier line, the selector the review's control used; port-table cells, code blocks, Copy and Download are untouched, and nothing is clipped or hidden. **Declared visual change:** the same module line on version "1" custom pages and the breadcrumb on every run page now wrap a long unbroken word instead of overflowing. Ordinary text renders as before. | Headless Chrome at a measured 500-pixel viewport (§2): document width 1,183 → **500** and heading scroll width 1,150 → **434** (its box is 434), on the reviewer's case (the generated page, an 80-character name) and on two more result pages and History. New test `test_user_chosen_names_wrap_instead_of_widening_the_result_page`. |
| **M3-V1D1-R1-N1**: same name, same outcome, same minute gives identical rows | **Fixed (claimed)** | `demo/views.py` `history_time` now shows seconds: "Dec 5, 2026 12:30:40 UTC". Run ids remain link targets only. | New test `test_repeated_labels_with_one_outcome_in_one_minute_are_told_apart_by_seconds`: the reviewer's 12:30:01 / 12:30:40 case; the rows differ, and only in the seconds. |
| M3-V1C2-R1-N1 | Fixed in R1 (verified by review R1) | — | unchanged |
| M3-V1A-R1-N2, native History/result-link focus, closeout N1/N2 | **Deferred** (V1-D2 / V1-E), as in review R1 §5 | — | — |

**Remaining collision.** Two runs with the same name and outcome that finish within the same second still have identical visible rows. They are listed newest first, and each run page shows its run id in the folded details. The review mentioned an ordinal as one option; it is not added. That is a judgement, not a tested property: the demo server runs one job at a time, so its own runs are unlikely to finish within one second of each other. Runs written directly through the CLI are not bound by the job manager.

## 2. Layout evidence (I1)

The method is the review's own, plus three more pages.

1. `$S/prepare_layout.py` writes real inspected v2 runs with the fake provider into a scratch demo server's runs root:
   - **model-selected:** the label `"A" * 80`, plus a 300-character unbroken token in the description (more than the review's page had);
   - **declared:** the label `"C" * 80`, whose candidate does not match, so the run is unusable;
   - **generated:** the label `"A" * 80` with a matching 48-character derived module name, so the "Generated module" heading is rendered. This is the closest match to the review's page.
2. It fetches each result page and History from the loopback server, inlines `demo/static/app.css`, and appends a measurement script.
3. `$S/measure.sh` runs the installed headless Chrome with fresh scratch profiles, the review's flags and `--window-size=500,900`. It saves `--dump-dom` output and a screenshot.

**Before** uses the R1 stylesheet, from a scratch copy; **after** uses the final stylesheet (`$S/after3`, rerun after narrowing the selector to `.spec .small code`; the figures did not change). No application file was edited for the measurement.

| Page (measured viewport 500) | Document width before → after | Heading client / scroll width before → after |
| --- | --- | --- |
| model-selected result (`"A" * 80` and a long description token) | 1,183 → **500** | 434 / 1,150 → **434 / 434** |
| declared result (`"C" * 80`) | 1,226 → **500** | 434 / 1,193 → **434 / 434** |
| generated result (`"A" * 80`, 48-character module name; the review's case) | 1,183 → **500** | 434 / 1,150 → **434 / 434** |
| History | 500 → 500 | — |

The screenshot `$S/after/result-model-selected-500.png` (an earlier capture with the wider selector) was inspected: the breadcrumb, heading and description wrap inside the card.

The script also lists any element wider than its box, excluding code blocks and port tables, which scroll by design. After the fix, only `details > summary` remains, by 2 pixels (436 against 434), inside its card. The same 2 pixels appear on the History page with or without long names, so they are not caused by a name.

A 390-pixel window request still measured a 500-pixel viewport, as the review found. **No true 390-pixel measurement is claimed**, and these are headless snapshots, not a native rehearsal (V1-E).

## 3. Tests

**`tests/unit/test_demo_v1_display.py`:** 21 functions, 34 cases; it was 32.

- **New, I1:** an 80-character label is the heading and the breadcrumb, and the generated-module heading carries the long module name. The stylesheet's `#run-view-h` rule sets `overflow-wrap: anywhere` for all four selectors. Chrome is not a test dependency, so the test pins the rule and the markup; §2 is the layout evidence.
- **New, N1:** the reviewer's two finishing times in one minute, with one name and one outcome.
- **Changed expectations:** the existing time expectations in this file gain `:SS`. They are in 4 tests (`test_history_names_each_kind_of_run`, the fixed-map test, the different-minute repeated-label test and the window test) and 4 rows of the time table, all in this slice's own new file. No other test file pins these times.

**Controls.** Each control ran in a scratch copy of `src/`, `demo/`, `tests/` and `docs/contracts/` (`$S/mutation`).

| Control | Result |
| --- | --- |
| the new file against the **R1 stylesheet** | 1 failed (the I1 test), 33 passed; rerun after the selector change, same result |
| the new file against the **R1 `views.py`** (minutes only) | 9 failed (the N1 test and every changed time expectation), 25 passed |

## 4. Validation

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1d1r2`.

**Evidence classes.** Providers are fake. The demo server ran on loopback, and no job was started. Headless Chrome read local snapshot files. The full suite also runs the existing real host-Icarus tests and the real isolated Docker worker on reviewed synthetic fixtures. No paid call, image build or pull, or browser session against a live server.

The full and focused runs used `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`, and the layout scripts unset the key as well. The single-file run, the controls and the read-only History listing ran in the ordinary shell environment; the fake provider and the test module's guard never read a key.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_demo_v1_display.py` | **34 passed** |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml tests` | **3099 passed, 0 failed, 0 errors, 0 skipped** (431.6 s; junit agrees), on the final code; an earlier run before the selector was narrowed also gave 3099. 3099 = 3097 (R1) + 2 new cases. Includes the existing real host-Icarus and real isolated-worker fixture tests. |
| `PATH=/usr/bin:/bin … pytest -p no:cacheprovider -q -rs --junitxml=$S/focused2.xml tests/unit/test_demo_v1_display.py tests/unit/test_demo_app.py tests/unit/test_custom_v2_runs.py` | **373 passed, 0 skipped** (180.6 s; junit agrees; the same count before the selector change), host Icarus removed from `PATH`. A focused run, not a full-suite matrix; no backend claim. |
| `$S/prepare_layout.py` and `$S/measure.sh` (§2) | before: three result pages 1,183–1,226 px wide; after: all four pages 500 px |
| `views.history_rows` on `runs/demo` (read-only) | the five real runs keep their names; times now carry seconds (for example "Dec 5, 2026 10:40:02 UTC") |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json` before and after | Unchanged (`5d74780c…`) |
| `shasum -a 256` of all 362 files under `runs/`, before and after | Unchanged; still 362 files |
| Hash inventory of 88 source, test, demo and contract files, before and after | Only the three claimed code and test files changed |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | Empty |
| `git diff --check`; trailing-whitespace scan of the changed untracked files | Clean |

## 5. Files changed

Line counts are against the pre-edit copies in `$S/base/`, taken before the first edit.

| File | Change | Lines | SHA-256 prefix after |
| --- | --- | --- | --- |
| `demo/static/app.css` | the wrapping rule (I1) | +3/−0 | `2f364fd21d29` |
| `demo/views.py` | `history_time` shows seconds (N1); one comment | +2/−2 | `380d3e023274` |
| `tests/unit/test_demo_v1_display.py` | 2 new tests; time expectations gain seconds | +49/−12 (486 lines) | `9b3c6611a078` |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | handoff; status line and row; claim row released and one dated sentence | — | — |

**Unchanged:** `demo/app.py`, `demo/jobs.py`, `demo/static/app.js`, every `src/` file, every other test file and the contract (verified by the hash inventory).

## 6. Limitations

- No true phone-width or native browser evidence (V1-E). Long names should be part of that rehearsal.
- The same-second collision described in §1.
- The CSS test checks the rule, not the rendered layout; §2 is the layout evidence.

**Next:** Codex re-review of V1-D1. Then V1-D2 (tabs, Describe, job view, routes, navigation and V1A-N2) under a new claim.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

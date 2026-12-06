# M3 Live Demo L7 — Slice C2b (Custom Result Display) Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:**
- [M3L7_C2A_INPUT_REVIEW_R2.md](M3L7_C2A_INPUT_REVIEW_R2.md) §5, the C2b assignment;
- follow-up **M3L7-C2A-R2-N1**, partly (see §5);
- [custom_spec v1](../contracts/custom_spec_v1/README.md) revision 2: §7 (outcome matrix and display rules), §8.4 (result display) and §9.6 (an outcome test per row).

**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**

**Status:** implemented and tested offline only: fake children, fake-provider runs and the real CLI with a fake provider. It awaits independent Codex review and is not an approval.

## 1. What changed

The C1c interim guard is gone. A **complete** custom run is now shown with its §7 headline and never with a verdict. Fixed-task (adder4) live, mock and recorded displays take the old code path unchanged. The new branch applies only when the inspection is complete **and** the task id is a custom id.

| File | Change |
| --- | --- |
| `demo/views.py` | `CUSTOM_RUN_NOT_SHOWN` removed. New pieces:<ul><li>The §7 matrix, `_CUSTOM_ROWS` at [views.py:53](../../demo/views.py#L53).</li><li>`custom_outcome` ([:113](../../demo/views.py#L113)) and `CustomView` ([:101](../../demo/views.py#L101)).</li><li>`_custom_view` ([:296](../../demo/views.py#L296)), called from `_live_view` ([:262](../../demo/views.py#L262)).</li><li>`RunView.custom`.</li><li>A `custom` block in the summary ([:491](../../demo/views.py#L491)).</li></ul>The Origin fact for custom runs drops "including after a pass". |
| `demo/app.py` | New pieces:<ul><li>`CUSTOM_SOURCE`, `CUSTOM_HEADLINES` and the fixed texts `NOT_CHECKED`, `STORED_OUTCOME` and `REJECTED_OUTPUT` ([app.py:151](../../demo/app.py#L151)).</li><li>`source_badge` and `custom_badge` ([:160](../../demo/app.py#L160)).</li><li>`custom_run_body` ([:692](../../demo/app.py#L692)), dispatched from `run_body` ([:644](../../demo/app.py#L644)).</li><li>Custom handling in `attempt_html` ([:754](../../demo/app.py#L754)): no verdict badge, the rejected-output label, and no stored outcome.</li><li>A `label` parameter on `code_block`.</li><li>Recorded-list badges ([:574](../../demo/app.py#L574)).</li><li>Two legend entries ([:313](../../demo/app.py#L313)).</li></ul>POST handling, limits, the error policy, job control and every other mode are unchanged. |
| `demo/static/app.css` | A `generated` tone for light and dark ([app.css:32](../../demo/static/app.css#L32), [:67](../../demo/static/app.css#L67), [:152](../../demo/static/app.css#L152)), plus `.spec`, `.spec-text` and `.note`. The description is wrapped and keeps its line breaks, with no scroll region. |
| `demo/README.md` | The modes table now has four modes. New section "Describe a circuit (generation only)" ([README:41](../../demo/README.md#L41)). The modes list, the downloads bullet, the verdicts bullet and the line saying custom descriptions were unsupported are updated. A limitation about no real custom run and the pending N1 walkthrough is added. |
| `tests/unit/test_demo_app.py` | Two changes, both declared:<ul><li>**Replaced** the two interim C1c tests. `test_a_complete_custom_run_gets_no_verdict_badge_until_c2` (5 cases) is removed, because the behavior it pinned is replaced. `test_registry_live_runs_are_still_shown` now asserts `view.custom is None` instead of the removed constant. The section comment changed.</li><li>**Appended** the C2b section from line 1396: 19 cases.</li></ul>Every other existing test is byte-identical (§3). |
| `docs/contracts/custom_spec_v1/README.md` | Status line only: C2a approved with non-blocking issues; C2b implemented and awaiting review. |

No change to `demo/jobs.py`, `demo/static/app.js`, the CLI, service, inspector, models, fixtures, ledger or runs.

## 2. The §7 matrix as implemented

A complete custom run is shown only when its stored **(final verdict, final category, stop reason, attempt-0 outcome)** is exactly one row below, and the attempt's category equals the final category. Anything else is shown as **NO VERDICT**, with "not one row of the custom outcome matrix", and downloads are refused.

The stored values were read from real runs written by the unchanged service with fake providers before the table was written. They were not assumed.

| §7 row | Stored verdict / category / stop / outcome | Headline (badge · sentence) | Candidate shown | Test id |
| --- | --- | --- | --- | --- |
| Usable candidate | unknown / generation_only / generated_not_verified / completed | **GENERATED — NOT VERIFIED** · "One module was generated from your description and saved; it was not compiled, simulated or checked." | Up front: "Generated module", the `NOT_CHECKED` note, Copy and Download | `generated` |
| Extraction rejected | fail / extraction_error / non_repairable_outcome / completed | **NO USABLE CANDIDATE** · "The reply had no single usable Verilog block." | none stored | `extraction` |
| Candidate too large | unknown / candidate_too_large / non_repairable / completed | … "the module exceeded the size limit" | none stored | `candidate-too-large` |
| Interface mismatch | fail / interface_mismatch / non_repairable / completed | … "does not match your declared name or ports" | **Only in the attempt details**, "Rejected output (not usable)", downloadable | `interface-mismatch` |
| Unsupported interface | unknown / unsupported_interface / non_repairable / completed | … "port declarations could not be read" | Same as above | `unsupported-interface` |
| RTL policy | fail / candidate_policy_violation / non_repairable / completed | … "uses a construct the demo does not allow" | Same as above | `policy` |
| Provider error, truncated or oversize | unknown / provider_error, response_truncated or response_too_large / provider_failure / completed | … "the provider call did not return a usable reply" | none stored | `provider-error`, `response-truncated`, `response-too-large` |
| Not sent | unknown / none / token_count_failed, prompt_budget_exceeded, deadline_exceeded or artifact_budget_exhausted / not_invoked | … "no generation request was sent (stop reason X); a token-count request may already have been sent, as the operation counts in the run details show" | none | `token-count-failed`, `prompt-budget`, `deadline` |
| Interrupted, terminated, storage error | no `result.json`, or incomplete | **NO VERDICT** (existing incomplete display) | none | `test_an_interrupted_custom_run_shows_no_verdict` |
| Refused before reservation (exit 2) | no run directory | the existing refusal notice (C2a) | none | C2a tests, unchanged |

**`artifact_budget_exhausted` is mapped but can't be produced.** In generate-only mode the service raises it only in verify mode or between repair attempts, so a custom run can't reach it. Its row is tested through `custom_outcome` only, in `test_the_custom_outcome_matrix_is_strict`.

**Display rules, each asserted in the row test:**
- No PASS, FAIL, UNKNOWN or NO VERDICT badge appears for the run, its attempt or its recorded-list entry.
- No "Definite failure", "Verified pass by", "Verdict unknown", "256-vector", "of 256 checks", "including after a pass" or repair sentence appears.
- The result box is never `result fail` or `result unknown`.
- The stored verdict and category appear **exactly once**, in the run details, labelled "Stored outcome (admission check; nothing was simulated)".
- Every row shows the escaped description and the declared ports, labelled "Custom · Live Claude", both on the run page and in the recorded list.

**Specification read-back.** `_custom_view` reads `public_task.json` again (bounded, no-follow) after inspection and rebuilds the spec with `CS.from_task_spec`. That spec's `task_id()` must equal the inspected run's. Otherwise the run is shown as NO VERDICT ("no longer gives this custom run's specification").

**Stage chips, a reading for review.** Inside the collapsed "Attempt details", the existing stage chips still show each stage's recorded category, for example `interface_mismatch` on the interface stage. My reading is that these are per-stage records, not the stored final verdict and category. No verdict word appears there, and the "exactly once" assertion counts the labelled stored-outcome pair. If the reviewer reads §7 as excluding these too, the chips can be suppressed for custom runs.

**Summary JSON, a deliberate choice for review.** The download keeps every existing key, including the stored `final_verdict` (for example `"fail"`), so the registry shape is unchanged. A custom run adds a `custom` block with:
- source, spec hash, headline and reason;
- description and ports;
- a note that `final_verdict` and `final_category` are "the stored admission-check outcome, not a hardware result".

If the reviewer prefers to omit or rename the stored verdict for custom runs, that is a one-line change.

## 3. Tests

The new tests are in `tests/unit/test_demo_app.py`; existing tests are byte-identical apart from the declared replacement.

| Test | Cases | Checks |
| --- | --- | --- |
| `test_each_custom_outcome_gets_its_contract_headline_and_never_a_verdict` | 12 | **Every §7 row the service can produce**, each stored by the real service with a fake provider. Checks: the headline and reason; the description and ports; the stored outcome shown once, in the details; no verdict badge or fixed-task wording; the generated module up front only for the generated row; rejected output only inside the attempt details; the recorded-list badges; summary 200 with the `custom` block; `candidate-0` 200 when a candidate is stored (bytes equal the file), 404 otherwise; nothing started. |
| `test_the_custom_outcome_matrix_is_strict` | 1 | All four not-sent stop reasons, including `artifact_budget_exhausted`, and the generated row map correctly. Seven near-miss tuples give None: a pass, a wrong verdict, a mismatch stored as unknown, a too-large stored as fail, a "not sent" with an invoked attempt, a provider category with the wrong stop, and an unknown stop. |
| `test_a_complete_custom_run_outside_the_matrix_gets_no_verdict` | 1 | A complete run with an empty matrix gives NO VERDICT, no headline and both downloads 404. |
| `test_a_public_task_that_no_longer_gives_the_run_id_is_not_shown` | 1 | A `public_task.json` swapped after inspection (simulated) gives an incomplete view and a candidate download 404. |
| `test_an_interrupted_custom_run_shows_no_verdict` | 1 | A KeyboardInterrupt during generation leaves no `result.json` and the page shows NO VERDICT, no headline. |
| `test_a_custom_description_is_escaped_and_kept_exactly` | 1 | `<script>`, `<b>`, `&`, é, CJK, emoji, TAB and an inner newline are escaped on the page, and the description is identical in the summary. |
| `test_a_finished_custom_job_shows_its_result_in_the_job_panel` | 1 | A fake child exits with 3 and the run is written under the job's own run name. The Last-job panel shows the exit-3 custom meaning, the headline, the note, the source and the escaped description, with no verdict badge and nothing more started. |
| `test_the_legend_explains_the_custom_headlines` | 1 | The legend has both entries and "This is not a hardware failure." |

**The §9.6 exit statuses per row** are pinned by the approved C1c CLI test `test_custom_outcomes_exit_as_the_contract_matrix` in `tests/unit/test_cli_live.py`, unchanged. It covers 8 rows: generated, extraction, too-large, interface, policy, provider error, token-count failed and over the token limit. Interrupts are covered by `EXIT_INTERRUPTED`, storage failure by `test_a_custom_storage_failure_exits_unknown`. This slice adds the page side. Its only exit-status check is exit 3 through the job panel, and C2a's tests already cover the custom exit meanings.

**Preserved tests.**
- Lines 1–920 of the test file are byte-identical to the pre-C2b file.
- The C2a section (old 952–1410) equals new 935–1393 byte for byte.
- The only other differences are the declared replacement: the section comment, the removed interim test, and one assertion in `test_registry_live_runs_are_still_shown`.

**Mutation controls.** Each mutation was applied to a scratch copy of `src tests demo pyproject.toml docs/contracts` with one change, then the 20 C2b-related tests were run. Every mutation is caught.

| Mutation | Result |
| --- | --- |
| M1: pre-C2b `views.py`, `app.py` and CSS (guard restored) | 20 failed |
| M2: matrix ignores the stored verdict | 1 failed (the strictness test) |
| M3: verdict badge kept on a custom attempt | 13 failed |
| M4: rejected output shown up front | 3 failed (the three rejected-with-candidate rows) |
| M5: no spec re-check against the run id | 1 failed |
| M6: stored outcome also shown in attempts | 12 failed |
| M7: description not escaped | 2 failed |
| M8: registry verdict badge as the custom headline | 13 failed |
| M9: recorded list shows the stored verdict | 12 failed |

## 4. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b`. `ANTHROPIC_API_KEY` was unset for every command. No network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp $S/bt-demo tests/unit/test_demo_app.py` | **223 passed**: 209 − 5 removed interim cases + 19 new. |
| `env -u ANTHROPIC_API_KEY .venv/bin/python $S/mutate.py $S` | The 9 mutation results in §3. |
| `shasum -a 256 … && env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml` | **2759 passed in 312.35 s, exit 0.** junit: tests 2759, failures 0, errors 0, skipped 0. That is 2745 − 5 + 19. The hashes printed before the run equal §6. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full run) | Empty, exit 0: **no worker containers left**. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python $S/rehearsal/rehearse.py $S/rehearsal` | **Fake-child end-to-end rehearsal.** The real demo server, job manager and `python -m verilog_copilot live-generate --spec … --allow-paid-call`, with the CLI's provider replaced by the suite's `FakeProvider` (`$S/rehearsal/fakechild.py`). Exit 0. Results below. |

**Rehearsal results:**
- A form with module `counter4` gives exit 3 ("generated, not verified, or no usable reply") and the GENERATED — NOT VERIFIED headline.
- A form with module `counter8` gives exit 1 ("output rejected before any verification") and NO USABLE CANDIDATE, "does not match your declared name or ports".
- Neither page has a verdict badge, and the description is intact. The first description holds HTML, é, CJK, emoji, TAB and a 1,900-code-point slice of the review's mixed-Unicode string.
- The summary description equals the submitted text after canonicalization.
- Candidate download 200, and the rejected-output download 200.
- Headless Chrome screenshots, light mode, 1280 px wide, are in `$S/rehearsal/shots/`. The implementer viewed each one:
  - `run-generated.png`: the generated headline, the description with the tab and line break kept, the port table, the module with its note and Copy/Download.
  - `run-mismatch.png`: NO USABLE CANDIDATE with its reason, and no code up front.
  - `custom-tab-after-job.png`: the Last-job panel before the form.
  - `recorded-full.png`: both list rows, each with its "Custom · Live Claude" and headline badges. This was taken afterwards by `$S/rehearsal/shots.py`, which serves the same stored runs read-only with no live session, so no job could start.
  - `recorded.png`: an earlier 900 px shot that is cut off inside the Last-job panel and does not show the list.
- The scratch ledger's budget line in `custom-tab-after-job.png` reflects fake-provider estimates in that scratch ledger only.

## 5. Follow-up N1 (browser walkthrough): partly done

| N1 item | Status |
| --- | --- |
| The full legal mixed-Unicode string reaches the canonical spec unchanged | **Over HTTP: yes.** C2a's permanent test (`MIXED_LEGAL` round trip) plus this rehearsal. **Native browser paste: not executed.** |
| Over-limit field errors stay safe | Over HTTP: yes, C2a tests unchanged. Not in a browser. |
| Keyboard and focus access | **Not executed.** |
| Final custom headline, code and downloads use generation-only meanings | Over HTTP: yes, plus headless screenshots of the rendered result. |

No browser-control tool is available in this session, so the native interaction steps (paste, typing, keyboard and focus) were **not executed**. N1 stays **open** for the reviewer or user. To run it with the fake child (no API call):

```sh
cd /Users/ycw/Desktop/Capstone
env -u ANTHROPIC_API_KEY .venv/bin/python /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal/serve.py /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal 8799
```

Then open `http://127.0.0.1:8799/?mode=custom`:
- Module name `counter4` gives a generated result.
- Any other module name gives an interface-mismatch result.
- The launcher sets a dummy key value only so the custom tab is offered. The child never sends it: its provider is the fake.

## 6. Files changed

| File | SHA-256 after | Before (prefix) |
| --- | --- | --- |
| `demo/views.py` | `ef63849772e0c1ec5f5378aedea1eabaf2c83f645bb7502ef92a1b86c49b2cc0` | `97fa60ce…` |
| `demo/app.py` | `384a333f374cd43596c5d3b815be3d707c47279cfa2888cd7043889b16688fb1` | `c03ae4e8…` |
| `demo/static/app.css` | `f92e2c5c48330fd5bebae98f5704b98256e82e631c30d25121b2c131f8d976a1` | `b6b354b8…` |
| `demo/README.md` | `08f6dbac89000dd097aff40553c3c862db9eb61d444f54a70300f74d40c5dcae` | `f25e847d…` |
| `tests/unit/test_demo_app.py` | `a01a09d3e33125815b0af4d102fc4a5d94d62db59a3fc71a2aebb71f1de24a20` | `326396ee…` |
| `docs/contracts/custom_spec_v1/README.md` | `2eb53bec233ae59095bc379bb9c27029a8e84274bb31bcab584ec581401e4c58` | `3a19475f…` |
| `docs/reviews/M3L7_C2B_DISPLAY_HANDOFF_R1.md` | (this handoff, new) | |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | the index status line and row; the claim row and one dated sentence | |

The pre-edit copies are in `$S/*.before`.

`demo/jobs.py` is unchanged: `cf32fe8a…`, as at C2a R1.

## 7. Limitations

- **No real custom run.** Every custom result here comes from fake providers. Actual Claude output for a described circuit needs the separately authorized paid C3.
- **N1's native browser interaction is still open** (§5). The screenshots are the implementer's own, light mode only.
- **A complete custom run with exit 0** shows its headline beside the exit meaning "impossible for a custom run; shown as an inconsistency". The page doesn't hide the stored evidence in that case. The service cannot produce exit 0 for a custom run.
- **An incomplete custom run shows the plain "Live Claude" source badge** with NO VERDICT, on its run page and in the recorded list. A cancelled run is one example. The custom source label is given only to a complete, matrix-consistent run, so an incomplete one can look like an adder4 live run. Its run name, `custom-…`, still tells them apart. This is not changed in this slice.
- The generated module is **never checked**, by design. The page and summary say so.

## 8. Next bounded task and ownership

**Next:** an independent Codex review of C2b, including N1 if browser tooling is available. C3, the optional paid rehearsal, needs its own explicit authorization under LD-D4.

**Ownership:** released by Claude Code on December 5, 2026, after the index and ROADMAP updates. Claude Code holds no active editing claim.

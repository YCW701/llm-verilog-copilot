# M3 Demo v1 — Slice V1-D1 Result Page and History Names Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [contract demo_v1](../contracts/demo_v1/README.md) §5.3 (page wording), §8.5 (the result view, except the "Back to Describe" link) and §9 (History names); item 4 of [M3_DEMO_V1C2_WIRING_REVIEW_R1](M3_DEMO_V1C2_WIRING_REVIEW_R1.md) §7, and its Minor **M3-V1C2-R1-N1**.
**Addresses:** [M3_DEMO_V1C2_WIRING_REVIEW_R1](M3_DEMO_V1C2_WIRING_REVIEW_R1.md) (APPROVED WITH NON-BLOCKING ISSUES).
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, image build or pull, FPGA work, commit or push.**
**Status:** implemented and tested offline. It awaits independent Codex review and is not an approval.

## 1. Why V1-D is split

V1-D (review §7) covers two separable parts. **V1-D1** (this handoff) is display only: it reads stored runs and renders them, and starts nothing. **V1-D2** follows after review: the three tabs (Describe / Mock / History), the Describe form and its POST, `GET /jobs/<job_id>` (§8.4), the routes and legacy URLs (§8.1–§8.3), the optional pre-fill (V1A-P11), re-pinning the form-body size with the real fields, and the V1A-N2 navigation wording. Splitting keeps the review of "what a stored run claims" apart from "what a request starts".

Until V1-D2, a version "2" run can be created only through `live-generate --spec FILE`. This slice makes such a run readable in the existing pages.

## 2. What changed

**`demo/views.py`** (+163/−3)

- **The v2 view.** `_custom_view` sends a public task at revision `u2` to the new `_custom_v2_view`; version "1" custom runs take the unchanged path.
  - **Binding.** The label and record come from `live_inspection.manifest_custom_spec_v2(run_dir)`, which validates the record, its hash and the manifest task id (V1-C2). The view also requires `spec.task_id() == result.task_id` **and** `spec.to_task_spec() == task`, where `task` is `public_task.json` re-read through the bounded, no-follow loader. Otherwise it returns `CUSTOM_V2_UNBOUND` and the run shows NO VERDICT with nothing claimed.
  - **Observed ports.** For a model-selected run, the ports are the page's own `rtl.read_interface` reading of the candidate bytes. Those bytes are read by the existing `read_candidate`, which checks them against the inspected `candidate_sha256` and the result's size limit. Ports are shown only when the stored interface stage is `ok` **and** the page's reading is `ok`. Otherwise the page shows a fixed note: `NO_CODE_KEPT` ("No ports are shown: no generated code was kept for this run.") when the attempt stored no candidate (not sent, provider failure, extraction error), else `PORTS_NOT_SHOWN` ("…the generated code did not give a readable interface"). The stored stage message is never displayed or used as a fallback.
  - **Wording (§5.3).** Model-selected: "Ports chosen by the model (read from the generated code; not a user-approved interface and not evidence of correct behaviour)". Declared, when both readings are `ok`: "Matches your declared ports".
  - **Reasons.** `_CUSTOM_ROWS` (version "1") is unchanged.
    - Model-selected runs override two rows, because they have no declaration to mismatch: `interface_mismatch` becomes "the generated code does not declare the required module, or declares a port twice", and `unsupported_interface` becomes "…outside the supported form, so its ports could not be read". Both are true of every `observe-1` case in contract §5.2.
    - A declared v2 run whose module name was derived says "the derived module name or your declared ports".
  - **Prompt version.** It is derived from the specification version (`rtl-custom-v2`). The inspector already binds the manifest prompt to the specification.
- **New `CustomView` fields** (defaulted, so version "1" views and the tests' positional `RunView(...)` constructions are unchanged): `version`, `label`, `top_module_origin`, `interface`, `interface_ok`, `observed_ports`, `prompt_version`, `ports_note`. `RunView` gains `finished_at` (the inspected result's own text, shown only through `history_time`).
- **History (§9).**
  - `history_rows(runs_root, inspected)` returns `HistoryRow(name, title, view, labelled_incomplete, time)` for every listed run.
  - Only the newest `inspected` runs are read; older rows are "Saved run" and nothing in them is opened.
  - Titles:
    - complete v2: the label;
    - incomplete v2 whose manifest record still validates and binds: the label plus "Incomplete run";
    - any other incomplete run: "Incomplete run";
    - version "1" custom: "Described circuit · `top_module`";
    - live registry `adder4`: "4-bit adder (verified example)", and mock: "4-bit adder · offline mock", both from fixed maps keyed by registry id.
  - `history_time(finished_at, name)`:
    - An inspected `finished_at` is used when it is a string of at most 64 characters, parses with `datetime.fromisoformat` and is timezone-aware; it is converted to UTC. A conversion that leaves the datetime range (`OverflowError`, e.g. year 1 with a positive offset) counts as unparsable.
    - Otherwise the strict folder stamp `^(live|custom|mock)-YYYYmmdd-HHMMSS-<6 lowercase hex>$` is used, parsed with `strptime` as UTC.
    - Otherwise the time is "time unknown".
    - Output is formatted as "Dec 5, 2026 10:30 UTC". Stored text is never echoed.
- **`summary()`.** Version "1" summaries keep exactly their keys. Version "2" adds `custom_spec_version`, `label`, `top_module_origin`, `interface`, `prompt_version`, `observed_ports` (null unless shown on the page) and `interface_note`.

**`demo/app.py`** (+78/−23)

- **`recorded_html`** renders `V.history_rows`. Each row is `<li><a href="/runs/<id>"><span class="run-name">TITLE</span></a><span class="run-meta">TIME, badges</span></li>`. Run ids stay in the link target only (§9). Badges are unchanged. A bound incomplete v2 row adds "Incomplete run" before NO VERDICT. The window note now names "Saved run".
- **`run_page`.** For a complete v2 run, the heading, breadcrumb and `<title>` are the escaped label; every other run keeps "Stored run `<id>`" and "Run `<id>`". Every run page gains **Back to workspace** (`/`) beside the existing **Back to History**; the breadcrumb History link is unchanged.
- **`custom_run_body`.**
  - Version "1" output is unchanged; its ports table moved into the shared `ports_table` helper with identical markup.
  - A v2 run shows "Your description", then the interface section (`custom_v2_interface`). The module identifier is marked "derived from the name" or "your module name". A model-selected run says "No ports were declared".
  - Its folded Run details add Run id, Specification, Module identifier (with origin), Interface and Prompt version.
- **`run_exit_fact`.** The exit status appears only on the page of the run named by this server's latest finished command, never for exit 2, and is labelled as such. Exit statuses are not stored with runs, so other runs show none.

**`demo/static/app.css`** (+4/−2): run names in History use the body font at weight 600 instead of the monospace id style; the time uses tabular figures; `.run-links` spaces the two links.

**`tests/unit/test_custom_v2_runs.py`** (declared, §5): the V1C2-N1 docstring fix and the display-gap test.

**`docs/contracts/demo_v1/README.md`** (+1): a V1-D1 status line.

## 3. Review V1-C2 R1 items

| Item | Status | Evidence |
| --- | --- | --- |
| §7 item 4: display v2 results honestly; validated History names with legacy and incomplete fallbacks and a bounded window; replace the false-alarm wording for a valid v2 run | **Done (display)** | §4 tests 1–15; the real-run comparison in §6 |
| **M3-V1C2-R1-N1** (Minor): the module docstring overstated the shared guard | **Claimed fixed** | `test_custom_v2_runs.py` lines 6–13 now say the shared guard blocks Icarus entry points and `iverilog`/`vvp` and only *records* other processes, with Docker excluded by assertions. The new display module has its own guard that refuses `docker`, `iverilog` and `vvp` launches and non-loopback connections, with refusal tests (§4 tests 16–17), as the review's acceptance asks for a strengthened guarantee |
| §7 items 2, 3, 5 (tabs, Describe, job view, Back/refresh, form-size re-pin, V1A-N2) | **Deferred to V1-D2** | not started; no route, form or job code changed |
| M3-V1A-R1-N2, native History/result-link focus, closeout N1/N2 | **Deferred** (V1-D2 / V1-E) | unchanged |

## 4. New tests: `tests/unit/test_demo_v1_display.py`

19 functions, 32 cases, 449 lines. Runs are written by the real service with `FakeProvider` into server-style folders `live-YYYYmmdd-HHMMSS-<hex>` inside the demo server's runs root, and pages are fetched from the real loopback server.

| # | Test | What it pins |
| --- | --- | --- |
| 1 | `test_a_model_selected_run_is_named_by_its_label_with_the_models_ports` | heading, breadcrumb and `<title>` are the label; GENERATED — NOT VERIFIED, no verdict badge; §5.3 model-selected wording; the observed table lists clk, rst, ns_light, ew_light in order with `[1:0]` widths; folded details carry run id, task id, spec hash, `traffic_light_controller (derived)`, `rtl-custom-v2`, `observe-1`; no exit status; Copy and Download present; both links; no job started |
| 2 | `…declared_v2_run_says_it_matches_the_declared_ports` | "Matches your declared ports", declared table, `counter4 (declared)`, no model-selected wording |
| 3 | `…observed_ports_come_from_the_pages_own_reading_never_the_stage_message` | with only the view's reader forced to non-`ok` (the inspector keeps the real one, so the run still inspects complete), the page shows `PORTS_NOT_SHOWN`, no observed table, **not** the stored diagnostic, and the summary's `observed_ports` is null |
| 4 | `…model_selected_interface_problem_has_wording_true_without_a_declaration` | a candidate without the required module: `interface_mismatch`, unusable headline, the model-selected reason (no word "declared"), no ports, `PORTS_NOT_SHOWN` (a candidate was stored), no "Generated module" |
| 4a | `…model_selected_run_that_kept_no_code_does_not_blame_the_code` | an extraction error (two fences) stores no candidate: `NO_CODE_KEPT` is shown and `PORTS_NOT_SHOWN` is not |
| 5 | `…derived_name_mismatch_does_not_call_the_name_declared` | a declared-ports v2 run with a derived name (`counter_four`) against a `counter4` candidate |
| 6 | `…manifest_record_no_longer_binds_claims_nothing` | a different valid record, or none, gives `CUSTOM_V2_UNBOUND` and NO VERDICT |
| 7 | `…exit_status_is_shown_only_for_this_servers_latest_command` | other run, exit 2, running and no job give nothing |
| 8 | `…v2_summary_adds_its_fields_and_a_v1_summary_keeps_its_keys` | the seven v2 keys; a version "1" summary's key set equals the pre-slice set |
| 9 | `…v1_custom_and_a_registry_run_keep_their_page_and_gain_the_links` | "Stored run `<id>`" headings and titles, no v2 details, both links |
| 10 | `test_history_names_each_kind_of_run` | complete v2 (label; the time is `history_time` of the run's own `finished_at`, and the 09:00 folder-stamp time is absent, so `finished_at` takes precedence; headline); incomplete v2 with `result.json` removed (label + Incomplete run + NO VERDICT, folder-stamp time); a manifest label tamper (Incomplete run, the tampered text appears nowhere); a version "1" run; run ids not shown as text |
| 11 | `…registry_and_mock_rows_use_the_fixed_display_map` | adder4 live and mock titles; an offset `finished_at` converted to UTC; folder-stamp fallback; incomplete registry run (substituted views: a real mock run needs host Icarus) |
| 12 | `…repeated_labels_are_told_apart_by_time_and_outcome` | two real runs with one label and different outcomes, newest first; their rows differ by outcome (they finish within seconds, so the minute-level time may be equal) |
| 12a | `…repeated_labels_with_one_outcome_are_told_apart_by_time` | two rows with one label and one outcome (substituted views with different `finished_at`): the rows are identical except for the time |
| 13 | `…rows_beyond_the_window_read_nothing` | 27 runs, the two oldest being real v2 runs (one complete, one with `result.json` removed) whose manifests would name them (control: the reader returns the label when called directly). `load_view` is called for exactly the 25 newest names; neither old run's manifest is read; neither label appears; both rows are "Saved run", "open to inspect", with folder-stamp times |
| 14 | `…labels_are_escaped_everywhere_they_appear` | the label `Mux <b> & "co"` is escaped in the History row, heading and `<title>`; raw in the JSON summary |
| 15 | `test_history_times_are_parsed_not_echoed` (12 cases) | UTC and offset times; naive time not trusted; `<script>`; over 64 characters; month 13; upper-case hex; a suffixed name; a non-run name; a non-string; two out-of-range conversions (`OverflowError`) |
| 16 | `…guard_refuses_docker_and_hdl_launches_before_they_start` (3 cases) | the module trap raises before `Popen.__init__` |
| 17 | `…guard_refuses_other_addresses_and_name_lookups` | a TEST-NET-1 connect and an external name lookup are refused |

**Mutation controls** (each applied to a scratch copy, run against this file, then reverted; final files verified by hash):

| Mutation | Caught by |
| --- | --- |
| M1: inspect every row (window ignored) | `test_rows_beyond_the_window_read_nothing` |
| M2: echo a string `finished_at` as is | 9 cases: the time table, the fixed-map test, the same-outcome repeated-label test |
| M3: show observed ports for any reading, not only `ok` | `test_observed_ports_come_from_the_pages_own_reading_never_the_stage_message` |
| M4: drop the task-id and task binding of the manifest record | `test_a_view_whose_manifest_record_no_longer_binds_claims_nothing` |
| M5: heading label not escaped | `test_labels_are_escaped_everywhere_they_appear` |
| M6: remove the model-selected reason overrides | `test_a_model_selected_interface_problem_has_wording_true_without_a_declaration` |
| M7: remove the incomplete-v2 label branch | `test_history_names_each_kind_of_run` |
| M8: trust a naive `finished_at` as UTC | 5 cases: the time table and the fixed-map test |
| M9: show the exit status for any run | `test_the_exit_status_is_shown_only_for_this_servers_latest_command` |
| M11: always say "did not give a readable interface" | `test_a_model_selected_run_that_kept_no_code_does_not_blame_the_code` |
| M12: read the manifest of rows beyond the window (still no `load_view`) | `test_rows_beyond_the_window_read_nothing` |
| M10: disable this module's launch trap | the 3 trap cases. To avoid starting Docker, this control also replaced the `docker` argv with a non-existent binary name. With the trap off, the `vvp -V` case started host `/opt/homebrew/bin/vvp -V` (a version query; nothing compiled or simulated). `/usr/local/bin/iverilog` does not exist, so that case started nothing |

Each mutation made 1–9 of the 32 cases fail; all other cases still passed. The controls were first run on the 28-case version (10 mutations, all caught) and rerun on the final version after the pre-review corrections in §9; this table is the rerun. The controls ran in a scratch copy of `src/`, `demo/`, `tests/` and `docs/contracts/` (`$S/mutation`, script `$S/mutate.py`); the repository files were not edited by them (hash check, §6).

## 5. Declared changes to existing tests

| File | Before | After | Why |
| --- | --- | --- | --- |
| `tests/unit/test_demo_app.py` lines 804, 1531 | regex `<li><a href="/runs/run">run</a><span class="run-meta">…` | `<li><a href="/runs/run"><span class="run-name">[^<]*</span></a><span class="run-meta">…` | §9: the link text is the readable name, not the id; the assertions on the row's badges are unchanged |
| line 814 | `'<a href="/runs/run">run</a>'` and "open to inspect" | `'<a href="/runs/run"><span class="run-name">Saved run</span></a>'` and "open to inspect" | §9's beyond-window name |
| lines 1768, 1784 | `'<a href="/runs/{run}">{run}</a>'`, `'<a href="/runs/run">run</a>'` | `'<li><a href="/runs/{run}"><span class="run-name">'`, `'<a href="/runs/run"><span class="run-name">'` | same; the History-row link still points at the run |
| `tests/unit/test_custom_v2_runs.py` docstring | "blocks … every HDL tool … no test can … run … Docker" | the accurate guard description | **M3-V1C2-R1-N1** |
| `test_custom_v2_runs.py::test_the_current_result_page_shows_no_label_or_verdict_for_a_v2_run` | pinned the V1-C2 display gap (incomplete, nothing claimed) | renamed `test_the_result_view_names_a_complete_v2_run_since_v1_d1`: complete, no problems, version "2", the label, generated headline, model-selected | the gap is what this slice closes |

The ROADMAP claim named "the three History-row regexes"; the first run found two more History-row assertions pinning the id as link text (lines 1768 and 1784), changed the same way within the same claimed file. The kept assertions — `'<a href="/?mode=recorded">History</a>'`, "Back to History" and the `<li><a href="/runs/([^"]+)">` ordering regex — still pass unchanged. No other existing test changed.

## 6. Validation

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1d1`.

**Evidence classes.** Providers are fake (`FakeProvider`); the demo server is real on loopback with the fake child recorder, which no new test triggers. The full suite also includes the existing real host-Icarus tests and the real isolated Docker worker on reviewed synthetic fixtures (the approved image, already present). No paid call was made, no image was built or pulled, and no browser was used. None of this is a live-model result or a native browser walkthrough.

The final full and focused runs used `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`. The file-level runs, the interim full run, the mutation controls and `views_real.py` ran in the ordinary shell environment; the fake provider and this module's guard never read a key.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_demo_v1_display.py` | **32 passed** (19 functions), final version |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml tests` | Final run: **3097 passed, 0 failed, 0 errors, 0 skipped** (435.3 s; junit agrees). 3097 = 3065 (V1-C2) + 32 new; the declared changes replace assertions without changing the count. Earlier full runs on intermediate versions of the new file gave 3089 and 3093 passed, 0 skipped (§9). Includes the existing real host-Icarus and real isolated-worker fixture tests. |
| `PATH=/usr/bin:/bin … pytest -p no:cacheprovider -q -rs --junitxml=$S/focused2.xml tests/unit/test_demo_v1_display.py test_demo_app.py test_custom_v2_runs.py test_live_inspection.py test_live_service.py` | **587 passed, 0 skipped** (234.4 s; junit agrees), host Icarus removed from `PATH`. This is a focused run, not a second full-suite matrix, and makes no claim about other backends. |
| Mutation controls in `$S/mutation`, script `$S/mutate.py` | 12 of 12 caught on the final version (§4); 10 of 10 on the 28-case version |
| `PYTHONPATH=. .venv/bin/python $S/views_real.py` before and after, on `runs/demo` | The five real saved runs (three live adder4, two mock) give identical views apart from the new defaulted fields, checked again on the final code; all complete. `history_rows` names them "4-bit adder (verified example)" / "4-bit adder · offline mock" with times from `finished_at` (Dec 4, 2026 23:23 UTC – Dec 5, 2026 10:40 UTC) |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json` before and after | Unchanged (`5d74780c…`) |
| `shasum -a 256` of all 362 files under `runs/`, before and after | Unchanged; still 362 files |
| Hash inventory of 101 source, test, demo and contract files, before and after | Only the six claimed files in §7 changed |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` after the runs | Empty, exit 0 |
| `git diff --check`; a trailing-whitespace scan of the untracked changed files | Clean |

## 7. Files changed

Line counts are against the pre-edit copies in `$S/base/`, taken before the first edit in this slice (these files are untracked or already differed from HEAD).

| File | Change | Lines | SHA-256 prefix after |
| --- | --- | --- | --- |
| `demo/views.py` | v2 view, History rows and times, summary fields | +163/−3 | `75eb5bf3bb93` |
| `demo/app.py` | History rows, v2 result body, heading and title, links, exit fact | +78/−23 | `93c4803a979f` |
| `demo/static/app.css` | run-name, time and link rules | +4/−2 | `58ca88a1f94e` |
| `tests/unit/test_demo_v1_display.py` | new: 19 functions, 32 cases | 449 lines | `681e29703dde` |
| `tests/unit/test_demo_app.py` | declared, §5 | +5/−5 | `7665a8e7a75e` |
| `tests/unit/test_custom_v2_runs.py` | declared, §5 | +14/−10 | `961df61fa203` |
| `docs/contracts/demo_v1/README.md` | status line | +1/−0 | `b211fd2f46b3` |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | handoff; status line and row; claim row released and one dated sentence | — | — |

**Unchanged, verified by hash against the pre-slice inventory:** every `src/verilog_copilot/` file (including `live_inspection.py`, `live_service.py`, `rtl.py`, `custom_spec.py`), `demo/jobs.py`, `demo/static/app.js`, every other test file and every contract example file.

## 8. Limitations

- **No real described-circuit run, and no browser.** The pages were exercised through the loopback server and HTML assertions only; a native walkthrough is V1-E.
- **The "Back to Describe" link** is "Back to workspace" until V1-D2 creates the Describe tab; both go to `/`.
- **Exit status** is shown only for the current server's latest command, because exit codes are not stored with runs; after a restart no run page shows one.
- **Mock titles** are tested with substituted views; the five real saved runs (two mock) were read through the real code (§6).
- **The binding check `spec.to_task_spec() == task`** is stricter than the inspector's own task-id comparison. A record that binds by id but not by task already fails V1-C2 inspection, so this is defence in depth and has no separate failing fixture.
- **Two runs with one label, one outcome and the same finishing minute** have identical rows apart from their link targets. Opening either shows its run id in the folded details. Seconds are not shown.
- **Live registry runs are titled "4-bit adder (verified example)"** whatever their verdict, as contract §9 specifies: the name says which task it is, and the badge beside it gives the outcome.

## 9. Corrections made before review

A self-check before release found five problems, fixed under the same claim (the ROADMAP row was set back to active, then released again):

1. **A date-dependent assertion.** `test_history_names_each_kind_of_run` expected "Dec 5, 2026" for a service-written run, which would fail on any later day. It now compares with `history_time` of that run's own `finished_at`, and asserts the folder-stamp time is absent.
2. **A false note.** A model-selected run that kept no code (not sent, provider failure, extraction error) said "the generated code did not give a readable interface". It now says `NO_CODE_KEPT` (new `ports_note` field; test 4a; mutation M11).
3. **Two test claims stronger than the tests.**
   - The repeated-label runs finish within seconds, so they differed only by outcome; test 12a now pins the time difference, and §8 states the same-minute limitation.
   - The window test's beyond-window rows were empty directories, so a manifest read could not have been detected. They are now real v2 runs whose labels would show; M12 shows the test now catches a manifest read.
4. **`history_time` could raise.** `astimezone` raises `OverflowError` at the edges of the datetime range; it is now caught, with two new cases.
5. **Wording.** The M10 description and the environment note in §6 now say exactly what ran.

The new file went from 28 to 32 cases; the counts in §4, §6 and §7 are the final ones.

**Next:** Codex review of V1-D1. Then V1-D2 (tabs, Describe, job view, routes, navigation) under its own claim.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

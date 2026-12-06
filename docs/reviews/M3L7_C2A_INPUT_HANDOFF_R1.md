# M3 Live Demo L7 — Slice C2a (Custom Input Path in the Demo) Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:**

- [M3L7_C1C_CLI_REVIEW_R1.md](M3L7_C1C_CLI_REVIEW_R1.md) §5: next is C2, the custom form plus source-aware display and downloads, replacing the guard;
- [custom_spec_v1](../contracts/custom_spec_v1/README.md) §8.1–§8.3 and the §9.9 rows for the input path.

**Earlier handoff (unchanged):** [C1c R1](M3L7_C1C_CLI_HANDOFF_R1.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline, with fake children only. It awaits independent Codex review and is not an approval.

## 0. Declared split: C2 becomes C2a (this slice) and C2b

The contract's §10 lists C2 as one slice. To keep slices small, it is split here, and the claim row says so:

- **C2a (this slice): the input path.**
  - `start_custom`;
  - the "Describe a circuit" form;
  - the `/jobs` transport limits and field allowlist;
  - the §8.3 error policy;
  - custom job labels, exit meanings and cancel.
- **C2b (next): the display, §8.4.**
  - the source-aware run view and §7 headlines;
  - the custom result, code and downloads;
  - the recorded-list entries;
  - `demo/README.md`;
  - removal of the C1c interim guard and replacement of its two interim tests.

**Until C2b, the C1c guard stays in force.** A finished custom run started from this page therefore shows NO VERDICT with the C1c notice, and never PASS, FAIL or UNKNOWN. `demo/views.py` is unchanged in C2a.

## 1. What this slice delivers

| Item | Where | Behavior |
| --- | --- | --- |
| `start_custom(spec)` | `demo/jobs.py:175`; `custom_live_config` `:98`; `_write_new` `:106` | The same live conditions as `start_live`: `--live-session`, the key in the server's environment and the SDK. It refuses anything that is not a `CustomSpec`. In the job directory it writes `custom_spec.json`, holding the canonical record bytes (§4.1), and `live_config.json`, a generate-only config with the spec's task id, the default profile, limits and spend, and no execution profile. Both are written with `O_CREAT\|O_EXCL\|O_NOFOLLOW` and mode 0600. The child is **exactly** `python -m verilog_copilot live-generate --config … --spec … --session … --ledger-dir … --allow-paid-call`, never `live-verify`. It inherits the key, as a live child does. The job kind is `custom`, and its run is named `custom-<stamp>-<hex>`. |
| Custom exit meanings (§7) | `demo/jobs.py:58`, `:319` | For `kind == "custom"`: <br>• 1 is "output rejected before any verification"; <br>• 3 is "generated, not verified, or no usable reply"; <br>• **0 is "impossible for a custom run; shown as an inconsistency"**; <br>• 2, 130, 143, 129 and −9 keep their existing meanings. <br>Live and mock jobs keep `EXIT_MEANINGS`. |
| "Describe a circuit" tab (§8.1) | `demo/app.py`: `MODES` `:75`, `MODE_TABS`, `custom_panel` `:486`, `custom_field` `:466` | It is offered only when live runs are available; otherwise it shows "Custom runs are unavailable" with the reason, and no form. <br>**Fields:** description, module name, ports, optional clock and optional reset. Each has a visible `<label>` and help text, referenced by `aria-describedby`, plus a visible ports example. <br>**Length hints:** `maxlength` is only a hint; the server decides. <br>**Confirmation:** the existing paid wording plus "Your description is sent to the Claude API and stored in this demo's runs directory. Do not include secrets." <br>**Button:** "Generate with Claude". A collapsed "Settings, budget and what is stored" section follows. <br>The custom tab has its own heading: "Generate Verilog from a description … never PASS or FAIL". The other three tabs keep theirs, which a test checks. |
| `/jobs` transport (§8.2) | `do_POST`, `demo/app.py:815–836` | 1. The path is known first. A `Content-Length` that is missing or malformed (411), negative, or above **32 KiB for `/jobs`** or 4 KiB elsewhere (413) is refused **before anything is read**. <br>2. Exactly that many bytes are read; a non-ASCII raw body is 400. <br>3. `parse_qs` runs with `strict_parsing`, `max_num_fields=12` for `/jobs` (8 elsewhere), and **`errors="strict"` UTF-8 percent-decoding for `/jobs`**. `/cancel` keeps `"replace"`, unchanged. <br>4. **Only a `mode=custom` form may exceed 4 KiB.** Any other `/jobs` body over 4 KiB still gets the existing 413. Before C2a it was refused before anything was read; it is now refused after reading and parsing at most 32 KiB, because §8.2 notes that "only the byte length is known before reading" and the mode is inside the body. The status, message and outcome for mock and live are unchanged. <br>5. Duplicate fields are refused (400, existing). <br>6. `/jobs` fields must come from a fixed allowlist: `token`, `nonce`, `mode`, `sequence`, `confirm` and the five spec fields. Anything else is 400, "The form could not be read." <br>7. Then the token, path and nonce checks, unchanged. <br>Every transport refusal reuses an existing generic message and reflects nothing. |
| Field errors (§8.3) | `custom_submission` `:435`; POST branch `:862` | `CS.from_form` validates all five fields. Missing confirmation is a field error too, so typed text is not lost. On any error the response is **422**: the custom tab is rendered again with the notice "The form has problems, so nothing was started…" and the fixed messages next to each failing field (`aria-invalid`, `aria-describedby`). It carries a **fresh nonce**, the same token and the same CSP. **Nothing is written and nothing is started**, because no job directory exists before `start_custom`. |
| Credential-like and unsafe text (§8.3) | `CLEARED_MESSAGES` `:424` | `from_form` runs its credential (`secret_like_problems`) and control-character checks on **every** field before any other rule. A flagged field is **cleared** and gets the fixed message, either "This field looks like it contains a credential; it was cleared. Remove it and try again." or the control-character equivalent. Every other value has passed both checks, so it is display-safe, and it is shown again **escaped**. The other fields' INVALID messages are C1a's fixed, non-echoing texts. Problems for non-form fields are shown at form level. |
| Custom job in the panel | `job_panel`, `JOB_KINDS` `:227` | The panel labels the job "Custom · Live Claude". It shows the reservation note while running and the exit-2 ledger guidance like a live job, and says "The stored outcome below comes from the inspected evidence; nothing was compiled or simulated." Cancel returns to `?mode=custom` (`:850`). |
| Fixed-task wording | `task_html` (`:317`) | The disclaimer now reads "This tab runs this one fixed task; custom circuit descriptions are not supported yet **for verification**. To generate code for your own circuit (never verified), use Describe a circuit." The pinned phrase stays true, and the existing test passes unmodified. |
| Styles | `demo/static/app.css` | Text inputs and textareas (44 px minimum, monospace for identifiers and ports), the ports example, and inline errors with an icon and text, never color alone. |

**Behavior changes for existing modes, both deliberate:**

- A `/jobs` post with an unknown field is now 400. No form on the page sends one.
- A `/jobs` post with invalid UTF-8 in its percent-encoding is now 400. Previously the bytes became U+FFFD and failed later, for example as an unknown sequence.

`/cancel` is unchanged. **All 106 existing `test_demo_app.py` tests pass unmodified**, including the `big` 413 row.

## 2. Contract rows: claimed status

| Contract row | Claimed | Evidence (appended tests in `tests/unit/test_demo_app.py`, from line 952) |
| --- | --- | --- |
| §9.9 the existing protections cover `mode=custom` | **Done** | `test_the_existing_protections_cover_custom_posts_and_reflect_nothing` (10 rows). Each sends a full custom form whose description carries a marker and whose ports carry a credential sentinel. The rows: a foreign Origin, `Origin: null`, cross-site and same-site `Sec-Fetch-Site`, multipart and JSON content types, a foreign Host, no token, a bad token, and a used or forged nonce. Each gets the existing status (403, 415, 421 or the 303 "duplicate" redirect). Neither value appears in the body, the headers or the server's stdout and stderr (`capfd`), and nothing starts. |
| §8.1 mode offered only when live is available | **Done** | `test_the_custom_form_is_offered_only_when_live_runs_are` (3: no session, no key, no SDK), which includes a hand-made POST redirected as unavailable with nothing started. `test_the_custom_form_has_labelled_fields_and_the_paid_confirmation`. |
| §4.3/§8: jobs start only through `live-generate --spec` | **Done** | `test_a_valid_custom_form_starts_the_reviewed_live_generate_command`: <br>• the argv, the session and ledger, and the env key; <br>• the spec file equals the canonical bytes, and `from_record_json` accepts it; <br>• the config is `generate_only` with the custom id and no profile; <br>• the output directory is new; <br>• both files are 0600 and hold no key. <br>`test_different_descriptions_reach_different_spec_files`. `test_the_vector_form_is_the_contract_vector`. |
| §8.2 limits and order | **Done** | `test_the_largest_legal_form_fits_the_jobs_limit_and_starts`: a 4,000-byte emoji description and 4,096 bytes of port text (tab-padded), whose encoded body lies between 4 KiB and 32 KiB, starts a job. <br>`test_transport_errors_are_generic_and_reflect_nothing` (10 rows): a duplicate field, invalid or truncated UTF-8, an unknown field, too many fields, a raw non-ASCII body, a malformed body, `Content-Length` over 32 KiB (sent without a body: refused before reading), negative, or not a number. Each gets the generic status and message, the marker value never appears, and nothing starts. <br>`test_only_a_custom_form_may_exceed_the_old_limit`: live and mock bodies over 4 KiB give 413, and `/cancel` keeps 4 KiB. |
| §8.3 field errors | **Done** | `test_a_field_error_re_renders_the_form_and_starts_nothing` (22 rows): <br>• empty, whitespace-only, over 2,000 code points, over 4,000 bytes, a marker line; <br>• a reserved word, the `custom_` prefix, an invalid identifier; <br>• inout, `[0:0]`, `[64:0]`, no output, 33 ports, duplicate names, non-ASCII, over 4,096 bytes; <br>• a missing, output, wide or signed clock; reset equal to clock; <br>• missing confirmation. <br>Each gets 422, the message in that field's error list, `aria-invalid`, a fresh nonce and the same token, and nothing started. An unrelated display-safe value (`counter4`) is shown again. The consumed nonce then gives "duplicate", and the fresh one starts exactly one job. <br>`test_a_hostile_display_safe_value_is_shown_again_escaped`: `</textarea><script>…` comes back escaped. |
| §8.3 credential and control text | **Done** | `test_credential_like_text_is_cleared_and_never_reflected` (all 5 fields): the fixed message, the field cleared, and the sentinel absent from the response body, the headers and the server's stdout and stderr (`capfd`; the log line is only `POST /jobs -> 422`); nothing written. <br>`test_control_characters_clear_the_field` (7: BEL, C1 NEL, DEL, ESC, NUL, TAB in clock, LF in reset). |
| §9.9 refresh and navigation start nothing; one job | **Done** | `test_get_and_refresh_of_the_custom_tab_start_nothing`, which includes a resubmitted form as "duplicate". `test_a_custom_form_cannot_start_a_second_job`: the form is disabled while a job runs, and a POST gets "busy". |
| §7 exit statuses in the panel | **Done** | `test_a_finished_custom_job_uses_the_custom_exit_meanings` (exits 3, 1, 0 and 130). `test_a_refused_custom_job_names_the_ledger`. `test_cancelling_a_custom_job_stays_on_its_tab_and_keeps_the_reservation_note`. |
| §9.10 credentials | **Done** | `test_the_key_never_appears_on_the_custom_pages`, which includes a 422 page and a child that prints the key. `test_start_custom_refuses_without_a_validated_spec_or_live_conditions`. |
| §8.4 display, headlines, downloads, recorded list | **Deferred to C2b** | The C1c guard keeps custom runs neutral meanwhile; this is verified in the rehearsal (§3). |

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2a`. Every pytest command ran with `ANTHROPIC_API_KEY` unset, and no network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt0 tests/unit/test_demo_app.py`, **before** any test was appended, with the new `jobs.py`, `app.py` and `app.css` | **106 passed**: every existing demo test, unmodified. |
| The same command on the final file (`--basetemp $S/bt2`) | **180 passed**: 106 existing plus 74 new. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml` (the default full suite, on the final bytes in §4) | **2716 passed**, 0 failures, errors or skips, exit 0 (263.9 s), according to the junit file: C1c's 2642 plus the 74 new cases. An earlier full run (`$S/full.xml`), before the 10-row protections test, gave 2706 passed (`test_demo_app` 170, `test_cli_live` 76). It includes the existing reviewed live and isolated integration cases (mocked providers), some of which execute Docker and Icarus on reviewed fixtures. |
| **Mutation controls.** `$S/mutate.py` applies one mutation to a scratch copy of `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts`; then `pytest tests/unit/test_demo_app.py` runs in that copy. | The mutations ran before the 10-row protections test was appended, and they were **not rerun** with it. That test exercises checks that existed before C2a and refuse the request before any mutated line runs, so it is expected to pass under all six; this is reasoning, not an executed result. <br>**`replace-decoding`** (`/jobs` percent-decoding with `errors="replace"`): 2 failed, invalid-utf8 and truncated-utf8. <br>**`no-clearing`**: 12 failed, all 5 credential rows and all 7 control-character rows. The first loop printed no summary, because the test ids contain control characters, which made `grep` treat the output as binary. It was rerun on its own, and the count is from the plain output. <br>**`no-allowlist`**: 1 failed, unknown-field. <br>**`no-small-cap-for-other-modes`**: 2 failed, the existing `big` row and the old-limit test. <br>**`verify-command`** (`live-verify` in `start_custom`): 1 failed. <br>**`no-confirm`**: 1 failed, the confirmation row. |
| **HTTP-level rehearsal.** `$S/rehearsal/rehearse.py` runs the real `DemoApp`, `make_server` and `JobManager` over HTTP. The job manager uses `python=$S/rehearsal/fake-python`, whose child runs the **real CLI** with `cli._live_provider` replaced by the suite's `FakeProvider(text=COUNTER)`. The ledger, runs and work directories are in scratch. The server's environment had a dummy, non-credential key value only so the live checks pass; the fake child never sends it. | • **Credential form:** 422; the secret is absent from the response, and the description field was cleared with the fixed message. <br>• **Valid form:** 303 to `/?mode=custom&notice=started`. The child argv was `live-generate --config live_config.json --spec custom_spec.json --session rehearsal-c2a --ledger-dir … --allow-paid-call`. <br>• **Job:** kind `custom`, exit **3**, "generated, not verified, or no usable reply". The panel said "Custom · Live Claude command finished…; nothing was compiled or simulated." The CLI output showed the `source:` line, `stop: generated_not_verified`, `verdict: unknown` and 1 inference call. <br>• **Run page:** the C1c interim NO VERDICT notice (intended until C2b). <br>• `inspect_live_run` on the stored run: complete, `unknown`/`generated_not_verified`, `task_source.kind` `custom`. <br>• `grep` for the secret in the server log, the job output and every runs, work and ledger file: 0 matches. <br>• "estimate 728 µUSD" in the output is the fake provider's token counts priced into the **scratch** ledger; nothing was spent. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full suite) | Printed nothing (exit 0): no worker container remains. |

**Not done: an in-browser rehearsal.** No browser tool is available in this session, so the rehearsal is HTTP-level only. Keyboard order, focus rings, dark mode and the rendering of error lists were not inspected visually.

A browser rehearsal can use the same **fake child**. `$S/rehearsal/serve.py` serves the real demo with the fake-child job manager and scratch directories until Ctrl-C:

```sh
cd /Users/ycw/Desktop/Capstone
env -u ANTHROPIC_API_KEY .venv/bin/python $S/rehearsal/serve.py $S/rehearsal 8799
```

Then open `http://127.0.0.1:8799/?mode=custom`. A five-second smoke start of this launcher served the custom tab with its form. **Use only the custom tab with this launcher.** Its dummy key also enables the Live Claude adder4 tab, whose child would be the real `live-verify` with the fake provider. That makes no API call, but it queries the local Docker runtime and could run the isolated worker. **`python -m demo.app --live-session …` with a real key would use the real child and make paid calls, so it is not suggested before C3 is authorized.**

## 4. Files changed in this slice

| File | Change | SHA-256 after |
| --- | --- | --- |
| `demo/jobs.py` | `start_custom`, `custom_live_config`, `_write_new`, `CUSTOM_EXIT_MEANINGS`, per-kind snapshot meaning, docstring | `cf32fe8ae46f0ae60146d1defa0727992dee5a0870c4742f18ea49668af18cbb` |
| `demo/app.py` | The custom tab, form and submission; `/jobs` limits and allowlist; job-panel kinds; cancel map; custom heading; one sentence in `task_html`; docstring | `9827b3ffc8586511b4fbff270e99316594d2f44113d7da8c9b10af219a7b69fd` |
| `demo/static/app.css` | Form field, example and error styles | `b6b354b8adb7efeb35b4b6bb71f2d9dcc294d2cc0d4437d0dc9ebb108a21dfff` |
| `tests/unit/test_demo_app.py` | Appended from line 952: 74 cases | `497ef6c1b6abd14383c00341fcc4027faa7b681ad2bbb7980784c0f0d6a5e483` |
| `docs/contracts/custom_spec_v1/README.md` | Status line only (C1c approved; the C2a/C2b split; C2a awaiting review) | `3a19475fc1ed1f7d4bf247535eddfab2563ca64319b4a46afe34e6016ee2401a` |
| `docs/reviews/M3L7_C2A_INPUT_HANDOFF_R1.md` | This handoff | (new) |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | Index status line and row; the claim row and one dated sentence | |

The pre-edit copies are in `$S/*.before`. Their SHA-256 prefixes are `0bd485cc…` (`jobs.py`), `763d881c…` (`app.py`), `6dd5c9f1…` (`app.css`), `86985ae4…` (the test file) and `b9b0cac1…` (the contract). `demo/views.py`, `demo/static/app.js`, `demo/README.md`, the CLI, the service, the inspector, the models, the fixtures, the ledger and the runs are unchanged.

## 5. Limitations

- **The display is C2b.** A finished custom run shows the C1c NO VERDICT notice, not "Generated — not verified" or the code. The run's code can be read from the run directory but not on the page.
- **Busy and unavailable redirects lose the typed text,** as the existing live and mock redirects do. Field errors and a missing confirmation keep it, through the 422 re-render.
- **`maxlength` counts UTF-16 units in the browser.** A description that fits the server's 2,000 code points might need more units when it contains emoji. In that case it is the browser that cuts the text, and the server still decides. §8.2 already states that `maxlength` is a hint.
- **No in-browser check** (see §3). The JavaScript is unchanged; the status poller lists `request.json`, `response.json` and `candidate.json` stages, which a custom run produces.
- **No real model output, and no paid call.** C3 needs separate authorization.

## 6. Next bounded task and ownership

**Next:** Codex review of C2a. After approval, **C2b** gets its own claim: the §8.4 display in `demo/views.py` and `demo/app.py` (the source label, the §7 headline, the description and ports, the code with the "Not compiled, simulated or checked" note, the rejected-output label, and the recorded list), plus `demo/README.md`. C2b removes the C1c guard and replaces its two interim tests, as the C1c handoff stated.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

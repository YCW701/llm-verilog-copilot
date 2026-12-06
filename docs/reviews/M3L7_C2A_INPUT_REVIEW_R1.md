# M3 Live Demo L7 — C2a Custom Input Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2a input form, job launch and POST/error handling  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED — C2a only**  
**Handoff:** [M3L7_C2A_INPUT_HANDOFF_R1.md](M3L7_C2A_INPUT_HANDOFF_R1.md)  
**Previous applicable review:** [C1c review R1](M3L7_C1C_CLI_REVIEW_R1.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

The form, safe field-error rendering, custom job configuration and generate-only CLI launch are substantially implemented. Independently reproduced **2716 full-suite passes with no skips** and **180 demo-suite passes**. However, two Important input-contract defects remain:

1. **I1:** malformed percent escapes are accepted as literal description text, allocate files and start a custom job instead of producing the required generic transport refusal.
2. **I2:** the rendered description field's `maxlength=2000` measures UTF-16 units and excludes valid descriptions within the server's 2000-code-point/4000-byte bounds. The handoff acknowledges this as a limitation, but calling an enforced client maximum a hint does not preserve the contract's valid input range.

Fix these before C2a is approved and before dependent C2b work edits the same `demo/app.py`. No observed execution-isolation bypass, false functional PASS, actual paid request or credential disclosure is alleged by these reproductions.

The declared C2a/C2b split is reasonable for review size. Missing final result/code/download presentation is explicitly C2b work, not an additional defect in this input slice. The unchanged C1c guard still withholds custom verdicts/downloads. Full custom-page completion, actual custom model output, live repair and physical FPGA/full M3 remain separate.

## 2. Scope and preservation

Read the current handoff, applicable contract/acceptance rows, prior C1c review and current roadmap ownership entries. Shared rules/specification/architecture/decisions/roles are unchanged from the last independent review inventory. Claude's claim is released; this review claims only its new report, history index and required roadmap entries.

Compared the working tree to the C1c review's saved `after.json`: changed only `demo/app.py`, `demo/jobs.py`, `demo/static/app.css`, appended `tests/unit/test_demo_app.py`, contract status line, index and roadmap; added the C2a handoff; no removed file. Independently verified all five pre-edit file copies against the prior reviewer's hashes before reading the diffs. The prior 106-case demo test file is preserved as an exact byte prefix.

Source review confirms:

- `start_custom` uses fixed default profile/limits/spend, generate-only, no execution profile and only `live-generate --spec`; private spec/config files use exclusive/no-follow creation and mode 0600. Existing child lifecycle and one-job lock are reused.
- Form values pass the approved parser before a job is created. Credential/control fields are cleared; safe values and fixed field messages are escaped; errors re-render with a fresh nonce.
- Host/origin/token/nonce and confirmation checks remain. `/jobs` accepts at most 32 KiB/12 fields and preserves the 4 KiB limit for non-custom modes; `/cancel` retains its existing behavior. Unknown fields and invalid UTF-8 are now refused. I1 qualifies the claimed transport completeness.
- Live/mock exit meanings are preserved; custom exit meanings do not promise verification. CSS additions follow the existing tokens/layout.
- `demo/views.py`, C1c guard, JavaScript, CLI, service, inspector, models, provider adapters, trusted fixtures and execution gates retain their approved hashes.

No application/test edits, new dependencies, image build/pull, paid/API request, FPGA work, commit, push or tag change by this review. Original run files and historical reports are preserved; HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 3. Independently executed validation

Existing local environment; `S=/private/tmp/capstone-c2a-review-1afqj576`. API key removed and bytecode/cache writes disabled. Localhost/process-table/Docker permissions were provided for the existing offline integration suite. Children/providers remain fake or mocked.

### Full suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2716 passed, no failures/errors/skips, 263.60 s**, matching the handoff's final count (2642 plus 74). Existing reviewed fixture integrations execute Icarus/Docker; no newly obtained model RTL or actual provider request is implied.

### Focused demo suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" tests/unit/test_demo_app.py
```

**180 passed, no skips, 87.55 s.** Includes all prior 106 and new 74 cases: real local HTTP, fake children, error clearing/no reflection, strict UTF-8, field counts, confirmation, one-job/cancel and guarded display. This is not an in-browser walkthrough.

### Additional independent probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/probes-final-tmp" --junitxml="$S/probes-final.xml" \
"$S/test_review_probes.py"
```

**6 failed / 3 passed, no skips, 6.94 s.** Five failures reproduce I1 via actual HTTP; one reproduces I2 by comparing the actual rendered control to a parser-accepted spec's UTF-16 length. Passing controls verify correctly encoded literal `%`/`%GG` text can start, the mixed-Unicode boundary value is stored unchanged when posted directly, and simultaneous secret/control field errors clear both unsafe fields while retaining escaped safe text and starting nothing.

The first eight-case version produced **6 failed / 2 passed, 6.29 s**; the final run adds the server-acceptance positive control. No failing assertion was relaxed and no repository code changed. `probes.*`, `probes-final.*` retain the outputs; `malformed-starts.json` records the five generated scratch spec descriptions/job inventories.

### UI/UX and browser evidence limits

Applied UI/UX Pro Max with the targeted local query `error summary validation --domain ux`. Verified its returned guidance concerned focusable error summaries, retained safe input and validation timing. Source review finds explicit labels, helper/error associations and text alongside error icons; safe re-population is exercised by HTTP tests. This guidance is advisory, not a new architectural decision or evidence of a full accessibility audit.

Attempted a temporary fake-child preview with a dummy non-credential key, separate scratch run/work/ledger directories and no API path. A first launcher invocation lacked its scratch parent directory; created that directory and successfully launched the preview. Computer-use browser access returned **“The browser access host is unavailable.”** No browser tab, screenshot, paste, keyboard, focus or responsive-layout result was obtained. The preview was then stopped (exit 0). No personal demo server was changed.

I2's **rendered attribute and server acceptance are independently verified**; actual native-browser truncation/validation behavior is an inference from `maxlength` semantics, not an observed browser interaction in this round. Require a fake-child browser check when available before claiming that interaction tested.

No separate no-host-Icarus/SDK-hidden full suite, actual model request, paid rehearsal or FPGA demonstration ran here. Claude's six mutation checks and fake-provider end-to-end rehearsal were read as implementer evidence, not independently repeated or claimed as new reviewer evidence.

After the full suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**: no labelled worker containers remain.

## 4. Findings

### M3L7-C2A-R1-I1 — Important: malformed percent escapes start jobs

**Status:** verified, unresolved.  
**Reference:** [demo/app.py:825](../../demo/app.py#L825), POST form parsing. [Contract §8.3](../contracts/custom_spec_v1/README.md#83-error-policy-i3-normative) explicitly treats invalid percent-encoding as a generic transport error with no request reflection, file writes or job start.

**Reproduction:** obtain a fresh page token/nonce, construct an otherwise valid custom POST with confirmation, then replace its encoded description with raw text containing each of `%`, `%2`, `%GG`, `%G1`, `%1G` followed by the same harmless marker. Send the ASCII body as `application/x-www-form-urlencoded` over local HTTP.

**Expected:** generic HTTP 400, no reflected marker, no job allocation/files/provider path. **Actual:** all five return **303 `/?mode=custom&notice=started`**. Each creates `custom_spec.json`, `live_config.json` and `output.log` and launches the fake child. The saved descriptions are `Read%MARKER`, `Read%2MARKER`, `Read%GGMARKER`, `Read%G1MARKER`, `Read%1GMARKER`. Real paid calls were not made; these tests replace child execution.

**Cause:** `parse_qs(strict_parsing=True, errors="strict")` does not validate `%HH` syntax. Strict parsing addresses form structure and strict errors address decoded UTF-8; malformed escapes remain literal text. That literal text passes description validation, so processing reaches `start_custom`.

**Consequence:** transport that the contract requires rejecting proceeds to files and a live-job launch. In normal live configuration, such an accepted job can reach the paid CLI; that consequence is inferred from the unchanged launch path, not a paid experiment. Existing token/origin/confirmation protections are not bypassed.

**Recommended fix:** after bounded ASCII body reading and **before** `parse_qs`, validate that every raw `%` is followed by exactly two ASCII hex digits. On failure return the existing generic 400 without consuming the nonce or starting anything. Validate the raw encoding once; do not reject a literal percent sequence in already-decoded description text. Preserve `/cancel`'s assigned behavior, all body/field bounds and the current strict UTF-8 handling. No new parser framework is needed.

**Missing tests:** the current transport rows test invalid/truncated UTF-8 but omit malformed percent syntax. Add public HTTP cases for all five escapes and assert no run/work/ledger/job side effects or reflection. Add controls for valid `%25`, literal decoded `%GG`, valid multi-byte UTF-8 escapes and a valid resubmission with the unconsumed nonce.

### M3L7-C2A-R1-I2 — Important: client maximum excludes legal Unicode specs

**Status:** rendered mismatch and server acceptance verified; native browser interaction untested.  
**References:** [demo/app.py:419](../../demo/app.py#L419) (`CUSTOM_HINT_LIMITS`), [demo/app.py:470](../../demo/app.py#L470) (rendered `maxlength`); contract §8.2 and acceptance §9.1–§9.2 (Unicode preservation and valid boundaries). Handoff §5 discloses the limitation but does not resolve it.

**Reproduction value:** `"a" * 1334 + "😀" * 666`.

- 2000 Unicode code points, 3998 UTF-8 bytes: the shared parser accepts it.
- 2666 UTF-16 code units.
- The actual page emits `<textarea id="cs-description" … maxlength="2000" …>`.
- Posting the complete value directly starts the fake job and stores the exact original description, proving that the server accepts it without loss.

**Consequence:** native text-entry length handling can truncate/prevent this legal specification before submission; calling the attribute a hint does not make the browser count code points. The page can therefore prevent users from supplying a supported specification or send a shortened description. Actual paste behavior was not executed because browser control was unavailable; do not cite this report as a browser reproduction.

**Recommended fix:** remove the description's HTML maximum or use a deliberately permissive UTF-16 ceiling that admits every legal server value (for example 4000 units). Keep the **server** limits exactly 2000 code points/4000 UTF-8 bytes. Other field hints can retain their appropriate limits. Do not raise semantic limits or add a Unicode-counting framework merely to fix this attribute.

**Missing tests:** the existing largest form uses 1000 emoji (exactly 2000 UTF-16 units), so it misses this mismatch. Add mixed ASCII/non-BMP boundary cases and verify generated markup does not impose the smaller ceiling; retain parser/direct-HTTP round-trip controls. With browser access, type/paste the full legal mixed string and verify it reaches the canonical spec unchanged; over-limit input must still get the server's 422 refusal.

No Critical finding or additional code finding was established. Both fixes fit a small correction batch in the current form/POST code.

## 5. Previous issue tracking and remaining scope

| Prior issue / obligation | Status | Evidence / limitation |
| --- | --- | --- |
| C1b I1 custom artifact layout | **Fixed; closure retained** | Inspector/tests unchanged; full suite includes its permanent regressions. |
| C1c CLI spec boundary, pairing, early verify refusal | **Fixed / retained** | CLI and supporting modules unchanged; full suite passes. |
| C1c interim custom display guard | **Retained** | `demo/views.py` unchanged; prior guard regressions pass in the full/demo suites. |
| C2 form/private spec file/custom CLI launch and secret-safe 422 errors | **Implemented with I1/I2 unresolved** | 180 demo tests plus independent controls; no API behavior claimed. |
| C2b source-aware result/recorded display and downloads | **Deferred by declared split** | Guard still shows NO VERDICT. Final result/code/download UI and `demo/README.md` remain C2b work. |
| Browser accessibility/keyboard/narrow-layout evidence | **Untested this round** | Browser host unavailable; source/HTTP checks are not a visual audit. |
| Actual custom API output, actual live repair, FPGA | **Separate, incomplete evidence** | No paid/custom model or physical result produced by this review. |

Retaining the existing labels, helpers and cleared-field policy is useful; do not replace this form with a framework or a large redesign to resolve the findings. Team adoption of pending proposals and unchanged spending/isolation policies remain separate from technical approval.

## 6. Prioritized correction and re-review acceptance

1. **Fix I1** with a bounded raw-percent syntax check and permanent HTTP regressions. All five original probes must return generic 400 without job/files, while valid encoded literal-percent and UTF-8 controls continue to work.
2. **Fix I2** without changing server semantic limits. Legal mixed-Unicode strings must fit the rendered control and survive a direct submission unchanged. Add a browser paste/typing check with fake children when tooling is available; explicitly report any unexecuted browser checks.
3. Run the affected demo tests and full offline regression with required integration access, verify cleanup, save a new uniquely named correction handoff and release exact-file ownership. Preserve old reports and all unrelated source/tests/fixtures.
4. Codex re-review must reproduce the six previous failures as passes, verify regressions detect the reviewed source, retain all current safety/reflection controls and confirm the input path still launches only generate-only CLI. Then C2b may depend on C2a under a separate claim. Optional paid C3 needs its own authorization.

Reviewer edits only: this report, `docs/reviews/README.md` and required `docs/ROADMAP.md` status/ownership entries. No application/test modifications or Git publication.

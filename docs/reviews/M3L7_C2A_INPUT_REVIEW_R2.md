# M3 Live Demo L7 — C2a Input Correction Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2a correction; percent transport and Unicode client limit  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested C2a code/HTTP scope**  
**Handoff:** [M3L7_C2A_INPUT_HANDOFF_R2.md](M3L7_C2A_INPUT_HANDOFF_R2.md)  
**Previous review:** [M3L7_C2A_INPUT_REVIEW_R1.md](M3L7_C2A_INPUT_REVIEW_R1.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

**Both Important R1 findings are independently verified fixed.** All six former failing assertions and the three original positive controls pass without changing the reviewer probe source. Malformed raw percent syntax is refused before parsing/token/nonce/job handling, while correctly encoded literal percent and UTF-8 text remain accepted. The rendered description maximum now admits all legal Unicode values without changing the server's semantic limits.

No new blocking code defect was established. **C2b may proceed under its own exact-file claim.** Minor verification follow-up **M3L7-C2A-R2-N1** remains: complete the fake-child browser interaction/rehearsal when reviewing the finished C2b presentation. HTTP/markup checks establish the code corrections; they do not establish a successful native browser paste, keyboard, focus or responsive-layout test.

This is scoped technical approval, not full C2, actual custom-model output, custom simulation/repair, real live-repair evidence, physical FPGA/full M3, team adoption of proposals or authorization for paid C3.

## 2. Source inspection and preservation

Read the correction handoff, R1 findings and acceptance criteria, current contract and ownership/status records. Normative project documents, agent rules and UI/UX guidance already read remain unchanged from the previous reviewer snapshot.

Compared against R1's saved `after.json`. Only `demo/app.py`, appended `tests/unit/test_demo_app.py`, roadmap/index and the new correction handoff changed; no removed file. Independently verified the supplied R1 source copies against the reviewer's hashes before diffing or using them for old-source tests:

- App: `9827b3ffc8586511b4fbff270e99316594d2f44113d7da8c9b10af219a7b69fd`.
- Tests: `497ef6c1b6abd14383c00341fcc4027faa7b681ad2bbb7980784c0f0d6a5e483`.

All prior test bytes remain an exact prefix. The app diff is limited to `import re`, the fixed-lookahead regex, its `/jobs` raw-body check and the description's HTML maximum/comment:

- [app.py:77](../../demo/app.py#L77): `r"%(?![0-9A-Fa-f]{2})"` identifies a literal raw `%` without two following ASCII hex digits. Fixed lookahead over an already bounded ASCII body; no unbounded parser recursion or backtracking mechanism added.
- [app.py:832](../../demo/app.py#L832): read/decode once, reject malformed raw syntax before `parse_qs`, using the same generic 400 handler. The decoded text is not scanned a second time. `/cancel` bypasses this new check, retaining its assigned behavior.
- [app.py:426](../../demo/app.py#L426): description maximum is 4000 UTF-16 units. Each of at most 2000 legal code points contributes at most two units, so no legal value is blocked by this hint. Server checks remain 2000 code points/4000 UTF-8 bytes; ASCII-field limits unchanged.

Jobs, views, CSS, JavaScript, CLI, service, inspector, models, parser, fixtures and execution gates retain their prior hashes. The C1c display guard remains. No source/test change by the reviewer. Historical reports, original run files and Git refs are preserved; HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 3. Independently executed tests

Existing environment, no dependency installation or image build/pull. Scratch `S=/private/tmp/capstone-c2a-r2-review-me55azh2`. API key removed and bytecode/cache writes disabled; localhost/process-table/Docker access supplied where existing offline integration tests require it. Providers/children remain fake or mocked; no actual model request or paid call.

### Current demo plus all original reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_app.py \
/private/tmp/capstone-c2a-review-1afqj576/test_review_probes.py
```

**218 passed, no skips, 107.42 s**: 209 demo tests plus all nine unchanged R1 reviewer probes. This reproduces closure of the five malformed-escape cases and the rendered Unicode mismatch, retaining the three positive controls.

New permanent tests cover 24 malformed escapes across description/ports/body end/field name, bounded generic/no-reflection errors with no job/work/run/ledger effects, resubmission using the unconsumed nonce, three encoded-percent/UTF-8 positive cases, full mixed-Unicode round-trip, and unchanged server rejection of over-2000-code-point or over-4000-byte text.

### Full offline regression

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2745 passed, no failures/errors/skips, 283.52 s**, independently reproducing the handoff count (2716 plus 29 new cases).

Existing worker/tool integrations use reviewed fixture texts and mocked providers. No new model RTL execution is established. No separate SDK-hidden/no-host-Icarus full suite or hardware test was run.

### Actual old-source sensitivity

Copied current `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts` into `$S/old-source`, replacing **only the scratch app** with the independently hash-verified R1 source. From that working directory:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest \
-p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/old-tmp" --junitxml="$S/old.xml" tests/unit/test_demo_app.py \
-k 'test_a_malformed_percent_escape_is_a_generic_transport_error or test_correctly_encoded_percent_and_utf8_text_still_starts or test_the_description_control_admits_every_legal_description or test_a_mixed_unicode_boundary_description_round_trips_and_one_more_is_refused'
```

**19 expected behavioral failures / 10 passes / 180 deselected, 17.29 s.** Eighteen malformed value/end cases and the HTML-limit case fail on reviewed R1 source; six malformed field-name cases already fail the old allowlist correctly, and the four encoded/round-trip controls pass. No missing-helper/bootstrap failures were counted. This independently establishes the new tests' sensitivity; it is not a repetition of Claude's full-file 19-fail/190-pass claim. The 180 earlier cases were deselected for this scratch check, while the current-source full/focused suites exercised them.

Logs/XML are `focused.*`, `full.*`, `old.*`; source diff and verified old copies are also in `$S`. Repository application/test files were not mutated for this experiment.

### Browser attempt and cleanup

Rechecked computer-use availability. The browser connector still reported its access host unavailable. A native Safari fallback did expose the custom form's accessibility tree on a newly opened, temporary tab served by a scratch loopback server. That preview used a dummy non-credential key and `FakePopen` for every child, so no API execution path was enabled.

The attempt to click the description field failed with `elementHasNoFrame`; screenshot captures showed blank content and a refresh did not make a usable input frame available. The paste step was not reached. Thus **no successful paste/typing/submit/browser-visual result is claimed**. This is an observed testing/tooling limitation, not evidence that the product itself is blank or that I2 remains unfixed. Closed the review's tab, returning to the existing Start Page and preserving the original tabs; stopped the preview server with exit 0. No personal demo server or account setting was changed.

After the completed suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**: no labelled workers remained.

## 4. Previous issues and remaining follow-up

| ID / obligation | Status | Independent evidence |
| --- | --- | --- |
| **M3L7-C2A-R1-I1 — Important**, malformed percent transport | **Fixed** | Original five HTTP cases now return generic 400 with no job side effects. Permanent tests additionally verify no reflection and nonce reuse; valid encoded literal percent and UTF-8 controls pass. Exact old source fails the affected cases. |
| **M3L7-C2A-R1-I2 — Important**, client Unicode ceiling | **Fixed in code/markup/HTTP scope** | Actual markup now admits the legal 2666-unit value; canonical stored spec equals original input; server still refuses excess code points/bytes. Exact old source fails the new markup regression. Native paste remains unexecuted, as explicitly required to disclose. |
| Prior C1b/C1c closures and execution restrictions | **Retained** | Supporting sources unchanged; current full/demo suites pass, including the guard and safety regressions. |
| C2b final custom result/code/download/recorded display and README | **Deferred to assigned slice** | Interim guard still shows NO VERDICT. Not required to close this narrow correction. |

**M3L7-C2A-R2-N1 — Minor, non-blocking verification follow-up:** complete a fake-child browser walkthrough with usable browser tooling during C2b. Verify the full legal mixed Unicode string reaches the canonical spec unchanged, over-limit field errors remain safe, keyboard/focus access works, and final custom headline/code/downloads use generation-only meanings. The source/HTTP proof closes the C2a code defect and permits dependent implementation; it does not replace the final browser evidence. No extra C2a code refactor is requested for this follow-up.

## 5. Next bounded task and acceptance

Claude may claim **C2b** under the declared split: replace the C1c interim guard with contract §7/§8.4 source-aware results, description/ports, generated-not-verified or admission headlines, code/rejected-output labels, allowed downloads, recorded entries and `demo/README.md`. Preserve fixed-task views, origins/token/nonce/one-job/cancel controls, secrets, budget and generate-only restrictions. Replace only the explicitly interim guard tests when behavior changes; retain the input and safety regressions.

C2b handoff/review must include automated display/download/error tests and the browser follow-up N1 with fake children when possible. Custom results must never claim functional PASS/FAIL or simulation/repair; no new custom HDL execution or paid rehearsal is authorized by this review. Actual custom-model evidence (optional C3) needs a separate budgeted assignment. Actual live repair and required physical FPGA AC13/AC14 still prevent full M3 completion; this report does not close them or adopt team proposals.

**Reviewer documentation only:** new `docs/reviews/M3L7_C2A_INPUT_REVIEW_R2.md`, current index and required roadmap status/ownership entries. No application/test edit, paid/API request, installation, FPGA work, Git commit/push or tag update.

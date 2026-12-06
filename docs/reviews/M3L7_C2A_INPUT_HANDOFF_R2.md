# M3 Live Demo L7 — Slice C2a Correction (Percent Escapes, Description Length) Handoff R2

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L7_C2A_INPUT_REVIEW_R1.md](M3L7_C2A_INPUT_REVIEW_R1.md), findings **M3L7-C2A-R1-I1** and **I2**, and §6 items 1–3. Nothing else.
**Earlier handoff (unchanged):** [C2a handoff R1](M3L7_C2A_INPUT_HANDOFF_R1.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline, with fake children only. It awaits independent Codex re-review and is not an approval.

## 1. The fixes (`demo/app.py` only)

| ID | Change | Where |
| --- | --- | --- |
| I1 | **Malformed percent escapes are a transport error.** For `/jobs`, the raw ASCII body is checked **before** `parse_qs`. A `%` not followed by two hex digits, matched by `MALFORMED_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")`, raises the same `ValueError` path as the other parse errors. The result is the existing generic **400 "The form could not be read."** <br>The check runs before the token and nonce checks, so the nonce is **not consumed**, and nothing is reflected, written or started. The raw encoding is checked once. A literal `%` in decoded text (sent as `%25`) is untouched. `/cancel` is unchanged. The regex makes one fixed lookahead per `%` over a body of at most 32 KiB. | `demo/app.py:77` (pattern), `:833` (check) |
| I2 | **The description's `maxlength` admits every legal description.** HTML `maxlength` counts UTF-16 code units. A legal description has at most 2,000 code points, each of at most 2 units, so the attribute is now `2 * CS.MAX_DESCRIPTION_CHARS` (4,000). <br>The server's limits are **unchanged**: 2,000 code points and 4,000 UTF-8 bytes, enforced by `CS.from_form`. The ASCII-only fields keep their exact limits: module name, clock and reset 64, ports 4,096. | `demo/app.py:426` (with a comment explaining the bound) |

No other source, server limit, jobs, views, CSS, JavaScript, CLI, service, inspector, model, fixture, ledger or run file changed. The hash checks in §3 confirm this for `demo/jobs.py`, `demo/views.py`, `demo/static/app.css` and the contract.

## 2. Issue status

| ID | Claimed status | Evidence (appended tests, `tests/unit/test_demo_app.py` from line 1323; 29 cases: 24 + 3 + 1 + 1) |
| --- | --- | --- |
| M3L7-C2A-R1-I1 | **Fixed (claimed; awaits independent verification)** | `test_a_malformed_percent_escape_is_a_generic_transport_error` (24 cases): the review's five escapes `%`, `%2`, `%GG`, `%G1`, `%1G`, plus lowercase `%g0`, each placed in the description, in the ports, at the very end of the body, and in a field **name**. <br>Each gets 400 with the generic message, and the marker and the description text are absent from the response and from the server's stdout and stderr (`capfd`). There is no `Location`, and nothing is started or written: no run, work or ledger entry. **The same form, correctly encoded with the unconsumed nonce, then starts exactly one job.** <br>Controls in `test_correctly_encoded_percent_and_utf8_text_still_starts` (3): a decoded literal `%GG` (sent as `%25GG`); `100%`, `%2` and `%1G` as literal text; and multi-byte UTF-8 escapes (é, CJK, emoji). Each starts, and the stored spec description equals the input exactly. |
| M3L7-C2A-R1-I2 | **Fixed (claimed; awaits independent verification)** | `test_the_description_control_admits_every_legal_description`: the review's value `"a" * 1334 + "😀" * 666` is 2,000 code points, 3,998 bytes and 2,666 UTF-16 units, and the server accepts it. The rendered `maxlength` is at least `2 × 2,000`, which also covers 2,000 non-BMP characters, and the ASCII fields keep their exact limits. <br>`test_a_mixed_unicode_boundary_description_round_trips_and_one_more_is_refused`: posting that value starts a job, and the stored spec description equals it exactly. One more code point gives 422 "longer than 2000"; 2,000 code points but 4,004 bytes gives 422 "longer than 4000". |

**Against the R1-reviewed source.** In a scratch copy with `demo/app.py` replaced by the R1-reviewed version (`$S/app.py.R1-reviewed`), the file has **19 failed, 190 passed**:

- 18 malformed-escape cases fail: every description, ports and end position.
- The `maxlength` test fails.
- The 6 field-name cases pass even on the R1 source. A malformed name such as `top%GG_module` is not in the allowlist, so R1 already refused it as an unknown field. They are kept as regressions for the new check.
- The round-trip and encoded-percent controls pass on both versions, as expected: the server always accepted those values.

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2a/r2`. Every command ran with `ANTHROPIC_API_KEY` unset, and no network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp $S/bt2 tests/unit/test_demo_app.py` | **209 passed** (209 collected): R1's 180 plus the 29 new cases in §2. |
| The same command in the scratch copy with the R1-reviewed `demo/app.py` (`--basetemp $S/bt-mut2`) | **19 failed, 190 passed**, as described in §2. |
| `shasum -a 256 demo/app.py tests/unit/test_demo_app.py && env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml` (full offline suite) | **2745 passed in 286.55 s, exit 0.** The junit totals are tests 2745, failures 0, errors 0, skipped 0. That is the R1 baseline of 2716 plus the 29 new cases. The hashes printed before the run match §4. |
| `head -n 1320 tests/unit/test_demo_app.py \| shasum -a 256` | `497ef6c1…`, the R1-reviewed hash. **The existing 1,320 lines are byte-identical**, so the new cases are appended only. |
| `diff $S/app.py.R1-reviewed demo/app.py` | Exactly four hunks: `import re` (line 49), the commented `MALFORMED_PERCENT` (lines 75–77), the commented `maxlength` bound (lines 423–426), and the raw check before `parse_qs` in `do_POST` (lines 832–835). Nothing else differs. |
| `shasum -a 256 demo/jobs.py demo/static/app.css demo/views.py docs/contracts/custom_spec_v1/README.md` | `cf32fe8a…`, `b6b354b8…`, `97fa60ce…`, `3a19475f…`. These equal the C2a R1 handoff's recorded hashes for jobs, CSS and the contract, and the C1c handoff's for `views.py`: **unchanged**. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full run) | Empty output, exit 0: **no worker containers were left behind**. |

**Not done: an in-browser check.** No browser tool is available in this session, so pasting or typing the mixed value into a real browser was **not executed**. The fix is verified from the rendered attribute and by direct HTTP submission. The R1 handoff's fake-child launcher can be used for a browser check (`serve.py` in the R1 scratch directory; custom tab only).

## 4. Files changed

| File | Change | SHA-256 after |
| --- | --- | --- |
| `demo/app.py` | `import re`, `MALFORMED_PERCENT` and its check for `/jobs`, the description `maxlength` bound | `c03ae4e843e0b8bc1e9d650cdbbb53df135b873188b796279021480bf3c222ee` |
| `tests/unit/test_demo_app.py` | Appended from line 1323 | `326396ee77bbb987e84c97c3eaea45d9243e9bec8c0c14381be30c51773fa0aa` |
| `docs/reviews/M3L7_C2A_INPUT_HANDOFF_R2.md` | This handoff | (new) |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | Index status line and row; the claim row and one dated sentence | |

The R1-reviewed copies are in `$S`. Their SHA-256 prefixes are `9827b3ff…` (`app.py`) and `497ef6c1…` (the tests), matching the R1 handoff.

## 5. Limitations

- **No browser interaction was tested** (see §3).
- The browser may still cut a description at 4,000 UTF-16 units. No legal description reaches that, and anything longer is refused by the server anyway.
- The C1c guard still governs the display until C2b.

## 6. Next bounded task and ownership

**Next:** Codex re-review of C2a. After approval, **C2b** (the §8.4 display, removal of the guard, and `demo/README.md`) gets its own claim.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

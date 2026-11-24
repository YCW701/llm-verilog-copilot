# M2-C Implementation Handoff — Corrections for Review R1

Date: **November 22, 2026**<br>
Milestone slice: **M2-C — RTL extraction and ANSI-only interface checks**<br>
Addresses: [M2C_EXTRACTION_REVIEW_R1.md](M2C_EXTRACTION_REVIEW_R1.md) (CHANGES REQUIRED), findings **M2C-R1-I1, I2 and I3**, plus the pre-existing integration follow-up **M2C-R1-F1**<br>
Earlier handoff: [M2C_EXTRACTION_HANDOFF_R1.md](M2C_EXTRACTION_HANDOFF_R1.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. Every status below is an implementation claim until independently verified.**

These are targeted corrections.
- **The reviewed sources:** both snapshots matched R1 §2 before editing: `rtl.py` `8df21ac0…` and `models.py` `9ce2a786…`.
- **What changed, by AST comparison against them.**
  - `rtl.py`: `_DECIMAL_RE`, `_parse_port_item`, `_compare_ports` and `validate_interface`, plus the new `MAX_RANGE_DIGITS` constant and an `import collections` in the M2-C section. **No M1 screen definition changed.** The in-suite AST test against HEAD still passes.
  - `models.py`: `check_request`, `check_response` and `check_extraction`, plus the new helper `_utf8_or_none`. No record, field, enum, table or schema change.
- **Unchanged:** the extraction rules, registry and fixtures, contract examples, config, providers, prompts and M1 code.
- **Boundaries:** model-generated RTL execution remains blocked. **M2 is not complete.** No commit, push or tag change.

## 1. Finding-by-finding status

| Finding | Claimed status | Change | Regression tests |
| --- | --- | --- | --- |
| **M2C-R1-I1**: a long decimal range bound raised `ValueError` from `int()` | **Claimed fixed** | Range bounds must match `\d{1,9}` (`MAX_RANGE_DIGITS = 9`) **before** conversion. A longer literal gives `unsupported` ("constant decimal [msb:lsb] with at most 9 digits per bound"). The interpreter's integer limit is not touched. | `test_long_range_literals_are_unsupported_not_exceptions[10, 4301, 5000, 100000]`. Control: `test_nine_digit_bounds_are_still_read_and_compared` (`[999999999:0]` is still a definite range **mismatch**). Existing orientation, signed and non-constant controls are unchanged and pass. |
| **M2C-R1-I2**: an escaped top name (`\adder4`) was reported as not declared, `mismatch` | **Claimed fixed** | `module`/`macromodule` followed by an escaped-name token is recorded as a module declaration marked `escaped`. It counts toward the module total, and it is classified `unsupported` ("escaped module names are not supported") **before** any name comparison, since the escaped spelling may denote the required top. Nothing is renamed or rewritten, and the M1 screen is unchanged (it still rejects backslashes). | `test_escaped_module_names_are_unsupported_not_missing[escaped-top, escaped-no-space, escaped-other-name, escaped-macromodule]` and `test_escaped_module_plus_another_module_is_still_multiple_modules`. Controls in `test_no_module_and_wrong_top_controls_after_the_escape_fix`: prose with no module is still `mismatch`, and an ordinary wrong top name is still `mismatch`. |
| **M2C-R1-I3**: quadratic duplicate-port scan (`names.count` per name) | **Claimed fixed** | One `collections.Counter` pass. Diagnostics stay deterministic (sorted names), and exact port comparison is unchanged. | `test_duplicate_detection_is_single_pass_and_correct_on_large_lists`. It finds exactly the duplicated names in a list of 20,000 ports plus 3 duplicates. Over four times as many ports, the cost must grow by less than 10×, where a quadratic scan grows by about 16×. It uses best-of-3 timings: a ratio, not a machine-specific time limit. |
| **M2C-R1-F1** (pre-existing): `check_response` raised `UnicodeEncodeError` on a lone surrogate | **Claimed fixed** for the three validators that encode text | `check_response` and `check_extraction` (when given raw text) now report `"raw_text is not encodable as UTF-8"`. `check_request` first checks that the whole request is canonically serializable. That covers surrogates in the prompt or task text, **and** NaN or non-serializable setting values, which raised from `request_fingerprint` the same way; all of these become one reported problem. `extract_rtl`'s `invalid_encoding` behavior is unchanged. | `test_check_response_reports_a_lone_surrogate`, `test_check_request_reports_unserializable_content` (surrogates in the prompt and task, NaN, an object), `test_check_extraction_reports_unencodable_raw_text`. Control: `test_valid_non_ascii_utf8_still_validates` (non-ASCII response and prompt, and every approved example scenario). |

## 2. Evidence

**R1 reproductions, replayed on the corrected source:**

```text
I1  5,000-digit range bound           -> unsupported: port ranges must be constant decimal [msb:lsb] with at most 9 digits per bound
I2  module \adder4 (...)              -> unsupported: escaped module names are not supported
I3  16,000 distinct ports (100,921 B) -> 0.0386 s (R1 measured 2.2139 s); 64,000 ports (436,921 B) -> 0.1686 s, roughly linear
F1  check_response(lone surrogate)    -> ['raw_text is not encodable as UTF-8']   (no exception)
```

**Sensitivity on the exact reviewed sources.** In a scratch copy, the reviewed `rtl.py` and `models.py` snapshots (hashes verified equal to R1 §2) were swapped in, and the two test files run against them. **Result: 13 failed, 247 passed, 1 skipped** (the in-suite AST test; no `.git` in the copy). The failures, by finding:
- **I1, 4 failures.** The 4,301-, 5,000- and 100,000-digit cases raise on the old code. The 10-digit case fails because of the **new 9-digit policy** (old code returned a range mismatch), not because of an exception.
- **I2, 5.**
- **I3, 1:** the scaling ratio.
- **F1, 3.**

Every valid control passes on the old code, too.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_rtl_generation.py tests/unit/test_generation_models.py` | **261 passed** |
| The same two files against the reviewed sources (scratch) | **13 failed, 247 passed, 1 skipped**: the expected failures; see §2 |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-with` | **720 passed**, 0 skipped, exit 0 (704 before plus 16 new) |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **672 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml tests/unit/test_rtl_policy.py` | No differences. |
| AST audit against the reviewed snapshots | Exactly the definitions listed above changed. |

Not executed: storage, controller, CLI or replay (not implemented); live API calls; other platforms.

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/rtl.py` | I1, I2 and I3 in the M2-C interface helpers. |
| `src/verilog_copilot/models.py` | F1 encoding and serialization guards in three validators. |
| `tests/unit/test_rtl_generation.py` | 12 new test cases. |
| `tests/unit/test_generation_models.py` | 4 new test functions. |
| `docs/reviews/M2C_EXTRACTION_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

## 5. Remaining limitations

- **New restriction:** range bounds with more than 9 decimal digits are `unsupported`, a deliberate bound on the adopted subset. No realistic port width approaches it.
- **Not a parser:** the interface checker remains a bounded token scan. Header syntax errors are `unsupported`, as disclosed in R1 handoff §4.
- **Other validators:** `check_task_spec` and the record checks don't hash text and were not changed. A strict JSON loader for replay (M2-F) still needs its own type validation.
- **Deferred:** FU-M1-1.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent re-review**, as `M2C_EXTRACTION_REVIEW_R2.md`.
2. **M2-D generation storage**, under its own claim; it can proceed in parallel.
3. **After C and D are approved:** M2-E (controller and CLI), then M2-F (replay).

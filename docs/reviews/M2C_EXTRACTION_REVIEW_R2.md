# M2-C Extraction and Interface Re-review — Round 2

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-C, RTL extraction and ANSI interface validation  
**Reviewer** Codex  
**Verdict** **APPROVED WITH NON-BLOCKING ISSUES** for M2-C  
**Evidence** [R1 findings](M2C_EXTRACTION_REVIEW_R1.md) and [R2 correction handoff](M2C_EXTRACTION_HANDOFF_R2.md)

All three R1 findings and the pre-existing UTF-8 validator follow-up are independently verified fixed. The extractor still preserves exact candidate bytes, and the interface checker now handles the previously failing cases within its documented subset. The inherited minor wrapper-log issue remains deferred. Full M2 acceptance still requires generation storage, controller and CLI integration, replay, and the end-to-end acceptance run.

## Findings and acceptance

| Finding | Severity | Disposition and evidence |
| --- | --- | --- |
| M2C-R1-I1 · Decimal conversion exception | Important | **Fixed.** The checker bounds each decimal range endpoint to nine digits before `int()` and reports a larger representation as unsupported. The original 5,000-digit probe passes. Tests cover 10 to 100,000 digits and confirm a nine-digit endpoint still produces a definite mismatch when it differs from the task. [Implementation](../../src/verilog_copilot/rtl.py) · [Regression tests](../../tests/unit/test_rtl_generation.py). |
| M2C-R1-I2 · Escaped top name misclassified | Important | **Fixed.** An escaped module declaration returns unsupported, including an escaped spelling of the required top. Ordinary wrong tops and responses without a module still produce mismatch. A second module still triggers the multiple-module restriction. [Implementation](../../src/verilog_copilot/rtl.py) · [Regression tests](../../tests/unit/test_rtl_generation.py). |
| M2C-R1-I3 · Quadratic duplicate scan | Important | **Fixed.** `_compare_ports` counts names in one `Counter` pass and sorts just the duplicate names for deterministic diagnostics. The 20,000-port duplicate test and scaling check pass. The independent timing probe measured 0.0400 s at 16,000 ports (100,921 bytes) and 0.1709 s at 64,000 ports (436,921 bytes), best of three. R1 took 2.2139 s at 16,000 ports. These measurements cover this input family. [Implementation](../../src/verilog_copilot/rtl.py) · [Regression tests](../../tests/unit/test_rtl_generation.py). |
| M2C-R1-F1 · Surrogate text raises during validation | Important integration follow-up | **Fixed.** `check_response` and `check_extraction` report that raw text cannot be encoded as UTF-8. `check_request` reports noncanonical content before fingerprinting. The prior lone-surrogate probe and the new malformed/valid Unicode tests pass. Direct extraction retains its `invalid_encoding` outcome. [Implementation](../../src/verilog_copilot/models.py) · [Regression tests](../../tests/unit/test_generation_models.py). |
| FU-M1-1 · Version logs for same-basename tool wrappers | Minor | **Deferred.** Resolve before relying on such wrappers. Default Icarus and M2-C are clear to proceed. |

The relevant source locations are `rtl.py:359` and `:399` for the range guard, `:493` for port counting, and `:567` for escaped declarations. Encoding validation is in `models.py:673`, `:767`, and `:837`. No new Critical or Important issue was found in this correction. The tested scope remains one unparameterized ANSI module. Storage and replay still need to decode and type-check incoming records at their boundaries. Model-generated RTL execution remains gated by Q05.

Earlier M2-A record/configuration fixes and M2B-R1-I1 fixture-I/O normalization remain closed within their prior scope. Their permanent regressions passed in the full suite. The M1 `Verdict` docstring clarification, FU-M1-2, remains fixed.

## Independently executed verification

macOS, Python 3.14.6, pytest 9.2.0 and Icarus Verilog 13.0. Commands used the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and pytest's cache disabled. In the commands below, `$review_tmp` is `/private/tmp/capstone-m2c-r2.Oca3Hf`.

| Command or check | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/full"` | **720 passed** in 38.80 s, including real Icarus fixtures. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp "$review_tmp/without-icarus"` | **672 passed, 48 skipped** in 6.62 s. Each skip identified missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_rtl_generation.py tests/unit/test_generation_models.py --basetemp "$review_tmp/focused"` | **261 passed** in 0.89 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2c-r1-_31uon2s/test_independent_m2c.py --basetemp "$review_tmp/prior-probes"` | **4 passed** in 0.03 s. The same range, escaped-name and surrogate probes failed in R1, and the raw/fenced control passed in both rounds. |
| `.venv/bin/python -m pytest -p no:cacheprovider --noconftest -o pythonpath="$review_tmp/r1-source" -q tests/unit/test_rtl_generation.py -k 'long_range_literals or nine_digit_bounds or escaped_module or no_module_and_wrong_top' --basetemp "$review_tmp/old-tests"` | **9 expected failures and 2 passing controls** on the hash-verified R1 `rtl.py` in a scratch copy. Three long bounds raise, the ten-digit case detects the new limit, and five escaped-name cases detect the old classification. Claude's broader old-source run was reported in the handoff. This independently executed run covers the numeric and escaped-name tests. |

No live API call, generated RTL simulation, or end-to-end generation storage, controller or replay workflow was exercised. Real Icarus runs covered the existing reviewed M1 fixtures.

The inspected working tree is based on `726ceafc5b09e4ed8ba352a556ca60731f4b93bc`. Current SHA-256 values are `8bfeca361109bc558380031d1704173aec4b18c83d23e268051f1eeee2ecba8d` for `rtl.py` and `0f43494f06968f039139b7ad147e3e801984aa4ae4f1e8cc358135d1a121cd09` for `models.py`. The independent AST comparison found all 25 original top-level M1 nodes in `rtl.py` equal to HEAD. All 41 record and enum classes in `models.py` matched HEAD after excluding docstrings. The M1 runtime and fixtures, M1 policy tests, illustrative JSON, and package configuration passed the preservation diff.

## Next work

1. Claim **M2-D generation storage** separately in ROADMAP. The planned implementation files are `src/verilog_copilot/generation_storage.py` and `tests/unit/test_generation_storage.py`. Cover exact bytes and hashes, linked request/response/candidate evidence, exclusive writes, path containment, and recoverable partial failures. Record the storage handoff for independent review.
2. After storage review, wire the approved components together in **M2-E controller and CLI**. Derive candidate origin from trusted registry evidence, keep the M1 verifier boundary, and record a terminal attempt even when a stage fails.
3. Follow with **M2-F replay**, then run the full M2 acceptance matrix. This review closes the M2-C component gate.

Verified 134 local documentation links and anchors, `git diff --check`, and pre-review file hashes and Git refs. This task added the review and updated seven active status documents. The ROADMAP review claim is released.

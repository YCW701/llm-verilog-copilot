# M2-C Implementation Handoff — RTL Extraction and ANSI-only Interface Checks (Round 1)

Date: **November 22, 2026**<br>
Milestone slice: **M2-C**, the remaining scope after the registry prerequisite delivered with M2-B<br>
Builds on:
- [M2B_MOCK_REVIEW_R2.md](M2B_MOCK_REVIEW_R2.md) (M2-B APPROVED WITH NON-BLOCKING ISSUES);
- the adopted decision M2-P3 in [DECISIONS §7](../DECISIONS.md#7-m2-a-generation-contract-choices-adopted-november-16-2026);
- [M2_PLAN §7](../milestones/M2_PLAN.md#7-extraction-and-interface-policy).

Implementer: **Claude Code**<br>
Document type: **implementation handoff. This is not an independent review or approval.**

**M2 is not complete.**
- No generation storage, controller, `generate` CLI or replay adapter exists.
- Nothing yet connects extraction to M1 verification.
- Model-generated RTL execution remains blocked.
- No registry entries or fixtures were added: every malformed, truncated and encoding case is inline test data.
- No commit, push or tag change; no dependency installed.

## 1. What was implemented (additive, in `src/verilog_copilot/rtl.py`)

| Function | Contract |
| --- | --- |
| `extract_rtl(response, *, max_response_bytes, max_candidate_bytes) -> ExtractionResult` | Finds the candidate inside a `GenerationResponse` without changing a byte. There are two supported forms: the whole response as raw RTL, or **exactly one** fenced block opened by a column-0 ```` ``` ```` line tagged `verilog` or untagged, and closed by a bare ```` ``` ```` line. The result records the method, extractor version `m2c-1`, the **byte** span, the SHA-256 and the size; surrounding prose is excluded by offsets only. LF, CRLF and lone CR all end a line, consistent with the M1 lexer, and the candidate's line endings are preserved exactly. |
| `extracted_bytes(response, result) -> bytes` | Returns the exact candidate bytes for an `ok` result after re-running `check_extraction` against the raw text. Raises `ValueError` otherwise. |
| `validate_interface(candidate_bytes, task) -> InterfaceCheck` | Checks the declared interface against the public `TaskSpec` (top name; exact port set; direction; range, including orientation; signedness) using the adopted ANSI-only subset. Uses the approved M1 `_blank_comments_and_strings` and `_line_lookup` **unchanged**, so comments and strings can't fake a header. Interface checker version `m2c-1`. |

**The M1 screen is preserved.** Every pre-existing top-level definition in `rtl.py` is AST-identical to HEAD; `test_existing_m1_definitions_are_unchanged` checks this inside the suite. `test_rtl_policy.py` is byte-identical to HEAD and still passes, and the real-Icarus separator, number-prefix and forgery sweeps pass within the full suite. The M1 screen still runs separately on the exact bytes: `validate_interface` never takes over its job (§3).

## 2. Requested rejections: where each is decided

The status values and category maps are the adopted M2-A contract; no enum was changed.

| Requested rejection | Extraction status | Terminal category (`models` tables) | Tests |
| --- | --- | --- | --- |
| Empty response, whitespace only, empty or blank fenced block | `empty_response` | `extraction_error` (`fail`) | `test_empty[...]` (4 cases) |
| Malformed fence: unclosed, indented, `~~~`, four or more backticks, a closing fence with an info string | `malformed_fence` | `extraction_error` | `test_malformed_fences[...]` (5) |
| Ambiguous: more than one fenced block, never resolved by picking one | `multiple_blocks` | `extraction_error` | `test_multiple_blocks_are_never_resolved_by_picking_one[...]` (3) |
| Unsupported fence language: `systemverilog`, `Verilog`, `v`, `python`, extra info words, non-ASCII | `unsupported_fence_language` | `extraction_error` | `test_unsupported_fence_language[...]` (6) |
| Encoding: NUL, a UTF-8 BOM, a lone surrogate | `invalid_encoding` | `extraction_error` | `test_invalid_encoding[...]`, `test_lone_surrogate_is_invalid_encoding_not_an_exception` |
| **Truncated** response (`finish_reason=length`) | `not_run`, no span | `response_truncated` (`unknown`), from `classify_response` at the **provider** stage | `test_provider_stage_responses_are_not_extracted[truncated]` |
| **Oversized response** (over `max_response_bytes`) | `not_run`, no span | `response_too_large` (`unknown`, provider stage) | `test_provider_stage_responses_are_not_extracted[oversized-response]` |
| **Oversized candidate**, fenced or raw | `too_large` | `candidate_too_large` (`unknown`) | `test_oversized_candidate_is_too_large`, `test_raw_candidate_over_the_candidate_limit_is_too_large` |
| An error response, or an internally inconsistent one (for example a forged hash) | `not_run` | Provider stage (`provider_error`) | `test_error_and_inconsistent_responses_are_not_extracted` |

## 3. Interface classification

- **`ok`:** exactly one module named `task.top_module` whose ANSI header declares exactly the task's ports. The supported subset:
  - `input`, `output` or `inout`;
  - optional `wire` or `reg`, and optional `signed`;
  - an optional constant decimal `[msb:lsb]` or a scalar;
  - inherited declarations such as `input [3:0] a, b`;
  - comments, and `` `timescale ``.

  `ok` says nothing about behavior or synthesizability.
- **`mismatch` (a definite `fail`):**
  - a wrong top name, which is a mismatch even when the header is otherwise unsupported;
  - missing, extra or duplicate ports;
  - a wrong direction, range or orientation (for example `[0:3]` versus `[3:0]`), or a scalar where a vector is expected;
  - wrong signedness;
  - a module with zero ports;
  - **no module declaration at all**: prose, a refusal, an empty candidate, or the word "module" only in prose.
- **`unsupported` (`unknown`):**
  - a parameter port list, or a body `parameter` (`localparam` is fine);
  - a non-ANSI port list, or a mixed one (`input`/`output` in the body outside a `function`/`task`);
  - a non-constant or sized-number range;
  - multiple packed dimensions or an unpacked dimension;
  - port types other than `wire`/`reg` (such as `logic`, `integer`, `tri`);
  - attributes in the header, escaped or `$` names, a macro in the header, an explicit `.a(x)` port;
  - multiple or nested modules, `macromodule`;
  - undecodable input.
- **Deliberately not interface failures** (each has a test):
  - **The body is not parsed.** A body syntax error such as `syntax_error.v` stays `ok`, so M1 can still report `compile_error`.
  - **`always @(*)` and `always @*`** are fine; attributes are detected only in the header.
  - **Function and task `input`s** in the body are fine.
  - **Constructs the M1 screen rejects** are left to the screen, so that a policy violation stays `fail` / `candidate_policy_violation` rather than becoming `unknown`. These are system tasks, directives other than `` `timescale `` (for example `` `define ``) and `force`.
  - **Stray text** before or after the module, and a missing `endmodule`, give diagnostics only, and the compiler decides.
  - **Port order** differing from the task is a diagnostic only, because ports connect by name.

## 4. Deviations, choices and a pre-existing issue

| Item | Choice | Reason |
| --- | --- | --- |
| M2_PLAN §6 signature `extract_rtl(response)` | `extract_rtl(response, *, max_response_bytes, max_candidate_bytes)` | The adopted M2-P5 limits must be applied by the extractor. Passing them explicitly keeps it pure, with no config import. |
| Added `extracted_bytes` | Re-verifying accessor | The controller needs the bytes but should never re-slice by hand. |
| UTF-8 BOM | Rejected as `invalid_encoding` | It is my own conservative policy: a BOM before `module` is not part of the supported form. The team may relax it. |
| Fence syntax | Column-0 ```` ``` ```` only; `~~~`, indented and four-backtick fences are `malformed_fence`; the language tag is case-sensitive `verilog` | Small, explicit and unambiguous, matching the prompt (`rtl-oneshot-v1`), which asks for a ```` ```verilog ```` block. |
| Raw mode | The whole response is the candidate, prose included | §7 removes only the documented envelope. Prose then appears as stray text: interface `ok` with a diagnostic if the header is valid, then a compile error. |
| Header syntax errors (for example a missing comma) | `unsupported` | The checker can't tell an illegal header from an unhandled legal one, so it doesn't certify either. Documented as a limitation. |
| **Pre-existing `models.py` issue (not fixed; outside this claim)** | `check_response` raises `UnicodeEncodeError` when `raw_text` contains a lone surrogate, because `sha256_text` encodes it. | Reproduction: `check_response(GenerationResponse(... raw_text="module adder4;\ud800\n", raw_sha256="0"*64, ...))`. `extract_rtl` encodes first and returns `invalid_encoding`, so M2-C is unaffected. A small follow-up under a `models.py` claim should make `check_response` report a problem instead of raising. |

## 5. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_rtl_generation.py` | **116 passed** (all new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_rtl_generation.py tests/unit/test_rtl_policy.py` | **291 passed** |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-with` | **704 passed**, 0 skipped, exit 0 (588 before plus 116 new) |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **656 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml tests/unit/test_rtl_policy.py` | No differences. |
| SHA-256 snapshot of the shared docs, `models.py`, `config.py`, the registry, the mock and the prompts, taken before editing | All unchanged except the claimed ROADMAP and index rows. All 9 response fixtures still match their pins. |

**Registry cases.** For all 10 registered mock cases, the extraction status and candidate hash equal the reviewed `expected_extraction` and `expected_candidate_sha256`. The extracted bytes equal the reviewed M1 fixture, and `reviewed_evidence` recognizes them. The interface result is `ok` for the six candidate cases and `mismatch` for `wrong-interface`, and the M1 screen rejects only `fenced-policy-violation`.

**Robustness probes** (scratch, not in the suite): 3,000 random byte mutations of `correct.v` through `validate_interface`, and 3,000 random mutations of a fenced response through `extract_rtl`. **0 exceptions**, and every `ok` extraction passed `check_extraction`.

**Mutation checks** (scratch copies without `.git`, so the in-suite AST test was a labeled skip in each run):

| Mutation | Tests failed |
| --- | --- |
| A: pick the first of several blocks | 4 |
| B: no fence-language check | 6 |
| C: extract truncated responses | 2 |
| D: normalize CRLF in the candidate | 1 |
| E: ignore signedness | 1 |
| F: accept non-ANSI headers | **survived at first; caught (1) after a header-only non-ANSI test was added** |
| G: treat `(*` in the body as an attribute | 1 |
| H: classify no-module as unsupported | 3 |

**Defect found by the tests before handoff.** A hedged test showed that raw mode didn't apply `max_candidate_bytes`. It is fixed, and the test now asserts `too_large` exactly.

## 6. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/rtl.py` | Additive M2-C section: `extract_rtl`, `extracted_bytes`, `validate_interface` and their helpers. Existing definitions are AST-identical to HEAD. |
| `tests/unit/test_rtl_generation.py` | New, 116 tests. |
| `docs/reviews/M2C_EXTRACTION_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This slice's ledger row only. |

### Status text this slice made outdated (for the documents' owner; not edited here)

| File:line | Outdated statement |
| --- | --- |
| `README.md:64` | "Extraction, generation storage, controller and replay remain planned." Extraction now exists. |
| `docs/contracts/generation_v1/README.md:7` | "extraction/interface and orchestration algorithms remain future work" |
| `docs/ARCHITECTURE.md:11` | "extraction/interface algorithms, generation storage, controller, generation CLI and replay remain unimplemented" |
| `docs/milestones/M2_PLAN.md:17` | The same sentence as ARCHITECTURE. |

## 7. Acceptance status and limitations

| Criterion | Status after this slice |
| --- | --- |
| M2-AC4: extraction is deterministic, bounded and transparent | **Component evidence:** byte spans and hashes, LF/CRLF/CR handling, and rejection of empty, malformed, multiple-block, truncated and oversize input without rewriting, all tested. Integration needs M2-E. |
| M2-AC5: interface checks without overclaiming | **Component evidence:** ANSI forms accepted; definite mismatches rejected; unsupported forms labeled; a valid header with a body syntax error stays `ok` for M1. The end-to-end `compile_error` needs M2-E. |
| M2-AC1, AC3, AC6–AC12 | Not met by this slice (they need storage, controller, CLI and replay). |

Other limitations:
- The checker is a bounded token scan, not a Verilog parser.
- Header syntax errors are classified `unsupported`, not `mismatch`.
- Only the adder4-style ANSI subset is supported; broader support needs a recorded scope change.
- The truncation, malformed-fence, language and encoding cases are inline tests, not registry entries. If the controller (M2-E) needs them as mock cases, they must be added under a registry claim with review.
- The `check_response` surrogate issue in §4 is open.
- FU-M1-1 remains deferred.

## 8. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent review**, as `M2C_EXTRACTION_REVIEW_R1.md`.
2. **M2-D generation storage**, under its own claim, in parallel or after.
3. **Then** M2-E (controller and CLI), running extraction, interface check, M1 admission, independent origin derivation and public `verify()` in order, followed by M2-F (replay).

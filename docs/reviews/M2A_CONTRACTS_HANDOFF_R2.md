# M2-A Implementation Handoff — Corrections for Review R2

Date: **November 16, 2026**<br>
Milestone slice: **M2-A — Contracts and decisions**<br>
Addresses: [M2A_CONTRACTS_REVIEW_R2.md](M2A_CONTRACTS_REVIEW_R2.md) (CHANGES REQUIRED). Finding IDs and reproductions come from [M2A_CONTRACTS_REVIEW_R1.md](M2A_CONTRACTS_REVIEW_R1.md). The earlier handoff is [M2A_CONTRACTS_HANDOFF_R1.md](M2A_CONTRACTS_HANDOFF_R1.md).<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. Every status below is an implementation claim until an independent reviewer verifies it.**

This is a bounded validation fix. It changes the `check_*` validation functions in `models.py`, the configuration validation in `config.py`, and their tests. Record shapes, field names, enum values, generation schema "1", M1 schema "3", the contract examples, the fixtures, the trusted checker and every M1 module are unchanged. Model-generated RTL execution remains blocked. M2-P1–P5 remain proposed. **M2 is not complete.** Nothing was committed or pushed, and `m1-baseline` is untouched.

## 1. Finding-by-finding status

| Finding | Claimed status | Change | Permanent regression tests |
| --- | --- | --- | --- |
| **M2A-R1-I1**: malformed provider types escape `ConfigError` | **Claimed fixed** | `check_generation_config` type-checks `provider` before any membership test or indexing; non-string values are treated as "not allowed". The loader also rejects non-string setting names, which hit the same `TypeError` path through `sorted`. | `test_unhashable_provider_is_a_config_error[list, dict]` (the exact R1 cases). A property test feeds 10 malformed values into every top-level key and every `limits`/`simulation` key, and requires either a valid config or a `ConfigError`, never any other exception. `test_non_string_setting_names_are_a_config_error`. Valid mock and replay controls. |
| **M2A-R1-I2**: extraction span beyond the response is accepted | **Claimed fixed** | `check_extraction` requires span offsets and size to be non-negative, non-bool integers and the hash to be a sha256. Given the raw text, it rejects a span ending past the raw byte length *before* slicing, because Python clamps slices at EOF. | The exact R1 case (`[0, 1189)` over 189 bytes); a fenced span past EOF; bool, negative, float and string offsets and sizes; a malformed hash. Valid raw whole-file and fenced spans as controls. |
| **M2A-R1-I3**: contradictory response/provenance and an unrelated verifier task are accepted | **Claimed fixed** | New pinned table `PROVENANCE_SOURCE_FOR_KIND`: mock → `mock_case`, replay → `replay_record`, live → `live_response`. `check_attempt_links` now requires the candidate's provenance source, adapter ID and replay source to match the response. Both `check_one_shot_result` and `check_attempt_links` reject an embedded M1 record whose `task_id` differs from the outer task. | The exact R1 cases (a LIVE/Anthropic response with a reviewed-mock candidate; `task_id="unrelated_task"`). Adapter mismatch, mock-versus-replay kind mismatch, missing replay source, a forged replay source, and the pinned table. All four example scenarios still pass as controls. |
| **M2A-R1-I4**: response schema version not checked | **Claimed fixed** | `check_response` requires `generation_schema_version == "1"`. | `"999"`, `"0"`, `""` and `"3"` (M1's schema is not a generation schema) are rejected for an ok mock response, an error response and a replay response. A test confirms that request, response, candidate and result all check their schema version. |
| **M2A-R1-N1**: fractional diagnostic count accepted | **Claimed fixed** | `max_diagnostics` must be the integer 20, not merely equal to it. | `20.0`, `True`, `"20"` and `None` are rejected; integer `20` is accepted. A guard test checks that the fixed one-shot counts also reject float and bool values. |
| FU-M1-2 / M1-R3-N2 | Fixed per R2; unchanged | — | — |
| FU-M1-1 / M1-R3-N1 | Deferred per R2; unchanged | Not in this slice's files. | — |

I3 is a record-consistency defect, as R2 notes. These validators remain **consistency checks, not execution authority**. The future controller (M2-E) must still derive trust independently from the closed reviewed-fixture registry (M2-C).

## 2. Evidence that the new tests detect the reviewed defects

The new tests were run against the exact source that R2 reviewed: `git show HEAD:` for both files in a scratch copy. Their SHA-256 values are `c3f18fc3dfab902e…` (`models.py`) and `99bff36632030990…` (`config.py`), matching R2 §2.

- **Result on that source: 23 failed, 157 passed.**
- Every finding has at least one failing test:
  - I1: 3 tests, plus 1 for setting names;
  - I2: 6;
  - I3: 7, including the pinned table;
  - I4: 5;
  - N1: 1.
- On the corrected source, all 180 focused tests pass.

The seven R1 reproduction snippets, rerun verbatim against the corrected source, now give:

```text
I1  provider=[] / {}         -> ConfigError: provider [] is not allowed in M2 (allowed: mock, replay)
N1  max_diagnostics=20.0     -> ConfigError: limits.max_diagnostics is fixed at 20
I2  span [0,1189) on 189 B   -> byte span ends at 1189, beyond the 189-byte raw response
I3a LIVE response + mock     -> candidate provenance 'mock_case' contradicts a 'live' response;
                                candidate provenance names a different adapter than the response
I3b unrelated verifier task  -> the embedded M1 record is for a different task (one-shot check and link check)
I4  schema "999"             -> generation_schema_version must be '1'
```

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, temporary directories under the session scratchpad.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_models.py tests/unit/test_generation_config.py` | **180 passed** (was 136; 44 new) |
| The same two files against the R2-reviewed source (scratch copy) | **23 failed, 157 passed**: the expected failures, see §2 |
| `.venv/bin/python -m pytest -p no:cacheprovider --basetemp <scratch>/pt-with` | **467 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **419 passed, 48 skipped**, exit 0 (was 375 + 48 at R2). Every skip is labeled `iverilog and/or vvp not found on PATH` (grep found 0 other reasons). Skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures docs/contracts src/verilog_copilot/{rtl.py,cli.py,storage.py} src/verilog_copilot/{tools,benchmarks} tests/unit/generation_examples.py` | No differences. The examples, fixtures and M1 modules are unchanged, and the golden example test still passes. |

Not executed: live API calls, provider, controller or CLI tests (those components don't exist), and other platforms.

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/config.py` | Provider type guard (I1); string setting names in the loader (I1); integer `max_diagnostics` (N1). |
| `src/verilog_copilot/models.py` | `_is_count` helper and integer span validation with an explicit EOF bound (I2); `PROVENANCE_SOURCE_FOR_KIND` and the response–provenance and verifier-task cross-checks (I3); response schema check (I4). The only removed lines are the two old span checks that were replaced. |
| `tests/unit/test_generation_config.py` | 7 new test functions (I1, N1 and controls). |
| `tests/unit/test_generation_models.py` | 11 new test functions (I2, I3, I4 and controls). |
| `docs/reviews/M2A_CONTRACTS_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. The status paragraph Codex wrote in section 1 still describes R2 and was left for the reviewer to update. |

## 5. Remaining limitations

- **Still a draft.** The contract is pending M2-P1–P5 adoption, including the ANSI versus non-ANSI interface decision that blocks M2-C, and independent re-review.
- **Consistency only.** The validators check consistency, not authority. Strict JSON-to-record parsing for replay (M2-F) and file-system path containment (M2-D/F) are still future work.
- **Raw text is optional.** `check_extraction` can check the EOF bound and hash only when the caller supplies the raw text. Callers that have the response must pass it; the future controller and storage should always do so.
- **Remaining validators were not hardened in this pass.** Only the reviewed paths were fuzzed. For example, `check_response` assumes its enum fields hold enum values; it rejects wrong types but has no dedicated type tests. A strict parser (M2-F) is the right place to enforce field types on loaded documents.
- **FU-M1-1** remains deferred.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent re-review**, saved as `M2A_CONTRACTS_REVIEW_R3.md`. Rerun the R1/R2 reproductions and probe file, confirm the valid scenarios, M1 behavior and the origin gate, and track I1–I4 and N1 as fixed, unresolved or deferred.
2. **Team decisions** on M2-P1–P5 and the interface-subset scope.
3. **Then the smallest M2-B prompt and mock slice**, under a new exact-file claim.

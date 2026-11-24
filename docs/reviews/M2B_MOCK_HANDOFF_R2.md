# M2-B Implementation Handoff — Correction for Review R1

Date: **November 16, 2026**<br>
Milestone slices: **M2-B** (prompt/mock) with the **M2-C registry prerequisite**<br>
Addresses: [M2B_MOCK_REVIEW_R1.md](M2B_MOCK_REVIEW_R1.md) (CHANGES REQUIRED), finding **M2B-R1-I1**<br>
Earlier handoff: [M2B_MOCK_HANDOFF_R1.md](M2B_MOCK_HANDOFF_R1.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. The status below is an implementation claim until an independent reviewer verifies it.**

This is a narrow fix to the registry loader's filesystem error handling, plus permanent regressions.
- **Unchanged and byte-identical to the R1-reviewed hashes:** `providers/mock.py` (`f11ea37e…`), `providers/base.py` (`7fe27e55…`), `prompts.py` (`32026ea5…`) and `benchmarks/local_tasks.py` (`da3eec5c…`).
- **Also unchanged:** every response fixture and pin, the adopted contracts, the M1 code, fixtures and checker, and the approved M2-A examples.
- **Boundaries:** model-generated RTL execution remains blocked. **M2 is not complete.** No commit, push or tag change.

## 1. M2B-R1-I1 — claimed fixed

**Problem (R1 §4).** `load_response_text` raised `RegistryIntegrityError` for its own policy, hash and encoding checks, but filesystem `OSError`s from resolve, stat, open or read escaped as raw exceptions. `MockProvider.generate()` catches only `RegistryIntegrityError`. So an unreadable file, a file removed between checks, or an I/O error made `generate()` raise instead of returning a normalized error response.

**Change (in `src/verilog_copilot/benchmarks/generation_registry.py` only).** The filesystem operations in `load_response_text` (resolving the root and target, the containment and `is_file` check, `stat`, `open` and `read`) now sit inside one `try` that catches **only `OSError`**. It re-raises as `RegistryIntegrityError("response for '<case>' could not be read: <ExceptionType>: <strerror>")`, with the original exception kept as `__cause__`.

The mock's existing handler then returns a bounded `INTERNAL_ERROR` response with null raw text, hash and size.

What did **not** change:
- traversal and containment, size, hash, strict UTF-8 and the no-execution behavior;
- `BaseException` subclasses such as `KeyboardInterrupt` still propagate, so cancellation isn't swallowed;
- there is no retry and no fallback text;
- the provider wasn't redesigned, and `mock.py` is unchanged.

## 2. Permanent regressions (15 new tests)

**`tests/unit/test_generation_registry.py`** (loader contract):

| Test | Purpose |
| --- | --- |
| `test_open_failures_are_registry_integrity_errors[permission, vanished, io]` | `PermissionError`, `FileNotFoundError` (removed after `stat`) and a generic `OSError`, each injected at the module's `open`. Each becomes `RegistryIntegrityError` naming the exception type, and `__cause__` is the original. |
| `test_read_failure_is_a_registry_integrity_error` | An `OSError` raised during `read`. |
| `test_stat_failure_is_a_registry_integrity_error` | A `PermissionError` from `Path.stat` on the target. |
| `test_symlink_loop_is_a_registry_integrity_error` | A real self-referencing symlink. |
| `test_real_unreadable_file_is_a_registry_integrity_error` | The reviewer's real reproduction: a correctly sized copy with mode `000`, restored in `finally`. Skipped (with a label) when running as root. |
| `test_cancellation_is_not_converted` | `KeyboardInterrupt` from `open` propagates unchanged. |
| `test_normal_loading_still_works_after_the_fix` | Every registered response still loads, with its pinned size. |

**`tests/unit/test_providers.py`** (provider contract, through `MockProvider.generate()`):

| Test | Purpose |
| --- | --- |
| `test_fixture_open_failure_returns_a_normalized_error[permission, vanished, io]` | Each gives `calls == 1`, an `ERROR` status and `INTERNAL_ERROR`. The message says "could not be read" and names the exception type, and is bounded. Raw text, hash and size are null, and `check_response` returns `[]`. |
| `test_fixture_read_failure_returns_a_normalized_error` | The same assertions for a read failure. |
| `test_real_unreadable_fixture_returns_a_normalized_error` | The reviewer's mode-`000` reproduction through the provider (skipped as root). |
| `test_valid_and_tampered_controls_after_the_io_fix` | A valid case is still `OK`. A tampered fixture is still an `INTERNAL_ERROR` integrity failure ("pinned size/sha256"). |

**Sensitivity on the exact reviewed source.** In a scratch copy, the loader change was reversed. The rebuilt `generation_registry.py` has SHA-256 `ba3b4ae2b652493074…`, equal to R1 §2.
- On that source, **11 of the new tests fail, all for behavioral reasons.** The I/O exceptions escape at the loader (6) and through the provider (5).
- Several new tests pass on the old source too:
  - the symlink-loop test: the old `is_file()` already returned `False` there, so this test is an extra guard, not evidence of the defect;
  - the cancellation guard, normal loading and the controls.
- **Labeled skip:** the one Git-attribute test, because the scratch copy has no `.git`.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories. Run as a non-root user, so the real-permission tests executed.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs tests/unit/test_generation_registry.py tests/unit/test_providers.py tests/unit/test_local_tasks.py tests/unit/test_prompts.py` | **106 passed** (was 91), no skips |
| The registry and provider test files against the hash-verified R1 source (scratch) | **11 failed, 75 passed, 1 skipped** (Git attributes; no `.git`). The failures are expected; see §2. |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-with` | **588 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **540 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH` (grep found 0 other reasons). Skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,rtl.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. |
| SHA-256 of `mock.py`, `base.py`, `prompts.py` and `local_tasks.py`, and of all 9 response fixtures | Equal to the R1-reviewed and pinned values. |

Not executed: extraction, storage, controller, CLI or replay (not implemented); live API calls; other platforms; running as root.

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/benchmarks/generation_registry.py` | `load_response_text`: an `OSError` boundary around the filesystem operations, and a docstring describing it. |
| `tests/unit/test_generation_registry.py` | 9 new test cases (§2). |
| `tests/unit/test_providers.py` | 6 new test cases (§2). |
| `docs/reviews/M2B_MOCK_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

## 5. Remaining limitations

These are unchanged from R1 §5–7:
- Containment checks and bounded reads are fixture hygiene, not a race-proof sandbox; concurrent malicious file replacement isn't tested.
- `MockProvider(registry=..., fixture_root=...)` injection exists for tests only and is not an authority source.
- The `expected_*` registry fields are expectations, not measured outcomes.
- The truncation, malformed-fence, unsupported-language and encoding cases are still to come with M2-C/E.
- Full M2 gates AC1 and AC3–AC12 remain open.
- FU-M1-1 remains deferred.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent verification**, saved as `M2B_MOCK_REVIEW_R2.md`.
2. **After approval:** M2-C (extraction and ANSI-only interface checks in `rtl.py`) and M2-D (generation storage), as disjoint exact-file claims.
3. **Then** M2-E (controller and CLI) and M2-F (replay).

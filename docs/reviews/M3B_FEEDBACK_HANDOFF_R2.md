# M3-B Implementation Handoff R2: Corrections for Review R1

**Date:** November 23, 2026
**Slice:** M3, slice M3-B (safe feedback and repair prompt)
**Implementer:** Claude Code
**Addresses:** [M3B_FEEDBACK_REVIEW_R1.md](M3B_FEEDBACK_REVIEW_R1.md) findings M3B-R1-I1, I2 and I3 (Important) and N1 (Minor). Builds on [handoff R1](M3B_FEEDBACK_HANDOFF_R1.md).
**Status:** All four findings are claimed fixed. This is implementer evidence. Codex verification is pending (rule 11). M3-C and the later slices have not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/feedback.py` | Corrections only. SHA-256 `8837d918…`; it was `52432304…` at review. |
| `tests/unit/test_feedback.py` | One test helper now writes a real stdout log, and 13 regression cases were appended. SHA-256 `c2e79d73…`. |
| `docs/reviews/M3B_FEEDBACK_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-B status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

These are unchanged:

| File | SHA-256 prefix |
| --- | --- |
| `repair_prompts.py` | `a22dea6a` |
| `test_repair_prompts.py` | `9330ef9a` |
| `repair_models.py` (approved) | `32b7427e` |
| `models.py` | `b3720363` |
| `prompts.py` | `32026ea5` |

Fixtures and DECISIONS are also unchanged; `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. Importing `feedback` still loads only `models` and `repair_models`. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status (claimed; Codex verification pending)

### M3B-R1-I1: evidence reads cannot block. **Fixed (claimed)**

`_read_bounded` now:
- opens with `os.O_RDONLY | O_NONBLOCK | O_NOFOLLOW`, so it never waits on a FIFO writer and never follows a final symlink;
- checks the opened descriptor with `fstat` and reads only when it is a regular file (`S_ISREG`);
- then reads at most limit + 1 bytes in chunks.

It applies to the executed candidate copy and both compile logs.

A FIFO, symlink, directory, missing file or unreadable file counts as lost evidence:
- a lost candidate copy gives the minimal summary with `truncated=True`;
- a lost log sets `truncated=True`, and any other log is still parsed.

No step checks a path and then opens it in a way that could block.

### M3B-R1-I2: explicit feedback-budget outcome. **Fixed (claimed)**

- **New `FeedbackBudgetError`** (a subclass of `FeedbackError`). It is raised when not even the smallest valid record fits `limits.max_feedback_bytes`. The builder never returns an over-budget or invalid record.
- **New `minimum_feedback_bytes(category, omitted_entries=0)`.** It gives the encoded size of that smallest record: a category-only summary with `truncated=True`. For both categories, with 0 omitted, that is 101 bytes.
- **Every path goes through the same check, `_within_budget`:**
  - the compile-diagnostic path;
  - the minimal summary returned when the candidate copy can't be verified;
  - the checker summary. It first degrades to the category-only record, with `omitted_entries=1`, before raising.
- **For M3-E:** treat `FeedbackBudgetError` as a budget stop taken before any repair request is built or sent. It is never a design failure.

M3-A's limits accept `max_feedback_bytes` values below this floor; Codex's probe uses 1. Raising a documented error is the outcome the review allowed. A matching floor in `check_repair_limits` would be an M3-A contract change. I left `repair_models.py` untouched and list the floor as an option for the team in section 4.

### M3B-R1-I3: short private names. **Fixed (claimed)**

- `private_terms_from_verification` no longer discards terms shorter than three characters, so `tb`, `x` and a one-character plusarg name or value are kept.
- Terms are matched as whole identifier tokens, not inside longer identifiers. The pattern is `(?<![A-Za-z0-9_$])term(?![A-Za-z0-9_$])`.
- A scope clause naming a term is removed (for example, ``in `tb.dut'``). A line that still names a term is dropped.
- Identifiers such as `tbx_sig` or `my_tb` stay public, and the long-name control `tb_adder4` behaves as before.
- Dropping a line that mentions a short private token, for example a plusarg value `7`, is the deliberate, conservative trade-off.

### M3B-R1-N1: lost evidence is flagged. **Fixed (claimed)**

Missing or unusable expected logs set `truncated=True` (via the I1 reader). A complete, successfully read log, including an empty stdout, leaves `truncated=False`. Tests assert the flag, not only empty entries.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_feedback.py tests/unit/test_repair_prompts.py` | **98 passed** (85 earlier + 13 new) |
| Same command with `PATH=/usr/bin:/bin` | **93 passed, 5 skipped**, all "iverilog and/or vvp not found on PATH" |
| Same options: `tests/unit/test_repair_models.py tests/unit/test_generation_models.py tests/unit/test_prompts.py tests/unit/test_providers.py tests/unit/test_generation_storage.py` | **531 passed** |
| Full suite, same options | **1199 passed** in 55.95 s |
| `PATH=/usr/bin:/bin` + full suite | **1141 passed, 58 skipped** in 19.22 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3b-review.xwgowF/test_probes.py` (Codex's 7 probes, unmodified) | **6 passed, 1 failed.** The FIFO, short-top, missing-log and control probes pass. `test_accepted_small_budget_does_not_return_invalid_feedback` now raises the documented `FeedbackBudgetError` for `max_feedback_bytes=1`, the explicit rejection the review allowed. At review the result was 5 failed, 2 passed. |
| Codex's `real_probe.py`, with a fresh output root and its final reproducer assertion inverted to require no leak (scratch copy `real_probe_fixed.py`) | All three real-Icarus scenarios pass: the syntax-error case gives 2 entries in a 1,614-byte prompt, and the mismatch case gives 1 entry in a 1,617-byte prompt. In the short-top `tb` case, Icarus prints `tb.dut`. The feedback keeps ``error: Unable to bind wire/reg/memory `c'`` and the r-value line, and `tb.dut` is absent from the prompt. |
| `.venv/bin/python -I <scratch>/e2e.py <scratch dir>` (R1 end-to-end probe) | **2 of 2 OK**, unchanged from R1 |

**Sensitivity against the reviewed source.** The test was run against an exact copy of the reviewed `feedback.py` (SHA-256 `52432304`, from an R1 mutation copy whose `feedback.py` was untouched), with `PYTHONPATH` pointed at it.
- All 10 new defect cases fail. The two FIFO cases fail through their 20-second bounded child process instead of hanging pytest.
- The 88 controls and earlier cases pass.

**New tests (13 cases):**
- **I1:** bounded-subprocess FIFO cases for the candidate and the log; symlink and directory substitutions for the candidate and the log.
- **I2:**
  - the exact floor: a valid minimal record at the floor, and `FeedbackBudgetError` one byte below it and at 1 byte;
  - the default and lowered profiles still return valid feedback;
  - the checker summary degrades, then rejects;
  - the unverified-copy fallback respects the budget.
- **I3:** short top, stem and plusarg name/value, with identifier-boundary controls; the long-name control; a real-Icarus short-top regression that writes its private checker in `tmp_path`.
- **N1:** complete evidence is unflagged; a lost stderr or stdout is flagged.

## 4. Notes and limitations

- **Team option.** `check_repair_limits` could require `max_feedback_bytes >= minimum_feedback_bytes(...)`, so the budget error becomes unreachable from validated limits. That is a change to the approved M3-A contract and needs its own claim and review.
- **Short tokens.** Matching short private tokens can drop otherwise useful lines that mention the same token.
- **POSIX flags.** `O_NONBLOCK` and `O_NOFOLLOW` are POSIX flags. On a platform without them the code falls back to `0`, and the descriptor type check still runs before reading. The project's tested scope is POSIX.
- **Concurrency.** A writer racing the bounded read of a regular file can still change what is read. Hashes bind the candidate copy, but compile logs are untrusted text in any case.
- **Carried items.** M3A-R2-N1 stays with M3-D. `M3_PLAN.md`'s M3-A status line remains outside my claim.

## 5. Next step and ownership

Codex should verify I1, I2, I3 and N1 and save `M3B_FEEDBACK_REVIEW_R2.md`. M3-C can proceed under its own claim. My ROADMAP claim is released.

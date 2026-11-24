# M3-B Review R1 — Feedback and repair prompts

**Date:** November 23, 2026  
**Milestone and round:** M3-B, R1  
**Reviewer:** Codex  
**Implementer:** Claude Code  
**Verdict:** **CHANGES REQUIRED**

## Scope and executed evidence

Reviewed [the M3-B handoff](M3B_FEEDBACK_HANDOFF_R1.md), both new application modules and their tests against the [M3 plan](../milestones/M3_PLAN.md) and adopted limits. Codex did not author these implementation files. The code correctly separates feedback from provider execution, reuses the public task prompt, fingerprints repair requests, and preserves the M3-A/M2 interfaces. Three Important findings need correction before relying on this feedback path in the controller.

Reviewed source SHA-256 values:

- `feedback.py` — `5243230461c187c35eb9218accfe7092c745b01f177dc43d003cfaf7f8f96c9d`.
- `repair_prompts.py` — `a22dea6a79a1a855057e8a4adbe9ffa2fa37963458534005cd1e5371d31ede80`.

Existing macOS environment with Python 3.14.6, pytest 9.2.0 and Icarus 13.0. `SCRATCH` is `/private/tmp/capstone-m3b-review.xwgowF`. All Python invocations used `PYTHONDONTWRITEBYTECODE=1`. No dependencies were installed.

| Executed command | Observed result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"` | **1186 passed** in 51.10 s. |
| `PATH=/usr/bin:/bin` followed by the same command with `--basetemp "$SCRATCH/no-icarus"` | **1129 passed, 57 skipped** in 18.11 s. All skips cite missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp "$SCRATCH/focused" tests/unit/test_feedback.py tests/unit/test_repair_prompts.py` | **85 passed** in 0.77 s. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short --basetemp "$SCRATCH/probes" "$SCRATCH/test_probes.py"` | **5 failed, 2 passed** in 4.17 s. Two failures are safely terminated FIFO subprocess probes. Others reproduce the budget, short-name privacy and missing-log findings. Normal diagnostic and default private-top controls pass. |
| `.venv/bin/python "$SCRATCH/real_probe.py"` | Real syntax and mismatch fixtures produce valid feedback and requests, with prompt sizes **1614** and **1617 bytes**. A third real-Icarus scenario confirms short private-top leakage into the repair prompt. |

The third real-Icarus scenario uses a reviewer-authored candidate and private checker file in scratch. It changes no trusted project fixture. The compiler fails on an undeclared candidate identifier, so no simulation is run in that scenario. No model-generated code, live provider, repair loop or FPGA tooling was executed. Claude's mutation tests were not repeated.

## Findings

### M3B-R1-I1 — Feedback file reads can block indefinitely

**Severity:** Important.  
**Reference:** `src/verilog_copilot/feedback.py:177–186`, used by `build_feedback` at `:199–218`.

`_read_bounded` limits byte count using `open(...).read(limit + 1)`. It does not verify a regular file or use a nonblocking open. The function's docstring promises a regular-file read, but a FIFO is accepted by `open` and waits for a writer. This happens before the read cap can help.

**Verified reproduction:** Build an otherwise valid synthetic compile-failure record using the existing test helper `_compile_case`. Replace either its executed candidate copy or `compile.stderr.log` with `os.mkfifo(path)`. In both cases, `build_feedback(record)` failed to return within the review subprocess's **2-second** timeout. The parent killed and reaped each probe child. No unbounded reviewer process was left running.

**Consequence:** Feedback construction can stall the later repair controller outside the compiler/simulator runner's timeout. The adopted 180-second trajectory deadline does not itself interrupt a blocking file open.

**Concrete fix:** Read only regular evidence files using a descriptor that cannot block while opening a substituted FIFO, and check the opened descriptor's file type before reading. Apply this to candidate and log reads. If evidence is unusable, return the documented safe fallback or an explicit bounded evidence error. Avoid a check-then-blocking-open gap. Add bounded subprocess regressions for both candidate and log FIFOs, retaining normal file and missing-file controls.

### M3B-R1-I2 — The fallback can exceed a valid feedback budget

**Severity:** Important.  
**References:** `src/verilog_copilot/feedback.py:134–142`, `:198–206`; lowered limits are accepted by `src/verilog_copilot/repair_models.py:156`.

When the canonical feedback record cannot fit, `feedback_from_compiler_text` substitutes a minimal record without checking that this fallback fits. Candidate-copy failures take another unconditional minimal-record path. The minimal JSON itself needs space even with zero entries.

**Verified reproduction:**

```python
from dataclasses import replace
from verilog_copilot import feedback as f, repair_models as r

limits = replace(r.DEFAULT_REPAIR_LIMITS, max_feedback_bytes=1)
assert r.check_repair_limits(limits) == []
result = f.feedback_from_compiler_text(
    ["candidate.v:2: syntax error\n"], candidate_names=["candidate.v"],
    candidate_line_count=3, limits=limits)
print(r.check_feedback(result, limits))
# ['feedback is 101 bytes; the limit is 1']
```

**Consequence:** A supported lowered limit breaks the builder's documented guarantee that its output passes `check_feedback`. Downstream prompt construction then rejects the record instead of providing a deliberate budget outcome. Default-limit success does not cover this supported boundary.

**Concrete fix:** Define and enforce the minimum representable feedback size, or raise a documented explicit budget error when even the minimum cannot fit. Apply the same rule to every fallback and checker-summary path. Never silently return an over-budget record. Test the exact minimum, one byte below it, the normal lowered profile and default limits. If the API uses a budget exception, document it so M3-E can terminate without invoking a repair or reporting a design failure.

### M3B-R1-I3 — Short private names are excluded from sanitization

**Severity:** Important for the feedback privacy contract.  
**Reference:** `src/verilog_copilot/feedback.py:62–79`, especially `len(t) >= 3` at `:79`.

`private_terms_from_verification` discards private identifiers shorter than three characters. The record model and M1 verifier allow shorter testbench-top names. The sanitizer can then preserve the corresponding private hierarchy clause.

**Verified real-Icarus reproduction:** In scratch, a private `x.v` defines `module tb` and instantiates `adder4 dut`. A reviewer-authored candidate references an undeclared `c`. Icarus emits a candidate-labeled diagnostic containing the scope `tb.dut`. The trusted file path/name remains private, but the top `tb` and stem `x` are discarded by the length filter. `build_feedback` retains the private hierarchy, and `build_repair_request` embeds it. Both feedback and request pass their validators. The standard `tb_adder4` control is correctly sanitized.

**Consequence:** The claim that this filtering can over-drop but never under-drop is false for valid verifier records. Known private verification metadata reaches provider-visible text. The built-in `adder4` checker happens to have a longer top name, which masks the defect in existing tests.

**Concrete fix:** Retain short private names and use appropriate identifier boundaries or conservative scope removal. A diagnostic may be dropped when safe redaction cannot be established. Add short top/stem and short plusarg-name/value tests, plus the real-Icarus short-top regression. Preserve useful public diagnostics and the existing long-name control.

### M3B-R1-N1 — Missing compiler evidence is not marked incomplete

**Severity:** Minor.  
**Reference:** `src/verilog_copilot/feedback.py:213–218`.

An unreadable or missing log returns `(None, False)`, and `build_feedback` only combines the second value with its truncation flag. Deleting a real path from the synthetic compile-failure test produces an empty summary with `truncated=False`. The handoff describes missing evidence as a truncated minimal summary. The current missing-log test asserts only that entries are empty.

**Recommendation:** Distinguish a missing/unreadable expected log from a successfully read empty log and flag lost evidence. Test the flag as well as the empty entries. This can be addressed with I1's reader change.

## Architecture, tests and carried issues

- Import boundaries and the count-only mismatch feedback are appropriate. The real default fixtures reproduce Claude's expected diagnostics, and no private checker terms were found in those two provider views.
- The repair prompt correctly versions and fingerprints public material and uses a longer fence for backticks in the previous candidate. Budget enforcement remains a controller responsibility for prepared requests. It has not yet been tested in an integrated repair loop.
- The new tests cover exact file tokens, continuations, hierarchy removal, UTF-8, byte caps, import boundaries and actual Icarus output. Missing coverage is demonstrated by the independent probes above.
- M3A-R1-I1/I2 remain closed within their R2 scope. `repair_models.py`, `models.py` and the original generation prompt retain their approved hashes. M3A-R2-N1 remains deferred to validated nested-record construction/loading in M3-D.
- No Critical finding was established. I1–I3 block approval of M3-B. M3-C reviewed fixture sequences and board qualification may continue independently under their own exact-file claims.

## Correction and re-review acceptance

1. Fix the regular-file read boundary and evidence-loss flags, enforce a clear minimum-feedback-budget outcome, and eliminate short private-name leakage.
2. Add regressions that directly fail on these cases, with bounded FIFO tests and controls showing safe diagnostics still survive. The budget probe may assert a documented safe rejection if the implementation adopts an explicit budget-error API.
3. Reproduce the two standard real-Icarus repair cases and verify the short-top sentinel stays out of the provider view. Rerun relevant contract tests and the full suite with and without Icarus, reporting actual counts and skips.
4. Save `M3B_FEEDBACK_HANDOFF_R2.md` with issue-by-issue status, changed files, commands and limitations. Preserve the original handoff and this report, update the index and release ownership for Codex re-review.

This review changed only this report, the review index and the roadmap status/ownership entry. Application code, tests, trusted fixtures, earlier reports and Git heads/tags were preserved.

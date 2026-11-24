# M3-E2 Implementation Handoff R2: Corrections for CLI Review R1

**Date:** November 23, 2026
**Slice:** M3, slice M3-E part 2 (the `repair` CLI)
**Implementer:** Claude Code
**Addresses:** [M3E_CLI_REVIEW_R1.md](M3E_CLI_REVIEW_R1.md), findings M3E2-R1-N1 and N2 (both Minor). It builds on [handoff R1](M3E_CLI_HANDOFF_R1.md).
**Status:** Both are claimed fixed. This is implementer evidence; Codex verification is pending (rule 11). M3-F and the FPGA track have not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/cli.py` | `_cmd_repair` changed and one helper added, `_report_repair_interruption`. Also one import (`inspect_repair_run`) and a sentence in the docstring's repair paragraph. An AST comparison with the R1-reviewed file (`9356ad34`) shows those are the only function-level changes; `verify`, `generate` and `main` are unchanged. SHA-256 now `a85dcc97…`. |
| `tests/integration/test_repair_cli.py` | 5 cases appended (27 in total). The R1-reviewed file (`3dabb945…`) is an exact byte prefix of the new one, so the 22 earlier cases are unchanged. SHA-256 now `f8d3cac4…`. |
| `README.md` | The current-status text only (N1), plus the repair section's interruption row. SHA-256 now `47e21693…`. |
| `docs/reviews/M3E_CLI_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-E status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

**Unchanged** (they keep their approved hashes):

| File | SHA-256 prefix |
| --- | --- |
| `repair_controller.py` | `0edf690d` |
| `repair_storage.py` | `e73462ec` |
| `controller.py` | `83657781` |

The other M3 modules, DECISIONS and the historical reports are also unchanged. `git diff --quiet HEAD` over `tests/fixtures`, `src/verilog_copilot/tools`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status (claimed; Codex verification pending)

### M3E2-R1-N2: the interruption message now reports what was actually saved. **Fixed (claimed)**

On SIGINT or SIGTERM, `_cmd_repair` now calls `_report_repair_interruption`. It runs the read-only `inspect_repair_run` on the output and words the message by what it finds:

| Saved state found | Message |
| --- | --- |
| The run inspects complete (the signal arrived after `result.json` was committed) | "the repair run had already completed: result.json was written and inspects complete" |
| `result.json` is present but the run does not inspect complete | "result.json is present but the run does not inspect complete; check the artifacts … before use" |
| No run directory | "repair run incomplete, no result written; no run directory at …" |
| Otherwise | The original "repair run incomplete, no result written; partial artifacts in …" |

If another signal arrives during the check, the message falls back to the neutral "saved state not determined; inspect … before use".

**The `try` now covers the summary printing too**, as well as tool discovery. A signal while the summary was being printed used to fall through to `main`'s shared handler, whose "run incomplete, no verdict written" was equally inaccurate after a commit. `main`'s shared handler is unchanged, so `verify` and `generate` messages are unchanged.

**Exit codes are unchanged:** 130 or 143 even when a completed result was found. The process was interrupted, and that keeps the existing signal-exit convention. The committed result is left as it is and described accurately. If the reviewer prefers the verdict's exit code in that case, it is a one-line change.

### M3E2-R1-N1: the README's current status matches the implementation. **Fixed (claimed)**

Only status statements changed:

- **Header "Current application" row:** M1–M3 software slices, including offline bounded repair with reviewed fixtures.
- **Overview sentence:** the repair trajectories driven by reviewed fixture sequences are implemented; live inference, and so repair of real model output, is planned.
- **Architecture sentence:** the offline extension is implemented and live adapters are planned. The link now points to `M3_PLAN.md` instead of `M2_PLAN.md`.
- **Status table:** the old row "Runtime model integration and simulation-guided repair: planned; no … repair loop" is split in two:
  - offline simulation-guided repair, implemented and tested, with the canned-response caveat, a link to the E2 review and "M3-F pending";
  - runtime model integration, planned, with the Q05 execution block.
- **Approval paragraph:** the M2-A-only sentence is replaced by:
  - the M2 acceptance (`M2_REVIEW_R1`) and pre-M3 correction (`M2_REVIEW_R2`) verdicts;
  - the M3 A–E slice verdicts, each APPROVED WITH NON-BLOCKING ISSUES, linking the E2 review;
  - the pending M3-F acceptance and the Q11 FPGA track.

  It keeps the open live-model, isolation, benchmark and checkpoint caveats.
- **Repair section:** the 130/143 row now describes the state-aware message.

Dated historical reports are untouched.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. Options are `-p no:cacheprovider -rs -W error::SyntaxWarning` throughout.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/integration/test_repair_cli.py` | **27 passed** (22 earlier + 5 new) |
| Same command with `PATH=/usr/bin:/bin` | **12 passed, 15 skipped**: lines 58 (×12), 75 and 173 (×2), all "iverilog and/or vvp not found on PATH". The 5 new cases run here too: without Icarus the run completes as `missing_tool`. |
| `tests/unit/test_cli.py tests/integration/test_cli_end_to_end.py tests/integration/test_generate_cli.py` (existing `verify`/`generate` CLI tests) | **43 passed** |
| Full suite | **1434 passed** in 89.81 s (1429 before + 5 new) |
| `PATH=/usr/bin:/bin` + full suite | **1343 passed, 91 skipped** in 30.37 s. Every skip is "iverilog and/or vvp not found on PATH" (0 other skips). |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

**The new tests (DOUBLE, for signal timing only).** A driver wraps the real `run_repair` and calls the real `cli.main` on `pass-first`, with production defaults. It sends an actual signal to its own process at a controlled boundary:

| Boundary | Signal | Expected |
| --- | --- | --- |
| After the result is committed | SIGINT, SIGTERM | 130/143, "already completed", and no "no result written". The run still inspects complete. This is the reviewer's reproduction. |
| During the first summary `print` | SIGINT | Same as above |
| Before the run starts | SIGTERM | 143, "no run directory at", and no output was created |
| After the result is committed and the stored `candidate.v` changed | SIGINT | 130, "does not inspect complete" |

The existing active-vvp signal tests still require "no result written", `vvp_seen` and no surviving descendant.

**Sensitivity.** I rebuilt a scratch tree with the R1-reviewed `cli.py` (`9356ad34`) and everything else current, including `tests/fixtures`, and pointed `PYTHONPATH` at it. **All 5 new cases fail on it and pass on the fix.**

## 4. Limitations and carried items

- **Process-table access.** As the review recorded, the active-vvp signal tests need `ps`/`pgrep` access. The new boundary tests do not.
- **Second signal.** A second signal during the inspection falls back to the neutral message; this was not exercised by a test. A signal that lands after the message is printed but before return is outside what the CLI can report.
- **Platform.** The tests were verified on macOS only; Linux signal behavior and SIGHUP were not exercised.
- **Outside my claim:** the README's "Testing and verification" section still quotes the M2-G counts (876 tests), and `M3_PLAN.md` still has its stale M3-A status line. M3-F documentation is the natural place to refresh both.
- **Carried:** M3-P9 remains proposed, M3C-R1-N2 remains deferred, and the 104 s reservation, `sim.vvp` estimate and parent-path race are unchanged (E1/D limitations).

## 5. Next step and ownership

Codex verifies N1 and N2 and saves `M3E_CLI_REVIEW_R2.md`. Then M3-F's software acceptance matrix (AC1–AC12) can be prepared under its own claim. AC13/AC14 depend on board and tool access (Q11), which is still unresolved. My ROADMAP claim is released.

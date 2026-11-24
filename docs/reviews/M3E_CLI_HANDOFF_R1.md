# M3-E2 Implementation Handoff R1: The `repair` CLI

**Date:** November 23, 2026
**Milestone and slice:** M3, slice M3-E part 2, the `repair` command
**Implementer:** Claude Code
**Builds on:** [M3E_CONTROLLER_REVIEW_R2](M3E_CONTROLLER_REVIEW_R2.md). The repair controller (E1) was approved with non-blocking issues, and the review cleared E2 under its own claim.
**Status:** Implemented and tested. This is implementer evidence, not an independent review. M3-F (full acceptance) and the FPGA track have not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/cli.py` | Additive `repair` subcommand (`_cmd_repair`, parser and dispatch) and the module docstring. Compared with the approved version (`f2ccf45b`), only two lines were replaced, both extended: the docstring's first line and the benchmarks import. `verify` and `generate` are unchanged. SHA-256 now `9356ad34…`. |
| `tests/integration/test_repair_cli.py` | New. 22 test cases, 15 of them with real Icarus. SHA-256 `3dabb945…`. |
| `README.md` | New section, "Run one offline repair trajectory": usage, exit codes, executed examples, evidence labels and the "not a model baseline" note. The planned "Next work" row no longer exists, so no row was edited. |
| `docs/reviews/M3E_CLI_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-E status line. |
| `docs/ROADMAP.md` | My claim row only, now released. |

**Unchanged:** these keep their approved hashes:

| File | SHA-256 prefix |
| --- | --- |
| `repair_controller.py` | `0edf690d` |
| `controller.py` | `83657781` |
| `repair_storage.py` | `e73462ec` |

The rest of M3-A/B/C/D, the registry, the fixtures, DECISIONS and the M1/M2 tests are also unchanged. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Design

**Command:** `verilog_copilot repair --task <id> --sequence <id> --output <new dir>`.
- `--task` and `--sequence` accept only registered choices; anything else exits 2 through argparse.
- The run uses the sequence's own reviewed limits, with no overrides, so the controller's sequence-limit preflight can never be bypassed from the CLI.
- The model label is fixed at `offline-mock`.
- The command calls the approved `run_repair` with its production defaults: the scripted reviewed provider, registry trust, M1 `verify` and `RepairRun`.

**Exit codes** follow the final verdict, using M2's mapping:

| Exit | Meaning |
| --- | --- |
| 0 | Pass |
| 1 | Fail. This includes a budget, repeat or non-repairable stop after a definite failure; the code follows the failed verdict, not the stop reason. |
| 3 | Unknown: timeout, missing tool, provider failure or blocked provenance. For provenance this comes from source, not a CLI run: `provenance_blocked` maps to `Verdict.UNKNOWN` in `models.py:429`, and the CLI exits by verdict. |
| 2 | Usage error: `ConfigError`, an existing output, an unusable output parent, or an invalid choice |
| 130 / 143 | SIGINT / SIGTERM. The message names the partial-artifact directory and says no result was written. |

Any other unexpected error still goes through `main`'s existing handler (exit 3).

**Output:** the task, sequence, stop reason, final verdict and category, the call counters, one line per attempt (outcome plus category or halt reason) and the artifact directory.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/integration/test_repair_cli.py` | **22 passed** |
| Same command with `PATH=/usr/bin:/bin` | **7 passed, 15 skipped**: lines 58 (×12), 75 and 173 (×2), all "iverilog and/or vvp not found on PATH" |
| Same options: `tests/unit/test_cli.py tests/integration/test_cli_end_to_end.py tests/integration/test_generate_cli.py` (the existing `verify` and `generate` CLI tests) | **43 passed** |
| Full suite, same options | **1429 passed** in 104.51 s (1407 before + 22 new) |
| `PATH=/usr/bin:/bin` + full suite | **1338 passed, 91 skipped** in 32.68 s. Every skip is "iverilog and/or vvp not found on PATH". |

**README examples, executed from the repository root** (real Icarus 13.0, reviewed mock fixtures). All four runs inspect complete:

| Command | Exit | Result |
| --- | --- | --- |
| `repair --task adder4 --sequence wrong-behavior-then-correct --output runs/m3-repair-mismatch` | **0** | `test_mismatch` → pass, 2 calls |
| `repair --task adder4 --sequence syntax-error-then-correct --output runs/m3-repair-compile` | **0** | `compile_error` → pass, 2 calls |
| `repair --task adder4 --sequence exhausted-one-repair --output runs/m3-repair-exhausted` | **1** | `repair_budget_exhausted` under the one-repair limit |
| `repair --task adder4 --sequence cycle-back --output runs/m3-repair-cycle` | **1** | `repeated_candidate` |

These are git-ignored local artifacts. Rerunning the same commands in this checkout exits 2, because the outputs now exist; the README says so.

**What the tests cover**, by evidence type:

- **REAL** (the public CLI as a subprocess, production defaults, real Icarus):
  - **all 12 reviewed sequences:** exit code, stored stop reason and provider-call count, final category, limits and printed stop line. Every saved run inspects complete. This covers:
    - repaired mismatch and repaired compile error;
    - an immediate pass;
    - repeat and cycle stops;
    - one-repair exhaustion;
    - provider failure, initial and on repair;
    - timeout, policy, extraction and interface outcomes, which are not repaired;
  - **repaired-mismatch lineage:** parent ID, checker counts, and the feedback category and counts;
  - **SIGINT and SIGTERM** are sent by a Python driver, because bash background jobs ignore SIGINT.
    - The driver walks the `ps` table until it sees `vvp` among the CLI's descendants, and fails if vvp never appears within 30 s. It then records every descendant PID and signals the CLI.
    - Result: exit 130 or 143 and "no result written". None of the recorded descendant PIDs is still alive, and `pgrep -f <output>` matches nothing (the driver's own PID excluded). The run inspects incomplete with no `result.json`, and the partial evidence is kept: manifest, public task, request, response, candidate record and RTL.
    - Executed reports for both signals: `vvp_seen: true`, `children: ['vvp']`, `children_left: []`.
- **Missing tools** (`PATH=/usr/bin:/bin`, run in both environments): exit 3, `missing_tool`, `non_repairable_outcome`, inspects complete.
- **Usage errors:** unknown sequence or task (exit 2, no output); an existing output is refused and left untouched; a regular file as the output parent; `verify`, `generate` and `repair` all registered.

**Mutation check** (scratch copies, with `PYTHONPATH` pointing at each mutant):
- **fail exits 0:** caught by 6 tests;
- **usage errors not caught:** caught by 2;
- **no repair-specific interrupt handler:** caught by 1, the SIGINT case. SIGTERM goes through its own handler. This was run against the earlier driver and not rerun; the exit-code and message assertions it relies on are unchanged.
- **the runner leaves the tool running when interrupted:** in a scratch copy of `tools/process.py`, the `finally` block skips `_kill_tree` and the reap while an exception is propagating. Both signal tests fail on `children_left`, and two vvp processes stayed alive. I killed them by PID afterwards.
  - The earlier `pgrep`-only driver, run against the same mutant, reported `left: []` while vvp leaked. vvp runs as `vvp -n sim.vvp` with a relative path (`simulation.py:282`), so its argv never names the output directory.
  - **This was a vacuous check in my first draft of this test, found before review.** The descendant-PID check above replaces it.
  - Mutant setup note: scratch copies must include `tests/fixtures`, because `local_fixtures` resolves fixtures relative to the package. A `src`-only copy exits 3 without starting vvp, and the `vvp_seen` guard fails on it.

## 4. Coverage boundaries for review

1. **Provenance denial is not reachable through the CLI** with reviewed fixtures: by design, the scripted provider only returns pinned registry bytes. Its evidence stays at controller level: DOUBLE byte-swap and other-case tests with registry trust, plus a REAL `Popen` spy showing no process launches.
2. **Default-limit exhaustion** is covered by the labeled controller test double, per the user's decision. Through the CLI, the reviewed `exhausted-one-repair` sequence shows real exhaustion under its own one-repair limit.
3. **The signal test was verified on macOS only.** It uses `ps -A -o pid=,ppid=,comm=` and `pgrep -f` with the driver's own PID filtered out. Linux `ps`/`pgrep` accept these options, but the test was not run there.
4. **SIGHUP** is not exercised. Its handler is the existing M1/M2 mechanism shared with SIGTERM.
5. **Inspection** has no CLI command. The README points to `inspect_repair_run`. Adding an `inspect` command would be a separate scope decision.

## 5. Limitations and carried items

- These offline runs show the repair pipeline with reviewed canned responses. They are not model repair results.
- Live providers, generated-RTL isolation (Q05) and benchmark evaluation remain separate gates.
- The 104 s reservation and the `sim.vvp` estimate are reservations, not hard runtime caps (as in E1).
- The disclosed parent-path race is unchanged.
- **Carried:** M3-P9 remains proposed. M3C-R1-N2 remains deferred. `M3_PLAN.md`'s stale M3-A status line is outside my claim.
- **Still needed for full M3:** M3-F (the full acceptance matrix and the independent `M3_REVIEW_R1.md`) and the M3-HW board track (Q11).

## 6. Next step and ownership

Codex reviews E2 and saves `M3E_CLI_REVIEW_R1.md`. After approval, M3-F acceptance can be planned. The hardware track depends on the board decision (Q11). My ROADMAP claim is released.

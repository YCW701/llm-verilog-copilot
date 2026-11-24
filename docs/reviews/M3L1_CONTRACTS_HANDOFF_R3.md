# M3 Live Demo L1 Implementation Handoff R3: Correction for Contracts Review R2

**Date:** November 23, 2026
**Slice:** live demo L1, live contracts and gate design ([plan](../milestones/M3_LIVE_DEMO_PLAN.md))
**Implementer:** Claude Code
**Addresses:** [M3L1_CONTRACTS_REVIEW_R2.md](M3L1_CONTRACTS_REVIEW_R2.md), CHANGES REQUIRED, finding M3L1-R2-I1 (Important). It builds on [handoff R2](M3L1_CONTRACTS_HANDOFF_R2.md). The I2–I5 closures verified in R2 are preserved.
**Status:** R2-I1 is claimed fixed. This is implementer evidence; Codex re-review is pending (rule 11). Nothing is adopted by the team: Q02, Q05 and G1 (AC13/AC14) remain open.

## 1. Changed files

| File | Change | SHA-256 (R2 → R3) |
| --- | --- | --- |
| `src/verilog_copilot/live_models.py` | The process-shape validator (`_process_shape_problems`) only | `12225fdf…` → `7db2c69ea5bff852e1e3349ff345f0cc9a28651e0cc1bde3307e338d505f31cb` |
| `tests/unit/test_live_models.py` | 12 appended regression and control cases. One existing parametrized case was put in canonical form (see §2). | `180d5cf4…` → `e6ac7f0d239f0c0b6094633c72872f8baac6a3c0fa5bb347bc59fcb0d2f3b436` |
| `docs/contracts/live_demo_v1/README.md` | One rule sentence on canonical process records | — |
| `docs/reviews/M3L1_CONTRACTS_HANDOFF_R3.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One status line and handoff row; my claim row (released) and one dated sentence | — |

**Unchanged:**
- **Example builder:** `tests/unit/live_examples.py` (`128b4dbd…`) is unchanged. I ran the writer by mistake; the builder is unchanged, and the golden tests confirm the 12 example files are byte-identical.
- **Approved code:** a SHA-256 comparison of `src/`, `tests/`, `pyproject.toml` and `docs/contracts/` against the R2 snapshot shows every file outside the L1 code unchanged.
- **Other documents:** DECISIONS is unchanged; the R1 amendment note already covers LD-P9's process rule.

**Not done:** no SDK, UI, installation, API call or execution of model-generated RTL, and nothing was committed or pushed.

## 2. M3L1-R2-I1: malformed completion facts became repairable compile errors. **Fixed (claimed)**

**Fix.** `_process_shape_problems` now enforces the runner's canonical form. In `tools/process.run_process`, a non-negative return code becomes `exit_code` and a negative one becomes `exit_code=None` with `signal=-rc`.

| Field | Rule |
| --- | --- |
| `exit_code` | A non-negative integer, or None |
| `signal` | A positive integer, or None |
| Both together | A record has either an exit code or a signal, never both |
| `spawn_error` | Non-empty text, or None. An empty string no longer counts as a completion fact. |

A process with no exit code, signal, timeout or spawn error is still rejected. As a result, `compile_error` can follow only from a real non-zero normal exit, with no timeout, signal, spawn failure or capture failure: process-derived status already requires `failed`, and `failed` now needs such an exit. A malformed record is rejected rather than reclassified, and no runner change was needed.

**Regressions.**
- **Negatives.** Six compile-error records are each rejected by `check_isolated_result` and `isolated_authority_problems`. Each one also gives `is_live_repairable` = false with complete host context and test registries:
  - no completion fact;
  - an **empty spawn error** (reported case 1);
  - a **negative exit with no signal** (reported case 2);
  - both an exit code and a signal;
  - signal 0;
  - a negative signal.
- **Positive controls.**
  - The valid compile error is still accepted and repairable under the same host context.
  - These outcomes are still accepted by the standalone validator and the authority helper: a canonical compile timeout and simulation timeout (`exit_code=None`, `signal=9`, `timed_out=True`), a non-empty spawn error as infrastructure, a canonical signal kill as infrastructure, and the normal zero-exit pass.

**One existing case changed.** In `test_inconsistent_isolated_results_are_rejected`, one case was `exit_code=0` plus `signal=9`, which is not canonical. The new shape rule rejects it first, with the more precise "either an exit code or a signal" message, so its "contradicts" needle no longer matched. I changed it to the canonical kill (`exit_code=None`, `signal=9`) with status `ok`. That keeps its original intent, a signal contradicting an `ok` status, and it is still rejected with "contradicts".

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. The options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_live_models.py` | **246 passed** (234 + 12) |
| Reviewer files `/private/tmp/capstone-m3l1-r2-review.7fx0ga0a/test_review_probes_adapted.py` and `test_extra_boundaries.py`, unmodified | **28 passed** (18 adapted originals + 10 extra boundaries) |
| New `r2_i1` tests against the **reviewed R2** `live_models.py` (`12225fdf…`, saved copy) in a scratch tree | **2 failed, 10 passed**. The two failures are exactly the reported records, `empty-spawn-error` and `negative-exit-no-signal`. The other four negatives were already rejected in R2 and remain as guards; all controls pass. |
| Full suite | **1681 passed** in 99.92 s (1435 + 246). It needs process-table access for the existing signal tests, as before. |
| `PATH=/usr/bin:/bin` + full suite | **1590 passed, 91 skipped** in 33.88 s (1344 + 246). Every skip is "iverilog and/or vvp not found on PATH"; there are no other skips. |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

The saved R2 copy is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l1r3/live_models.R2.py`, which is scratch only.

**Evidence type.** All L1 tests remain pure and offline: hand-built records, explicit test registries and test host context. The module's execution registries stay empty.

## 4. Limitations and carried items

- **Only the shape is checked.** The canonical-form rule checks a record's shape, not that a real runner produced it. Building receipts from actual launches is L3/L4.
- **Not fuzzed.** I did not fuzz the validators exhaustively, beyond the review probes and targeted regressions.
- **Carried from R2:** LD-P7–LD-P12 and the amendments are proposals. The settings-allowlist check against the official documentation is L2. Profile enforcement and filesystem import checks are L3. Cross-reader refusal is L4. Q02, Q05 and G1 (AC13/AC14) remain open.

## 5. Next step and ownership

Codex re-reviews R2-I1 and saves `M3L1_CONTRACTS_REVIEW_R3.md`. L2 and L3 wait for L1 approval and, for paid calls or execution, for Q02 and Q05. My ROADMAP claim is released.

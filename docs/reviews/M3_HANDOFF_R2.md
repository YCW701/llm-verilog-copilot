# M3 Implementation Handoff R2: Correction for Software Review R1

**Date:** November 23, 2026
**Milestone:** M3, slice M3-F software acceptance follow-up
**Implementer:** Claude Code
**Addresses:** [M3_REVIEW_R1.md](M3_REVIEW_R1.md), minor finding M3-R1-N1. It builds on [handoff R1](M3_HANDOFF_R1.md).
**Status:** N1 is claimed fixed. This is implementer evidence; Codex verification is pending (rule 11). G1 (physical FPGA, AC13/AC14) is untouched and still blocked on Q11, so full M3 remains not complete.

## 1. Changed files

| File | Change |
| --- | --- |
| `tests/unit/test_repair_controller.py` | One test appended: `test_m3_r1_n1_checker_inconclusive_is_unknown_and_never_repaired`. The E1-approved file (`9f0a10d5…`, per [M3E_CONTROLLER_REVIEW_R2](M3E_CONTROLLER_REVIEW_R2.md)) is an exact byte prefix of the new file, so the 56 earlier cases are unchanged. SHA-256 now `1d8f82c50a0076a940ccd025cfb3e56d9d7594f1508b45c4fd85dbe868ec9989`. |
| `docs/reviews/M3_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and one status line. |
| `docs/ROADMAP.md` | My claim row (now released) and one dated status sentence. |

**Unchanged:** all application source, fixtures and the registry. The source hashes are the approved ones:

| File | SHA-256 prefix |
| --- | --- |
| `repair_models.py` | `32b7427e` |
| `repair_controller.py` | `0edf690d` |
| `repair_storage.py` | `e73462ec` |
| `cli.py` | `a85dcc97` |

README, the M3 plan, DECISIONS and historical reports are also unchanged. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. M3-R1-N1: controller-level inconclusive-checker regression. **Fixed (claimed)**

**Evidence type: DOUBLE.** No reviewed fixture or trusted checker produces an inconclusive result. A synthetic verifier therefore returns an M1-shaped record whose checker did not finish (`CheckerSummary(UNKNOWN, CHECKER_INCONCLUSIVE, 0, None, None, 256, …)`). No trusted checker, testbench or expectation is added or altered. The test follows the reviewer's probe in [M3_REVIEW_R1 §2](M3_REVIEW_R1.md#2-independently-executed-verification), using the file's existing `SpyProvider`, `run` and `fake_verify` helpers.

The real controller, the real `RepairMockProvider` and real storage run on `wrong-behavior-then-correct`, a sequence that would be repaired had the checker reported a mismatch. The test asserts:

- the stop reason is `non_repairable_outcome`, the final verdict `unknown` and the category `checker_inconclusive`;
- 1 provider call, 0 repairs invoked and 0 prepared-but-not-invoked;
- the provider saw one initial request and no repair request, and the verifier ran once;
- the single attempt records `checker_inconclusive`, and no attempt `001` directory exists;
- the saved run inspects complete.

**Sensitivity** (scratch copies of `src` and `tests`, with `PYTHONPATH` pointed at the copy):

| Mutant | Result |
| --- | --- |
| `decide_after_attempt` without its `is_repairable` stop | **The test fails.** The controller moves on to a repair, and storage refuses it: "a repair attempt follows only a completed, repairable attempt". |
| `REPAIRABLE_CATEGORIES` marks `checker_inconclusive` repairable | The test still passes. `is_repairable` also requires a definite `fail` verdict, and an inconclusive result is `unknown`. This shows the layered checks rather than a gap in the test. |

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory. Options are `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options> tests/unit/test_repair_controller.py -k m3_r1_n1` | **1 passed**, 56 deselected |
| Same with `PATH=/usr/bin:/bin` | **1 passed**. The test needs no Icarus. |
| `.venv/bin/python -m pytest <options> tests/unit/test_repair_controller.py` | **57 passed** (56 earlier + 1) |
| Full suite | **1435 passed** in 96.67 s (1434 + 1). It needs process-table access, as before. |
| `PATH=/usr/bin:/bin` + full suite | **1344 passed, 91 skipped** in 31.32 s. Every skip is "iverilog and/or vvp not found on PATH" (0 other skips). |
| `pgrep -lf "vvp -n"` after the runs | No vvp process left |

The M1/M2 files are unchanged, so their 880 and 827/53 counts are unaffected; the one new case is an M3 addition (M3 now 555 with Icarus, 517 passed and 38 skipped without).

## 4. Other review items

- **G1 (Important, hardware):** not addressed. It needs a team decision on Q11: board and part, toolchain and licence, build and programming host, and hardware owner. Nothing about hardware is assumed here.
- **DECISIONS §9 note:** not addressed. The review asks for review-pointer refresh and a record of any real adoption authority for the M3 record choices and M3-P9. Adoption is a team decision, so I have not edited DECISIONS.
- **Evidence script exit status:** unchanged. The companion probe stays a scratch report generator, not a repository gate.
- **Carried, unchanged:** M3-P9 proposed; M3C-R1-N2 deferred; the 104 s reservation, `sim.vvp` estimate and parent-path race; Linux, SIGHUP and second-signal timing untested.

## 5. Next step and ownership

Codex verifies N1 and saves the next M3 review. M3-HW (AC13/AC14) can start once Q11 is resolved. My ROADMAP claim is released.

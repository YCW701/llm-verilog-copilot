# M3 Live Demo L2b Implementation Handoff R2: Corrections for Generate-Only Review R1

**Date:** November 28, 2026
**Slice:** live demo L2b, generate-only path ([plan](../milestones/M3_LIVE_DEMO_PLAN.md) §6, row L2)
**Implementer:** Claude Code
**Addresses:** [M3L2B_GENERATE_REVIEW_R1.md](M3L2B_GENERATE_REVIEW_R1.md), CHANGES REQUIRED, findings **M3L2B-R1-I1**, **M3L2B-R1-I2** (Important) and **M3L2B-R1-N1** (Minor). Builds on [handoff R1](M3L2B_GENERATE_HANDOFF_R1.md).
**Status:** I1, I2 and N1 are claimed fixed. This is implementer evidence; Codex re-review is pending (rule 11). LD-P16 and LD-P18 in [DECISIONS](../DECISIONS.md) were revised to match. They remain proposals, and LD-D4's amounts are unchanged.

**Not done:**
- No paid or live API call, no real credential and no real DNS lookup.
- No model-generated RTL was executed.
- Nothing was installed, committed or pushed.
- The L2a adapter, the process runner, `repair_storage.py`, the offline paths, the fixed profile and the budget amounts are unchanged.
- The live smoke run (Q02), Q05 and G1 (AC13/AC14) remain open.

## 1. Changed files

| File | Change | SHA-256 (reviewed R1 → R2) |
| --- | --- | --- |
| `src/verilog_copilot/live_ledger.py` | I1 safe ledger and lock access; I2 OS-error normalization and `LedgerCommitUncertain` | `08a90c1f…` → `e446f7a70a63d99872abb7e2bba8dd1bbffb417a3365c5c77abd59c9178c1d6b` |
| `src/verilog_copilot/live_storage.py` | I1 safe, bounded final audit; I2 OS-error normalization | `9dad6921…` → `0c37823b8ae5da3815b371aff52a72c499619ad3ab276917fdf96d0c1323369a` |
| `src/verilog_copilot/live_service.py` | I2 state read back after a failed close; original errors never replaced | `5401057e…` → `c8856e58cb096aaa30569e03b4b9655ad4cc80aabf5325e457a441c2d89b1fb5` |
| `src/verilog_copilot/cli.py` | I1 safe configuration read; N1 saved-state-aware interruption message (the `live-generate` helpers only) | `562b42d7…` → `cdeac80bd735b8cd24d8f53264c542be0a279e7f8ad5ec6df17a1d5182b05285` |
| `tests/unit/test_live_ledger.py` | 5 new test functions (6 cases), plus the `within` SIGALRM bound | `c98e5368…` → `eb3e277f23930bc4103644d4dfdd1454b308fcaf3edce501e6ab2d4a8e837ebf` |
| `tests/unit/test_live_service.py` | 7 new functions (9 cases) | `9a2a79ae…` → `842dc015c56f11633ac45f4978fa926a6e5944cb35272d2fcea9f4ff0ce36a42` |
| `tests/unit/test_cli_live.py` | 5 new functions | `6fb654a9…` → `63f42a9a0ec8f59b40e8dcc5805ad35b6b15853e1d20c5220f7d53452edb2180` |
| `docs/DECISIONS.md` | LD-P16 and LD-P18 rows only | — |
| `docs/reviews/M3L2B_GENERATE_HANDOFF_R2.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | L2b status line and one handoff row; my claim row (released) and one dated sentence | — |

These are unchanged: `live_models.py` (`d9550b0e…`), the adapter (`6b982558…`), `tools/process.py` (`25bc1c19…`), `repair_storage.py` and `pyproject.toml`. The corrections reuse the existing reviewed helper `repair_storage._read_regular`: a non-blocking, no-follow open, the descriptor type checked before any read, and a bounded read. No new helper or framework was added.

## 2. M3L2B-R1-I1: blocking reads and substituted evidence. **Fixed (claimed)**

| Read | Before | Now |
| --- | --- | --- |
| Ledger (`spend_ledger.json`) | `O_NOFOLLOW` open, which blocks on a FIFO before `fstat` | `_read_regular`: refused at once if not a regular file. A missing file still means an empty ledger. |
| Lock (`live_run.lock`) | `O_RDWR \| O_CREAT \| O_NOFOLLOW` | Also `O_NONBLOCK`, and the opened descriptor must be a regular file. Any `flock` error other than "busy" is a `LedgerError`. |
| Final audit (`_check_disk`) | `Path.read_bytes()`: follows symlinks, blocks on a FIFO, unbounded | `_read_regular` bounded by each file's published size. A symlink (even to identical bytes), FIFO, device, grown or unreadable file is refused as `LiveStorageError`. The inventory check (`os.walk`, not following directory symlinks) is unchanged. |
| Configuration (`--config`) | `open()`, which blocks on a FIFO | `_read_regular` with the 64 KiB bound. A FIFO, device or symlink is a configuration error (exit 2). **Symlinked configs are deliberately unsupported** (stated in LD-P18); pass the real file. |

## 3. M3L2B-R1-I2: real I/O failures. **Fixed (claimed)**

**Ledger:**
- **Domain errors:** every OS failure in directory creation, lock open or lock, read, temp-file write, fsync or `os.replace` is a `LedgerError` with a bounded message (step and error type only).
- **Failed writes:** a failure before the replace leaves the old ledger unchanged and the temp file removed.
- **Uncertain commit:** a failure while confirming durability after the replace (the directory fsync) raises `LedgerCommitUncertain`. The new contents are then visible, so callers must read the ledger back.
- **Cancellation** still propagates unchanged.

**Storage:**
- **Domain errors:** OS failures creating the run directory, making attempt directories, or writing, fsyncing or linking an artifact are `LiveStorageError`s naming the file and the error type.
- **Collisions** still raise `OutputExistsError`.
- **Temp files:** a temporary file is always removed. If removal fails, the final inventory refuses the run.

**Service:**
- **After `result.json` is published:** a failed close no longer raises. The service reads the ledger back and returns the run with `ledger_entry` as the ledger actually records it, and a warning that states that state:
  - "stays open and counts in full" when it is still `reserved`;
  - "records it as settled …; this update may not survive a crash" after an uncertain commit;
  - "could not be read back; treat the reservation as open" when even the read-back fails.
- **Error cleanup:** a failed close is added as a note (`add_note`) to the original exception, which is never replaced.

**CLI:** a post-publication ledger failure now prints the normal summary plus `warning: …`, and exits with the verdict's code (3) instead of "internal error".

## 4. M3L2B-R1-N1: interruption message. **Fixed (claimed)**

`_report_live_interruption` checks only file metadata, and reads nothing:
- **`result.json` is a file:** "the live run had already completed: result.json was written …; its spend reservation may still be open".
- **The run directory exists without a result:** "partial artifacts".
- **No run directory:** "no run directory".
- **A further signal or OS error during the check:** "saved state not determined".

Signal exit codes are unchanged.

## 5. Evidence

**Environment:**
- macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0.
- The existing `.venv` (`anthropic` 2.13.0, `httpx2`/`httpcore2` 2.16.2). Nothing installed.
- `PYTHONDONTWRITEBYTECODE=1`.
- Scratch directory `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2b`. Run logs are in `$S/r2runs`.
- `H=$S/sdk-hidden`, whose `anthropic/__init__.py` raises `ImportError`.

Every command spells out `-p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$S/r2runs/<name>-tmp"`.

| Selection | Result |
| --- | --- |
| Whole suite | **1916 passed** |
| Whole suite, `PATH=/usr/bin:/bin` | **1825 passed, 91 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |
| Whole suite, `PYTHONPATH=$H` | **1792 passed, 124 skipped**. Every skip is "optional Anthropic SDK ('live' extra) not installed". |
| The three L2b files, `PYTHONPATH=$H` | **82 passed, 16 skipped** |
| The three L2b files | **98 passed** |
| Codex's 13 probes, unchanged (`/private/tmp/capstone-m3l2b-review.ektlt2v_/test_review_probes.py`, SHA `a67f5f46…`) | **13 passed**. This includes the 10 earlier defect assertions and the 3 controls. |
| After the runs | `~/.verilog-copilot` absent; no `.pytest_cache`; 0 HDL or lookup processes |

### 5.1 New tests against the reviewed R1 sources

**Setup:** `$S/r1tree` holds the exact reviewed sources (hashes checked: `08a90c1f…`, `9dad6921…`, `5401057e…`, `562b42d7…`) plus the corrected tests. The pytest plugin `$S/shim/l2b_r1_names.py` only defines the new exception name the tests import. The reviewed code never raises it, and the plugin adds no behaviour.

**Command:** `cd $S/r1tree && PYTHONPATH=$S/shim:$S/r1tree/src … pytest -p l2b_r1_names -p no:cacheprovider -q -rf -W error::SyntaxWarning tests/unit/test_live_service.py tests/unit/test_live_ledger.py tests/unit/test_cli_live.py`

**Result:** **17 failed, 81 passed in 9.7 s.** Nothing hung: the three FIFO cases were stopped by the 2 s `within` bound. Every failure is behavioural:

| Failure | Count |
| --- | --- |
| `Hung` after 2 s (ledger, audit and config FIFOs) | 3 |
| A raw OS error escaped where a domain error, a returned outcome or the original error was expected. Service: the `response.json` link, run-directory mkdir, settlement replace (raised instead of returning), settlement directory fsync, and a cleanup replace that masked the original `LiveStorageError`. Ledger: a failed replace, the directory fsync, `NotADirectoryError`, ENOTSUP from `flock` on a FIFO lock, and ELOOP from a symlinked lock. | 10 |
| A same-bytes symlink accepted (`DID NOT RAISE`) | 1 |
| A symlinked config ran (exit 3, not 2) | 1 |
| CLI printed `internal error` instead of the warning | 1 |
| Interruption message denied the published result | 1 |

**Passing on the reviewed sources too:** the regular-file audit control, the "grown file" audit case (the old re-hash already caught it), and the no-run-directory interruption case.

## 6. Single-safeguard reverts

`$S/reverts.py` runs on `$S/tree`, a synced copy with a 344-case baseline that passes. It now has 41 rows: the 28 earlier rows, with three patterns updated for the new code, plus 13 for these corrections. Results are in `$S/reverts2.txt`.

**Caught: 39 of 41.** All 28 earlier rows are still caught.

| New row | Failures |
| --- | --- |
| I1 ledger read non-blocking regular | 2 |
| I1 audit reads regular, no-follow, bounded | 2 |
| I1 config read regular, no-follow, bounded | 2 |
| I2 ledger write errors normalized | 4 |
| I2 uncertain commit distinguished | 2 |
| I2 directory creation normalized | 1 |
| I2 storage publish errors normalized | 1 |
| I2 run directory errors normalized | 1 |
| I2 actual state read back | 1 |
| I2 cleanup failure noted on original | 1 |
| N1 published result reported | 1 |
| I1 lock file regular-type check | **Not caught** |
| I2 lock errors normalized | **Not caught** |

**The two uncaught rows** are a redundant pair on the lock file. Without the type check, `flock` on a FIFO fails with ENOTSUP, which the normalization turns into a `LedgerError`. Without the normalization, the type check refuses the FIFO first. Removing **both** together is caught (1 failure in `test_live_ledger.py`).

## 7. Issue status

| Issue | Status | Evidence |
| --- | --- | --- |
| M3L2B-R1-I1 | **Fixed (claimed)** | §2; regressions for ledger, lock, audit and config FIFOs; same-bytes symlink; grown file; symlinked lock and config; regular-file control. |
| M3L2B-R1-I2 | **Fixed (claimed)** | §3; regressions inject failures at the OS boundary (`os.link`, `os.replace`, the directory `os.fsync`, `mkdir`) and check the returned outcome, the CLI message, the run files and the actual ledger contents together. |
| M3L2B-R1-N1 | **Fixed (claimed)** | §4; regressions for the post-publication and no-directory interruption cases. |

**Decisions.** LD-P16 is revised (failure handling and file safety), and LD-P18 is revised (warning, config file type, interruption message). LD-P17 is unchanged. None is adopted.

## 8. Limitations

All of handoff R1's limitations stand, plus:
- **`O_NONBLOCK`/`O_NOFOLLOW` protect only the final path component.** A symlinked intermediate directory inside a run is caught by the inventory check, since `os.walk` does not follow it. A symlinked ledger *directory* is refused by the plain-directory check.
- **An uncertain commit's update may not survive a crash.** The warning says so; the ledger cannot know.
- **Codex's operational note stands:** a different `--ledger-dir` is a separate budget. The team still needs one agreed ledger and session convention, and account billing controls, before demo use.

## 9. Next step and ownership

The ROADMAP claim "M3 live demo L2b — R1 corrections (I1, I2, N1)" is **released**. Next is Codex's re-review, `M3L2B_GENERATE_REVIEW_R2.md`.

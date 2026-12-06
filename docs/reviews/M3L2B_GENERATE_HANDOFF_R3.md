# M3 Live Demo L2b Implementation Handoff R3: Follow-ups to Generate-Only Review R2

**Date:** November 30, 2026
**Slice:** live demo L2b, generate-only path
**Implementer:** Claude Code
**Addresses:** [M3L2B_GENERATE_REVIEW_R2.md](M3L2B_GENERATE_REVIEW_R2.md), APPROVED WITH NON-BLOCKING ISSUES, Minor findings **M3L2B-R2-N1** (silent terminal temporary-file cleanup failure) and **M3L2B-R2-N2** (exception notes need Python 3.11). Builds on [handoff R2](M3L2B_GENERATE_HANDOFF_R2.md).
**Status:** both are claimed addressed. N1 uses the review's first recommended option, explicit reporting, and one of Codex's extra probes encodes the other option (see §2). This is implementer evidence; Codex verification is pending (rule 11). No decision proposal changed.

**Not done:** no paid or live call, no real credential, no generated-RTL execution, no installation, no commit. The ledger, adapter, runner, contracts, offline paths, profile and budget amounts are unchanged. L3 has not started (see §6).

**Correction to handoff R2.** Handoff R2 §3 said a temporary file that cannot be removed "fails the final inventory". That holds only for files written **before** `result.json`. The terminal write (`result.json` itself) happens after the inventory, which is exactly R2-N1. Handoff R2 is left unchanged; this paragraph is the correction.

## 1. Changed files

| File | Change | SHA-256 (approved R2 → R3) |
| --- | --- | --- |
| `src/verilog_copilot/live_storage.py` | Records a temporary file that could not be removed (`LiveRun.leftover_temporaries`) instead of discarding the failure | `0c37823b…` → `b789dd71fa5158f8be740210e233e796a993d1f401bc2fde3547da144045eaea` |
| `src/verilog_copilot/live_service.py` | `LiveDemoOutcome.storage_warning`; `add_note` used only when available | `c8856e58…` → `cbb1e7c2653c0ccd2ad11462a938703d030df3c824766bcdc52e4977429cd575` |
| `src/verilog_copilot/cli.py` | `live-generate` prints the storage warning as well (one line) | `cdeac80b…` → `a752f37df2257b727024769671c1bb53e22d46e220fa65fed66aed2aacf143c9` |
| `tests/unit/test_live_service.py` | 4 new tests; the existing notes assertion runs only on Python ≥ 3.11 | → `a506323850a713885e1b982dfc26d8302768928361d0419fa17f3eeb2fdff020` |
| `tests/unit/test_cli_live.py` | 1 new test | → `00faa82973c62f969f0b425b885c3df9956e27493bcb714808a9eb35406686e2` |
| `docs/reviews/M3L2B_GENERATE_HANDOFF_R3.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | L2b status line and one handoff row; my claim row (released) and one dated sentence | — |

## 2. M3L2B-R2-N1: terminal temporary-file cleanup. **Addressed (claimed), by explicit reporting**

**Change:**
- **Recording:** `_publish` no longer ignores a failed `os.unlink` of its temporary file. It records the file's run-relative name in `leftover_temporaries`.
- **Before `result.json`:** such a leftover still fails the final inventory, so the run is refused with `LiveStorageError` (now a regression test).
- **After `result.json`:** the result stays published and valid. The service returns `storage_warning`, naming the leftover file. The CLI prints `warning: result.json was published, but … remain in the run directory: .result.json.<random>.tmp` and exits with the verdict's code. The ledger is settled normally.

The completion state and the files therefore agree:
- the result lists exactly the run's files;
- the warning names the one extra file;
- nothing is deleted or hidden.

A strict reader (L4) will correctly refuse such a run until the leftover is dealt with. The warning tells the operator why.

**Why the file is not removed instead.** Codex's extra probe `test_terminal_temp_cleanup_failure_is_not_silently_accepted` asserts that the run root holds exactly the listed files plus `result.json`, so no leftover at all. It **still fails** against this change, by design.
- The temporary name exists because `result.json` is published by an exclusive hard link: it never replaces an existing file.
- If removing that second name fails, the application cannot make it disappear.
- The only way to avoid the name would be to publish by `os.rename`, which on this platform (without a native no-replace rename) would give up the never-overwrite guarantee for the run's completion point.

I judged explicit reporting the safer trade, following the review's first-listed option ("report a terminal cleanup failure explicitly, preserving the already-published result and accurate completion state"). If the team prefers the strict-inventory alternative, it needs a reviewed change to the publication method.

## 3. M3L2B-R2-N2: exception notes on Python 3.10. **Addressed (claimed)**

The cleanup path now calls `add_note` only if the exception has a callable one. The original error always propagates either way.
- **Test of the missing capability:** an exception class whose `add_note` is `None` models Python 3.10. With the cleanup also failing, the original error still propagates, and the reservation stays `reserved`.
- **Existing test:** the notes assertion is now skipped below Python 3.11.
- **Not done:** Python 3.10 itself was **not** installed or run. Declared support is still unqualified, as the review notes.

## 4. Evidence

**Environment:** as handoff R2: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, nothing installed.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2b`, logs in `$S/r3runs`.
- **Options:** every command spells out `-p no:cacheprovider -q -rs -W error::SyntaxWarning`.

| Selection | Result |
| --- | --- |
| Whole suite | **1921 passed** |
| Whole suite, `PATH=/usr/bin:/bin` | **1830 passed, 91 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |
| Whole suite, `PYTHONPATH=$S/sdk-hidden` | **1797 passed, 124 skipped**. Every skip is "optional Anthropic SDK ('live' extra) not installed". |
| The three L2b files, SDK hidden | **87 passed, 16 skipped** |
| The three L2b files | **103 passed** |
| Codex's original 13 probes (`/private/tmp/capstone-m3l2b-review.ektlt2v_/test_review_probes.py`) | **13 passed** |
| Codex's 5 extra R2 probes (`/private/tmp/capstone-m3l2b-r2-review.lznzb9kq/test_extra_probes.py`, SHA `a374455b…`) | **4 passed, 1 failed.** The failure is the strict-inventory N1 probe, explained in §2. The Python 3.10 notes probe now passes. |
| New tests against the approved R2 sources (`$S/r2tree`, hashes checked) | **4 failed, 99 passed.** Three failures are behavioural: the silent leftover (service and CLI) and `AttributeError` replacing the original error. The fourth is structural: R2 has no `storage_warning` field. |
| One-at-a-time reverts of the four new safeguards (`$S/r3tree`) | **4 of 4 caught**: leftover recorded (2 failures), warning returned (2), CLI prints it (1), `add_note` guarded (1). |
| After the runs | `~/.verilog-copilot` absent; no `.pytest_cache`; 0 HDL or lookup processes |

## 5. Issue status

| Issue | Status |
| --- | --- |
| M3L2B-R1-I1, I2, N1 | Fixed (verified in review R2); unchanged, and the 13 original probes still pass |
| M3L2B-R2-N1 | **Addressed by explicit reporting (claimed).** The strict no-leftover alternative is not implemented; see §2. |
| M3L2B-R2-N2 | **Fixed (claimed)** for the missing-capability case. Python 3.10 execution is still unqualified. |
| L2a N1 (final-host cleanup allowance), canonical ledger/session convention | Still deferred, as in review R2 |

## 6. Next slice: L3 needs a decision first

Review R2 names **L3, isolated Icarus backend qualification**, as the next engineering slice. It cannot start on this machine as it stands:
- **No runtime:** on November 30, 2026, `docker`, `podman`, `colima`, `limactl`, `nerdctl` and `orb` were not on PATH, and no runtime application is in `/Applications`.
- **Host:** macOS 27.2.1, arm64.
- **Plan:** it recommends a Linux VM-backed container worker and forbids assuming an installation.

Installing and choosing a runtime needs the user's authorization. So does the Q05 policy adoption that L3 qualifies against. L3 therefore waits for those decisions.

## 7. Ownership

The ROADMAP claim "M3 live demo L2b — R2 follow-ups (R2-N1, R2-N2)" is **released**. Next is Codex's verification of these follow-ups.

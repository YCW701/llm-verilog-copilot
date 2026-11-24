# M3-E1 Implementation Handoff R2: Corrections for Review R1

**Date:** November 23, 2026
**Slice:** M3, slice M3-E part 1 (the repair controller)
**Implementer:** Claude Code
**Addresses:** [M3E_CONTROLLER_REVIEW_R1.md](M3E_CONTROLLER_REVIEW_R1.md), findings M3E-R1-I1 and I2 (Important) and N1 (Minor). It builds on [handoff R1](M3E_CONTROLLER_HANDOFF_R1.md).
**Status:** All three are claimed fixed. This is implementer evidence; Codex verification is pending (rule 11). E2 (the CLI) has not started.

## 1. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/repair_controller.py` | Narrow corrections. SHA-256 `0edf690d…`; it was `0982c400…` at review. |
| `tests/unit/test_repair_controller.py` | 9 regression cases appended. The 47 earlier cases are unchanged. SHA-256 `9f0a10d5…`. |
| `docs/reviews/M3E_CONTROLLER_HANDOFF_R2.md` | New (this file). |
| `docs/reviews/README.md` | One handoff row and the M3-E status line. |
| `docs/ROADMAP.md` | My correction claim row only, now released. |

Unchanged: `tools/process.py` (`25bc1c19`, identical to HEAD), `controller.py` (`83657781`), `cli.py` (`f2ccf45b`), `repair_storage.py` (`e73462ec`), `models.py` (`b3720363`), the other M3 modules, the registry, the fixtures and DECISIONS. `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py`, `tools/process.py` and `pyproject.toml` exited 0. No dependency was installed, no live call was made, and nothing was committed or pushed.

## 2. Issue status (claimed; Codex verification pending)

### M3E-R1-I1: the time reserved for verification now covers cleanup. **Fixed (claimed)**

`verification_time_needed` now reserves:

- both version-probe caps (2 × 10 s);
- the compile and simulation caps;
- `CLEANUP_ALLOWANCE_S`, the runner's cleanup for each of the four processes one verification launches. Each process gets two capture-pump joins of up to `_PIPE_DRAIN_GRACE_S` (5 s) each, plus a 1 s reap margin. In total, 4 × 11 s = 44 s.

At the default limits the reservation is **104 s**. `verify` starts only when at least that much trajectory time remains; otherwise the attempt halts with `deadline_exceeded` before verification. The check runs immediately before the verification directory is created, which is the last point before M1 launches anything that the controller can reach without changing the shared runner.

The runner's private constant is imported read-only; `tools/process.py` is not modified. Verification evidence and outcomes are unchanged, and nothing is relabeled after the fact.

### M3E-R1-I2: unencodable response metadata is normalized. **Fixed (claimed)**

Inside its existing validation, `_invoke` now also requires the whole response to serialize as canonical UTF-8 JSON (`models.canonical_json_bytes`), which is the storage read boundary's requirement. A failure becomes the existing bounded, generic `internal_error` response before the response is stored or trusted. The attempt then ends as a recorded provider failure, with no verification.

- Valid non-ASCII metadata is kept.
- Cancellation still propagates, because only `AttributeError`, `TypeError` and `ValueError` are caught.
- Storage checks and fingerprint rules are unchanged.

### M3E-R1-N1: the never-invoked deadline path has a permanent test. **Fixed (claimed)**

When the deadline passes while a repair request is being built, the request is stored and never sent: `(provider_calls, prepared_not_invoked) == (1, 1)`, and the saved run inspects complete.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0, the existing `.venv`, `PYTHONDONTWRITEBYTECODE=1`, and `--basetemp` under the session scratch directory.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning tests/unit/test_repair_controller.py` | **56 passed** (47 earlier + 9 new) |
| Same command with `PATH=/usr/bin:/bin` | **42 passed, 14 skipped**, all "iverilog and/or vvp not found on PATH" |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3e-review.gp8ew3h3/test_controller_probes.py` (Codex's 11 review probes, unmodified) | **11 passed.** At review: 2 failed, 9 passed. |
| Codex's `real_controller_probe.py`, copied to my scratch with a fresh output root and otherwise unchanged | All **12 of 12** production-default paths with real Icarus match their sequence expectations. The invalid-timestamp run now ends `unknown` / `provider_error` with `inspection_complete: true`; at review it ended `pass` with inspection incomplete. |
| Same options over `tests/unit/test_repair_models.py tests/unit/test_feedback.py tests/unit/test_repair_prompts.py tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py tests/unit/test_repair_storage.py tests/unit/test_controller.py tests/unit/test_generation_models.py` | **611 passed** |
| Full suite, same options | **1407 passed** in 76.13 s |
| `PATH=/usr/bin:/bin` + full suite | **1331 passed, 76 skipped** in 30.69 s. Every skip is "iverilog and/or vvp not found on PATH". |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/smoke.py <scratch dir>` (my R1 smoke run: 12 sequences, default limits, real Icarus, production defaults) | **12 of 12**, unchanged from R1 |

**Sensitivity against the reviewed source.** I rebuilt the reviewed `repair_controller.py` exactly (SHA-256 `0982c400`) by reversing this correction, and pointed `PYTHONPATH` at it.

- **5 of the 9 new cases fail on it:**
  - the cleanup-inclusive reservation value (104 s);
  - Codex's overrun model, where a verification uses its whole reservation;
  - the three unencodable-metadata cases (initial `created_at`, initial `provider_request_id`, repair `created_at`).
- **4 also pass on it:**
  - the N1 positive control;
  - the valid non-ASCII metadata control;
  - the boundary pair, which reads the module's own reservation value and so pins the boundary rule, while the explicit 104 s test pins the amount.

**Evidence labels**, as in R1, also apply to the new tests:
- **OFFLINE with a clock double:** the deadline and boundary tests.
- **DOUBLE:** the metadata tests use the reviewed provider with one metadata field replaced.
- **REAL:** the probe results above.

## 4. Limitations and carried items

- **Not a hard cap.** The cleanup allowance is a reservation computed from the runner's documented grace periods, not a hard wall-clock cap inside M1. A runner change that let the deadline propagate into the tools would need its own claim.
- **`sim.vvp`** is still unbounded at runtime in M1. The artifact check remains an estimate, and the path race disclosed in M3-D is unchanged.
- **Carried:** M3-P9 is still proposed; M3C-R1-N2 is still deferred; `M3_PLAN.md`'s stale M3-A status line is outside my claim.
- **E2 next.** The CLI, signal handling and README usage come in E2, after this review.

## 5. Next step and ownership

Codex should verify I1, I2 and N1 and save `M3E_CONTROLLER_REVIEW_R2.md`. My ROADMAP claim is released.

# M3 Live Demo L6 Readiness Handoff R3 (Refusal Accounting)

**Date:** December 3, 2026

**Addresses:** [M3L6_READINESS_REVIEW_R2](M3L6_READINESS_REVIEW_R2.md) (APPROVED WITH NON-BLOCKING ISSUES, readiness approval retained):
- residual **M3L6-R1-N1** (runbook wording on existing-output refusals);
- **M3L6-R2-N1** (the webpage's exit-2 headline).

Earlier handoffs: [R1](M3L6_READINESS_HANDOFF_R1.md), [R2](M3L6_READINESS_HANDOFF_R2.md).

**Implementer:** Claude Code
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call; no real model output; LD-AC11 is untouched.
- No install, image build or pull, commit or push.
- No change under `src/`, to `demo/jobs.py`, `demo/views.py`, other tests, README, contracts or the plan.

## 1. Issue status (claimed, not independently verified)

| ID | Claimed status | Where |
|---|---|---|
| M3L6-R1-N1 (residual) | **Fixed (claimed)** | [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) §5 "If the run is refused" and the §8 row "Blocked notice after a live start" |
| M3L6-R2-N1 | **Fixed (claimed)** | [demo/app.py](../../demo/app.py) `job_panel`, the finished-job exit-2 notice; regressions in [tests/unit/test_demo_app.py](../../tests/unit/test_demo_app.py) |

### M3L6-R1-N1 (residual): runbook wording

§5 now follows the review's recommended wording:
- **No message alone settles it.** Exit 2 alone, or any message alone, does not prove that no reservation was written. The rule is to **read the message, then check the ledger read-only before retrying**.
- **Existing output directory.** It adds no entry when the directory was found in the first check. The same message can also come later, after a reservation was written. The command then tries to close the reservation, and if closing fails the reservation stays open, without the message saying so. Codex's R2 probe reproduced both outcomes.
- **How entries count** (from `LedgerEntry.committed_microusd`, `live_ledger.py:113-115`):
  - `settled` counts only its `charged_microusd`, so a settled entry at 0 does not count;
  - `reserved` and `ambiguous` count the full reservation.
- **Unreadable or unclear state** is treated as an open reservation. Never edit, reset or delete the ledger; never retry blindly.

The bold-headline caveat added in R2 is removed, because the page no longer makes that claim (see below). The §8 troubleshooting row now says a reservation may still exist, and to check the ledger before retrying.

**A further case found while checking the "nothing was sent" wording (from the code, not probed).** `OutputExistsError` is also raised as "artifact already exists: …" by `LiveRun._publish` ([live_storage.py:270-271, 289-291](../../src/verilog_copilot/live_storage.py#L267-L291)). That happens when a run directory already in use holds an artifact at the path being written. It maps to exit 2 (`cli.py:469`) and can occur **after a request was sent**.
- The runbook therefore no longer says "nothing was sent" for every exit 2; that statement is scoped to the listed pre-request refusals.
- It treats "artifact already exists" like an interrupted run: keep the run directory and check the ledger. The entry may be settled with a charge, ambiguous, or still reserved.
- This is pre-existing behaviour. It is reachable only if something else writes into the run directory during the run.

### M3L6-R2-N1: the webpage's exit-2 headline

Before, every exit 2 showed "The command refused the run before any request; nothing was sent or reserved." ([demo/app.py:327](../../demo/app.py#L327) in the R2 snapshot). Now:

| Job | Headline (bold), followed by "Its message:" and the command's own output, as before |
|---|---|
| Live, exit 2 | "The command refused the run (exit status 2). Exit 2 alone does not show whether a spend reservation was written: read its message, and check the ledger's open reservations before retrying." |
| Offline mock, exit 2 | "The command refused the run (exit status 2)." (the mock path has no ledger) |
| No run directory, other exit | unchanged: "The command ended without creating a run directory." |

The page makes no claim about what was sent or reserved. The verdict logic, the evidence-derived results, the job manager and all execution and spend gates are unchanged.

**Tests** (in `tests/unit/test_demo_app.py`):
- `test_a_live_refusal_with_a_retained_reservation_does_not_claim_none` (new). Codex's R2 race shape:
  - a real US$1 `reserved` entry is written to the scratch ledger for session `demo-1` with `SpendLedger.reserve`;
  - the fake command prints only "output path already exists …" and exits 2.
  - The page must show the command's message and must not contain "nothing was sent or reserved" (or "reserved.").
  - It must show the new ledger guidance, and its own budget panel must show `Open reservations` = `1 (held until reconciled …)`.
- `test_a_mock_refusal_names_no_ledger` (new). A mock exit 2 shows the neutral headline and the command's message, with no ledger wording.
- `test_a_refused_live_run_shows_the_commands_reason` (existing). Its headline assertion changed from "refused the run before any request" to "refused the run (exit status 2)"; the rest is unchanged.

## 2. Validation (executed)

All commands were run from the repository root on December 3, 2026, unless a different directory is stated.

| Check | Command | Result |
|---|---|---|
| Refusal tests | `.venv/bin/python -m pytest tests/unit/test_demo_app.py -q -k "refus"` | 19 passed, 38 deselected |
| Old-headline control | scratch copy of `demo/` with only the R2 headline restored (`…/scratchpad/l5/l6r3/old/demo/app.py`); run from the scratch directory with `PYTHONPATH=<scratch>/old:src:tests/unit` and `--rootdir=<scratch>`, `-k "retained_reservation or mock_refusal or refused_live_run"` | **3 failed**, as expected: line 279 (updated assertion), line 675 (`"nothing was sent or reserved" not in page`), line 686 (neutral mock headline) |
| Focused demo | `.venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py -q -p no:cacheprovider` | **65 passed** (57 + 6 + 2) |
| Full suite, Docker Desktop running | `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest -q -p no:cacheprovider -rs` | **2294 passed**, 0 skipped, in 307.65 s (2292 from R1 plus the 2 new tests); exit 0. Afterwards `docker ps -a --filter label=verilog-copilot.isolated-worker` lists 0 containers. Log: `…/scratchpad/l5/l6r3/full.log` |
| Runbook whitespace and links | `grep -cE " +$" docs/demo/LIVE_DEMO.md`; relative-link resolver | `0`; `broken links: []` |

The first control run used the repository's working directory, so Python imported the repository's `demo/` rather than the scratch copy, and it passed (3 passed). That run is discarded as invalid. The control above was rerun from the scratch directory, and the failures confirm it imported the old headline.

**Not run:** the browser rehearsal (the change is one server-rendered string, covered by the HTTP tests), the no-spend check, and any paid run.

**Final hashes (sha256):**
- `demo/app.py` `85898b376dbce6fbf5a34af24ccf002330753827d886c895131f5ff50df1de69`
- `tests/unit/test_demo_app.py` `d9f31747c1470e8a7aaee2c13352445df80a9c6364f7c81fa127602d7777d570`
- `docs/demo/LIVE_DEMO.md` `c7a5c99dc8f68b04c67d60fcadefa794aec0a4ee35bca67228206308d16975a5`

## 3. Limitations

1. **Cleanup notes are still not printed.** `cli.py:469` still prints only `str(exc)`, so a failed reservation close after a race is not mentioned in the message. The runbook's ledger check is the safeguard. Printing exception notes remains a proposal; it would need a `src/` claim.
2. **"artifact already exists" after a request (§1)** was found by reading the code and was not probed.
3. **Open reservations are resolved manually.** No reviewed command resolves them yet (unchanged).
4. **Live-path readiness is unchanged.** The account, key, quota, network, model, LD-AC11 and physical FPGA G1/AC13–AC14 remain pending. A paid run needs Q02 confirmation and a separately authorized, budgeted assignment.

## 4. Changed files

- `demo/app.py`: the finished-job exit-2 notice text and its comment.
- `tests/unit/test_demo_app.py`: one existing assertion, plus two appended tests.
- `docs/demo/LIVE_DEMO.md`: §5 refusal guidance; one §8 row.
- `docs/reviews/M3L6_READINESS_HANDOFF_R3.md` (new; this file).
- `docs/reviews/README.md`: one status line and one handoff row.
- `docs/ROADMAP.md`: the claim row (now released) and one dated sentence.

## 5. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:** Codex independently verifies the residual M3L6-R1-N1 and M3L6-R2-N1 (rule 11). After that, the authorized paid live run (LD-AC11) once Q02 is confirmed and a budgeted assignment exists.

# M3 Live Demo L6 Readiness Handoff R2 (Runbook Corrections)

**Date:** December 2, 2026

**Addresses:** [M3L6_READINESS_REVIEW_R1](M3L6_READINESS_REVIEW_R1.md) (APPROVED WITH NON-BLOCKING ISSUES, readiness only), Minor findings M3L6-R1-N1 and M3L6-R1-N2. Earlier handoff: [M3L6_READINESS_HANDOFF_R1](M3L6_READINESS_HANDOFF_R1.md).

**Implementer:** Claude Code
**Status:** documentation corrections by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No code, test, README, contract, plan or configuration change. Only [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) changed, plus this handoff, the review index and ROADMAP.
- No paid or live API call; no real model output; LD-AC11 is untouched.
- No install, build, pull, commit or push.
- The full test suite was **not** rerun, because no code or test changed. The last executed suites are in handoff R1 and Codex's review R1.

## 1. Issue status (claimed, not independently verified)

| ID | Finding | Claimed status | Where |
|---|---|---|---|
| M3L6-R1-N1 | The runbook said an exit-2 refusal means "nothing was reserved or sent"; a durability failure after the ledger rename leaves a reservation. | **Fixed (claimed)** | §5 "If the run is refused"; §8 troubleshooting row "Blocked notice after a live start" |
| M3L6-R1-N2 | The no-spend check's coverage was overstated ("everything on this machine's side of the live path, up to the network"). | **Fixed (claimed)** | §3 "What this checks" / "What it stops before"; the token-count bullet of the expected result |

### M3L6-R1-N1: exit 2 and the reservation

§5 now says to **read the message**, because exit 2 alone does not say whether a reservation was written. It separates two groups.

**Nothing reserved and nothing sent.** Each of these is raised before `held.reserve` writes, or by the reservation's own pre-write checks:
- an invalid configuration;
- a closed isolation gate (`live_service.py:211`);
- an existing output directory;
- `LedgerBusy`;
- `BudgetUnavailable` (`live_ledger.py:308-314`);
- "the ledger was not updated" (`live_ledger.py:264`), where the rename failed and the old ledger is unchanged.

**A reservation may exist.** "the ledger was updated but its durability was not confirmed" (`LedgerCommitUncertain`, `live_ledger.py:273`), or any other ledger read or write problem. For these the runbook says:
- nothing was sent to the API;
- do not retry at once, and do not edit or reset the ledger;
- read the ledger read-only (`python3 -m json.tool …/spend_ledger.json`, or the server's `--ledger-dir`), or the page's "Committed" and "Open reservations" figures. These count reserved entries, but `DemoApp.budget_facts` ([demo/app.py:145-179](../../demo/app.py#L145-L179)) shows them only for the running server's live session, and only while no job runs; the runbook says so;
- a visible `"status": "reserved"` entry counts in full; note its run ID for the team.

Two further points are added:
- **The page headline.** The page's bold headline for every exit 2 reads "The command refused the run before any request; nothing was sent or reserved." ([demo/app.py:327](../../demo/app.py#L327)). The runbook now warns that this headline is not reliable for ledger messages, and to trust the message and the ledger instead. The page code is **not** changed in this documentation-only slice; see §4.
- **A read-only tie-breaker** for any doubt: a refusal before reservation adds no entry. A rare refusal after it leaves a `settled` entry at US$0, which does not count. This covers a narrow edge I found while checking the code, described in §4.

The troubleshooting row now says a ledger or durability message means a reservation may exist, and points to §5.

**Fault probe (executed, scratch only).** The real `cli.main` entry point was run with the key removed (`env -u ANTHROPIC_API_KEY`), a scratch ledger and one injected `OSError`. Script: `…/scratchpad/l5/l6r2/probe.py`; output: `…/scratchpad/l5/l6r2/probe.log`.

| Injected fault | Exit | CLI message | Scratch ledger afterwards | Run directory |
|---|---|---|---|---|
| `os.replace` of `spend_ledger.json` fails | 2 | `error: the ledger was not updated (OSError)` | no ledger file (no entry) | not created |
| directory `fsync` after the rename fails | 2 | `error: the ledger was updated but its durability was not confirmed (OSError)` | `[('reserved', 1000000)]` | not created |

Both cases match the runbook text. The second reproduces Codex's R1 fault probe.

### M3L6-R1-N2: what the no-spend check covers

§3 now lists what the check exercises:
- the configuration;
- the measured isolation profile and gate;
- the reservation, in a scratch ledger;
- request preparation;
- missing-key handling: a token-count operation is attempted locally and fails with **zero SDK or HTTP dispatch**;
- storage of the run, and its inspection.

A new paragraph, "What it stops before", lists what the check does not reach: building the SDK client or transport, inference, candidate extraction, the isolated worker launch and repair. It says these are covered only by separate automated tests, and links them:
- [test_anthropic_provider.py](../../tests/unit/test_anthropic_provider.py): the adapter against an `httpx2.MockTransport`;
- [test_live_service.py](../../tests/unit/test_live_service.py): the service with a scripted provider, including unusable model text (`test_unusable_model_text_is_a_non_repairable_outcome`);
- [test_live_verify.py](../../tests/unit/test_live_verify.py): bounded live repair with a scripted provider and a scripted worker envelope (for example `test_a_compile_error_is_repaired_with_sanitized_feedback`, `test_two_failed_repairs_exhaust_the_budget`);
- [test_isolated_icarus.py](../../tests/integration/test_isolated_icarus.py) and [test_live_verify_icarus.py](../../tests/integration/test_live_verify_icarus.py): the real isolated worker with reviewed fixture texts, including real-worker repair (`test_a_real_compile_error_is_repaired_from_sanitized_real_diagnostics`, `test_the_real_adapter_and_the_real_worker_repair_a_compile_error`).

These links name test files and functions found by reading them; the suites were not rerun in this slice.

The account, key, quota, network and model remain unchecked. The expected-result bullet `calls: 0 inference, 1 token count` now adds that the token-count operation was attempted locally and never dispatched.

## 2. Correction to handoff R1

Handoff R1 §1 said of the runbook: "Every command and expected result in it was executed (§3.2, §3.3)". That is too broad. R1's own evidence sections record:
- **R1 §3.2:** the runbook §3 checklist commands (Icarus banners, Docker version, image ID, leftover-worker check, SDK version, key `missing`) and the §3 no-spend check, run exactly as written.
- **R1 §3.3:** the runbook §4 offline scenarios A–E in headless Chrome, the Live tab without a key, the recorded view of the no-spend run, and the server stop.
- Partly, the runbook §7 checks: R1 §3.2 reports no `sk-ant` string or home path in the stored preflight run and no worker containers; R1 §3.3 checks the offered downloads. It does not record the §7 commands run literally over `runs/demo`.

R1 records **no** execution of:
- the runbook §2 one-time setup (installation and the image build; the existing environment and image were used);
- the runbook §5 paid-run procedure (no paid call was authorized);
- the §6 fallback and §8 troubleshooting steps as such.

Handoff R1 is unchanged; this section records the correction.

## 3. Validation (executed)

All commands were run from the repository root on December 2, 2026.

| Check | Command | Result |
|---|---|---|
| Whitespace | `git diff --check -- docs/demo/LIVE_DEMO.md` | clean (the file is untracked, so this checks nothing; see the next row) |
| Trailing whitespace | `grep -cE " +$" docs/demo/LIVE_DEMO.md` | `0` |
| Relative links | a short Python script that resolves every `](…)` target in `docs/demo/LIVE_DEMO.md` | `broken links: []` (includes the five new test links) |
| Messages quoted in the runbook match the code | `grep` in `src/verilog_copilot/live_ledger.py`, `live_service.py` and `cli.py` | gate message `live_service.py:211`; busy message `live_ledger.py:199`; ceiling messages `live_ledger.py:308-314`; "not updated" `:264`; "durability was not confirmed" `:273`; exit 2 mapping `cli.py:469`; default ledger `~/.verilog-copilot/live` (`cli.py:368`, file `spend_ledger.json`) |
| Fault probe | `env -u ANTHROPIC_API_KEY .venv/bin/python …/l6r2/probe.py <repo> <new dir> replace` and `… dirfsync` | as tabled in §1 |

The `git diff --check` row is weak evidence: `docs/demo/LIVE_DEMO.md` is not yet tracked by Git. The trailing-whitespace grep is the effective check.

**Not run:** the full or focused pytest suites (no code or test changed), the browser rehearsal, and the no-spend check itself (its command text did not change).

**Final file hash:** `docs/demo/LIVE_DEMO.md` sha256 `fb0ab3d3a9477891d7266781c3f08ab4a2f8f021ce3912942c72427f72e6ad89`.

## 4. Limitations and proposed follow-ups

1. **The page headline overstates (code, not changed here).** [demo/app.py:325-327](../../demo/app.py#L325-L327) states "nothing was sent or reserved" for every exit 2. The runbook now warns about it, but the page itself still says it.
   - Proposed small code follow-up: soften the headline to "The command refused the run before any request; nothing was sent. Read its message for whether a reservation was written."
   - It needs its own claim on `demo/app.py` and a test.
2. **A narrow exit-2 edge.** Some exit-2 errors are raised *after* the reservation, for example an `OutputExistsError` from `LiveRun.create` if the run directory appears after the pre-check.
   - The service tries to close the reservation ([live_service.py:374-381](../../src/verilog_copilot/live_service.py#L374-L381)); with no requests it should settle at zero (read from the code, not probed).
   - If that close also fails, the reservation stays open. The cleanup note is attached with `add_note`, but `cli.py:469` prints only `str(exc)`, so the CLI message does not mention it.
   - The runbook's read-only ledger tie-breaker covers this.
   - Not reproduced here (no probe was run for this path).
   - A code follow-up could print the exception's notes on exit 2.
3. **The ledger check is manual.** No reviewed command resolves an open reservation yet; that is unchanged from R1.
4. **The live-path claims are unchanged.** Account, key, quota, network, model and LD-AC11 remain pending a separately authorized, budgeted paid run once Q02 is confirmed.

## 5. Changed files

- `docs/demo/LIVE_DEMO.md`: §3 coverage text and the token-count expected-result bullet; §5 refusal guidance; one §8 troubleshooting row.
- `docs/reviews/M3L6_READINESS_HANDOFF_R2.md` (new; this file).
- `docs/reviews/README.md`: one status line and one handoff row.
- `docs/ROADMAP.md`: the claim row (now released) and one dated sentence.

## 6. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next bounded task:** Codex independently verifies N1 and N2 (rule 11). After that, either:
- the small page-headline code follow-up (§4 item 1), under its own claim; or
- the separately authorized paid live run (LD-AC11), once Q02 is confirmed and a budgeted assignment exists.

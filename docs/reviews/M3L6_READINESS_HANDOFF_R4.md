# M3 Live Demo L6 Readiness Handoff R4 (Exit-2 Status Label)

**Date:** December 3, 2026

**Addresses:** [M3L6_READINESS_REVIEW_R3](M3L6_READINESS_REVIEW_R3.md) (APPROVED WITH NON-BLOCKING ISSUES, readiness only), Minor **M3L6-R3-N1**: the job status caption and status metadata still labelled exit 2 "refused before any request". Earlier handoffs: [R1](M3L6_READINESS_HANDOFF_R1.md), [R2](M3L6_READINESS_HANDOFF_R2.md), [R3](M3L6_READINESS_HANDOFF_R3.md).

**Implementer:** Claude Code
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No paid or live API call; no real model output; LD-AC11 is untouched.
- No install, image build or pull, commit or push.
- No change to `src/`, `demo/app.py`, other `demo/` files, the runbook, README or other tests.
- Exit codes, the ledger, verdicts, provenance and all execution and spend gates are unchanged.

## 1. Issue status (claimed, not independently verified)

| ID | Claimed status | Where |
|---|---|---|
| M3L6-R3-N1 | **Fixed (claimed)** | [demo/jobs.py:48-50](../../demo/jobs.py#L48-L50); regression in [tests/unit/test_demo_app.py](../../tests/unit/test_demo_app.py) |

**The change.** `EXIT_MEANINGS[2]` is now `"refused or stopped; see its message"`, replacing `"refused before any request"`. A two-line comment cites the review and the post-response artifact collision.

The label reaches the page in two places:
- the job status caption, `demo/app.py:342`, which now reads "… finished with exit status 2 (refused or stopped; see its message) after …";
- the job's `exit_meaning` in `/api/status`, because `/api/status` returns the job snapshot as it is.

All other exit labels are unchanged. Kept as they were:
- the neutral bold notice from R3;
- the command's own message;
- the runbook's ledger guidance;
- the evidence-derived verdicts.

**Wording choice.** The review suggested "command stopped" as an example. I used "refused or stopped; see its message" so that the caption still matches the commonest exit-2 case, a refusal, while making no claim about timing. It points to the detailed message, as the bold notice does. This is a wording choice for Codex to accept or change.

**Regression** `test_the_exit_2_status_label_makes_no_timing_claim[live, mock]` (appended). Setup:
- A fake command prints "error: artifact already exists: attempts/000/response.json" and exits 2. This is the message from Codex's R3 post-response collision probe.
- For both a live and a mock job, the test reads the full page and `/api/status` after the job finishes.

Assertions:
- the status caption (`<p id="job-status" data-active="false">…</p>`) and the status JSON contain neither "before any request" nor "nothing was sent";
- `exit_meaning` is the new label, and the caption shows it;
- the command's own message is still on the page.

The assertion is scoped to the caption, not the whole page, on purpose. The live form's confirmation text, "Up to US$1.00 is reserved in the local spend ledger before any request" (`demo/app.py:268-269`), is accurate and stays. A whole-page assertion failed on it in my first run, and I narrowed the assertion to the caption.

## 2. Validation (executed)

All commands were run from the repository root on December 3, 2026, unless a different directory is stated. Docker Desktop was running.

| Check | Command | Result |
|---|---|---|
| Label and refusal tests | `.venv/bin/python -m pytest tests/unit/test_demo_app.py -q -p no:cacheprovider -k "status_label or refus"` | 21 passed, 38 deselected. The first run had 1 failure from the over-broad whole-page assertion described above, fixed in the test. |
| Old-label control | Scratch copy of `demo/` with only `EXIT_MEANINGS[2]` restored to `"refused before any request"` (`…/scratchpad/l5/l6r4/old/`). Run from that scratch directory with `PYTHONPATH=<scratch>/old:src:tests/unit` and `--rootdir=<scratch>`, `-k "status_label"`. The imported package was checked first: `…/l6r4/old/demo/__init__.py`. | **2 failed** (live and mock), each at the caption assertion: `'before any request' is contained here: (refused before any request) after` |
| Focused demo | `.venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py -q -p no:cacheprovider` | **67 passed** (59 + 6 + 2) |
| Full suite | `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest -q -p no:cacheprovider -rs` | **2296 passed**, 0 skipped, in 328.24 s (2294 from R3 plus the 2 new cases); exit 0. Afterwards `docker ps -a --filter label=verilog-copilot.isolated-worker -q` lists 0 containers. Log: `…/scratchpad/l5/l6r4/full.log` |
| Whitespace | `grep -cE " +$" demo/jobs.py tests/unit/test_demo_app.py` | `0`, `0` |

**Not run:** a browser rehearsal (this is one server-rendered label, covered by the HTTP tests), the no-host-Icarus, SDK-hidden and isolation-off matrices, the no-spend check and any paid run.

**Final hashes (sha256):**
- `demo/jobs.py` `0bd485cc5ef5cc5537a48bd38580f2bdf8b2477468a7d2ed0bb0cfd91a084f55`
- `tests/unit/test_demo_app.py` `356d2736b0d9cd1a7ac4787f321eecc7e9f5a3e91ffe008db22ba226bf68da6b`
- unchanged since R3: `demo/app.py` `85898b37…`, `docs/demo/LIVE_DEMO.md` `c7a5c99d…`

## 3. Limitations

1. **Cleanup notes are still not printed.** `cli.py:469` prints only `str(exc)`, so a failed reservation close is not mentioned in the CLI message. This is a documented limitation, not a change in this slice.
2. **Live readiness is unchanged.** The account, key, quota, network, model, LD-AC11, full L6 and physical FPGA G1/AC13–AC14 remain pending. The paid run needs Q02 confirmation and a separately authorized, budgeted assignment.

## 4. Changed files

- `demo/jobs.py`: the exit-2 entry of `EXIT_MEANINGS`, plus a two-line comment.
- `tests/unit/test_demo_app.py`: one appended, parametrized regression.
- `docs/reviews/M3L6_READINESS_HANDOFF_R4.md` (new; this file).
- `docs/reviews/README.md`: one status line and one handoff row.
- `docs/ROADMAP.md`: the claim row (now released) and one dated sentence.

## 5. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:** Codex independently verifies M3L6-R3-N1 (rule 11). After that comes the paid live run (LD-AC11). It needs the user's Q02 confirmation (account access, quota and data policy) and an explicit, budgeted assignment under LD-D4.

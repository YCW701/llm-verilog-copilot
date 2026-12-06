# M3 Live Demo L6 Live-Run Handoff R3 (Review R2 Follow-ups)

**Date:** December 4, 2026

**Addresses:** [M3L6_LIVE_RUN_REVIEW_R2](M3L6_LIVE_RUN_REVIEW_R2.md) (APPROVED WITH NON-BLOCKING ISSUES; LD-AC11 met for one real generation with qualified isolated verification), Minor findings:
- **M3L6-LIVE-R2-N1:** sub-cent charges display as zero;
- **N2:** active documentation predates the successful run;
- **N3:** the redaction guidance needs an integrity caveat.

Earlier handoffs: [R1](M3L6_LIVE_RUN_HANDOFF_R1.md), [R2](M3L6_LIVE_RUN_HANDOFF_R2.md).

**Implementer:** Claude Code
**Status:** implemented and tested by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

**Not done:**
- No API call and no new trajectory.
- Ledger arithmetic, `src/`, other `demo/` files, the gates, the stored run evidence and the real ledger are all unchanged.
- No install, build or pull, commit, push or FPGA work.
- Handoff R2 is unchanged; its redaction suggestion is qualified here (N3), not rewritten.

## 1. Issue status (claimed, not independently verified)

| ID | Claimed status | Where |
|---|---|---|
| M3L6-LIVE-R2-N1 | **Fixed (claimed)** | [demo/views.py:310-319](../../demo/views.py#L310-L319) `_usd`; tests appended to [tests/unit/test_demo_app.py](../../tests/unit/test_demo_app.py) |
| M3L6-LIVE-R2-N2 | **Fixed (claimed)** | [README.md](../../README.md) lines 11, 18, 46 and 66; [demo/README.md](../../demo/README.md) Limitations; [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) status block |
| M3L6-LIVE-R2-N3 | **Fixed (claimed)** | [docs/demo/LIVE_DEMO.md](../demo/LIVE_DEMO.md) §7, new row "Sharing a run" |

### N1: sub-cent display

`_usd` keeps whole cents as `US$x.yy`. Any other amount is now shown exactly, to the micro-dollar: trailing zeros are trimmed, but at least two decimals are kept. It uses integer `divmod` only, with no float.
- 3076 µUSD now reads `US$0.003076`, where it read `US$0.00`.
- A remainder is no longer rounded up: US$5 minus 3076 µUSD reads `US$4.996924`, where it read `US$5.00`.
- Whole-cent amounts are unchanged, for example `US$1.00`, `US$0.25`, `US$25.00`; zero is `US$0.00`; `None` is `unavailable`.

It is display only. Every caller (`demo/app.py` budget facts and `demo/views.py` run summaries) passes the integer µUSD values it already had, and no ledger or accounting code is touched.

**Tests (appended):**
- `test_usd_display_is_exact_below_a_cent_and_unchanged_for_whole_cents`, 13 cases: `None`; 0; sub-cent 3076, 1 and 1500; whole cents 0.01, 0.10, 0.25, 1, 5 and 25 dollars; remainders 4.996924 and 24.996924.
- `test_the_budget_panel_shows_a_real_sub_cent_charge`. It writes a real `reserve` + `settle(…, 3076, …)` entry to a scratch ledger. The Live tab must then show exactly:
  - `Committed: US$0.003076 this session (demo-1), US$0.003076 in total`;
  - `Remaining: US$4.996924 this session, US$24.996924 in total`;
  - `Reserved per run: US$1.00`, unchanged.

### N2: active documentation

These now cite [live-run review R2](M3L6_LIVE_RUN_REVIEW_R2.md) with the verified one-shot scope: one real `claude-opus-5-5` generation for `adder4`, a 256/256 pass in the isolated worker, no repair, about US$0.003. Each still states that no real repair, benchmark result or FPGA run is claimed.
- `README.md` line 11 (status header row), line 18 (overview), line 46 (status paragraph) and line 66 (the "Runtime model integration" row, which now notes LD-AC11 met for that requirement).
- `demo/README.md`: the first Limitations bullet, from "No live run through the page has been tested" to "One real live run through the page so far … A real repair through the page has not been seen yet."
- `docs/demo/LIVE_DEMO.md`: the status block is redated to December 4, 2026.

Historical reports, handoffs and dated ROADMAP/DECISIONS sentences are unchanged. Afterwards, `grep -n -i "no real model\|no real run\|no live api result\|no live run through"` over the three files prints nothing.

### N3: sharing caveat

The runbook's §7 has a new row, "Sharing a run":
- never edit a stored run directory, because it is the original evidence and edits break the hashes its inspection checks;
- share the page's downloads (`candidate.v` and the public summary);
- if more is needed, share a copy labelled as sanitized and not the original. For example, `manifest.json` records absolute local paths that include the username.

No export tool was added.

## 2. Validation (executed)

All commands were run from the repository root on December 4, 2026, unless a different directory is stated. Docker Desktop was running.

| Check | Command | Result |
|---|---|---|
| New tests | `.venv/bin/python -m pytest tests/unit/test_demo_app.py -q -p no:cacheprovider -k "usd_display or sub_cent"` | 14 passed |
| Old-formatter control | Scratch copy of `demo/` with only `_usd` restored to the two-decimal float version (`…/scratchpad/live/n1/old/`). Run from that directory with `PYTHONPATH=<scratch>/old:src:tests/unit` and `--rootdir=<scratch>`; the imported package was checked first: `…/n1/old/demo/__init__.py`. | **6 failed, 8 passed**, as expected. The failures are exactly the sub-cent and remainder cases (3076, 1, 1500, 4996924, 24996924) and the budget-panel test. The zero and whole-cent cases pass on both versions, so the existing display is preserved. |
| Focused demo | `.venv/bin/python -m pytest tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py -q -p no:cacheprovider` | **81 passed** (73 + 6 + 2) |
| Full suite | `env -u ANTHROPIC_API_KEY .venv/bin/python -m pytest -q -p no:cacheprovider -rs` | **2310 passed**, 0 skipped, in 200.44 s (2296 from readiness R4 plus the 14 new cases); exit 0. Afterwards `docker ps -a --filter label=verilog-copilot.isolated-worker -q` lists 0 containers. Log: `…/scratchpad/live/n1/full.log` |
| Docs | trailing-whitespace grep on all 5 changed files; relative-link resolver on the 3 docs; `git diff --check -- README.md` | `0` each; `broken links: []` for all three; clean |

**Not run:** a browser rehearsal, and any API call. The running demo server still has the old `_usd` loaded until it is restarted; the new display was checked through the HTTP tests.

**Final hashes (sha256):**
- `demo/views.py` `ff1a5ef37aed093d1c8a7eae27ccd736e5e1e4b596cb396078572f179207f826`
- `tests/unit/test_demo_app.py` `da8bad4fa004eeabcb2b5454a70a8e09f788e4e04e47095ea1d0a9300faf89fc`
- `README.md` `0994d4cca77f26f08efe64baf210197805de273d4cdb7922a932c69c57b0c2a4`
- `demo/README.md` `c198a7d009d45d17d6f2876bf8291a241f9f54acaf97dd33da7edc7c649cde22`
- `docs/demo/LIVE_DEMO.md` `a69a1adffc103239084cce34c14cab6e587ae372e6017168f024e8754435565b`

## 3. Limitations

1. **Real live repair is still not demonstrated** (review R2 §5 item 2). It needs a new, explicitly authorized trajectory on a legitimately failing task or candidate, or a separately planned and honestly labelled seeded-repair mode. Trusted checkers must never be weakened.
2. **Cleanup notes are still not printed** on exit 2 (`cli.py:469`); this remains a documented limitation.
3. **The scope is narrow.** One `adder4` pass is not a benchmark result. Full L6 closeout, full M3 and physical FPGA G1/AC13–AC14 remain open.

## 4. Changed files

- `demo/views.py` (`_usd` only).
- `tests/unit/test_demo_app.py` (two appended tests: one parametrized with 13 cases, one page test).
- `README.md` (the live-status sentences on lines 11, 18, 46 and 66).
- `demo/README.md` (the first Limitations bullet).
- `docs/demo/LIVE_DEMO.md` (the status block and one §7 row).
- `docs/reviews/M3L6_LIVE_RUN_HANDOFF_R3.md` (new; this file).
- `docs/reviews/README.md` (one status line and one handoff row).
- `docs/ROADMAP.md` (the claim row, now released, and one dated sentence).

## 5. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:**
1. Codex verifies N1–N3 (rule 11).
2. Restart the demo server before the next rehearsal, so the new display is loaded.
3. Any real live-repair demonstration needs a new explicit, budgeted trajectory assignment under LD-D4.

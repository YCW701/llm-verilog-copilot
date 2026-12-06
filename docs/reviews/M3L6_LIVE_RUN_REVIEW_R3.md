# M3 Live Demo L6 — Live-Evidence Follow-up Review R3

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** M3 live demo L6; live-run follow-ups R3
**Reviewer:** Codex
**Verdict:** **APPROVED — R2 follow-up corrections only**
**Reviewed handoff:** [M3L6_LIVE_RUN_HANDOFF_R3.md](M3L6_LIVE_RUN_HANDOFF_R3.md)
**Previous review:** [M3L6_LIVE_RUN_REVIEW_R2.md](M3L6_LIVE_RUN_REVIEW_R2.md)

## 1. Conclusion and scope

**M3L6-LIVE-R2-N1, N2 and N3 are independently verified fixed.** Nonzero sub-cent amounts now display exactly, current documentation cites the one verified real one-shot pass, and sharing instructions preserve the original evidence. No new blocking or non-blocking implementation finding was established in this batch.

Read the applicable project/collaboration rules, architecture, decisions, roadmap, roles, handoff and preceding review. Hash comparison with the independently saved R2 inventory shows exactly the claimed changes: the formatter, appended display tests, current status text in three documents, new handoff and review-navigation/ownership updates. No files were removed. Reconstructed the previous `demo/views.py` by restoring only `_usd`; its SHA-256 exactly matches the independent R2 snapshot. The earlier test file remains byte-for-byte intact before the appended section. Backend, ledger arithmetic, execution gates, worker, trusted assets, other demo modules and historical reports are unchanged.

This approval closes the **three follow-ups**, retaining R2's verified **LD-AC11 one-real-generation/qualified-verification evidence**. It does not establish actual live repair, benchmark results, complete L6 closeout, physical FPGA acceptance or full M3. No new inference was made and no model RTL was re-executed in this round. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this is a working-tree review.

## 2. Independently executed checks

Existing environment; no installation. Scratch: `S=/private/tmp/capstone-l6-followup-review-r144frlu`.

### Focused demo regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/focused-tmp" \
--junitxml="$S/focused.xml" \
tests/unit/test_demo_app.py \
tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py
```

**81 passed, no skips, 48.30 s**: 73 unit/HTTP cases, 6 real-server-process cases and 2 offline CLI/host-Icarus cases. This includes all 14 new display cases. Tests used scratch ledgers, harmless child commands and reviewed offline fixtures, with the real API key removed. Sandbox escalation enabled localhost/process checks; no paid request, installation or gate change was involved.

The new HTTP regression creates a real scratch ledger entry, reserves and settles it at 3076 microusd, then fetches the Live tab. It checks exact committed and remaining amounts and confirms the whole-cent reservation remains `US$1.00`. This exercises integration beyond directly calling the formatter.

### Old-source sensitivity control

Copied `demo/` into `$S/old/demo`, excluding bytecode caches. Restored only the old formatter and verified the entire module's hash against R2. Ran the current display tests from `$S/old`, with the absolute repository Python executable, `PYTHONPATH="$S/old:/Users/ycw/Desktop/Capstone/src:/Users/ycw/Desktop/Capstone/tests/unit"` and the same pytest flags, selecting:

```text
tests/unit/test_demo_app.py -k 'usd_display or sub_cent'
```

Checked that `demo.__file__` resolves into the scratch package before invoking pytest. **6 expected failures, 8 passes, 59 deselected, 1.91 s.** The five sub-cent/remainder values and budget-panel assertion fail on the old formatter; zero, unavailable and whole-cent controls still pass. These are deliberate old-source failures, not current-code failures. Logs/JUnit are `$S/old.log` and `$S/old.xml`.

### Independent numeric oracle and documentation/preservation checks

- A separate script checked **210 nonnegative amounts** against `Decimal` arithmetic, including 0, 1, 9999, 10000, 10001, 999999, 1000000, 1000001, 24999999, 25000000 and 200 deterministic samples in the configured budget range. Every display round-trips to the exact integer microusd value, with 2–6 decimals; whole cents retain two decimals. `None` remains `unavailable`. These are values checked in one script, not 210 pytest cases.
- Local links resolve: **55 in root README, 2 in demo README, 10 in runbook**. Changed source/tests and the three active documents have no trailing whitespace. Scoped stale “no real run/model/API result” assertions are absent from those documents; all three cite the independently reviewed real run.
- Compared original successful-run, keyless-preflight and real-ledger hashes with the independent R2 evidence snapshot: **unchanged**. No real ledger lock/write or new run was used by this review.
- Final review-document links, allowed-file inventory, whitespace and Git refs checked before completion. Historical reviews/handoffs remain unchanged.

**Full-suite distinction:** Claude reports **2310 passed, no skips** in handoff R3. This round independently ran the **81-test focused suite**, not the full 2310-test suite. No source beyond the pure display formatter changed, so another unchanged backend/worker campaign was unnecessary.

**Not performed:** browser/visual rehearsal, live API request, new trajectory, generated-RTL execution, full suite, optional-dependency/tool-disabled matrices, Docker qualification, synthesis or FPGA work. HTTP tests establish the rendered values, not a fresh visual/accessibility qualification. Targeted ui-ux-pro-max searches returned generic large-number formatting guidance, not a precision-specific rule; the exactness judgment uses the project requirement and independent decimal oracle. No design system, layout change or framework was introduced.

## 3. Issue-by-issue disposition

| Previous issue / severity | Status | Verified evidence and recommendation |
| --- | --- | --- |
| **M3L6-LIVE-R2-N1 — Minor: nonzero sub-cent charges displayed as zero** | **Fixed** | [demo/views.py:310](../../demo/views.py#L310) uses integer `divmod`, retaining whole cents and exact fractional microusd. 3076 now shows `US$0.003076`; remaining values show `US$4.996924` / `US$24.996924`. [tests/unit/test_demo_app.py:713](../../tests/unit/test_demo_app.py#L713) covers 13 direct cases; [line 724](../../tests/unit/test_demo_app.py#L724) checks the actual HTTP budget panel. Focused tests, independent numeric oracle and old-source controls support closure. Ledger/enforcement arithmetic is unchanged. |
| **M3L6-LIVE-R2-N2 — Minor: active status documentation predates successful generation** | **Fixed** | [README.md:11](../../README.md#L11), lines 18/46/66, [demo/README.md:89](../../demo/README.md#L89) and [LIVE_DEMO.md:10](../demo/LIVE_DEMO.md#L10) now cite one real `adder4` one-shot pass with zero repairs, and explicitly exclude real-repair, benchmark and FPGA claims. These match R2's evidence. Historical dated reports were not rewritten. |
| **M3L6-LIVE-R2-N3 — Minor: redaction advice lacks original-evidence integrity caveat** | **Fixed** | [LIVE_DEMO.md:210](../demo/LIVE_DEMO.md#L210) says never edit the stored original, prefers existing public candidate/summary downloads, and requires additional shared copies to be labelled sanitized/non-original. The historical handoff remains unchanged; no export framework added. |
| M3L6-LIVE-R1-N1 — token counting sends public prompt text | **Fixed; closure retained** | Handoff R2's correction remains unchanged and cited. No new credential/prompt behavior was introduced. |
| Earlier readiness caption/notice/runbook issues | **Fixed; closures retained** | Their source is unchanged; relevant focused regressions still pass. |
| CLI cleanup notes not printed | **Deferred, documented limitation** | Unchanged and not claimed fixed. This successful formatting correction supplies no failed-cleanup evidence. |
| Actual live-repair evidence | **Unresolved / not demonstrated** | The one accepted real sample passed first time and had zero repair requests. |
| Full L6 closeout, physical FPGA G1/AC13–AC14 and full M3 | **Not established by this scoped review** | Current correction approval is narrower than a complete final acceptance audit; no hardware evidence added. |

No further application correction is requested for N1–N3. Unexecuted scenarios are limitations, not newly discovered defects.

## 4. Handoff and remaining acceptance boundaries

1. **Restart the demo server before the next rehearsal** so it imports the new formatter. A process already running with the old code is not hot-reloaded. Restarting must not start a paid trajectory by itself.
2. Preserve the already reviewed successful sample and real ledger. No new API request is needed to demonstrate the corrected display or recorded result.
3. Any desired real live-repair demonstration needs a separate explicit, budgeted assignment and actual failed-candidate → feedback → real repair evidence. Keep the adopted US$1 reservation / US$5 session / US$25 aggregate limits and exact single-Mac Docker/Icarus gate. An optional seeded repair needs its own honest provenance/contract; do not fabricate a repair or weaken a trusted checker.
4. Full M3 still requires physical FPGA evidence. This one `adder4` sample is not benchmark performance, synthesis timing/area or academic-checkpoint approval.

**Follow-up acceptance:** no re-review is needed for this submitted batch unless it changes. Subsequent work must retain exact monetary display and immutable original evidence, distinguish actual/recorded/mock results, run checks appropriate to its changes, and record any real inference/repair/hardware claims separately.

**Review edits / ownership:** this new report, review-index current live-run status/new row and roadmap next-work/ownership entry only; ownership released on completion. Application/tests, original runs, real ledger, personal instructions, trusted assets, historical reports/handoffs and Git refs preserved. No paid call, install, image build/pull, commit, push or tag change.

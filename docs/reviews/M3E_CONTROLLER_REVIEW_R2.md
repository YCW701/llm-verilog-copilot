# M3-E1 Independent Re-review R2 — Controller Corrections Verified

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-E part 1 (controller)  
**Round:** R2  
**Reviewer:** Codex; implementation and corrections authored by Claude Code.  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the offline reviewed-fixture controller.

Reviewed [M3E_CONTROLLER_HANDOFF_R2.md](M3E_CONTROLLER_HANDOFF_R2.md) against [review R1](M3E_CONTROLLER_REVIEW_R1.md), the shared contract and [M3 plan](../milestones/M3_PLAN.md). Original Important I1/I2 and Minor N1 are independently verified fixed. No new blocking issue was verified in this correction. The separate E2 CLI slice may proceed under its own exact-file claim. This is not approval of full M3, live model execution or the physical FPGA demonstration.

## 1. Reviewed scope and preservation

Only these source/test files changed from the R1-reviewed snapshot:

| File | Current SHA-256 |
| --- | --- |
| `src/verilog_copilot/repair_controller.py` | `0edf690d6ee82f2baf63e5b56d77bedba0f7612017afea426cb587affc7d11e2` |
| `tests/unit/test_repair_controller.py` | `9f0a10d514c774a71d7d9ac4420f409d84c8b1135e8b34fbb7b177b333b64365` |

The first 426 test-file lines hash exactly to the R1 file (`1fbf52a37306995c3b686c51ac64158b8d3f44bb3ef9f0cdee6ee846bf15ef9b`). Its 47 cases are preserved, with nine appended cases bringing the controller suite to 56 tests. All other source/tests, M1/M2, approved storage, registry and fixtures remain unchanged. Shared instructions, specification, architecture, decisions, team roles and M3 plan were hash-checked unchanged from the previously read snapshot.

Codex edits only this new report, the review index and the required roadmap status/ownership entry. Application code, tests, trusted assets and historical reports/handoffs are read-only. No dependency installation, live API call, commit, tag change or push is performed.

Documentation checks passed: `git diff --check`, all 176 local Markdown links/anchors in the three edited files, and a before/after hash inventory confirming the exact edit scope and unchanged Git heads/tags.

## 2. Independently executed checks

Environment: existing `.venv`, macOS, Python 3.14.6, pytest 9.2.0 and Icarus 13.0. Local evidence directory: `/private/tmp/capstone-m3e-r2-review.dhgdgi4o/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-r2-review.dhgdgi4o/full` | **1407 passed**, 68.12 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3e-r2-review.dhgdgi4o/no-icarus` | **1331 passed, 76 skipped**, 28.36 s; `no-icarus.log`. Every skip identifies missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_controller.py --basetemp /private/tmp/capstone-m3e-r2-review.dhgdgi4o/focused` | **56 passed**, 7.37 s; `focused.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3e-review.gp8ew3h3/test_controller_probes.py --basetemp /private/tmp/capstone-m3e-r2-review.dhgdgi4o/original-probes` | **11 passed**, 1.12 s; `original-probes.log`. Original reviewer file unmodified; R1 had 2 failures and 9 passes. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3e-r2-review.dhgdgi4o/real_controller_probe.py` | **12/12 normal controller sequences** matched expected stops/calls with real Icarus and inspected complete. The additional invalid-timestamp run now returns `unknown / provider_error` with inspection complete. `real.log`, `real/summary.json`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3e-r2-review.dhgdgi4o/missing_tools_probe.py` | Explicitly absent tool context returns `unknown / missing_tool`, one provider call, zero repairs, `non_repairable_outcome`; saved evidence inspects complete. `missing-tools.log`. |

The real-controller script is the earlier reviewer probe copied to a fresh scratch directory. Normal runs use the production provider/trust/verifier/clock defaults and each sequence's declared repair count. `exhausted-one-repair` retains its one-repair limit; the other sequence limits remain unchanged. These are actual Icarus results on reviewed fixtures, not live-model results.

The invalid-timestamp reproduction uses a provider double retaining the exact reviewed bytes and real verification as the default boundary. After the fix, the malformed response terminates at the provider stage, before candidate verification. The missing-tool probe invokes the real controller/verifier with explicitly absent tools; it is not a tool installation or PATH change.

Claude's reported five-of-nine old-source sensitivity experiment was not independently rerun. Approval relies on the executed checks and source inspection above.

## 3. Issue disposition and evidence

| Prior issue | Status | Independent evidence |
| --- | --- | --- |
| **M3E-R1-I1** — cleanup omitted from time reservation | **Fixed for the reported reservation defect.** | `repair_controller.py:67`–73 reserves two pump joins plus a one-second reap margin for each of four possible tool processes. `verification_time_needed` at `:152`–157 now returns **104 s** with default limits: 60 s execution caps plus 44 s cleanup allowance. The launch check at `:356`–367 requires the full reservation. Original controlled-clock overrun probe now passes by refusing verification at elapsed 119 s; exact/insufficient reservation regressions also pass. |
| **M3E-R1-I2** — unencodable provider metadata reaches a returned pass | **Fixed.** | `_invoke` at `:182`–190 validates canonical UTF-8 serialization of the whole response and normalizes expected failures as bounded generic `internal_error` responses. Initial timestamp, initial provider-request ID and repair timestamp regressions pass. The actual-Icarus reproduction now reports `unknown / provider_error`, with inspectable complete evidence. No bad metadata is copied into the replacement error message. |
| **M3E-R1-N1** — missing permanent never-invoked deadline coverage | **Fixed.** | The appended test advances time during repair-request preparation, stores the request without invoking it, records `(provider_calls=1, prepared_not_invoked=1)`, retains the prior failed outcome and inspects complete. The original independent positive probe continues to pass. |

The fixes preserve actual verifier evidence rather than relabeling a pass after the fact. Valid non-ASCII response metadata remains supported, and the original cancellation test still propagates `KeyboardInterrupt` with incomplete evidence. Canonical hash/fingerprint rules and approved storage validation remain unchanged.

No new critical, important or minor code defect is raised by this re-review. The limitations below remain relevant to later acceptance and justify the scoped verdict.

## 4. Architecture and acceptance assessment

The changes are appropriately narrow: a cleanup-aware launch reservation, whole-response encoding validation and regression coverage. Importing the runner's existing private drain constant read-only avoids modifying approved M1 behavior. The four-process count and reap margin must be revisited if the verification lifecycle changes; that is maintenance coupling, not a reason for a utility-framework refactor now.

The existing real sequence evidence retains repaired compile/mismatch failures, immediate pass, repeat/cycle stops, provider and non-repairable outcomes, per-attempt registry trust, parent/hash bindings and stored result integrity. The full M1/M2 and M3-A/B/C/D regressions pass. This clears the E1 controller gate and its R1 correction requirements; it does not complete CLI-specific or hardware acceptance.

| Carried requirement | Disposition |
| --- | --- |
| **M3B-R2-N1**, feedback-budget terminal representation | **Resolved by the implemented preflight option; retained.** Too-small feedback budgets are rejected before any run file/provider call. M3-P9 remains labeled proposed in DECISIONS; technical approval does not invent team adoption. |
| **M3C-R1-N1**, default-limit exhaustion | **Controller coverage satisfied.** The labeled double tests three distinct failures under two repairs. Per the prior clarification, real CLI one-repair exhaustion is sufficient end-to-end evidence; it remains E2 work. No third registry fixture is required. |
| **M3C-R1-N2**, static sequence field typing | **Deferred**, minor and non-blocking for the current closed registry. |
| M3-D findings | **Fixed; approved scope retained.** Storage is byte-identical to its approved source and its tests run in the full suite. |

Remaining limits, not claimed as verified stronger guarantees:

- **Time:** 104 s is a conservative reservation derived from execution caps, drain grace and a reap margin. It may halt early when remaining time is below that amount. It is not an enforced hard wall-clock timer inside M1 and cannot prove an OS reap or filesystem operation always finishes within the chosen margin. Deadline propagation into shared tool APIs would require its own claim and review; the R1-requested conservative reservation option is now implemented.
- **Artifacts:** the verification estimate still includes an allowance for `sim.vvp`; M1 does not enforce a runtime executable-size limit. Storage rejection after writing is not a disk sandbox. Keep this distinction explicit in later acceptance evidence.
- **Paths:** the previously disclosed parent-component race remains unchanged and was not independently exploited in this round.
- **Scope:** only offline reviewed `adder4` sequences are configurable. Live API access/budget, generated-RTL execution isolation and benchmark evaluation remain separate gates. Neither a complete repair CLI nor physical FPGA evidence is established here.

## 5. Next handoff and acceptance gate

**Claude Code may implement M3-E2: the `repair` CLI, integration/signal tests and accurate usage documentation, under a separate exact-file claim.** Reuse the approved controller; avoid unrelated refactoring of M1/M2 or the fixture registry.

E2 should demonstrate fresh output directories, correct CLI exit classifications, the real initial-failure-to-repair paths, one-repair exhaustion, repeat/cycle stopping, and missing-tool/provider/provenance outcomes. SIGINT/SIGTERM must preserve partial artifacts, publish no completed result and leave no running tool children. Keep mock, synthetic and actual-tool evidence labeled, and preserve existing `verify` and `generate` behavior. Save an implementation handoff and obtain independent review.

Full M3 still requires M3-F acceptance and the required FPGA board track. Technical approval of E1 does not establish team approval of unresolved architectural proposals, advisor checkpoint completion, live-model performance or a completed board demonstration.

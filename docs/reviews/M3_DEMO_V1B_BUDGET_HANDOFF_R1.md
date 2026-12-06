# M3 Demo v1 — Slice V1-B Budget Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [M3_DEMO_V1_PLAN](../milestones/M3_DEMO_V1_PLAN.md) §5 and §6 V1-B, following [contract demo_v1 §10](../contracts/demo_v1/README.md) (V1A-P9).
**Previous review:** [M3_DEMO_V1A_CONTRACT_REVIEW_R1](M3_DEMO_V1A_CONTRACT_REVIEW_R1.md), APPROVED WITH NON-BLOCKING ISSUES. Its §7 item 1 is this slice's acceptance list.
**Authority for the amount:** the user's US$20 decision recorded in [DECISIONS LD-D7](../DECISIONS.md#ld-d7--demo-v1-workflow-and-us20-local-development-ceiling-december-5-2026).
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, FPGA work, commit or push.**
**Status:** implemented and tested offline with fake providers and fake children only. It awaits independent Codex review and is not an approval.

## 1. What changed

**Two named policies (`src/verilog_copilot/live_models.py`).**
- `SpendPolicy()` now defaults to **US$20 total**, US$5 per session and US$1 per run. That is `CURRENT_SPEND_POLICY`.
- `HISTORICAL_SPEND_BOUNDS` is the same with a **US$25** total. It exists only so stored records can be read.
- `PROPOSED_SPEND_POLICY` stays exported as an alias of `CURRENT_SPEND_POLICY`, so `check_service_config`'s US$1 reservation equality is unchanged.
- `check_spend_policy(policy, limits, *, bounds=CURRENT_SPEND_POLICY)` and `check_live_result(result, *, spend_bounds=CURRENT_SPEND_POLICY)` default to the current policy. A caller must name the historical bounds explicitly, so the check fails closed.
- The fixed refusal message is now: `spend.development_ceiling_microusd must be a positive integer no larger than the current new-run bound (20000000 µUSD)`. It replaces "…no larger than the proposed value". Under historical bounds it reads "historical record bound (25000000 µUSD)".

**Who uses which bound:**

| Caller | Bound | Effect |
| --- | --- | --- |
| `check_live_config`: CLI `load_live_config`, `check_service_config`, demo jobs | current (default) | A config asking for more than US$20, including the unmodified US$25 L1 example, is refused with **exit 2**. The CLI refuses it at config load, which comes before `_live_provider` construction, the ledger, any token count and any file. Lower caps stay allowed. |
| `HeldLedger.reserve` | current (default; `live_ledger.py` **unchanged**) | A US$25 policy raises `LedgerError` before any entry is written. |
| `LiveRun.write_result` | current (default; `live_storage.py` **unchanged**) | A new result is written under the current policy. |
| `inspect_live_run` (`live_inspection.py`, one call) | **historical**, named explicitly | Stored US$25 results keep their completeness and verdict. |

**Ledger.** There is no schema change, migration, reset or re-estimate. Entries hold no ceiling, so earlier reservations, ambiguous entries and charges count in full against US$20.

**Webpage (`demo/app.py`).**
- `budget_facts` is replaced by `budget_state`, which returns the facts and a blocked reason. The "Ceilings" fact becomes:
  > Local project budget: US$20.00 in total, US$5.00 per session (an estimate kept on this machine, not an Anthropic account balance)
- Committed, Remaining (`max(0, …)`, exact sub-cent) and Open reservations are computed as before, now against US$20.
- **Exhausted** means total committed plus US$1 exceeds US$20, or session committed plus US$1 exceeds US$5. In that case the Live Claude and Describe a circuit panels show a "Budget exhausted." notice, and the confirmation box and start button are rendered `disabled`. Two notice texts:
  > Another US$1.00 reservation cannot fit in the US$20.00 local project budget (US$20.00 committed).

  > US$22.00 is already committed, more than the US$20.00 local project budget.

  The ledger can hold more than US$20 because entries were made under the earlier US$25 ceiling. The page never shows a negative or fresh balance, and the Mock tab is unaffected.
- The server-side refusal is unchanged and independent of the page: a reservation that does not fit is refused before any request (`BudgetUnavailable`, CLI exit 2).
- **Unchanged:** `demo/jobs.py`, which takes the new default with no literal amounts, and `demo/views.py`.

**Runbook.** `docs/demo/LIVE_DEMO.md`'s limits table and ledger sentence now say US$20 for new runs, with US$25 records still readable.

## 2. Acceptance items (review R1 §7 item 1)

| Item | Status | Evidence |
| --- | --- | --- |
| Current policy defaults to US$20 | Done | `test_the_current_policy_is_us20_and_the_fail_closed_default`, `test_a_default_config_carries_the_current_policy`, `test_a_new_run_records_the_current_policy` (manifest and result) |
| US$19 committed can reserve US$1; US$19.000001 cannot | Done | `test_us19_committed_can_reserve_one_more_dollar` (with ambiguous entries counted in full); `test_us19_and_one_micro_dollar_committed_cannot` (ledger bytes unchanged) |
| Session, open, ambiguous and over-cap cases | Done | the ledger cases above; `test_commitments_above_the_lowered_cap_stay_counted_and_refuse` (US$22 stays counted, refused, bytes unchanged); the existing session-ceiling tests; demo `session-full` |
| Old US$25 configs cannot start, reserve or construct a provider | Done | CLI generate, custom and verify: `test_an_old_us25_*` (exit 2, exact stderr, provider factory never called, host never measured, no run directory, ledger absent or byte-identical); service: `test_a_us25_configuration_is_refused_before_any_reservation_or_call` (`provider.calls == []`); ledger: `test_a_us25_policy_cannot_reserve` |
| Old results remain readable | Done | `test_a_result_recorded_under_ld_d4_stays_inspectable` (US$20 and US$25 complete; US$25.000001 incomplete). The **9 real stored live runs** (all US$25) inspect complete with 0 problems, identical to before the change (§3). |
| Ledger bytes unchanged by reads | Done | demo exhausted cases compare ledger bytes before and after the page read; the real ledger SHA-256 is unchanged (§3) |
| UI accounting (contract §10 item 5) | Done | 5 new demo test functions (11 cases), listed in §4 |

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1b`. Every command ran with `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`, and no network request was made.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml tests` | **2825 passed, 0 failed, 0 errors, 0 skipped, exit 0** (342.2 s; junit agrees). Host Icarus was present, so no Icarus skips. |
| Demo suite: `pytest … -W error::SyntaxWarning tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **271 passed, exit 0** (152.8 s): 260 earlier plus 11 new test functions |
| Intermediate run, before the new V1-B cases were appended: `pytest … tests/unit/test_live_models.py test_cli_live.py test_live_ledger.py test_live_service.py test_live_inspection.py test_live_verify.py test_custom_spec.py` | 55 failures with only the source changed, all the expected US$25 coupling listed in §4; 783 passed after the declared updates. Superseded by the full-suite row. |
| **Real evidence, read only:** `$S/inspect_real.py` runs `inspect_live_run` on every stored live run under `runs/`, before and after the change | Before and after are identical: **9 runs, all complete, 0 problems, all `development_ceiling_microusd` 25000000** |
| `shasum -a 256 -c` of the real ledger `~/.verilog-copilot/live/spend_ledger.json`, taken before any edit | OK (`5d74780c…`). It holds 5 settled entries, US$0.006152 committed. With the page's arithmetic the remaining total would read US$19.993848; that figure is computed, not observed on a running server. |
| Hashes of all 362 files under `runs/` | Unchanged |
| The 12 `docs/contracts/live_demo_v1/*.json` examples | Unchanged, by hash and by `test_live_models`'s byte comparison against `live_examples.render` |
| **Control:** a scratch copy (`$S/control2`) with the **pre-V1-B** `live_models.py`, `live_inspection.py` and `demo/app.py`, plus a scratch-only shim that exposes the old single US$25 policy under the new names and ignores the new bound arguments. The new and changed V1-B tests ran on it with `-k` on 19 keywords across the six test files. | **34 failed, 15 passed, with no `AttributeError` or `TypeError`.** 31 failures are behavioural. 3 are message-only: old code also refuses the amount, with the old "proposed value" text (see below). The same selection on the new code: **49 passed**. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` after the suite | Empty, exit 0 |
| `git diff --check` on the changed files | Clean |

**The 15 control passes are expected.** They are:
- unchanged rules: 5 other `test_spend_policy_rules` cases, the US$10 and US$20 ceilings, session and reservation bounds, the US$19 ledger case, a lower cap via the CLI, historical reads at US$20 and US$25, and the Mock tab;
- two unrelated tests that the `exhausted` keyword picked up (`repair_budget_exhausted`).

**Three message-only control failures.** In each, the old code refuses the amount too, but with the old "…no larger than the proposed value" text:
- `test_spend_policy_rules[changes2…]` (US$30);
- `test_the_development_ceiling_is_bounded_by_the_named_policy[25000001-False-False]`;
- `test_a_result_recorded_under_ld_d4_stays_inspectable[25000001-False]`, which is incomplete in both versions.

**Not executed:**
- a running demo server against the real ledger;
- a native browser or keyboard check;
- an exhausted-budget POST through the real child process. The webpage tests use a fake `Popen`. The CLI refusal of a reservation that does not fit is covered by the existing `test_an_unavailable_budget_is_a_usage_error` and the ledger tests.
- Docker and any API call.

## 4. Test changes, declared

**Changed existing tests (all caused by the intended US$25 to US$20 change):**

| Test | Change |
| --- | --- |
| `tests/unit/live_examples.py` | Configs and results pinned to `HISTORICAL_SPEND = L.HISTORICAL_SPEND_BOUNDS`, so the 12 example files stay byte-identical as historical records (contract §10 item 6) |
| `test_live_models.py` | Added a `check_result` helper that reads example-derived results with historical bounds; 20 call sites switched to it, with no assertion changes. `test_spend_policy_rules`: the "proposed" needle became the new message, plus a 20000001 case. `test_example_configs_and_loader_round_trip`: the US$25 examples are now refused with the exact message, and round-trip with the current spend. |
| `test_live_ledger.py::test_the_development_ceiling_spans_sessions` | 25 reservations became 20; matches "20000000 µUSD development ceiling" |
| `test_cli_live.py` | `write_config` and `write_custom_config` now start from `example_data()`, the example with the current US$20 ceiling. This fixes the CLI tests that used the file only as a template. |
| `test_demo_app.py::test_the_budget_panel_shows_a_real_sub_cent_charge` | Remaining total US$24.996924 became US$19.996924 |
| `test_demo_app.py::test_the_live_config_matches_the_reviewed_contract_example` | `spend` is no longer compared equal to the US$25 example; it must equal the example except for `development_ceiling_microusd`, which is 20000000 |

**New tests, appended in "demo v1 V1-B" sections:**
- `test_live_models.py`: 4 functions, 8 cases;
- `test_live_ledger.py`: 5 functions, 6 cases;
- `test_cli_live.py`: 4 functions, 5 cases;
- `test_live_service.py`: 2 functions, 3 cases;
- `test_live_inspection.py`: 1 function, 3 cases;
- `test_demo_app.py`: 5 functions, 11 cases.

## 5. Files changed

| File | Change | SHA-256 prefix after |
| --- | --- | --- |
| `src/verilog_copilot/live_models.py` | policy constants, the two `bounds` keywords, exports | `a99e47ac38e4` |
| `src/verilog_copilot/live_inspection.py` | its one `check_live_result` call, and the docstring | `546fd652e53b` |
| `demo/app.py` | `budget_state`, `budget_blocked_notice`, the live and custom budget lines and paid-start disabling | `946dfa2746a3` |
| `tests/unit/live_examples.py`, `test_live_models.py`, `test_cli_live.py`, `test_live_ledger.py`, `test_live_service.py`, `test_live_inspection.py`, `test_demo_app.py` | §4 | `dab1b80f9e11`, `4add0e8c0f62`, `78bedb9505f0`, `31b97acb1982`, `f02bf4d3826e`, `4efd04855818`, `3734b1f1dc22` |
| `docs/demo/LIVE_DEMO.md` | limits table and ledger sentence | `5829eac23f8a` |
| `docs/reviews/M3_DEMO_V1B_BUDGET_HANDOFF_R1.md` | this handoff (new) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | one status line and row; the claim row and one dated sentence | — |
| `docs/DECISIONS.md` | one dated note appended under LD-D7 | — |

**Unchanged, verified by hash against the pre-edit snapshot:** `live_ledger.py`, `live_service.py`, `live_storage.py`, `cli.py`, `demo/jobs.py`, `demo/views.py` and the live_demo_v1 examples. The pre-edit copies are in `$S/base/`.

## 6. Limitations and notes for review

- **Shared records.** I appended one dated note under DECISIONS LD-D7 recording that V1-B is implemented and pending review. LD-D4, LD-P16 and LD-D7's own earlier "still uses US$25" line are left as historical text. The root README has no US$25 text. The ROADMAP's "current next-work" line is Codex's.
- **No documented command uses the US$25 example files.** I grepped `docs/demo/LIVE_DEMO.md`, `demo/README.md`, the root README and both contract READMEs for `live_config.` and `--config`. The runbook's only `--config` step (the no-spend check) writes its file with `demo.jobs.live_config`, which now carries the US$20 default. The contract README lists the example files as records only.
- **The bound label compares by value.** `check_spend_policy` labels the message "historical record" when `bounds == HISTORICAL_SPEND_BOUNDS`, and "current new-run" otherwise, including for any custom bounds a caller might pass. Only the text changes; the numeric bound is always the one passed.
- **Disabling the page controls is a convenience.** It is not the enforcement. A hand-crafted POST still goes to the child process, whose reservation refuses before any request.
- **This is a local application ceiling.** It is not an Anthropic account balance and not a cross-machine guarantee, as before.
- **Review N1 and N2 are not in this slice.** N1 (observer pinning, V1-C) and N2 (navigation wording and browser tests, V1-D/E) remain open.

**Next:** Codex review of V1-B. After that, V1-C (record, task, prompt, observer and storage) under its own claim. V1-C touches `live_models.py` and `live_service.py` again, so it must wait for this claim's release.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

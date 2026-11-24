# M3-C Independent Review R1 — Reviewed Sequences and Scripted Repair Provider

**Date:** November 23, 2026  
**Milestone:** M3, slice M3-C  
**Round:** R1  
**Reviewer:** Codex; Claude Code authored the implementation.  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES** for the offline sequence registry and scripted provider.

Reviewed handoff: [M3C_SEQUENCES_HANDOFF_R1.md](M3C_SEQUENCES_HANDOFF_R1.md). Governing scope: [M3_PLAN.md](../milestones/M3_PLAN.md), especially sections 4, 5, 7 and 8, and [DECISIONS.md](../DECISIONS.md) sections 8–9. The review included the shared specification, architecture, ownership rules and prior M3-A/B reviews.

No critical or important defect was verified in this slice. M3-D may proceed under its own exact-file claim. This is not approval of an integrated repair controller, full M3, live inference or the required physical FPGA demonstration.

## 1. Scope and preservation

Inspected all four new source/test files:

| File | SHA-256 at review |
| --- | --- |
| `src/verilog_copilot/benchmarks/repair_sequences.py` | `3a40f08c8ecee1320fc74195b95988e98a328c1b506523942b2b91b665a4fa41` |
| `src/verilog_copilot/providers/repair_mock.py` | `9719fe1a626d786e1d958ce92f454d0312056afcf3020d6f61e1991e215a75b5` |
| `tests/unit/test_repair_sequences.py` | `f22e6abb10722e437d4d606cc273e77e14370668443032a010b6eaa1062cd453` |
| `tests/unit/test_repair_mock.py` | `2bc97664f0e1b6ce24fd225966141fd020312dc5a1a564e876f2202a2f4d978a` |

Compared every pre-existing source/test file against the retained M3-B R2 review snapshot: **no changes**. The only new source/test files are the four above. The existing generation registry, M1 fixtures/checker, M2 behavior, M3-A contracts and M3-B feedback/prompts remain intact. The handoff's unchanged hash claims for the six named modules were consistent with that comparison.

This review changes only this report, the review index, and the roadmap status/ownership entry. No application code, tests, fixtures or historical reports were edited. No dependency was installed, live request made, commit created or push performed. Git heads/tags, including `m1-baseline`, are preserved.

Documentation validation: `git diff --check` passed; all 148 local Markdown links/anchors in the three review-edited files resolved. A before/after SHA-256 inventory confirmed the exact edit scope above.

## 2. Independently executed checks

Environment: existing local `.venv`, Python 3.14.6, pytest 9.2.0, macOS and installed Icarus 13.0. Scratch evidence directory: `/private/tmp/capstone-m3c-review.5jksjge9/`. Scratch files are local review evidence, not repository dependencies or permanent test artifacts.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3c-review.5jksjge9/full-tmp` | **1243 passed**, 52.88 s; `full.log`. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3c-review.5jksjge9/no-icarus-tmp` | **1185 passed, 58 skipped**, 18.22 s; `no-icarus.log`. Every skip names missing `iverilog` and/or `vvp`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_repair_sequences.py tests/unit/test_repair_mock.py --basetemp /private/tmp/capstone-m3c-review.5jksjge9/focused` | **44 passed**, 0.28 s; `focused.log`. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3c-review.5jksjge9/test_independent.py --basetemp /private/tmp/capstone-m3c-review.5jksjge9/probes-final` | **16 passed**, 0.06 s; `probes-final.log`. Reviewer-authored tests, outside the repository. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /private/tmp/capstone-m3c-review.5jksjge9/chain_probe.py` | **12/12 sequences matched actual outcomes**; every assembled `RepairAttempt` and `RepairResult` validated. `chain.log` and `chain-final/summary.json`. |

The additional fault probes cover missing fixture roots for both operations, fresh response IDs, request/response links, selection by the public attempt index, invalid indexes including booleans, lowered response limits, cancellation propagation, a fixture symlink escaping its root, valid sequence limits, unknown sequences, and failure to recognize changed candidate bytes as reviewed evidence.

The hand-chain probe was independently written. It builds actual initial/repair requests, obtains responses from the new provider, extracts and screens candidates, checks both raw response pins and exact extracted-byte registry evidence, and invokes the existing verifier only with that evidence. It builds feedback from actual failed verification records. Stop decisions use real outcomes and M3-A policy; sequence expectations are compared only after termination. Repeated candidates halt before another verifier call. The probe uses a 0.3 s simulation timeout for the known hanging fixture, rather than waiting the default 10 s. These are real Icarus results on reviewed fixtures, with no model call.

During development of the scratch probes, two reviewer harness errors were corrected: the terminal verification stage needed its category, and a lowered M2 response cap also required lowering its candidate cap. Those preliminary failures were not implementation defects. The table records the completed runs of the corrected probes. Claude's 11 mutation experiments were **not independently rerun**; they are not required to establish the results above.

## 3. Actual sequence results

“Verifier calls” counts calls to the existing verification boundary, not individual tool subprocesses. A compile error does not run simulation.

| Sequence | Provider calls | Verifier calls | Observed stop | Final verdict / category |
| --- | --- | --- | --- | --- |
| `pass-first` | 1 | 1 | `passed` | pass / none |
| `wrong-behavior-then-correct` | 2 | 2 | `passed` | pass / none |
| `syntax-error-then-correct` | 2 | 2 | `passed` | pass / none |
| `repeat-wrong-behavior` | 2 | 1 | `repeated_candidate` | fail / test_mismatch |
| `cycle-back` | 3 | 2 | `repeated_candidate` | fail / compile_error |
| `exhausted-one-repair` | 2 | 2 | `repair_budget_exhausted` | fail / compile_error |
| `provider-failure-on-repair` | 2 | 1 | `provider_failure` | unknown / provider_error |
| `provider-failure-initial` | 1 | 0 | `provider_failure` | unknown / provider_error |
| `timeout-not-repaired` | 1 | 1 | `non_repairable_outcome` | unknown / simulation_timeout |
| `policy-violation-not-repaired` | 1 | 0 | `non_repairable_outcome` | fail / candidate_policy_violation |
| `extraction-error-not-repaired` | 1 | 0 | `non_repairable_outcome` | fail / extraction_error |
| `interface-mismatch-not-repaired` | 1 | 0 | `non_repairable_outcome` | fail / interface_mismatch |

No guard repair was requested. The repeat/cycle cases retain the last completed verification outcome and do not invent a new result for repeated bytes. Provider failure remains unknown even when it follows a design failure; the earlier failure remains in the attempts. This matches the reviewed result policy.

## 4. Findings

### M3C-R1-N1 — Minor: default-limit exhaustion lacks sequence coverage

**Reference:** `src/verilog_copilot/benchmarks/repair_sequences.py:121`–124 and `tests/unit/test_repair_sequences.py:26`.

**Verified evidence:** `exhausted-one-repair` lowers `max_repairs` to 1. It correctly exhausts after two distinct failed candidates. Under the default two repairs, those two entries would leave an unscripted third attempt; the registry explicitly reports that misconfiguration. The three-call cycle tests repeated-candidate termination, not repair-budget exhaustion.

**Consequence:** this is valid coverage of lowered limits, but does not independently demonstrate default exhaustion after three distinct repairable failures. It does not block the sequence/provider slice or M3-D.

**Recommendation:** add a controller test for exhaustion with the default limits before M3-F acceptance. A bounded test double can establish the policy without adding executable RTL. If real-tool sequence coverage is desired, separately claim and review a third distinct repairable response/candidate through the existing registry process. Preserve every existing fixture expectation; no new fixture is authorized by this review.

### M3C-R1-N2 — Minor: sequence consistency checks assume some field types

**Reference:** `src/verilog_copilot/benchmarks/repair_sequences.py:188`–194.

**Verified evidence:** starting with `get_sequence("pass-first")` and using `dataclasses.replace`:

| Replacement | Actual `check_sequence` outcome |
| --- | --- |
| `expected_cases_consumed=True` | `[]` |
| `expected_cases_consumed=1.0` | `[]` |
| `expected_stop=None` | `AttributeError` when formatting `.value` |
| `guard_case_ids=None` | `TypeError` when converting to tuple |

The reproduction is retained in `sequence-types.log`. The current closed, code-authored registry contains none of these malformed values and passes all checks. No untrusted sequence loader exists.

**Consequence:** an editor mistake can be accepted through Python's numeric equality or produce an exception instead of a consistency diagnostic. This is a maintainability issue for a reviewed static registry, not an execution-permission bypass.

**Recommendation:** in a small follow-up, require a non-boolean integer count, a `RepairStopReason`, and a tuple of string guard IDs before comparison/formatting. Add focused tests for the examples above. Do not use this function as an arbitrary JSON validation boundary without that work. No framework or general parser is needed.

## 5. Architecture and acceptance assessment

| M3-C requirement / related acceptance criterion | Assessment |
| --- | --- |
| Failing-to-correct sequences for mismatch and compile error, AC1/AC2 | Demonstrated with actual feedback, repair requests and real Icarus in the hand-chain probe. Full storage/controller/CLI evidence remains for later slices. |
| Initial pass, accurate calls and terminal errors, AC3/AC4 | Expected outcomes reproduced. Both operations count calls and return linked, normalized responses. Wrong request classes raise `TypeError` as caller errors, consistent with the existing mock. |
| Repeat/cycle/exhaustion, AC5 | Reproduced. Repeats avoided further verification. Exhaustion uses the declared one-repair limit; N1 applies to default-limit coverage. |
| Bounded responses and offline operation | Registry size/hash checks are reused. Lowered caps and fixture I/O failures return errors. No SDK, network, GPU or subprocess dependency was added to the provider. Controller-wide time and artifact limits remain M3-D/E work. |
| Public-only request boundary, AC7 | The provider selects repairs by `provider_view()["attempt_index"]`. Its requests carry no sequence ID, checker bundle or local path. The hand-chain probe checked private top/nonce/path terms were absent from actual repair views. |
| Per-attempt trust | Membership supplies case IDs and expectations only. Neither new module constructs an origin or reviewed evidence. M3-E must independently check response pins and extracted bytes against the registry for each attempt. Expectations must never become runtime verdict inputs. |
| M1/M2 compatibility, AC10 | Existing source/tests are unchanged; full suites pass with and without Icarus. No M2 replay or schema rule is broadened. |
| Full M3 acceptance, AC6/AC8/AC9/AC11–AC14 | Not established by this slice: integrated budgets/storage, cancellation, repair CLI and physical FPGA evidence remain pending. |

The provider deliberately selects by the request's validated attempt index, rather than enforcing call order itself. An out-of-order request therefore returns that indexed response. This matches the stated adapter design; the future controller and storage own sequence, lineage and invocation-budget enforcement. Likewise, scripts that include an unused guard response do not authorize a repair after a terminal outcome.

The distinct adapter ID `repair-mock`, separate repair operation and unchanged `GenerationResponse` fit the reviewed M3-A extension. No unnecessary framework or infrastructure was introduced. Technical review does not adopt the still-proposed DECISIONS section 9 choices for the team.

## 6. Previous issues and next-slice obligations

| Existing issue | Disposition for this review |
| --- | --- |
| M3A-R1-I1/I2 | **Fixed; prior approval retained.** Approved source unchanged and its regression suite passes as part of the full run. |
| M3B-R1-I1/I2/I3/N1 | **Fixed; prior approval retained.** Approved feedback source unchanged and its regression suite passes. See [M3-B R2](M3B_FEEDBACK_REVIEW_R2.md) for the original independent closure evidence. |
| M3A-R2-N1, nested persisted-record validation | **Deferred to M3-D, unresolved.** No persisted-input loader was added here. The storage slice must validate nested records before construction/use. See [M3-A R2](M3A_CONTRACTS_REVIEW_R2.md). |
| M3B-R2-N1, feedback-budget stop before request preparation | **Deferred to M3-E, unresolved.** The controller must reject unsupported budgets before the run or represent this stop consistently in valid result records, preserving prior evidence and making no additional provider call. |

**Next bounded task:** M3-D trajectory storage, under a released/claimed exact-file handoff. Keep application implementation with Claude Code and independent review with Codex.

Before integrated M3 approval, demonstrate these acceptance conditions:

1. M3-D preserves ordered, immutable attempts and valid parents/IDs/hashes; rejects malformed nested records, wrong paths and changed evidence; distinguishes incomplete from complete runs; enforces retained-artifact limits and terminal reserve.
2. M3-E rejects incompatible script limits before creating a run, uses real per-attempt outcomes, re-derives execution trust, stops before repeated-candidate compilation, records failed calls, and correctly handles pre-request feedback-budget errors.
3. Add default-limit exhaustion coverage (N1); retain all 12 sequence outcomes and tests for terminal outcomes making no repair call. Treat N2 as a small optional hardening task for the current static registry, required before accepting untyped external sequences.
4. Execute the complete M3 acceptance matrix with fresh CLI outputs and signal/budget probes. Keep model-generated RTL blocked pending Q05 and live calls gated by Q02. Resolve Q11 and produce the required physical-board evidence before claiming full fall M3 completion.

All demonstrated generation/repair behavior here uses reviewed `adder4` fixtures. It is not model accuracy, benchmark performance or an end-to-end off-the-shelf-model baseline. The hand-chain probe is review evidence, not an implemented application repair loop.

# M3 Live Demo L6 — First Live-Run Evidence Review R1

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** M3 live demo L6; live-run evidence R1
**Reviewer:** Codex
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — authentication-failure evidence only**
**Live acceptance:** **LD-AC11 NOT MET; full L6 and full M3 remain incomplete.**
**Reviewed handoff:** [M3L6_LIVE_RUN_HANDOFF_R1.md](M3L6_LIVE_RUN_HANDOFF_R1.md)
**Prior source/readiness approval:** [M3L6_READINESS_REVIEW_R4.md](M3L6_READINESS_REVIEW_R4.md)

## 1. Conclusion and scope

Claude correctly reports an authentication failure, not a successful live demonstration. The latest saved run records HTTP **401 `authentication_error`** on its one token-count operation. It has **zero inference calls, zero repairs and no candidate or simulation evidence**. The inspected result is complete and UNKNOWN; complete means internally consistent, not a successful design. The real local ledger has three matching session entries, all settled at zero, with no open reservations. No application fix is established by this evidence.

The next blocking dependency is **Q02 authentication/account readiness**, not an unimplemented repair loop. Resolve the credential/account issue without sharing the key. The failed trajectory does not validate quota, billing, model access or actual generation. A new live attempt needs its own explicit assignment under the existing limits; this review makes no provider request and does not retry the consumed assignment.

Read the shared instructions, specification/collaboration rules, architecture, decisions, roadmap, roles, runbook, live acceptance gate and handoff. Hash comparison against the previous independent R4 snapshot confirms that only `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/reviews/README.md` and the new handoff changed. Application code, tests, qualified assets, historical reports and personal instructions are unchanged. This reviews the working tree based on HEAD `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 2. Independently inspected saved evidence

Used `inspect_live_run()` on each directory below, separately checked call/result JSON, compared the saved public task and prompt with the registered `adder4` task and `render_prompt()`, and matched real-ledger run IDs. All five inspections are **complete with no problems**. Every run has exactly the manifest, public task, result, first request and first call-record file, and no response, candidate, feedback or worker output.

| Saved directory | Recorded count operation | Recorded result |
| --- | --- | --- |
| `runs/preflight/run-2026-12-03` | `sdk_calls: 0`, missing credentials | UNKNOWN, `token_count_failed` |
| `runs/preflight/run-2026-12-04` | `sdk_calls: 0`, missing credentials | UNKNOWN, `token_count_failed` |
| `runs/live/demo-2026-12-03-run-1` | `sdk_calls: 0`, missing credentials | UNKNOWN, `token_count_failed` |
| `runs/live/demo-2026-12-03-run-2` | `sdk_calls: 1`, HTTP 401, authentication error; 130 response transport bytes | UNKNOWN, `token_count_failed` |
| `runs/demo/live-20261204-232332-19a3df` | `sdk_calls: 1`, HTTP 401, authentication error; 130 response transport bytes | UNKNOWN, `token_count_failed` |

Every result records **0 inference calls, 1 local token-count operation, 0 repairs, 0 retries, 0 usage tokens and 0 estimated microusd**. Missing-key runs have zero SDK dispatch; the two 401 records report a real SDK attempt. Do not conflate “no inference” with “no API request”: authenticated token counting sends public prompt material to the provider.

The manifests record the adopted profile digest `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952` and image `bfe3fe1360fa…`. This is inspection of saved profile evidence, **not a fresh measurement/qualification of the host by this review**.

Read `~/.verilog-copilot/live/spend_ledger.json` without acquiring a write lock or changing it. Its three entries match exactly the two CLI runs and latest webpage run, all in session `demo-2026-12-03`, each reserved at 1,000,000 microusd and now `settled` with `charged_microusd: 0`. Local committed amount is zero, open reservations zero, remaining local ceilings US$5/session and US$25 aggregate. This verifies the project's recorded accounting; Anthropic billing was not independently audited.

Scanned these five saved runs in memory for `sk-ant` markers and the project's secret-like patterns: none found. This is a bounded heuristic check, not proof that every possible secret representation is absent. The real credential and server process environment were not read. Saved task/prompt content exactly matches public registered material; no trusted checker or reference RTL is included.

## 3. Independently executed checks

Scratch: `S=/private/tmp/capstone-l6-live-r1-lnm5iyb8`. Evidence reader ran with `ANTHROPIC_API_KEY` removed and connection/DNS tripwires; **zero network attempts** occurred. Hashes of saved run files and real ledger are preserved for before/after comparison.

Executed this focused test command from the repository root:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/tests-tmp" --junitxml="$S/tests.xml" \
tests/unit/test_anthropic_provider.py::test_http_errors_are_classified_once_without_retry_or_leakage \
tests/unit/test_anthropic_provider.py::test_count_failures_report_no_count \
tests/unit/test_anthropic_provider.py::test_api_key_header_form_for_a_real_shaped_key \
tests/unit/test_anthropic_provider.py::test_requests_carry_only_public_material_and_records_no_credential \
tests/unit/test_live_service.py::test_missing_key_stops_before_any_request_and_settles_at_zero \
tests/unit/test_live_service.py::test_a_failed_token_count_sends_no_inference_request \
tests/unit/test_cli_live.py::test_the_real_adapter_without_a_key_sends_nothing \
"$S/test_auth_boundary.py"
```

**Result: 24 passed, no skips, 2.63 s** — 20 existing cases and 4 independent scratch probes. Logs/JUnit: `$S/tests.log`, `$S/tests.xml`.

The four reviewer probes exercise the real adapter/SDK against **mock HTTP** for both `generate_only` and `verify_isolated`, with missing credentials or a scripted 401. They assert one failed count, zero inference/repair, no retry, settlement at zero, complete UNKNOWN inspection, no candidate/response and no worker launch. The verification-mode probes use the existing approved-profile test double; they do not launch Docker or process real model output. Network/lookup guards remain active; all outputs use scratch ledgers, never the real one.

Also executed:

```sh
docker ps --all --filter label=verilog-copilot.isolated-worker --quiet
```

**Exit 0, empty output: zero labelled worker containers remain.** The first sandboxed query was denied access to the Docker socket; the same read-only query succeeded with sandbox escalation. No container was started or removed by this review.

**Not run:** full pytest suite, alternate dependency/tool matrices, fresh no-spend preflight, fresh host measurement, paid API request, inference/repair, browser POST/rehearsal, synthesis or FPGA work. No source changed, so a full unchanged worker/test campaign was unnecessary. Claude's earlier 67-test result is historical implementer evidence, not a newly rerun result here. Stored HTTP statuses are inspected evidence; the reviewer did not independently contact Anthropic or reproduce the historical browser interaction.

## 4. Findings, severity and prior-issue tracking

### M3L6-LIVE-R1-N1 — Minor, non-blocking: token counting is not “prompt-free”

**Verified reference:** [handoff R1:164](M3L6_LIVE_RUN_HANDOFF_R1.md#L164) calls token counting a “safe, prompt-free check.” The adapter builds its normal payload at [anthropic.py:560](../../src/verilog_copilot/providers/anthropic.py#L560); [anthropic.py:780](../../src/verilog_copilot/providers/anthropic.py#L780) includes `prompt_text` in the user message. The existing public-material/token-count tests and canonical request inspection support this distinction.

**Consequence:** an operator could interpret “prompt-free” as no prompt leaving the machine. A valid-key count request transmits public prompt material even though it generates no RTL. The separate keyless preflight does not dispatch anything.

**Recommendation / action item:** in the next live-evidence handoff or active instruction update, say “token-count-only; no generation,” and state that it sends the public prompt. Preserve this historical handoff unchanged. No adapter change, new framework or separate re-review cycle is needed just for this clarification.

| Previous issue / gate | Status | Basis |
| --- | --- | --- |
| M3L6-R3-N1, neutral status caption | **Fixed; closure retained** | Source/tests unchanged from approved readiness R4. |
| M3L6-R1-N1, reservation guidance | **Fixed; closure retained** | Runbook unchanged; actual real-ledger entries agree with the conservative documented accounting. |
| M3L6-R1-N2, keyless preflight scope | **Fixed; closure retained** | Handoff distinguishes missing-key local count attempts from dispatched SDK calls; account/quota readiness is not claimed. |
| M3L6-R2-N1, bold refusal notice | **Fixed; closure retained** | No application changes since the independently reviewed correction. |
| Cleanup notes not printed by CLI | **Deferred, documented limitation** | Unchanged from readiness R4; no new fix claimed or required by this authentication-only outcome. |
| Q02 account/authentication readiness | **Unresolved; blocks the next successful live demonstration** | Two saved 401 records. Exact credential/account cause is unverified; no key inspection performed. |
| LD-AC11, actual generation plus qualified isolated verification | **Unresolved / not met** | No inference, candidate or simulation evidence exists in these attempts. |
| Full L6, physical FPGA G1/AC13–AC14 and full M3 | **Unresolved / incomplete** | This failed token-count trajectory supplies none of the missing successful live/hardware evidence. |

## 5. Next bounded task and acceptance criteria

1. Obtain/configure a valid direct Anthropic Console credential in the demo server's environment, without placing it in source, chat or artifacts. Confirm account/quota/data readiness. A saved 401 does not establish that the chosen model is available or that billing is ready; do not guess by changing SDK headers or weakening the execution gate.
2. Restart the server after updating the key; a running process does not inherit later terminal environment changes. Preserve the existing ledger and session identity. Do not delete settled or ambiguous entries, reset budgets or rotate session IDs to bypass limits.
3. A further trajectory needs **new explicit authorization** because the assigned one was attempted. Keep adopted limits: US$1 reservation, US$5/session, US$25 aggregate, bounded repairs and no automatic retry. This review is not such authorization.
4. Save a fresh, uniquely named handoff with actual generation response, candidate provenance, qualified isolated compile/simulation evidence, complete inspection, usage/accounting and worker cleanup. Only claim repair when an actual repair request occurred. If authentication fails again, stop and retain the failure evidence rather than repeatedly trying trajectories.
5. Explicitly disposition the non-blocking prompt-wording clarification in that handoff. Keep actual model, fixture, mock-HTTP and prerecorded evidence distinct. Successful generation/verification can satisfy LD-AC11's stated scope; it does not itself complete physical FPGA acceptance or prove that a repair occurred.

**Reviewer changes:** this new report, review-index current live-run status/new row and roadmap current-next-work/ownership entry only. Application/tests, trusted assets, personal instructions, historical reports/handoffs, saved run evidence, real ledger and Git refs are preserved. Ownership released after documentation verification. No install, image build/pull, paid request, commit, push or tag change.

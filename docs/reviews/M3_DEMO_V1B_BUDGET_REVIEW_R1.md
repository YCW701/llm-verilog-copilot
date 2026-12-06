# M3 Demo v1 — V1-B Independent Budget Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-B budget implementation  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES**  
**Handoff:** [V1-B budget handoff R1](M3_DEMO_V1B_BUDGET_HANDOFF_R1.md)  
**Contract:** [demo_v1 §10](../contracts/demo_v1/README.md)  
**Previous review:** [V1-A contract R1](M3_DEMO_V1A_CONTRACT_REVIEW_R1.md)

## 1. Conclusion

The V1-B implementation meets its budget acceptance criteria. New configurations, reservations and result writes default to the **US$20 project / US$5 session / US$1 reservation** policy. Historical US$25 results are explicitly validated as read-only records. Earlier spending and unresolved reservations are preserved. Webpage disabling is presentation; service/ledger checks independently refuse unaffordable runs before token counting or inference.

No Critical or Important code finding was established. One Minor handoff evidence-description issue is recorded below. Earlier observer/navigation clarifications remain deferred to their planned slices; this budget change does not resolve them.

**V1-C may proceed** under a fresh exact-file claim: versioned Name + Description input, optional declared interface, prompt/observer/storage integration, and V1-A-N1's observer compatibility clarification. The three-tab navigation/result workflow is V1-D; it is not implemented by V1-B. This approval is scoped to the budget slice, not full M3, real custom-generation efficacy, live repair or FPGA completion.

## 2. Actual changes and preservation

Reviewed the shared engineering contract, demo-v1 work order, V1-A review/acceptance, V1-B handoff and actual source/test differences. Claude released ownership before this review.

Used the independent pre-V1-B inventory from the previous review/planning sequence, not only the accumulated Git diff. Verified Claude's `v1b/base/` copies against those independent hashes before diffing.

- `live_models.py`: SpendPolicy default, two named bounds/compatibility alias, explicit optional bounds in spend/result validators and exports. No record fields added.
- `live_inspection.py`: stored-result validation explicitly passes historical bounds; other inspection behavior unchanged.
- `demo/app.py`: `budget_facts` replaced by `budget_state`, one notice helper, and live/custom panel facts/disabled controls. All other `DemoApp` methods are AST-identical. No job, route, provider, CLI, service, storage, ledger or execution-policy implementation changed.
- Seven test/helper files changed as declared. No original test function was removed. After normalizing calls to the historical-reader helper, **88 original model-test functions are AST-identical**; only the spend-policy cases and example-config round-trip intentionally differ. Historical example helpers pin US$25 rather than following the new default, preserving all 12 example JSON files.
- Runbook edits state US$20 for new runs and preserve prior commitments. Decision/roadmap/index changes are dated coordination notes.

Reviewed source SHA-256:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_models.py` | `a99e47ac38e478d1d4694143db528e6f23f6bfe8e92c3dc143fc94ce91911815` |
| `src/verilog_copilot/live_inspection.py` | `546fd652e53b889c5ece3082cbac466e26938fc1cd7772f9269168903a91d343` |
| `demo/app.py` | `946dfa2746a37db1d06b9e2754d7e1974b7563499dfca27884209bb16a4f306f` |

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. Reviewer edits are restricted to this new report, the review index and required roadmap coordination/current-next-work text. Historical reports, trusted assets, application/tests, original run evidence, ledger and Git refs are preserved.

## 3. Independent execution evidence

Existing virtual environment; no dependencies installed. API key removed. No paid API request, worker-image build/pull, ledger reset, original-run rewrite, commit/push/tag or FPGA work. Regression tests include **fake providers with real approved Docker-worker fixture execution**, as well as host Icarus and fake-child demo HTTP tests. These are not live-model experiments.

Scratch evidence (logs, JUnit, independent probes, baseline inventories/diffs and saved-run results):

```sh
S=/private/tmp/capstone-demo-v1b-review-escjghe4
```

### Full regression with host Icarus

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests > "$S/full.log" 2>&1
```

**2,825 passed, zero failures/errors/skips, exit 0, 312.17 seconds.** Independently matches the reported total. Includes **271 demo tests** (263 unit, six exit tests, two mock-Icarus integration tests), and **33 real-worker tests** (28 `test_isolated_icarus`, five `test_live_verify_icarus`), all unskipped. Tests received localhost/process/runtime access because those existing integrations need it.

### Full regression without host Icarus

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/no-icarus-tmp" --junitxml="$S/no-icarus.xml" tests \
> "$S/no-icarus.log" 2>&1
```

**2,728 passed, 97 skipped, zero failures/errors, exit 0, 254.78 seconds.** JUnit confirms every skip is labelled missing host `iverilog` and/or `vvp`. The installed worker still ran 24 isolated-Icarus tests and five live-verify-worker tests; four isolated/host comparison cases were skipped.

This removes host Homebrew Icarus from PATH. The installed Docker worker can still be discovered through its explicit Docker Desktop path; absence of **host** Icarus is not absence of the isolated worker.

### Additional independent probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
"$S/test_reviewer_budget.py" > "$S/probes.log" 2>&1
```

**26 passed, zero skips, exit 0, 2.13 seconds.** Reviewer-written scratch tests exercise:

- current versus historical cap boundaries, including booleans, invalid types and non-positive amounts;
- real ledger reservation behavior at US$0, US$18.999999, US$19, US$19.000001, US$20 and legacy US$22, including ambiguous/settled entries and refused-operation byte preservation;
- production budget-display arithmetic at the same boundaries without creating a server or changing ledger bytes;
- direct production-service refusal at US$19.000001, US$20 and US$22, with **no provider calls and no run directory**;
- real CLI dispatch rejecting a US$25 config before provider construction or ledger creation, for both live command kinds.

The old-policy `live-verify` probe intentionally uses the generate-only example: spend validation must stop dispatch before mode-specific work. Claude's existing dedicated verify-mode regression also passes in the full suite. These probes are offline and add no production tests/files. Their fake provider reuses the established test double; boundary setup/assertions are reviewer-authored.

### Saved evidence and consistency

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
```

**All nine existing US$25 live runs independently inspect complete with zero problems.** The real spend-ledger hash matches the pre-Claude baseline; it was read directly, never locked or written by the reviewer. All 362 original run files retain their hashes. Baseline contract assets, including the 12 historical `live_demo_v1` JSON records, are unchanged. Final file/line-link and scoped whitespace checks passed; original run files, real ledger and Git refs are preserved. A read-only `docker ps --all --filter label=verilog-copilot.isolated-worker` check returned no containers (exit 0).

Exact-old-source contrast command:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_old_policy.py"
```

Two additional exact-old-source policy contrast controls passed (`check_old_policy.py`): the hash-verified original validator accepts US$20.000001 and US$25, while the current default refuses both. No compatibility shim was needed. Claude's larger scratch old-source control selection is an attributed handoff claim; that selection was not rerun here. Source comparison, preserved original assertions, the full matrices and independent probes provide the evidence for this verdict.

## 4. Acceptance criteria

| Criterion | Independent assessment |
| --- | --- |
| US$20 defaults; US$5 session / US$1 reservation retained | **Pass.** [live_models.py](../../src/verilog_copilot/live_models.py:352), full suite and independent policy probes. `PROPOSED_SPEND_POLICY` aliases current policy. |
| US$19 fits one more reservation; US$19.000001 does not | **Pass.** Real scratch ledger operations and service refusal probes; no float arithmetic. |
| Session/open/ambiguous/over-cap commitments remain counted | **Pass.** Existing and new ledger/demo tests plus ambiguous/settled and legacy-US$22 probes. Nothing reset or discounted. |
| Old US$25 config cannot authorize a new run/reservation/provider call | **Pass.** CLI/service/ledger regressions; independent provider-factory trap and no-side-effect assertions. |
| New result writes current; historical reads stay compatible | **Pass.** Writer still uses current-default `check_live_result`; only the reader explicitly opts into historical bounds ([inspection](../../src/verilog_copilot/live_inspection.py:119)). Nine actual old runs inspect complete; greater-than-US$25 synthetic records are rejected. |
| Webpage accounting and exhaustion | **Pass within tested HTTP/rendering scope.** Correct US$20 total, clamped remaining balance, project/session exhaustion, paid checkbox/button disabled, Mock unaffected. Backend refuses regardless of UI controls. |
| Preservation / offline reproducibility | **Pass.** Full with/without-host-Icarus matrices, unchanged old artifacts, ledger and refs. No SDK/network experiment or native browser claim. |

## 5. Findings

No Critical or Important implementation finding was established.

### M3-V1B-R1-N1 — Handoff mislabels real-worker regression evidence (Minor, documentation)

**Verified evidence classification issue:** [handoff line 9](M3_DEMO_V1B_BUDGET_HANDOFF_R1.md:9) says only fake providers/children were used, and [line 88](M3_DEMO_V1B_BUDGET_HANDOFF_R1.md:88) lists Docker as not executed. However, its full-suite JUnit records **28 real isolated-Icarus tests and five real live-verify-worker tests with zero skips**. Their unchanged integration source explicitly uses the real Docker backend and reviewed synthetic fixture bytes. This review independently executes those same 33 tests without skips. The handoff also reports a real `docker ps` check.

**Consequence:** the reader cannot accurately distinguish fake-provider/fake-child UI testing from fake-provider/**real-worker** integration, or know which installed runtime is needed to reproduce the zero-skip total. This does not invalidate the budget result and does not mean a paid API call occurred.

**Recommendation:** append a correction in the next handoff/status note, preserving the historical R1 file. Say: fake providers; fake-child webpage tests; real host Icarus and real isolated-worker fixture regressions; no paid API call and no image build/pull. Do not describe the entire full suite as fake-child-only.

**Acceptance:** subsequent evidence summaries distinguish provider, child, host simulator and isolated runtime. No application change is required. This is non-blocking for V1-C.

## 6. Prior issue tracking and limitations

| Previous issue | State | Evidence / next owner |
| --- | --- | --- |
| M3-V1A-R1-N1, observer-version/status-only promise | **Deferred / open** | No observer/input changes in V1-B. Address in V1-C by pinning semantics and port-list regressions. |
| M3-V1A-R1-N2, Browser Back / every-POST-redirect wording | **Deferred / open** | Navigation unchanged. Address wording and HTTP/native coverage in V1-D/E. |
| M3-HISTORY-R1-I1 and N1 | **Fixed; retained** | Reviewed History behavior unchanged outside budget rendering; all 271 demo tests pass. |
| Native History/result-link focus follow-up | **Deferred / open** | No native browser/keyboard walkthrough in this review. Consolidate with V1-D/E. |
| Software-closeout R1 runbook N1/N2 | **Deferred / open** | Budget table edits do not resolve the earlier mode-scope/refusal-evidence wording follow-ups. |

The full suite provides real-worker fixture evidence, not real model quality or a real generated repair trajectory. No new native-browser observation, real-ledger server session or exhausted-budget POST through a real webpage child was performed. The independent direct-service probe closes the specific enforcement question at the generation-only service boundary; it is not that browser/child experiment.

Existing costs/open/ambiguous reservations continue to count; US$20 is a local application budget, not an Anthropic account balance or cross-machine spending guarantee. Historical record validation grants no new spending or RTL execution authority. Custom circuits remain generation-only. FPGA and other full-M3 obligations remain separate.

## 7. Action items and next review

1. **Claude: V1-C next**, under its own claim after this review releases ownership. Implement the approved v2 input/prompt/task/observer/storage contract, including narrow validator predicates, strict manifest/hash binding, bounded partial-label inspection, unchanged v1 records/prompts, and no custom execution/repair path. Resolve V1-A-N1's compatibility wording; pin both observed ports and status.
2. Append the non-blocking evidence correction N1 above to the next handoff; preserve R1.
3. V1-D follows C: Describe/Mock/History, optional Advanced, separate progress/results, Back and readable names. Keep budget enforcement and History warning priority intact. V1-D/E handles the remaining navigation/native evidence and closeout wording.
4. Each implementation slice saves a unique handoff with exact changed files, executed results, limits and released ownership; Codex independently reviews. No paid call, board work or publication is authorized by this review.

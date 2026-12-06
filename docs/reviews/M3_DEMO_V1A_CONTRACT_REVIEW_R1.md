# M3 Demo v1 — V1-A Independent Contract Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-A documentation contract only  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES**  
**Handoff:** [V1-A handoff R1](M3_DEMO_V1A_CONTRACT_HANDOFF_R1.md)  
**Work order:** [demo v1 plan](../milestones/M3_DEMO_V1_PLAN.md) §6  
**Previous applicable review:** [History correction R2](M3_DEMO_HISTORY_REVIEW_R2.md)

## 1. Conclusion and scope

Claude delivered the requested contract and four JSON examples. No blocking contract defect was established. The versioned input, narrow task relaxation, generation-only boundary, persistent names, separate job view and current-versus-historical budget split are reasonable foundations for implementation. Two minor statements need clarification below.

This approves the **contract review scope**, not completed UI functionality or all of M3. Application defaults still use US$25. Describe/Mock/History consolidation, Name + Description input, model-selected ports and the US$20 operational cap are not implemented by this handoff. New v2 input is deliberately rejected by the existing implementation. Technical recommendations do not constitute team or faculty adoption of the twelve proposals.

**Next bounded task:** Claude may implement V1-B (budget split), then hand it off for independent review. V1-C is the versioned input/prompt/parser/storage work. B and C may be planned independently, but their overlapping exact files, including `live_models.py`/`live_service.py`, must have one editor at a time. V1-D navigation follows both; V1-E is acceptance/documentation. No paid call is authorized by this review.

## 2. Inspected changes and preservation

Compared against the independently saved pre-Claude inventory at `/private/tmp/capstone-demo-v1-plan-p3vkksmt/after.json`, not merely the Git diff: this checkout contains earlier uncommitted work.

- Added: `docs/contracts/demo_v1/README.md`, its four JSON examples, and the V1-A handoff.
- Modified: the dated proposal note in `docs/DECISIONS.md`, coordination/status text in `docs/ROADMAP.md`, and the review index.
- All 39 baseline `src/` files, 63 baseline `tests/` files and seven baseline `demo/` files retain their hashes. No previous report was changed.
- Demo app SHA-256 remains `9be9961a65d02529486e995395d1db0dbba849a1bd17615d927617884e077f1e`.
- HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. Reviewer edits are confined to this new report, its index and required roadmap coordination/current-next-work text.

Read the shared project contract, work order, latest History review, handoff, new contract/examples and relevant task validation, RTL parser, live storage/inspection and spend-policy callers. In particular, the existing candidate persists an interface **status**, rather than an entire `InterfaceCheck`; the new contract correctly accounts for that shape.

## 3. Independently executed checks

Existing virtual environment; no dependencies installed. API key removed, fake providers/children and reviewed fixture RTL only. No paid request, image build/pull, ledger reset, run deletion, FPGA action, commit, push or tag change.

Scratch evidence:

```sh
S=/private/tmp/capstone-demo-v1a-review-rg924_zb
```

### Regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/pytest-loopback-tmp" --junitxml="$S/tests-loopback.xml" \
tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py \
tests/integration/test_demo_mock_icarus.py tests/unit/test_custom_spec.py \
> "$S/tests-loopback.log" 2>&1
```

**419 passed, 0 skipped, exit 0, 142.89 seconds:** 252 demo unit tests, six server-exit tests, two real-Icarus mock integration tests and 159 custom-v1 tests. This independently reproduces the existing 260-test demo suite and verifies legacy custom input. It does not test a production v2 implementation, which does not yet exist.

The initial same-suite invocation under the restricted sandbox returned **192 passed, 213 failed and 14 errors**, including `PermissionError: [Errno 1] Operation not permitted` at `socket.bind`. Logs are retained as `tests.log`/`tests.xml`. The complete rerun above, with permission for localhost sockets, passed. These initial failures are not evidence of a newly introduced application defect.

### Independent contract checks

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_contract.py"
```

**43 assertions passed, exit 0.** Reviewer-written scratch checks independently verify strict JSON/duplicate-key handling for the four examples; all four file hashes; canonical spec bytes and exact nine-key shape; full model-selected manifest/spec/public-task binding; the 11 module-name vectors; the maximum 32-port collision suffix and identifier edge cases, including non-ASCII input; relative contract link targets; declared example compatibility with existing v1 validation; and current deliberate rejection of an empty-port task. One small model-level counterexample demonstrates N1 below. These checks do not substitute for future v2 validator, form-boundary or browser tests.

Independently reproduced hashes:

| Example | SHA-256 |
| --- | --- |
| Model-selected spec | `3183b7fc04e14a6592ebbc523162c6110dea9f375b3be94afc1e4b388c9e0218` |
| Declared spec | `cddd5c6a46c37481d298e9334ef1cf6d926115f6321ff3f2909a458279264eef` |
| Manifest task source | `40a4072ac23a02b3d4fbe05f455b10b1709857390196203ca4dac7851e3c20aa` |
| Public task | `8ac19acaa79d92223d50cdb88d4ce97133b89f22c3236f1968860a41213949cd` |

Claude reports 49 checks from its own validator. That is an attributed handoff result; the independent result above is 43 assertions from a separate script, plus the 419 existing tests. No full-suite, no-Icarus matrix, native browser walkthrough, Docker qualification or real API experiment was run in this review. Final documentation/preservation checks passed: review file/line links resolve, scoped `git diff --check` is clean, Git refs and all 362 root run evidence files are unchanged, and reviewer changes are limited to this report, the index and roadmap.

## 4. Findings

No Critical or Important finding was established in this documentation-only slice.

### M3-V1A-R1-N1 — Future parser compatibility guarantee is stronger than the binding (Minor)

**Verified text/logic finding:** [contract §5.4](../contracts/demo_v1/README.md:242), particularly lines 243–245, requires equality of the re-derived **status**, then says a future parser result change necessarily makes old runs inconsistent. That implication is incomplete. Two parsers can both return `OK` while deriving different port lists. The current stored `Candidate.interface` is only an enum ([models.py](../../src/verilog_copilot/models.py:929)); no persisted observer version or observed ports are compared. The scratch counterexample constructs two `InterfaceCheck` values with `OK` and different output names: status equality holds.

**Consequence:** without an explicit compatibility rule, a later parser could silently change displayed ports on a saved run while inspection still passes. No current v2 runtime defect or execution bypass is demonstrated: the observer is not implemented, and the contract already requires a separate compatibility decision for future parser changes.

**Recommendation:** clarify the promise during V1-C. Pin `u2` model-selected interpretation to `observe-1`, document how that mapping is enforced, and preserve its semantics or explicitly refuse affected historical records when a new parser is introduced. Add a pinned candidate-to-port-list regression. A new per-run artifact is not required just to solve this wording issue. Do not claim status comparison alone detects all parser changes.

**Acceptance:** the contract describes the actual guarantee; V1-C tests pin observed ports as well as status. Any later parser change receives its own historical-read policy and review.

### M3-V1A-R1-N2 — Browser history guarantee needs narrower wording and native evidence (Minor)

**Verified documentation inconsistency:** [contract line 368](../contracts/demo_v1/README.md:368) says every POST redirects and Browser Back/refresh behave like the explicit Back link. But §8.2/§8.3 deliberately returns **422 HTML** for Describe field errors. Also, a browser may restore a history entry rather than issue the same fresh GET as the explicit link. Actual behavior of the proposed navigation is untested.

**Consequence:** implementers could mistake successful-submit PRG coverage for proof of browser-history, fresh-consent and no-repeat behavior across invalid forms, cancelled jobs or replaced job IDs.

**Recommendation:** scope the redirect statement to accepted starts/cancellation; describe the explicit Back link separately from browser controls. Retain the 422 form behavior. In V1-D/V1-E, test refresh and Browser Back after success, validation error and cancellation; prove no additional child/API request starts, and check consent/nonces. Do not remove nonce or server checks to make navigation convenient.

**Acceptance:** corrected wording and relevant HTTP tests, plus native browser observations recorded as executed or still pending. This is not an established paid-call replay vulnerability.

## 5. Technical proposal dispositions

These are reviewer recommendations; `DECISIONS.md` still records proposals pending appropriate adoption.

| Proposal | Recommendation | Reason / condition |
| --- | --- | --- |
| P1 label in input/hash, outside prompt | Accept | Human name is persisted without another prompt-text channel. Label changes intentionally change spec identity. |
| P2 deterministic `derive-1` names | Accept | Reproduced vectors and collision bound; retain keyword/prefix/port-collision checks. |
| P3 clock/reset require declared ports | Accept | Avoids a partial-interface contract; explain the dependency inside Advanced. Timing can remain in Description. |
| P4 narrow `u2` empty-port task predicate | Accept | Avoids changing every existing task hash. Test all predicate negatives and refusal in registry/repair paths; structural acceptance is not execution authority. |
| P5 derive observed ports from candidate bytes | Accept with clarification | Appropriate without another stored artifact; address N1 and freeze parser semantics/version mapping. |
| P6 validated spec embedded in manifest | Accept | Supplies label/origin even before completion. Implement bounded partial-metadata inspection; never display a raw unvalidated manifest label. Pin maximum artifact accounting in V1-C. |
| P7 inspected History names/fallbacks | Accept | Bounded reads, escaped names and time/outcome distinguish repeats; IDs stay in technical details. |
| P8 ephemeral read-only job detail route | Accept | Fits the current one-job manager, with explicit expiry/404 and warning priority. No new job database. Address N2 in navigation tests. |
| P9 current US$20 / historical US$25 split | Accept | Preserves evidence and commitments while preventing a historical reader policy from authorizing new spending. Keep US$5/session and US$1 reservation. |
| P10 fixed verified-example POST kind | Accept | Select only the server-owned registry task. Reject edited non-empty Describe fields; never use submitted text to select checker authority. |
| P11 no draft retention / optional saved-run prefill | Accept core; defer optional prefill | Required Back remains simple and clears consent. Ship prefill later only if separately assigned/tested. |
| P12 declared-v2 prompt text matches v1 | Accept | Minimal semantic change with a distinct prompt version; pin text/fingerprint compatibility. |

Answers to the handoff's five questions: use the narrow task predicate; require ports for Advanced clock/reset; re-derivation is sufficient for the initial frozen observer with N1's qualification; the embedded record is reasonable subject to bounds and validated partial reads; the 303 job rule is appropriate with N2's browser qualification.

## 6. Earlier issues and remaining limits

| Earlier item | Status in this review | Evidence / disposition |
| --- | --- | --- |
| M3-HISTORY-R1-I1, incomplete-evidence warning | **Fixed; retained** | Independently approved in History R2; app hash unchanged and 260 demo tests pass here. |
| M3-HISTORY-R1-N1, success notice prominence | **Fixed; retained** | Same approved app hash; no application changes in V1-A. |
| Native History/result-link focus follow-up | **Deferred / open** | Not rerun. Consolidate with the new V1-D/V1-E native navigation check; do not claim completion. |
| Software-closeout R1 runbook N1/N2 | **Deferred / open** | Previously recorded mode-scope/refusal-attribution wording follow-ups remain for V1-E. This handoff does not fix them. |

No custom HDL compilation, simulation, repair, synthesis or FPGA work is authorized. The fixed verified adder example retains its separate approved isolation requirements. One API generation means one inference, not a promise that the preliminary token-count request sends no prompt. New budget accounting must include all existing charges/open/ambiguous reservations and must not reset the ledger or imply an Anthropic account balance/cross-machine guarantee.

Prior real fixed-adder success is separate historical evidence; this review made no live call and establishes no real custom-generation or live-repair result. Full M3/hardware approval is not conferred by this contract review.

## 7. Next handoff acceptance

1. V1-B: current policy defaults US$20; US$19 committed can reserve US$1, US$19.000001 cannot; session/open/ambiguous/over-cap cases tested. Old US$25 configurations cannot start/reserve a new run or construct a provider; old results remain readable. Ledger bytes unchanged by reads.
2. V1-C: exact vectors, strict version/key/origin validation and maximum input/body/artifact bounds; unchanged v1 hashes/prompts; narrow task-relaxation negatives; deterministic observer ports/status/subset; malformed candidates rejected; no custom execution/repair path. Include validated partial-record History extraction and N1 clarification.
3. V1-D/V1-E: exactly Describe/Mock/History, optional Advanced, honest generation-only results, separate job/result views, Back, readable names and explicit warning/expiry cases. Address N2; record keyboard/mobile/clipboard/download/browser observations without inferring native results from HTTP tests.
4. Each slice claims exact files, preserves historical records/ledger/fixtures, runs appropriate checks, saves a unique handoff, releases ownership and receives independent review. No API spend or publication merely to validate these changes.

# M3 Live Demo L1 Independent Correction Review R3

**Date:** November 23, 2026  
**Milestone / slice:** M3 live-demo extension, L1 contracts and gate design  
**Round:** R3  
**Reviewer:** Codex  
**Verdict:** **APPROVED — L1 pure contracts only.**

Independently reviewed [Claude's handoff R3](M3L1_CONTRACTS_HANDOFF_R3.md) against [review R2](M3L1_CONTRACTS_REVIEW_R2.md) and the [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md). **M3L1-R2-I1 is fixed**, earlier I1–I5 closures are retained, and no blocking L1 finding remains. Approval is limited to pure configuration/record validation; it does not establish a working live API, qualified isolation, webpage or physical FPGA demonstration.

## 1. Inspected change and preservation

The application diff against the hash-verified R2 source changes **only `_process_shape_problems`**, at `src/verilog_copilot/live_models.py:867`–888:

- An ordinary exit code must be a nonnegative integer or absent.
- A signal must be a positive integer or absent; exit code and signal cannot both be present.
- A supplied spawn error must be nonempty UTF-8 text. An empty string cannot bypass the missing-completion check.

These rules match the existing runner's normalized representation (`tools/process.py:248`–249). They reject malformed evidence before `process_stage_status` can classify it as a normal compiler failure. There is no runner, origin-policy, SDK or execution-gate change.

`tests/unit/test_live_models.py:941` adds six negative parameterized cases checked through standalone validation, host authority and live repairability. The valid compiler error is separately confirmed repairable with complete test host context; five further controls preserve pass, canonical compile/simulation timeouts, spawn failure and signal-killed infrastructure outcomes. An earlier signal/status test is placed into canonical form so it still tests the intended status contradiction.

I reconstructed the old test-file prefix plus the single disclosed case change and matched its exact R2 SHA-256. Thus no other earlier test was removed or rewritten. The example builder and all twelve JSON example files are byte-identical to R2. Claude disclosed an unnecessary writer invocation; no content change resulted, and the golden tests pass.

The only other submitted changes are a contract README sentence, the new handoff, index and roadmap entries. Previously approved source/tests/fixtures, DECISIONS, plans, historical reviews and personal project instruction files are preserved. The new source/test hashes match the handoff: `7db2c69e…` and `e6ac7f0d…`.

## 2. Independently executed verification

Existing local `.venv`, macOS and Icarus environment. Scratch evidence: `/private/tmp/capstone-m3l1-r3-review.folx0pai/`. No dependency installation, live API call or execution of model-produced RTL occurred.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-r3-review.folx0pai/full --junitxml /private/tmp/capstone-m3l1-r3-review.folx0pai/full.xml` | **1681 passed**, 88.42 s. Required process-table access was authorized for the existing simulator signal-cleanup tests. Saved `full.log` and XML. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-r3-review.folx0pai/no-icarus --junitxml /private/tmp/capstone-m3l1-r3-review.folx0pai/no-icarus.xml` | **1590 passed, 91 skipped**, 31.91 s. All skips explicitly identify unavailable `iverilog` and/or `vvp`. Saved `no-icarus.log` and XML. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/test_review_probes_adapted.py /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/test_extra_boundaries.py --basetemp /private/tmp/capstone-m3l1-r3-review.folx0pai/probes --junitxml /private/tmp/capstone-m3l1-r3-review.folx0pai/probes.xml` | **28 passed**, 0.09 s. Executed the final R2 reviewer files without further adaptations. |

Independent JUnit parsing confirms **all 246 L1 tests pass in each full run**. These are subsets of those executions, not separately repeated focused runs. The total increase from R2 is twelve tests, matching the disclosed additions. The pre-L1 suite remains unchanged.

### Regression sensitivity against the exact reviewed R2 source

I verified Claude's saved `live_models.R2.py` against the reviewer's R2 hash `12225fdf450bec3f2dfddd04dfc8a08e6eab85e7ff927a6413bd4c685b58df24`, then copied current source/tests/contracts to scratch and replaced only that copied module with the saved R2 version. No workspace application file was changed.

Executed from `/private/tmp/capstone-m3l1-r3-review.folx0pai/r2-sensitivity-copy`:

```bash
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=/private/tmp/capstone-m3l1-r3-review.folx0pai/r2-sensitivity-copy/src \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/unit/test_live_models.py -k r2_i1 \
  --basetemp /private/tmp/capstone-m3l1-r3-review.folx0pai/old-source-tests \
  --junitxml /private/tmp/capstone-m3l1-r3-review.folx0pai/old-source-tests.xml
```

Result: **2 failed, 10 passed, 234 deselected**, 0.21 s. The failures are exactly `empty-spawn-error` and `negative-exit-no-signal`. This independently establishes that the permanent regressions distinguish the reported defects from the correction, with controls passing on both versions. The other four malformed-record cases were already rejected by R2 and remain useful guards.

## 3. Issue disposition and acceptance

| Issue / acceptance requirement | Status and evidence |
| --- | --- |
| **M3L1-R2-I1**, invalid compiler completion facts | **Fixed.** Both reported records are rejected through record validation/authority and are no longer repairable; old-source sensitivity fails exactly those two cases. |
| **M3L1-R1-I1**, process/checker truth | **Fixed for the reported scope**, including its R2 residual. Process, trusted checker count/marker and legitimate unknown-outcome controls pass. |
| **M3L1-R1-I2**, profile/receipt/log binding | **Fixed; retained.** Binding code is unchanged from R2, all relevant probes/regressions pass, and the corrected examples remain unchanged. |
| **M3L1-R1-I3**, nested type/UTF-8 validation | **Fixed for reported cases; retained.** Original malformed-record probes and valid Unicode controls pass. No exhaustive fuzzing claim. |
| **M3L1-R1-I4**, initial preflight/zero inference | **Fixed; retained.** Initial/later token-budget/count-failure/deadline cases and zero-call accounting regressions pass. |
| **M3L1-R1-I5**, repeat/identity invariants | **Fixed; retained.** False repeats, duplicate IDs and repeated verification are rejected; immediate-repeat/cycle controls pass. |
| R2 acceptance: all 28 reviewer probes pass | **Met**, independently executed without modifying the probe files. |
| R2 acceptance: meaningful permanent regressions | **Met**, with the two expected failures on exact R2 source. |
| R2 acceptance: full suites, preserved offline code and new handoff | **Met**, with results above and released implementation ownership. |

No new L1 defect was identified. The R2 report's explicit correction of two R1 probe field-name errors remains part of the review history; this review uses the corrected, disclosed probes and does not restore the earlier erroneous evidence attribution.

## 4. Scope limits and decisions still pending

- **Technical approval is not team adoption.** LD-P7–LD-P12 and their amendments remain proposals until actual adoption is recorded. Update their current review pointers under a separate documentation claim; do not invent adoption authority.
- **Q02 remains open:** actual Messages API access, quota, data-use policy and spending confirmation are required before paid calls. This review authorizes no spending and validates no SDK request against a live endpoint.
- **Q05 remains open:** no actual execution profile is qualified or policy adopted. Both default execution registries remain empty. L1 records are not proof of real filesystem/network/resource enforcement, and model-generated RTL remains blocked by the existing paths.
- L2 must verify request mapping and optional SDK behavior; L3 must qualify actual execution/resource controls and host-issued evidence; L4 must implement file/hash inspection, reader-family refusal and shared controller integration. Those are planned work, not L1 omissions requiring implementation here.
- **M3-R1-G1 / physical FPGA AC13–AC14 remains unresolved.** The offline software approval and this L1 approval do not complete full M3. Prior minor M3C-R1-N2 and other recorded offline limitations remain deferred/unchanged.

All isolated verification examples/tests are labeled synthetic; test qualification arguments are not adoption evidence. Linux, clean installation, live generation/repair, actual isolation, webpage behavior and hardware were not tested here. UI UX Pro Max remains assigned to L5.

## 5. Next bounded implementation

**Claude Code may proceed to L2 — the Anthropic adapter and generate-only path**, under an exact-file claim and the live-demo plan. Keep tests offline with fake transport by default, preserve origin and fingerprints, normalize bounded failures, explicitly disable retries and retain generation-only as unverified. A paid smoke test waits for Q02 confirmation.

L3 qualification may be separately assigned with disjoint ownership; it does not permit model-produced RTL execution before the Q05 policy is adopted and independently validated. No L4/L5 implementation is started by this review.

This review is documentation-only: this report, the history index and required roadmap status/ownership entry. No application/test/example edits, installation, commit, tag change or push. Next reviews must track these verified closures and independently verify the corresponding L2/L3 evidence; L1 approval alone is not an end-to-end online demo.

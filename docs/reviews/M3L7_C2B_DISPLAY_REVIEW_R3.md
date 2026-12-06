# M3 Live Demo L7 — C2b Provider-Failure Sentence Review R3

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2b, correction of provider-failure source wording  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested offline software scope**  
**Handoff:** [correction handoff R3](M3L7_C2B_DISPLAY_HANDOFF_R3.md)  
**Previous review:** [review R2](M3L7_C2B_DISPLAY_REVIEW_R2.md)  
**Contract:** [custom_spec_v1](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

**M3L7-C2B-R2-N1 is independently verified fixed.** The provider-failure sentence now says: “The generation attempt for this described circuit produced no usable reply.” It correctly avoids claiming dispatch, delivery or a returned reply. Both before-dispatch and dispatched/error cases retain the correct stored outcome, source badge and NO USABLE CANDIDATE presentation, without a functional verdict.

No new Critical, Important or Minor code finding was established in this correction. The earlier **M3L7-C2A-R2-N1 native-browser walkthrough remains unresolved / partly verified previously**, a non-blocking validation follow-up. This review approves this bounded correction, not completion of actual custom-model evidence, actual live repair, FPGA acceptance or full M3.

## 2. Inspected changes and preservation

Read the handoff and prior review, project contract and ownership/status records. Claude released editing ownership. Compared the current files against the prior review's saved SHA-256 inventory, rather than treating the entire dirty checkout as new work.

Since R2, exactly four previously present files changed: `demo/app.py`, `tests/unit/test_demo_app.py`, review index and roadmap. The only added file was the R3 handoff; no file was removed. The app diff is **one source-text replacement plus one comment**, at [app.py:156](../../demo/app.py#L156). The tests append three cases beginning at [test_demo_app.py:1641](../../tests/unit/test_demo_app.py#L1641); all earlier test bytes remain an exact prefix. The old app/test copies were independently hash-verified against the R2 inventory before use as controls.

Current application/test hashes:

| File | SHA-256 |
| --- | --- |
| `demo/app.py` | `193fbb3e94877eb046c2862ba6d8299f94509c7d315ada1333dc30fa443bd093` |
| `tests/unit/test_demo_app.py` | `52aaf099a8effda01b8222f76617f479546f9bacdd84b0d210717a25005cf72b` |

No change to source-selection logic, views, schema, evidence inspection, job orchestration, spending policy, execution gate, trusted fixtures, provider/service behavior or contracts. This is an appropriately small correction; no new architecture or transport-state inference is necessary.

## 3. Independently executed tests

Existing local environment; no dependency installation. Real API key removed; provider HTTP mocked, with fake test credentials only. Local HTTP tests ran with required localhost permissions. Scratch evidence directory:

```sh
S=/private/tmp/capstone-c2b-r3-review-bsvewm5q
```

### Related permanent regressions

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/related-tmp" --junitxml="$S/related.xml" \
tests/unit/test_demo_app.py \
-k 'described_neutrally or claim_no_delivery or never_claims_a_reply'
```

**15 passed, 223 deselected, no skips, 11.45 s.** These comprise the three appended cases and the previous 12-row source-sentence matrix.

### Unchanged independent reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
/private/tmp/capstone-c2b-review-5xgfdkcb/test_review_probes.py \
/private/tmp/capstone-c2b-r2-review-3azh92im/test_dispatch_probes.py
```

**10 passed, no skips, 8.17 s.** Both formerly failing dispatch probes now pass, including the actual Anthropic adapter over mocked HTTP with its fake environment cleared after token counting. It records a generation invocation but **SDK dispatch count zero**, complete inspected evidence and zero ledger settlement; the page no longer claims dispatch. The original eight probes also pass, retaining no-inference wording, rejection context, integrity/download refusal and HTML escaping behavior.

### Regression sensitivity on the actual previous app

Copied current `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts` into `$S/control`, then replaced **only the scratch** `demo/app.py` with the hash-verified R2-reviewed file. From `$S/control`:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest \
-p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/control-tmp" --junitxml="$S/control.xml" \
tests/unit/test_demo_app.py \
-k 'described_neutrally or claim_no_delivery or never_claims_a_reply'
```

**3 expected failures, 12 passed, 223 deselected, no skips, 10.17 s.** Both real-adapter/mocked-HTTP cases reach the rendered page and fail on the old sentence; the semantic constant check also fails. The 12 pre-existing cases still pass. These are behavioral failures, not missing-symbol or harness failures. The new tests therefore exercise the intended fix.

### Full-suite claim and unexecuted checks

Claude reports **2774 passed, no skips** for the current full suite in the handoff. That count was **not independently rerun in this review**. The last independently executed full suite is **2771 passed, no skips** on R2, documented in the linked previous review. For the one-sentence/comment diff with appended tests, this round independently reran the relevant regressions and all earlier reviewer probes instead of repeating unrelated tool integrations.

No native-browser session, actual API call, actual model output, new generated-RTL execution, Docker worker test, FPGA check or SDK-hidden/no-Icarus suite was run this round. Mocked SDK dispatch is not evidence of a real external request. No full-suite worker-cleanup claim is independently renewed here.

## 4. Finding status and limitations

| Issue / obligation | Severity | Status and evidence |
| --- | --- | --- |
| **M3L7-C2B-R2-N1**, provider failure described as sent before dispatch | Minor | **Fixed.** Neutral text at app.py:157; both original dispatch probes and the new before/after-dispatch cases pass. Actual R2 app reproduces the wording failures. No additional fix needed. |
| **M3L7-C2B-R1-N1**, invented model output on zero inference | Minor | **Fixed; closure retained.** All eight original probes pass, as does the unchanged 12-row matrix. |
| **M3L7-C2A-R2-N1**, native browser walkthrough | Non-blocking validation follow-up | **Unresolved / partly verified previously.** This round did not attempt native-browser testing. Prior keyboard/over-limit evidence remains prior evidence; full mixed-Unicode paste/submit and generated/rejected interaction are not established by HTTP assertions. |
| C2a original I1 malformed transport / I2 legal Unicode input | Important, previously fixed | **Fixed; closure retained by unchanged source and previous review evidence.** Not independently rerun in full this round; this sentence correction does not touch their implementation. |
| Actual custom C3 inference, actual live repair and FPGA/full M3 | Separate acceptance obligations | **Not established here.** Paid custom inference needs its separately budgeted assignment. Custom mode remains generation-only with no functional pass/fail or execution permission. |

The permanent tests verify stored `sdk_calls`, outcome, settlement, inspected view and rendered page using the real adapter over mocked transport. This is stronger than merely comparing a renamed constant. Their dispatched HTTP-529 case also ensures the neutral wording remains valid when a request was attempted through the SDK. This does not independently prove real provider delivery or production reliability.

## 5. Remaining action items and next acceptance

1. **Finish the open C2A-R2-N1 native-browser walkthrough**, using fake children and no API key: full legal mixed-Unicode paste and submit; over-limit feedback; generated and rejected result display; keyboard/focus behavior; and code/summary downloads. Save evidence and distinguish native interaction from HTTP or mocked-provider checks. Claim exact files if any correction is needed.
2. Retain the current source wording and reviewed generation-only boundary. No further application correction is required by this review. Reopen a finding only with a concrete reproduction; avoid expanding schema or transport inference for a presentation sentence.
3. Track actual custom-model evidence, actual repair, final demo closeout and physical-board evidence separately. This approval does not authorize spending, change team decisions or satisfy full M3/hardware acceptance.

For the next browser re-review, demonstrate the interactions above, preserve the now-passing 25 focused/probe cases, and explicitly mark C2A-R2-N1 fixed or still unresolved with evidence. Historical reports and their scoped verdicts remain unchanged.

**Review-only edits:** this new report, review index and required roadmap status/ownership entries. No application/test edits, installations, paid requests, image build/pull, FPGA work, commit, tag or push. Git refs, original run evidence and pre-existing historical reports are preserved.

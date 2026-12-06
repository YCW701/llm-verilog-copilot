# M3 Live Demo L7 — C2b Source-Sentence Correction Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C2b correction of the custom source sentence  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — tested offline software scope**  
**Handoff:** [M3L7_C2B_DISPLAY_HANDOFF_R2.md](M3L7_C2B_DISPLAY_HANDOFF_R2.md)  
**Previous review:** [M3L7_C2B_DISPLAY_REVIEW_R1.md](M3L7_C2B_DISPLAY_REVIEW_R1.md)  
**Contract:** [custom_spec_v1](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

**M3L7-C2B-R1-N1 is verified fixed for its original zero-inference/output claim.** All eight unchanged original reviewer probes now pass. A run that did not invoke inference no longer claims model output; generated/rejected pages and exports retain their reviewed behavior.

No new Critical or Important code issue was established. One related **new Minor wording issue, M3L7-C2B-R2-N1**, remains: the provider-failure sentence says a generation request “was sent” even when the adapter's recorded SDK dispatch count is zero. The underlying evidence, settlement and outcome remain correct. Prefer a neutral generation-attempt sentence instead of introducing another transport-state inference into the UI.

The prior **M3L7-C2A-R2-N1 native-browser follow-up remains unresolved/partly verified** as described in R1; it was not rerun for this narrow copy change. Approval does not close browser rehearsal, actual custom API/model evidence, actual live repair, physical FPGA/full M3 or team policy adoption. No paid call is authorized.

## 2. Source and preservation

Read the correction handoff, previous review/acceptance criteria and current ownership records. Shared project rules/specification/architecture/decisions and custom contract remain unchanged from the last independent inventory. Implementation ownership is released; reviewer edits are restricted to review documentation/index/required roadmap entries.

Compared against the R1 reviewer's saved inventory. Changed only `demo/app.py`, appended `tests/unit/test_demo_app.py`, index/roadmap and the new R2 handoff; no removed file. Independently SHA-256 verified the supplied old app/test copies against that inventory and compared actual diffs. All prior test bytes are preserved as an exact prefix.

The app change has exactly the three described hunks: source text constants, `custom_source_sentence`, and use of the returned sentence in the custom result. Badge/headline, form transport, field clearing, job control, views, summaries, downloads, CSS/JS, README, CLI, service, inspector, models and trusted fixtures/gates are unchanged. This is a suitably bounded correction.

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; historical reports, original run files and Git refs are preserved. No application/test edit, installation, image build/pull, paid/API request, FPGA work or Git publication by the review.

## 3. Independently executed validation

Scratch `S=/private/tmp/capstone-c2b-r2-review-3azh92im`. Existing environment, API key removed and bytecode/cache writes disabled. Existing localhost/process-table/Docker integrations ran with their required permissions. All provider HTTP is mocked; no actual API/model output or new model RTL execution.

### Focused demo plus all original reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_demo_app.py \
/private/tmp/capstone-c2b-review-5xgfdkcb/test_review_probes.py
```

**243 passed, no skips, 124.06 s**: 235 demo cases plus all eight original reviewer probes, including the two previously failing zero-inference cases.

### Full offline regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2771 passed, no failures/errors/skips, 320.35 s**, independently reproducing the handoff count (2759 plus 12 new).

Existing reviewed tool/worker integrations use fixture RTL and mocked providers. No SDK-hidden/no-host-Icarus repeat, actual custom API request, actual repair or FPGA test was run for this copy change. The prior R1 two-case HTTP → actual CLI/fake provider → page/download evidence is retained as prior evidence, not misreported as a new run here.

### Independent behavioral sensitivity

Made a scratch copy of current `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts` under `$S/control`. Replaced only the scratch `custom_source_sentence` body to return `CUSTOM_SOURCE_SENT["reply"]` unconditionally, retaining new constants and the helper interface. This avoids structural missing-symbol failures.

From the scratch working directory:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest \
-p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/control-tmp" --junitxml="$S/control.xml" \
tests/unit/test_demo_app.py \
-k test_the_custom_source_sentence_never_claims_a_reply_that_was_not_made
```

**6 expected behavioral failures / 6 passes / 223 deselected, 8.82 s.** Exactly the three provider-error and three not-invoked rows fail, while the six reply rows pass. This independently reproduces the handoff's behavioral control; old-source missing-constant failures were not used as defect sensitivity. All 12 tests pass on the actual current source in the focused/full suites.

### Additional pre-dispatch probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/dispatch-tmp" --junitxml="$S/dispatch.xml" \
"$S/test_dispatch_probes.py"
```

**2 failed, no skips, 3.49 s**, both reproducing new Minor R2-N1 below. One uses the existing service suite's reviewed `sdk_calls=0` pre-send failure pattern. The other uses the **actual Anthropic adapter and SDK against mocked HTTP**, with a copied fake environment mapping cleared after a successful mocked token count, before generation. Actual key and network are not used. The adapter records generation `sdk_calls=0`; the service produces complete provider-error evidence and settles at zero. The page nevertheless claims generation was sent.

All product assertions reached the targeted source sentence; no reviewer harness correction was needed for these probes. Logs/XML are `focused.*`, `full.*`, `control.*`, `dispatch.*`, with source diffs and old-file snapshots in `$S`.

After the full suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**: no labelled workers remain.

## 4. Findings and prior issue tracking

### M3L7-C2B-R2-N1 — Minor: attempted generation is described as sent

**Status:** verified, unresolved; non-blocking wording issue.  
**References:** [app.py:154](../../demo/app.py#L154), `CUSTOM_SOURCE_SENT["no_reply"]`; [app.py:700](../../demo/app.py#L700), `custom_source_sentence`. The existing pre-send case is already documented in [test_live_service.py:484](../../tests/unit/test_live_service.py#L484).

**Reproduction facts, independently checked for both probes:**

- A custom run is complete and records `provider_failure`, `inference_calls == 1` (logical provider invocation), no usable reply and no candidate.
- Its generation call record has **`sdk_calls == 0`**: failure happened before SDK dispatch. The actual-adapter probe records missing credentials after the successful mocked count operation.
- The ledger correctly settles at **zero**; the inspector accepts the consistent evidence.
- The page says **“A generation request was sent to the Claude Messages API …; it returned no usable reply.”**

**Cause:** the outcome matrix distinguishes provider-stage failure from an attempt not invoked; it does **not** prove that the adapter dispatched a generation request. The new display helper infers sending from `provider_failure` alone. Real adapter records explicitly permit failures before dispatch. A token-count operation is not a generation request.

**Consequence:** the sentence can overstate external transmission, though all budget/call evidence and the NO USABLE CANDIDATE result remain correct. This does not cause another request, charge the user, enable execution or create a functional verdict. It remains a Minor presentation issue.

**Concrete recommendation:** make the provider-failure text neutral, for example **“The generation attempt produced no usable reply.”** Keep the not-invoked and reply wording. This covers pre-dispatch, connection and returned-error cases without asserting delivery. No new stored field, schema, call-history reader or architecture is needed just to repair this sentence. Add a zero-SDK-dispatch page regression, preferably retaining the real-adapter/mocked-HTTP control.

The new permanent 12-row tests verify the selected constant and absence of an invented reply, but their provider-error fake records do not exercise the no-dispatch distinction. The sentence constants therefore need semantic checks beyond selecting the expected row.

| Prior issue / obligation | Status | Evidence |
| --- | --- | --- |
| **M3L7-C2B-R1-N1**, false model-output claim on zero-inference runs | **Fixed** | Both original failing probes now pass, along with all six prior controls and the new 12-row suite. The new dispatch claim is separately tracked as R2-N1 rather than pretending the original reproduction remains unfixed. |
| **M3L7-C2A-R2-N1**, native browser walkthrough | **Unresolved / partly verified previously** | R1's native keyboard/over-limit evidence and its incomplete mixed-paste attempt remain the latest native results. No browser work was repeated for this copy-only correction. |
| C2a percent/Unicode corrections; C1b/C1c safety | **Fixed; closure retained** | Relevant source/tests unchanged; full regression passes. |
| C2b result/code/recorded/download behavior | **Retained** | Views/downloads/source-boundary code unchanged; current full/demo suites and original reviewer probes pass. |
| Actual custom paid C3, actual live repair, FPGA/full M3 | **Separate / not established here** | No real model or physical result produced. Paid work still requires its own budgeted assignment. |

No Critical or Important finding or application-code correction request beyond the Minor sentence above was established. Pending native validation is a verification follow-up, not a fabricated browser pass or a proven product failure.

## 5. Next bounded action and acceptance

1. Correct the provider-failure sentence neutrally under the exact-file ownership rules, and append a no-dispatch display regression. Preserve all current outcome/headline/badge and evidence semantics. The two new dispatch probes should pass, and the original eight probes and generated/rejected controls must remain passing.
2. Finish the already open fake-child native browser walkthrough when usable tooling is available: full legal mixed-Unicode paste/submit, safe over-limit feedback, final generated/rejected display and interaction. Distinguish it from HTTP checks and implementer headless screenshots. No real key or API spending is needed for this.
3. Save a unique handoff and release ownership. Codex should verify the bounded correction before closing its issue. Do not implement later milestones, weaken gates, change budgets or infer team/faculty approval from this review. Optional actual custom C3 needs explicit authorization; full M3 still needs its remaining live/hardware evidence.

**Review-only files:** this report, `docs/reviews/README.md`, and required `docs/ROADMAP.md` status/ownership entries. No application/test edit or Git publication.

# M3 Live Demo L7 — Slice C2b Correction 2 (Provider-Failure Sentence) Handoff R3

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L7_C2B_DISPLAY_REVIEW_R2.md](M3L7_C2B_DISPLAY_REVIEW_R2.md), finding **M3L7-C2B-R2-N1** (Minor), and §5 items 1 and 3. Item 2, the native browser follow-up **M3L7-C2A-R2-N1**, is still open (§4).
**Earlier handoffs (unchanged):** [R1](M3L7_C2B_DISPLAY_HANDOFF_R1.md), [R2](M3L7_C2B_DISPLAY_HANDOFF_R2.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline only: fake providers, plus the real adapter over a mocked transport. It awaits independent Codex verification and is not an approval.

## 1. The fix (`demo/app.py`, one text)

The provider-failure sentence (`CUSTOM_SOURCE_SENT["no_reply"]`, [app.py:156](../../demo/app.py#L156)) changed:

| | Text |
| --- | --- |
| Before | "A generation request was sent to the Claude Messages API for this described circuit; it returned no usable reply" |
| After | "**The generation attempt for this described circuit produced no usable reply**" |

The new text does not claim the request was dispatched or delivered, or that a reply came back. It is true whether the failure happened before the SDK was called (`sdk_calls == 0`), at the connection, or as a returned error.

**Unchanged:**
- the not-sent and reply sentences;
- the selection logic in `custom_source_sentence`;
- headlines, badges, storage, summary and views.

The `app.py` diff against the R2-reviewed file (`d5b187f7…`) is the one text plus a one-line comment citing the review, lines 156–157.

## 2. Issue status and evidence

| ID | Claimed status | Evidence |
| --- | --- | --- |
| M3L7-C2B-R2-N1 | **Fixed (claimed; awaits independent verification)** | Two appended tests in `tests/unit/test_demo_app.py`, from line 1641 (3 cases). Details below. |
| M3L7-C2B-R1-N1 (zero-inference false output) | Fix retained | The 12-case R2 test still passes, unchanged. |
| M3L7-C2A-R2-N1 (native browser walkthrough) | **Unresolved** | §4. |

**`test_a_provider_failure_is_described_neutrally_whether_or_not_it_was_dispatched`** (2 cases). Both use the **real Anthropic adapter over a mocked HTTP transport**, writing a complete custom run through the real service.

- **`before-dispatch`:** the mocked token count succeeds and clears the adapter's environment. The generation call then fails before the SDK is called. The test checks that the stored generate record has `sdk_calls == 0`, that the run is `provider_failure` with `inference_calls == 1`, and that the ledger is charged 0. This is the case Codex reproduced.
- **`dispatched`:** the mocked message endpoint returns 529 overloaded, so the generate record has `sdk_calls > 0`.
- **Both cases check:**
  - a complete view with NO USABLE CANDIDATE;
  - the neutral sentence is on the page;
  - none of "request was sent", "was sent to the Claude", "returned no usable reply" or "Real Claude Messages API" appears;
  - the "Custom · Live Claude" badge is kept and there is no verdict badge.

**`test_the_source_sentences_claim_no_delivery_they_cannot_show`** (1 case) is a semantic check on the constants. The provider-failure text contains no "sent", "returned" or "API", and the not-sent text still begins "No generation request was sent".

**Control against the R2-reviewed `app.py`.** A fresh scratch copy of `src tests demo pyproject.toml docs/contracts`, with only `demo/app.py` replaced by the R2-reviewed file. The 15 related cases (these 3 plus R2's 12) give **3 failed, 12 passed**. The three new cases fail on the old wording; the R2 file has `CUSTOM_SOURCE_SENT`, so these are behavioral failures, not missing names. R2's 12 cases pass on both versions.

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/r3`. `ANTHROPIC_API_KEY` was unset for every command. The adapter tests use the suite's fake key value over `httpx.MockTransport`, so no network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-new tests/unit/test_demo_app.py -k "described_neutrally or claim_no_delivery or never_claims_a_reply"` | **15 passed**, no skips. |
| `env -u ANTHROPIC_API_KEY .venv/bin/python $S/control.py $S` (R2-reviewed `app.py`) | **3 failed, 12 passed, 223 deselected** (§2). |
| `shasum -a 256 demo/app.py tests/unit/test_demo_app.py && env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml` | **2774 passed in 325.78 s, exit 0.** junit: tests 2774, failures 0, errors 0, skipped 0. That is 2771 + 3. The SDK-dependent cases ran; there are no skips. Hashes equal §5. The demo file alone was not run separately this round; the full suite includes all 238 of its cases. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full run) | Empty, exit 0: no workers left. |
| `head -n 1638 tests/unit/test_demo_app.py \| shasum -a 256` | `3d65ad58…`, the R2-reviewed test file. Every existing test is byte-identical; the new cases are appended. |

## 4. Native browser follow-up M3L7-C2A-R2-N1

This session still has **no browser-control tool**, so the native mixed-Unicode paste and submit, and the final generated and rejected walkthrough, were **not executed**. Nothing is claimed beyond Codex's R1 native evidence: keyboard order and an over-limit 422. It can be finished with the fake child, with no API call:

```sh
cd /Users/ycw/Desktop/Capstone
env -u ANTHROPIC_API_KEY .venv/bin/python /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal/serve.py /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal 8799
```

Then open `http://127.0.0.1:8799/?mode=custom`. Module name `counter4` gives a generated result; any other name gives an interface mismatch.

## 5. Files changed

| File | SHA-256 after |
| --- | --- |
| `demo/app.py` | `193fbb3e94877eb046c2862ba6d8299f94509c7d315ada1333dc30fa443bd093` |
| `tests/unit/test_demo_app.py` | `52aaf099a8effda01b8222f76617f479546f9bacdd84b0d210717a25005cf72b` |
| `docs/reviews/M3L7_C2B_DISPLAY_HANDOFF_R3.md` | (this handoff, new) |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | the index status line and row; the claim row and one dated sentence |

The R2-reviewed copies are in `$S/*.R2-reviewed`.

## 6. Limitations and next task

**Limitations:**
- N1's native browser walkthrough is still open (§4).
- All custom results are fake-provider or mocked-transport evidence. Actual custom-model output needs the separately authorized paid C3.

**Next:** Codex verification of R2-N1, and the browser follow-up if tooling allows.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

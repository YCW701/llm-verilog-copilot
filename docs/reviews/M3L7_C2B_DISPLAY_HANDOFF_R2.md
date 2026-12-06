# M3 Live Demo L7 — Slice C2b Correction (Source Sentence) Handoff R2

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L7_C2B_DISPLAY_REVIEW_R1.md](M3L7_C2B_DISPLAY_REVIEW_R1.md), finding **M3L7-C2B-R1-N1** (Minor), and the browser follow-up **M3L7-C2A-R2-N1** (still open; see §4).
**Earlier handoff (unchanged):** [C2b handoff R1](M3L7_C2B_DISPLAY_HANDOFF_R1.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline with fake providers only. It awaits independent Codex verification and is not an approval.

## 1. The fix (`demo/app.py` only)

**Before:** the custom result box always said "Real Claude Messages API output for a described circuit", even for runs where no generation request was sent.

**After:** the sentence is chosen from what the stored run shows. The new `custom_source_sentence` is at [app.py:700](../../demo/app.py#L700), and the `CUSTOM_SOURCE_SENT` texts at [app.py:154](../../demo/app.py#L154).

| Stored run | Sentence | §7 rows |
| --- | --- | --- |
| The attempt is `not_invoked` | "No generation request was sent to the Claude Messages API for this described circuit" | token count failed, prompt budget, deadline, artifact budget |
| Stop reason `provider_failure` | "A generation request was sent to the Claude Messages API for this described circuit; it returned no usable reply" | provider error, response truncated, response too large |
| Any other matrix row, where a model reply was stored | "Real Claude Messages API reply for a described circuit" | generated, extraction, candidate too large, interface mismatch, unsupported interface, policy |

These conditions follow from the strict matrix in `views.py`, which is unchanged:
- a complete custom run with a `not_invoked` attempt can only be a not-sent row;
- `provider_failure` occurs only on the three provider rows.

**Unchanged:**
- the short "Custom · Live Claude" badge (`CUSTOM_SOURCE` drops its now-unused third element);
- the following sentence, "Generation only: one inference request at most, no repair; nothing was compiled, simulated or checked.";
- all headlines, storage, summary JSON and other views.

The `app.py` diff against the C2b R1-reviewed file (`384a333f…`) has exactly three hunks:
- the `CUSTOM_SOURCE` constant and the new texts (lines 151–159);
- the new function (lines 698–707);
- the one sentence in `custom_run_body` (line 745).

## 2. Issue status

| ID | Claimed status | Evidence |
| --- | --- | --- |
| M3L7-C2B-R1-N1 | **Fixed (claimed; awaits independent verification)** | Appended `test_the_custom_source_sentence_never_claims_a_reply_that_was_not_made`, 12 cases: every stored §7 row from the C2b row test, written by the real service with fake providers. Each case checks:<ul><li>`inference_calls == 0` exactly for the not-sent rows;</li><li>the page shows that row's sentence and neither of the other two;</li><li>for the not-sent and provider rows, neither "Real Claude Messages API" nor the old "output for a described circuit" appears;</li><li>the "Custom · Live Claude" badge is kept.</li></ul>The two zero-inference cases Codex reproduced (`counted=None` and `counted=20000`) are the `token-count-failed` and `prompt-budget` cases. |
| M3L7-C2A-R2-N1 | **Unresolved: native browser walkthrough not executed here** | See §4. |

**Controls.**
- **Behavioral control:** a scratch copy with the current code, but `custom_source_sentence` always returning the reply sentence. The new test gives **6 failed** (the three provider and three not-sent rows) **and 6 passed** (the six reply rows).
- **R1-reviewed `app.py`:** in a scratch copy, the 12 new cases all fail. The cause is `AttributeError` (`CUSTOM_SOURCE_SENT` is missing), so that run is **not** a behavioral sensitivity measurement. The behavioral control above is.

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/r2`. `ANTHROPIC_API_KEY` was unset for every command. No network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp $S/bt-demo tests/unit/test_demo_app.py` | **235 passed**: 223 + 12 new. |
| `env -u ANTHROPIC_API_KEY .venv/bin/python $S/control2.py $S` (behavioral control) | **6 failed, 6 passed, 223 deselected**, as in §2. |
| `env -u ANTHROPIC_API_KEY .venv/bin/python $S/control.py $S` (R1 `app.py`) | 12 failed, all with `AttributeError` (§2). |
| `shasum -a 256 demo/app.py tests/unit/test_demo_app.py && env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml` | **2771 passed in 311.94 s, exit 0.** junit: tests 2771, failures 0, errors 0, skipped 0. That is 2759 + 12. The printed hashes equal §5. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full run) | Empty, exit 0: no workers left. |
| `head -n 1615 tests/unit/test_demo_app.py \| shasum -a 256` | `a01a09d3…`, the C2b R1-reviewed test file. **All existing tests are byte-identical**; the new cases are appended from line 1617. |

## 4. Browser follow-up M3L7-C2A-R2-N1

This session has **no browser-control tool**. I checked again for this correction: no browser or Chrome tool is available. So the native full mixed-Unicode paste and submit, and the final browser walkthrough, were **not executed** by the implementer. No native-browser result is claimed here.

Codex's review R1 records what already ran natively: keyboard navigation and an over-limit 422. Its independent HTTP → real CLI with fake provider → page and download integration also passed with the full mixed-Unicode description.

To finish N1 with the fake child (no API call), run:

```sh
cd /Users/ycw/Desktop/Capstone
env -u ANTHROPIC_API_KEY .venv/bin/python /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal/serve.py /private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c2b/rehearsal 8799
```

Then open `http://127.0.0.1:8799/?mode=custom`:
- Module name `counter4` gives a generated result.
- Any other module name gives an interface mismatch.
- The launcher's dummy key value only enables the tab; its child uses the fake provider.

## 5. Files changed

| File | SHA-256 after |
| --- | --- |
| `demo/app.py` | `d5b187f7bab0c24b5fda4bf27475e72f07dfce6229301b8e90dc2e42d5d3c09b` |
| `tests/unit/test_demo_app.py` | `3d65ad58fd97f82e1ed78e46a167d0bb09d4b4c90be4c8d3f5516e380051aaef` |
| `docs/reviews/M3L7_C2B_DISPLAY_HANDOFF_R2.md` | (this handoff, new) |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | the index status line and row; the claim row and one dated sentence |

The C2b R1-reviewed copies are in `$S/*.R1-reviewed`.

## 6. Limitations and next task

**Limitations:**
- N1's native browser interaction is still open (§4).
- Every custom result is fake-provider evidence. Actual custom-model output needs the separately authorized paid C3.

**Next:** Codex verification of N1, plus the browser follow-up if tooling allows.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.

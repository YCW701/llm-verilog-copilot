# M2-A Implementation Handoff — Correction for Review R3

Date: **November 16, 2026**<br>
Milestone slice: **M2-A — Contracts and decisions**<br>
Addresses: [M2A_CONTRACTS_REVIEW_R3.md](M2A_CONTRACTS_REVIEW_R3.md) (CHANGES REQUIRED), finding **M2A-R3-I1**<br>
Earlier handoffs: [R1](M2A_CONTRACTS_HANDOFF_R1.md), [R2](M2A_CONTRACTS_HANDOFF_R2.md)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. The status below is an implementation claim until independently verified.**

This is a bounded fix to the provenance consistency checks in `models.py`. Record shapes, field names, enum values, generation schema "1", M1 schema "3", `config.py` (still `0151057293916af3…`, as reviewed in R3), the JSON examples and their builder, the fixtures, the checker and every M1 module are unchanged. M2-P1–P5 remain proposed. Model-generated RTL execution remains blocked. **M2 is not complete.** No commit, push or tag change.

## 1. M2A-R3-I1 — claimed fixed

**Problem (R3 §5).** A replay's `ResponseSource` could record `original_kind=LIVE` together with `original_provenance=MOCK_CASE`. The same contradictory source in the response and the candidate, plus a `team_authored` origin, passed every validator. The R2 fix compared the two source objects for equality but never checked a source's own consistency.

**Change.**

1. **New pinned table `SUPPORTED_REPLAY_ORIGINS`**, tagged M2-P2 (proposed). It allows `offline_mock` → `mock_case` and `live` → `live_response`.
   - **Replay-of-replay is explicitly unsupported in M2.** An original kind of `offline_replay`, or provenance `replay_record`, is rejected with a message saying so. A replay record must name the response that was actually produced. The plan didn't define replay-of-replay semantics, so this rejects it rather than guessing.
2. **New `check_response_source(source)`.** It rejects an unsupported original kind, and any original provenance that contradicts the original kind.
   - `check_response` applies it to every replay response.
   - `check_candidate_consistency` applies it to every candidate with a replay source.
3. **Team-authored eligibility for a replayed candidate now requires both** `original_provenance is MOCK_CASE` **and** `original_kind is OFFLINE_MOCK`.
4. **The live-output rule now triggers on either signal** (`original_provenance is LIVE_RESPONSE` or `original_kind is LIVE`). Contradictory records are therefore never treated as team-authored, and relabeling such a record `model_generated` doesn't make it valid. Provenance is never rewritten, and execution is never granted from a hash match.

**R3 reproduction, verbatim, on the corrected source:**

```text
check_request                -> []   (no provenance content; unchanged)
check_response               -> ["original provenance 'mock_case' contradicts original kind 'live' (expected 'live_response')"]
check_candidate_consistency  -> ['team_authored origin requires a reviewed mock case (directly or replayed)',
                                 "original provenance 'mock_case' contradicts original kind 'live' (expected 'live_response')",
                                 'live model output (direct or replayed) is always model_generated']
check_one_shot_result        -> []   (carries no provenance)
check_attempt_links          -> []   (the source objects are equal; the self-consistency failure is reported by the two checks above)
```

The record set as a whole is rejected, because the response and candidate validators both fail.

## 2. Permanent regression tests (15 new cases in `tests/unit/test_generation_models.py`)

| Test | Purpose |
| --- | --- |
| `test_pinned_supported_replay_origins` | Pins the M2-P2 table. |
| `test_every_original_kind_provenance_pair` (9 cases) | All 3 × 3 (kind, provenance) pairs: valid exactly when the pair is in the table. |
| `test_r3_contradictory_live_original_is_rejected` | The exact R3 reproduction. The response is rejected, and the candidate is rejected for the contradiction, for team-authored eligibility, and by the live rule. |
| `test_r3_case_is_not_laundered_by_relabeling_origin` | The same record declared `model_generated` is still rejected. |
| `test_mock_kind_with_live_provenance_is_rejected` | The reverse contradiction. |
| `test_replay_of_replay_is_rejected_explicitly` | `offline_replay`/`replay_record` originals are rejected with an explicit message, on both the source and the response path. |
| `test_valid_replay_controls_still_pass` | Both controls R3 requested: a consistent live-model replay (scenario 4) stays `model_generated` and valid, and a consistent replay of a reviewed mock case may stay `team_authored`. |

**Sensitivity, honestly stated.** I rebuilt the exact R3-reviewed `models.py` in a scratch copy by reversing this change. Its SHA-256 is `739ca3f7458ba839…`, equal to R3 §2.
- **On that source, the R3 reproduction returns `[] [] [] [] []`.** The defect is confirmed present.
- **15 of the new tests fail; the earlier 180 pass.**
- **Only 2 of the 15 fail on behavior:** the exact R3 case and the no-laundering case. The other 13 fail because the new table or function doesn't exist in the old source (`AttributeError`). They pin the new contract but are not behavioral evidence against the old code.

## 3. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_models.py tests/unit/test_generation_config.py` | **195 passed** (was 180) |
| The same two files against the reconstructed R3 source (hash-verified) | **15 failed, 180 passed** (see §2 for the split) |
| `.venv/bin/python -m pytest -p no:cacheprovider --basetemp <scratch>/pt-with` | **482 passed**, 0 skipped, exit 0 |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **434 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH` (grep found 0 other reasons). Skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures docs/contracts/generation_v1/*.json src/verilog_copilot/{cli.py,rtl.py,storage.py} src/verilog_copilot/{tools,benchmarks} tests/unit/generation_examples.py pyproject.toml` | No differences. |

All earlier regressions (the R1/R2 findings) still pass inside these runs. Not executed: live API, provider, controller or CLI tests (those components don't exist), and other platforms.

## 4. Changed files

| File | Change |
| --- | --- |
| `src/verilog_copilot/models.py` | `SUPPORTED_REPLAY_ORIGINS`, `check_response_source`, its use in `check_response` and `check_candidate_consistency`, and the tightened team-authored and live-output conditions. Relative to the R3-reviewed source, only 2 existing lines are replaced. |
| `tests/unit/test_generation_models.py` | 15 new test cases (§2). |
| `docs/reviews/M2A_CONTRACTS_HANDOFF_R3.md` | New (this file). |
| `docs/reviews/README.md` | Implementation-handoff row only. |
| `docs/ROADMAP.md` | This correction's ledger row only. |

The uncommitted documentation edits Codex made during R3 (README, ARCHITECTURE, DECISIONS, M2_PLAN, the contract-example README, the review index and ROADMAP text) were not modified, apart from the two single rows listed above.

## 5. Decision note and remaining limitations

- **Replay-of-replay is unsupported** (`SUPPORTED_REPLAY_ORIGINS`, tagged M2-P2 proposed). If the team wants chained replays, it should record the semantics under M2-P2 first; then the table and its tests change together.
- **Consistency, not authority.** The validators remain consistency checks. The controller (M2-E) must still derive trust from the closed reviewed-fixture registry (M2-C).
- **`check_attempt_links` doesn't re-run source self-consistency.** It relies on `check_response` and `check_candidate_consistency`, so callers must run all three. The future controller and storage should always do so.
- **Carried over from R3 §6:** extraction bounds need the raw text; strict replay parsing and filesystem containment belong to later I/O slices; general type and timestamp validation is not exhaustive; FU-M1-1 remains deferred.

## 6. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent verification**, saved as `M2A_CONTRACTS_REVIEW_R4.md`. Rerun the R3 reproduction and the controls, and confirm the earlier closures, M1 shapes, schemas and the origin gate.
2. **Team decisions** on M2-P1–P5, including the interface subset and replay-of-replay.
3. **Then the smallest M2-B prompt and mock slice**, under a new claim.

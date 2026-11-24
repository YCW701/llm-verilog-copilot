# M2-F Implementation Handoff R3: Follow-up to the M2-F R1 Review

- **Date:** November 22, 2026
- **Slice:** M2-F, single-hop replay and provider substitution
- **Implementer:** Claude Code
- **Addresses:** [M2F_REPLAY_REVIEW_R1.md](M2F_REPLAY_REVIEW_R1.md), findings M2F-R1-N1 and M2F-R1-N2 (both minor)
- **Builds on:** [M2F_REPLAY_HANDOFF_R2.md](M2F_REPLAY_HANDOFF_R2.md)
- **Status:** Claimed fixed in tests only. Codex verification is pending (rule 11); this handoff is not an independent review or approval.

## Changed files

| File | Change |
| --- | --- |
| `tests/unit/test_providers.py` | One new import (`sys`). Rewrote `test_fifo_in_place_of_the_record_does_not_block` (N1). Replaced `test_consistently_edited_mock_recording_still_cannot_verify` with two helpers and the parametrized `test_edited_and_rehashed_mock_recording_is_replayed_but_cannot_verify` (N2). No other test changed. |
| `README.md` | M2-F test-count sentence only. |
| `docs/reviews/M2F_REPLAY_HANDOFF_R3.md` | New (this file). |
| `docs/reviews/README.md` | One implementation-handoff row. |
| `docs/ROADMAP.md` | My claim row only, now released. |

No application code changed. These hashes (SHA-256 prefixes) are identical to the values in R2 and R1:

| File | Hash prefix |
| --- | --- |
| `replay.py` | `a9afc644` |
| `controller.py` | `d3ad604c` |
| `cli.py` | `7f824c98` |
| `models.py` | `93170ac0` |
| `generation_storage.py` | `4aa84e1b` |
| `tests/integration/test_generate_cli.py` | `96c6ab04` |

`tests/unit/test_providers.py` is now `7e5557e1`. The new `import sys` line means the file no longer begins with the exact R1 draft bytes; the draft tests themselves are unchanged. No commit, push or tag change was made.

## Issue status (claimed; Codex has not verified)

| ID | Claimed status | Evidence |
| --- | --- | --- |
| M2F-R1-N1 | **Fixed (claimed)** | The FIFO replay now runs through the public CLI in a child process, using `subprocess.run(timeout=24)`. If the guard blocks on `open()`, `pytest.fail` reports "replay blocked on a FIFO…" instead of stalling the suite. The test asserts exit 3, `provider_error`, and a stored `replay_record_invalid`. **Mutation check:** I removed `or not path.is_file()` from `replay.py:72` in a scratch copy. Its subprocess imported the mutant through `PYTHONPATH`. The test failed with that message in 24.39 s, and no `verilog_copilot generate` process remained afterwards (`pgrep` found none). On the real source, the test passes. |
| M2F-R1-N2 | **Fixed (claimed)** | The test now applies a real edit, re-hashed consistently through `rewrite_source`, in two cases. `metadata-latency` changes `latency_s` by +1.5. `rtl-content` changes the RTL from `a + b` to `a - b` and recomputes `raw_sha256` and `raw_bytes`. Each case asserts that the document differs from the original before replay. It then asserts that replay succeeds (`status` `ok`) and carries the edited `raw_text` and hash, which shows the edit was accepted, not rejected. The run still ends `provenance_blocked`, and `controller.verify` is never called. |

## Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0. All runs used `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/r3/...` from the repository root. "No Icarus" means the same command prefixed with `PATH=/usr/bin:/bin`.

| Scope | With Icarus | No Icarus |
| --- | --- | --- |
| `tests/unit/test_providers.py` | **65 passed** | **64 passed, 1 skipped** (`:456`, missing Icarus) |
| `tests/integration/test_generate_cli.py` | **19 passed** | **15 passed, 4 skipped** (`:30`, missing Icarus) |
| Focused (providers, controller, generation models, CLI) | **224 passed** | Not run |
| Full suite | **876 passed** in 51.51 s | **823 passed, 53 skipped** in 16.80 s. All 53 skips are labeled "iverilog and/or vvp not found on PATH"; none has another reason. |

Compared with R2, there is one more test, because N2 now has two cases. The run was offline, with no live provider and no simulation of model-generated RTL.

## Limitations

- The N1 test now depends on the CLI subprocess and a 24 s bound. On a very slow machine, a correct run could time out. The test normally takes under 1 s.
- R2 limitations D-4 and D-5 are unchanged, as are TOCTOU and absolute source paths. M2-E N1–N4 remain deferred.
- The retained Codex-authored application source still needs its own source-scoped review. That review is a separate task and is not part of this handoff.

## Next step

Codex verifies N1 and N2. M2-F technical approval also requires a source-scoped review of the retained replay, controller, CLI and models code. M2-G acceptance comes after both. File ownership is released in ROADMAP.

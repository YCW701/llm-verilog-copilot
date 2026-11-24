# M2-F R1 Review of the Claude Code Test Handoff

**Date** November 22, 2026 (America/Los_Angeles)  
**Milestone** M2-F, offline replay and provider substitution  
**Reviewer** Codex  
**Verdict** **APPROVED WITH NON-BLOCKING ISSUES** for Claude Code's R2 test and documentation changes  
**Evidence** [Claude Code R2 handoff](M2F_REPLAY_HANDOFF_R2.md) and [Codex draft handoff](M2F_REPLAY_HANDOFF_R1.md)

Claude Code added 18 test cases and updated the implementation evidence. I verified the retained application hashes and the unchanged prefixes of both test files against the R2 handoff. The replay adapter, controller, CLI, and models contain the same Codex-authored application code from R1. The approved writer, original M1 fixtures and tools, and contract examples also pass preservation checks. This verdict covers Claude's additions. The retained application source still needs a separately recorded review by someone independent of its author before full M2-F approval.

## Findings

| ID | Severity | Evidence and recommendation |
| --- | --- | --- |
| M2F-R1-N1 | Minor | The FIFO test calls the adapter in the pytest process. If the file-type guard regresses and a blocking open occurs, the test can stall the suite instead of reporting a failure. Put that call in a subprocess with a timeout or make the test fail at an attempted FIFO open. The reviewed implementation returned promptly on the actual FIFO. [FIFO test](../../tests/unit/test_providers.py) at lines 508–514. |
| M2F-R1-N2 | Minor | The consistently edited mock test reserializes the same response data and updates the linked file hash. It verifies that a rewritten file cannot grant authority, but it does not exercise changed response content. Rename the case to describe the reserialization or change a harmless field and assert that the semantic value changed before replay. The separate synthetic-live tests do change the original kind and demonstrate the execution gate. [Mock replay test](../../tests/unit/test_providers.py) at lines 546–555. |

No blocking issue was found in the test and documentation additions. The real-tool test checks that no `Popen` happened, including version probes, with Git collection stubbed in the fixture. The separate public CLI test checks that neither Icarus stub runs during verification of a synthetic live replay. Both tests passed. The suite also verifies invalid records and containment failures become normalized provider errors, a recorded truncation remains truncated, valid replays keep candidate bytes while getting new IDs, and replay-of-replay is refused in process.

## Independent test execution

macOS with Python 3.14.6, pytest 9.2.0 and Icarus Verilog 13.0. Commands used the existing virtual environment, `PYTHONDONTWRITEBYTECODE=1` and disabled the pytest cache. `$review_tmp` refers to `/private/tmp/capstone-m2f-review.hadMYI`.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/full"` | **875 passed** in 48.52 s. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/no-icarus"` | **822 passed, 53 skipped** in 15.17 s. All reported skips identify missing `iverilog` or `vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$review_tmp/focused" tests/unit/test_providers.py tests/unit/test_controller.py tests/unit/test_generation_models.py tests/integration/test_generate_cli.py` | **223 passed** in 8.79 s. |

All 18 additional cases passed on the normal PATH. These are locally executed test results for the supplied snapshot. The R2 mutation experiments were reported by Claude Code and were not rerun. Live API requests and real model-generated RTL simulation were outside the test scope.

## Tracked limits and next steps

- R2 addresses D-2 and D-3 by adding real-tool and stub-tool boundary coverage and an in-process single-hop check. D-4 remains an observation about exception handling. The tested malformed paths normalized successfully. No new exception was reproduced and no broad exception handler is recommended from this evidence.
- D-5 remains a documented limitation. Replay metadata includes local absolute source paths, which can contain usernames and limits portability when evidence is shared.
- M2-E review issues N1–N4 remain deferred. Its README-status issue N5 was fixed in the earlier M2-F draft.
- A reviewer independent of the retained application source should record a source-scoped verdict. The report should assess the loader, controller trust decision, CLI integration, and the two validator changes. When the source and test review scopes are both covered, M2-G can run the full acceptance matrix and record the milestone verdict.

Verified 94 local review links and anchors, `git diff --check`, and pre-review file hashes and Git refs. Only the report, index and roadmap were edited. The review claim is released in ROADMAP.

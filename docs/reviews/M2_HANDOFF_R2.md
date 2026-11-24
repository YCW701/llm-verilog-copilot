# M2 Handoff R2 — Pre-M3 corrections

**Date:** November 22, 2026  
**Milestone:** M2 correction batch before M3  
**Implementer:** Codex, assigned by the user for this batch  
**Addresses:** [M2 acceptance R1](M2_REVIEW_R1.md), [M2-E R1](M2E_CONTROLLER_REVIEW_R1.md), [M2-F source R2](M2F_REPLAY_REVIEW_R2.md), and FU-M1-1 in the [roadmap](../ROADMAP.md#5-follow-up-backlog).  
**Status:** Implementation and validation evidence. The revised code awaits a non-author review.

## Corrections claimed

| Issue | Change | Validation |
| --- | --- | --- |
| M2G-R1-N1 | Added a [command correction](M2_HANDOFF_R1_COMMANDS.md) with unique explicit output paths. The original handoff and past reviews are preserved. | Executed the fenced and raw mocks, generate-only mock and replay, rejected second hop, and fingerprint mismatch. All six produced complete records with the documented results. |
| M2G-R1-N2 | Updated the contributor guide and current status references in DECISIONS to point to M2 acceptance. | Local links checked. The prior decision scope remains in place. |
| M2E-R1-N1 | The public `generate --case` validates against the registered mock IDs. | Unknown case exits 2 before writing a run. Registered provider error still exits 3 and writes evidence. |
| M2E-R1-N2 | An output root creation error has a distinct storage exception and exits 2 through the CLI. | A regular file as the output parent is refused. The file remains unchanged. |
| M2E-R1-N3 | A successful Git status query can prove `dirty: true` from captured output even if it was truncated. HEAD still requires complete valid output. | A scratch repo with over 8 KiB of status output reports dirty. Clean and normal dirty controls also pass. |
| M2E-R1-N4 | Git metadata requires the package to be under the checkout’s `src/verilog_copilot/` path. Source hashes still identify other installs. | A site-packages path inside a Git worktree reports no revision. |
| M2F-R2-N1 | Kept the reviewed bounded validation of the replay input records. The architecture and README describe `inspect_run` as the separate full evidence check. | Changing only a source run’s unused candidate copy makes inspection incomplete, while the independently validated stored response remains replayable without execution authority. |
| M2F-R2-N2 | Generate-only mock playback records provenance `failed` with category `provenance_blocked`. A candidate with no execution origin can still be saved as `generation_only`, verdict `unknown`. | The CLI test checks both recorded statuses and absence of verification. Verify-mode mock playback still stops with `provenance_blocked`. |
| M2-F D-5 | New replay `source_run_ref` uses the original run ID. The local record path is kept out of the response and manifest. | The replay CLI test compares the original ID and checks that the private path is absent. Both prior M2 demo runs remain inspectable. |
| M2-F path-check/open race | Replay resolves child paths through directory descriptors using no-follow opens. It rejects non-regular files and checks the opened descriptor before reading. | The symlink-swap regression rejects a record replaced between stat and open. The existing FIFO, symlinked-root and symlinked-parent regressions pass. |
| FU-M1-1 | Icarus and vvp version probes use separate logical log filenames. | Same-basename tool wrappers retain distinct captured paths and version output. No trusted Verilog assets were edited. |

## Executed validation

Ran locally with existing Python 3.14.6, pytest 9.2.0 and Icarus 13.0. `SCRATCH` is `/private/tmp/capstone-before-m3.w8mICN`.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/full"
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$SCRATCH/no-icarus"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$SCRATCH/cli_acceptance.py"
TMPDIR="$SCRATCH" /bin/bash "$SCRATCH/reproduce.sh"
```

- **880 passed** with Icarus in 49.69 s. Four additional cases compared with the R1 acceptance suite.
- **827 passed, 53 skipped** without Icarus in 16.92 s. The skips all cited missing `iverilog` or `vvp`.
- Repeated the R1 integration probe with 19 public CLI calls and two instrumented signal calls. The 10 reviewed mock outcomes, replay restrictions, collision refusal and the original M1 CLI result reproduced. SIGINT and SIGTERM returned 130 and 143 and reaped the observed `vvp` child. The public/private controller spy and manifest source-hash checks also passed.
- Executed the command correction’s six commands and inspected their terminal records. Both successful verify runs passed all 256 checks. Both expected provider errors had the documented error code.
- Re-ran the 309 policy and generation-model tests after updating the documentation. Checked 178 local Markdown links and anchors and ran `git diff --check`.

## Files and scope

- Application: `src/verilog_copilot/cli.py`, `controller.py`, `generation_storage.py`, `models.py`, `providers/replay.py`, `tools/icarus.py`, `tools/simulation.py`.
- Regression tests: `tests/integration/test_generate_cli.py`, `tests/unit/test_controller.py`, `tests/unit/test_providers.py`, `tests/unit/test_simulation_policy.py`.
- Documentation: `README.md`, `CONTRIBUTING.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/reviews/README.md`, `docs/reviews/M2_HANDOFF_R1_COMMANDS.md`, and this handoff.

Replay still relies on the consumed record hashes for cross-file consistency. Descriptor-relative reads protect containment and do not make a mutable directory a transactional snapshot. The replay path is POSIX-scoped. Historical run JSON keeps its original provenance fields. Existing source-hash and schema checks remain in place. Live inference, arbitrary generated RTL execution, benchmarking and M3 implementation were outside this batch. No commit or tag changed.

## Pending before M3 starts

The file claims are released in ROADMAP. A non-author reviewer should verify the fixes and save the next milestone review before closing this batch. Q06 remains a team decision on repairable outcomes and repair budgets. Q02 and Q05 still govern live provider use and execution of model-generated RTL, respectively. This handoff records implementation evidence and leaves those decisions open.

# M3 Live Demo L5 Handoff R1B: Docker-On Evidence Addendum

**Date:** December 2, 2026
**Adds to:** [M3L5_DEMO_HANDOFF_R1](M3L5_DEMO_HANDOFF_R1.md). That handoff is unchanged. Its §4.1 reported that the Docker daemon was down, so no test that starts a real worker container ran.
**Authority:** after reading handoff R1's report, the user asked Claude Code to start Docker and rerun.
**Implementer:** Claude Code
**Status:** evidence only, not an independent review. Codex's review `M3L5_DEMO_REVIEW_R1.md`, including the rendered interface, is still pending.

**What changed:** nothing in code, tests or other documents. Every `demo/` and test file keeps the hash listed in handoff R1 §2.

## 1. What was done

- **Docker.** Docker Desktop was started with `open -a Docker`. The daemon (server 29.9.3) answered within a few seconds.
- **Worker image.** The worker image `verilog-copilot-icarus-worker:1` (`bfe3fe1360fa`) was already present locally. Nothing was built or pulled, and nothing was installed.
- **Before the runs.** 0 containers with the label `verilog-copilot.isolated-worker`.
- **The runs.** The same four configurations as handoff R1 §4.1, one after another, with the same command:

  ```sh
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/runs-docker/<name>-tmp
  ```

  - `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l5`
  - Runner: `$S/runall-docker.sh`, which is `$S/runall.sh` with only the log directory changed.
  - Logs: `$S/runs-docker/`.

## 2. Results

| Configuration | Result | Skips |
| --- | --- | --- |
| Whole suite (Docker, host Icarus, SDK) | **2275 passed** | none |
| `PATH=/usr/bin:/bin` (no host Icarus) | **2178 passed, 97 skipped** | All 97: "iverilog and/or vvp not found on PATH". That is R3's 95 plus the 2 demo integration tests. 4 are in `test_isolated_icarus.py`, which compares against host Icarus. |
| SDK hidden (`PYTHONPATH=…/l2b/sdk-hidden`) | **2144 passed, 131 skipped** | All 131: "optional Anthropic SDK ('live' extra) not installed". 108 adapter, 16 service, 6 inspection, 1 live-verify; the same as at R3. |
| `VC_ISOLATION_TESTS=off` | **2242 passed, 33 skipped** | All 33: "isolation tests disabled". 28 in `test_isolated_icarus.py`, 5 in `test_live_verify_icarus.py`. |
| After the runs | **0** labelled worker containers | `docker ps -a --filter label=verilog-copilot.isolated-worker -q` exited 0 with empty output. No new `.pytest_cache`. |

**Now run with Docker.** The full run passed all 33 real-worker tests that skipped in handoff R1:
- the 28 L3 isolated-worker tests;
- the 5 L4 `live-verify` worker tests, including `test_the_real_adapter_and_the_real_worker_repair_a_compile_error` (the combined real-adapter + real-worker regression, with mocked HTTP and no paid call).

**Totals.** Every configuration totals 2275 tests: the 2229 of L4b R3 plus 46 new demo tests. Each count is 46 above the matching L4b R3 count:

| Configuration | L4b R3 | Now |
| --- | --- | --- |
| Full | 2229 | 2275 |
| No host Icarus | 2134 / 95 | 2178 / 97 |
| Isolation off | 2196 / 33 | 2242 / 33 |

## 3. Still not covered

These items from handoff R1 §5 still stand:
- no live run through the page and no paid call;
- Cancel is tested with fake child commands, not through the page with the real CLI;
- the screenshots are the implementer's own check, on fake-worker or fake-child data.

Docker Desktop was left running.

## 4. Ownership

The ROADMAP claim "M3 live demo L5 — Docker-on evidence addendum" is released. Next is Codex's review `M3L5_DEMO_REVIEW_R1.md`.

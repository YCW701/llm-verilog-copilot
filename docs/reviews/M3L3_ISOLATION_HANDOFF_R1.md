# M3 Live Demo L3 Implementation Handoff R1: Isolated Icarus Worker and Q05 Profile Proposal

**Date:** November 30, 2026
**Slice:** live demo L3, isolated Icarus backend ([plan](../milestones/M3_LIVE_DEMO_PLAN.md) §5 and §6)
**Implementer:** Claude Code
**Builds on:** [M3L2B_GENERATE_REVIEW_R3.md](M3L2B_GENERATE_REVIEW_R3.md) (L2b approved; L3 named as the next slice), the approved L1 isolation contracts in `live_models.py`, and the user's instruction of November 30, 2026: Docker Desktop is installed; propose the Q05 profile, claim and implement L3 with reviewed synthetic fixtures, and keep model-generated RTL blocked until Codex verifies qualification.
**Status:** L3 is claimed implemented, and the profile is qualified **by implementer evidence only**, **for one demo host**: this Mac's Docker Desktop. Every other machine stays blocked, and Q05 for other team machines remains open. Whether one qualified demo host is enough for the demo is a team and Codex decision. The Q05 profile is the **proposal** LD-P19 in [DECISIONS](../DECISIONS.md). It is not adopted. The production registries are unchanged and empty, so **model-generated RTL stays blocked** (tested). Codex's independent verification is pending (rule 11).

**Not done:**
- No model-generated RTL was executed.
- No paid or live API call, no real credential, no commit.
- No change to `live_models.py`, M1's `verify` gate, the adapter, the ledger, L2b or any offline path.
- L4 (wiring isolated verification into the live service) has not started.

**Network use (disclosure).** These steps used the network: `docker pull debian:bookworm-slim` (to pin it by digest), one package-index lookup in a throwaway container, and two image builds that downloaded the pinned Debian packages.
- **How they ran:** from my shell, using Docker Desktop's CLI with its `bin` directory on PATH and the user's normal Docker configuration. Docker Desktop's credential helper was therefore active. I did not check whether a signed-in Docker account was used, and recorded no account details.
- **Build path:** the image was built with `docker build` directly, not through `isolation.build_worker_image`, which has not been run.
- **After the build:** nothing downloads. Launches use the image ID with `--pull never`, the launcher's CLI runs with an empty private Docker configuration, and the tests never build or pull.

## 1. Changed files

| File | Change | SHA-256 |
| --- | --- | --- |
| `sandbox/Dockerfile` | **New.** Pinned base image and packages, non-root user 10001, read-only root-owned worker script | `3a19411c23a477f1e65d12ca15b6723ea32aaafd875e3f85419e115cb27a87e8` |
| `sandbox/worker.py` | **New.** Trusted in-container worker: `versions`, `verify` (bounded compile and simulate, logs back as base64 in one JSON envelope, no verdict) and qualification `probe` modes | `b9beacd9cdc8f34e876d79734cd2996bc9303da822452cd5aa16c959669bf795` |
| `src/verilog_copilot/tools/isolation.py` | **New.** Docker discovery, the minimal CLI environment, exact `docker create` flags, `docker inspect` conformance check, launch under one deadline with guaranteed removal, the proposed profile, envelope parsing | `d894c450f6876b08f13d2cb1ec061b74ca73613703dd3f9586eeb14db485a13e` |
| `src/verilog_copilot/tools/isolated_simulation.py` | **New.** `verify_isolated` → `IsolatedVerificationResult` with a host-issued `ExecutionReceipt` | `8fe5662ee8579f32df560d3776e7251229081b9e8f191742dcf1e08ed85573f4` |
| `tests/unit/test_isolation.py` | **New.** 69 cases with a fake Docker CLI | `d7e995ae64d3797ac1888b8eadaf599d323fae869718e636c70de3e18d35974a` |
| `tests/integration/test_isolated_icarus.py` | **New.** 25 cases on the real runtime; skipped without it | `2cc6d4e2a2f428303b4777d56425d06686e9f14ca571fd515494b90e33c7e8cc` |
| `docs/DECISIONS.md` | One appended block: LD-P19 (proposed) | — |
| `docs/reviews/M3L3_ISOLATION_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | One L3 status line and one handoff row; my claim row (released) and one dated sentence | — |

**Local artifacts (not committed):**
- **Images:** the base image `debian@sha256:e67eeead…` and the worker image ID `bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a`, tagged `verilog-copilot-icarus-worker:1`, both in Docker Desktop.
- **An earlier worker image:** a first build used `python3-minimal`, which lacks `json`. The Dockerfile now uses `python3` at the same pinned version, so that image is unused.

## 2. The proposed Q05 profile (LD-P19)

`docker-desktop-icarus-v1`, policy version "1":
- **Profile digest:** `01d3127cec0cee165cda1a2a4c26cd2d3b56a1a146b9c6ceb7a09c13b71e523f`.
- **Runtime:** `docker 29.9.3 linux/arm64` (Docker Desktop, macOS 27.2.1, arm64).
- **Tools:** Icarus Verilog 11.0 (stable), with its `vvp` runtime.
- **Targets:** every L1 proposed target: 1 CPU, 512 MiB, no swap, 64 processes, 256 MiB scratch, no network, read-only root, non-root user, all capabilities dropped, no new privileges, the runtime's default seccomp profile, mounts exactly candidate/trusted/scratch, and no inherited environment.

The full launch controls and the platform tradeoff are in LD-P19.

**Three layers of evidence:**

| Layer | What it shows | Where |
| --- | --- | --- |
| Requested | The exact `docker create` arguments | `create_argv`; unit test |
| Recorded by the runtime | `docker inspect` matches the profile exactly, or the launch is refused. 29 deviations are each refused (other runtime, private IPC, privileged, devices, bridge network, ports, extra hosts, host PID/IPC, writable root, root user, added or kept capabilities, new privileges, unconfined seccomp, more CPU/memory/processes, swap, disabled OOM killer, bigger scratch, extra bind, writable mount, home mount, runtime socket, extra environment, other entrypoint, malformed). The receipt's `EnforcedLimits` come from this record. | `check_container`; unit tests |
| Enforced by the kernel | Probes inside the real container, each with a positive control (§4) | integration tests |

## 3. `verify_isolated` and the gate

**Order:**
1. **The gate, before any runtime call.**
   - **Model-generated RTL** must pass `live_models.execution_gate(profile)` with the module's own, still empty, registries. No parameter can override them. It is therefore always `unknown` / `execution_policy_blocked` / `no_adopted_policy`, with no process and no receipt.
   - **Team-authored RTL** runs only if its sha256 is one of the nine reviewed adder4 fixtures (`QUALIFICATION_FIXTURES`). Any other bytes are refused the same way.
   - **No runtime or profile** is `runtime_unavailable`. A profile missing a target is `profile_unqualified`. There is no host fallback.
2. **Inputs.** The RTL admission screen runs on the exact bytes, then the size bound, then the trusted-file hashes.
3. **Staging.** The candidate and trusted files are staged read-only in a private temporary directory. The host picks a fresh nonce and launches the worker.
   - **Time bound:** one deadline (compile + simulation timeouts + 50 s) covers every Docker call up to and including the run, and each call gets at most the time left.
   - **Cleanup:** the three cleanup calls (state, remove, confirm) then get 10 s each, even after the deadline.
   - **Worst case:** a verification therefore ends within deadline + 30 s plus the runner's kill-and-reap time, also with a hung daemon (unit test with a clock where every call uses its whole timeout).
   - **Interruption:** removal is armed before `docker create`, so even an interrupted create is followed by removal (unit test).
4. **Results.** The envelope is decoded strictly and with a byte bound. Process facts become canonical M1 stage records; a negative return code becomes a signal. The host writes and hashes the allowed logs, and applies the bundle's trusted verdict rule itself; the worker reports no verdict, and a forged one is ignored (tested).
5. **Failures.** Each of these is `unknown` / `infrastructure_error`.
   - **Without a receipt,** because no worker ran: the runtime refusing the profile, a launch error before the container existed, or the deadline passing before the worker started.
   - **With a host-issued receipt:**
     - overrunning the host deadline;
     - an OOM kill, a worker crash, or an output overflow;
     - a malformed envelope or invalid base64;
     - a wrong tool in the argv, or a tool-version mismatch with the profile;
     - removal of the container not being confirmed;
     - a staged or trusted file changing.

Every result passes `check_isolated_result` before it is returned. An inconsistent result is raised as a host bug, never returned as an outcome.

## 4. Qualification evidence (real Docker, this Mac)

**Fixtures** (`test_every_reviewed_fixture_gets_its_expected_isolated_outcome`, and `test_isolated_outcomes_match_host_m1` against host M1 with Icarus 13.0):

| Fixture | Isolated (Icarus 11.0) | Host M1 (Icarus 13.0) |
| --- | --- | --- |
| correct | pass / none | pass / none |
| syntax_error | fail / compile_error | fail / compile_error |
| wrong_behavior | fail / test_mismatch | fail / test_mismatch |
| hang_silent | unknown / simulation_timeout | unknown / simulation_timeout |
| early_finish, fake_pass, hang, hierarchical_tamper, nonce_forgery | fail / candidate_policy_violation (screened; no container) | same |

**Negative controls**, each with a positive control under the same profile:

| Control | Positive | Negative |
| --- | --- | --- |
| Network | loopback connects | external IP, external DNS server IP, `host.docker.internal`, Docker Desktop gateway, bridge gateway and DNS resolution all fail |
| Scratch | 200 MB written | 300 MB stops at ≤ 256 MB with ENOSPC |
| Processes | 30 started | 100 stops below 64 with EAGAIN |
| Memory | 400 MB allocated | 600 MB: the worker is OOM-killed (`OOMKilled` true) |

**Identity and filesystem:**
- **User and privileges:** the worker runs as uid, euid and gid 10001. All capability sets are 0, `NoNewPrivs` is 1 and `Seccomp` is 2 (filter mode).
- **Filesystem:** a write to `/` is refused (EROFS). `/Users` and both Docker socket paths are absent. The mount points include no host home or repository path.
- **Environment:** a fake `ANTHROPIC_API_KEY` set in the host environment is absent. The worker's environment is only `HOME`, `HOSTNAME`, `LC_CTYPE` and `PATH`.

**Deadlines and cleanup:**
- **Host deadline:** an overrun of the host wall deadline (a silent hang outlasting an 11.5 s deadline) gives `infrastructure_error`, with the container removed.
- **Interruption:** a `KeyboardInterrupt` during a hanging simulation propagates, and no container remains.
- **Module check:** after the integration module finishes, no labelled container remains.

**Timing** (`$S/measure.py`, 20 passing verifications of `correct.v`, this Mac, before the deadline correction): total 0.417 to 0.645 s (median 0.465 s). That splits into create plus inspect (median 0.161 s), run (0.171 s) and cleanup (0.124 s). This is host-specific.
- **Typical:** about 1 s of launch overhead per verification on top of the tool deadlines.
- **Worst case:** L4 must reserve the stated bound: the tool deadlines + 50 s + 30 s cleanup allowance.

## 5. Executed commands and results

**Environment:** macOS 27.2.1 arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0, the existing `.venv`, and Docker Desktop 29.9.3.
- **Scratch:** `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l3`, logs in `$S/runs`.
- **Options:** every command spells out `-p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$S/runs/<name>-tmp"`.

| Selection | Result |
| --- | --- |
| Whole suite, Docker available (final code, after the pre-review corrections) | **2015 passed (1921 before L3 + 94 new)** |
| Whole suite, `PATH=/usr/bin:/bin` (no Icarus; Docker still found at its bundled path) | **1920 passed, 95 skipped. Every skip is "iverilog and/or vvp not found on PATH": the usual 91 plus the 4 host-M1 comparisons; the Docker tests still ran** |
| Whole suite, `PYTHONPATH=<sdk-hidden>` | **1891 passed, 124 skipped. Every skip is "optional Anthropic SDK ('live' extra) not installed"; the L3 tests need no SDK** |
| Whole suite, `VC_ISOLATION_TESTS=off` | **1990 passed, 25 skipped. Every skip is "isolation tests disabled (VC_ISOLATION_TESTS=off)": all 25 integration cases skip cleanly, and the 69 unit cases still run** |
| The two L3 files | **94 passed, 32.2 s** |
| After the runs | **0 labelled worker containers; no `.pytest_cache`; 0 host HDL processes** |

**Revert pairs** (`$S/reverts.py` on `$S/tree`, a synced copy). The baseline of 81 cases passes; the host-M1 comparison is deselected there because the tree runs without Icarus on PATH.

| Removed | Caught by | Result |
| --- | --- | --- |
| `--network none` only | create-argv unit test | 1 failed |
| `--network none` and its inspect check | network probe on Docker | 3 failed |
| `--read-only` only / and its check | unit / identity probe | 1 failed / 2 failed |
| `--cap-drop ALL` only / and its check | unit / identity probe | 1 failed / 3 failed |
| `no-new-privileges` only / and its check | unit / identity probe | 1 failed / 3 failed |
| no-swap `--memory-swap` only / and its check | unit / memory probe (600 MB no longer OOM-killed) | 1 failed / 2 failed |
| `--pids-limit` only / and its check | unit / pids probe | 1 failed / 3 failed |
| scratch size and its check | scratch probe | 3 failed |
| the model-generated gate | unit (`no_launch` guard) | 1 failed |
| the reviewed-fixture restriction | unit | 1 failed |

All 15 rows were caught, and no container was left afterwards.

**Rows added after the pre-review corrections** (unit tests, the same harness):

| Removed | Result |
| --- | --- |
| Each call capped by the time left | 1 failed |
| Removal armed before `docker create` | 8 failed |
| Fixed cleanup allowance | 2 failed |
| `runc` runtime check | 1 failed |
| IPC mode `none` check | 2 failed |

**Total: 20 of 20 caught.**
- **`--user` alone is not in the matrix:** it duplicates the image's `USER 10001`, so removing only the flag changes nothing. Removing it together with the user check would need a different image, and the identity probe would catch that.
- **Changed since the first matrix:** after these corrections only the unit tests were rerun on the earlier rows. The probe rows exercise `create_argv` and `check_container`, which changed only by the two added checks. A removed flag alone is caught by the exact-argument test, and the inspection check would also refuse it at runtime. Removing both the flag and its check is caught by the kernel-level probe, so the probes are not vacuous.

## 6. Limitations

- **Qualification is self-reported until Codex verifies it.** It covers this Mac and this Docker Desktop version only. Any new host, runtime version, image ID or worker change needs requalification.
- **Process facts come from inside the same container as the candidate.** The trusted worker reports exit codes, timeouts and durations. The host independently bounds the whole container (wall deadline, OOM flag, removal), and the verdict comes only from the host's rule.
- **Isolation strength:** Docker Desktop runs one Linux VM, and containers share its kernel. This is not a VM per run. Seccomp is the runtime default and was not reviewed rule by rule.
- **Memory accounting:** scratch tmpfs pages count toward the 512 MiB memory limit, so a candidate that fills scratch can be OOM-killed earlier than expected. That fails closed as `infrastructure_error`.
- **Single demo host:** Q05 for other team machines remains open (LD-P19).
- **Network devices:** the network namespace lists inactive tunnel devices (`gre0`, `sit0` …) besides `lo`. No traffic leaves (network probe).
- **The image:** the build's package dependencies resolve at build time, so the built image ID, not the Dockerfile text, is the pinned identity. Rebuilding may give a different ID, which then needs requalification.
- **Fixture coverage:** only adder4 fixtures exist, so other tasks are unqualified. Large-output (log truncation) behaviour is covered by the unit envelope tests only, not by a real fixture.
- **Not done:** Python 3.10 and Linux hosts were not tested.
- **The live path:** `verify_isolated` is not yet wired into the live service. That, and the decision to fill the registries, are L4 and team work.

## 7. Next step and ownership

The ROADMAP claim "M3 live demo L3 — isolated Icarus backend and Q05 profile proposal" is **released**.

**Next:** Codex's independent review and qualification check, `M3L3_ISOLATION_REVIEW_R1.md`.

**After that:** the team decides on adopting LD-P19. Only a separately reviewed change may then add policy "1" and the profile digest to the registries, before L4 relies on them.

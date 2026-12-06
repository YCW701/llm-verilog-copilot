# M3 Live Demo L3 Independent Isolation Review R1

**Date:** November 30, 2026  
**Milestone / round:** M3 live demo, L3 isolated Icarus worker and proposed Q05 qualification, R1  
**Reviewer:** Codex, independent of the implementation and submitted tests  
**Verdict: CHANGES REQUIRED.** **Critical C1** and **Important I1–I3** must be corrected before Q05 adoption or L4 reliance. **Minor N1** concerns the caller-provided output directory. Do not populate the execution-policy/profile registries on the basis of this review.

The normal Docker qualification tests pass, including the resource/privilege/network controls. Additional independent probes expose host-side evidence, identity and cleanup defects. This is not a claim of a demonstrated container escape or an incorrect-RTL functional pass: the false-pass reproductions use the valid reviewed fixture with injected infrastructure faults. The production model-generated RTL gate remains closed.

Reviewed [handoff R1](M3L3_ISOLATION_HANDOFF_R1.md), [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), L1 contracts, shared specification/architecture/decisions and applicable earlier reviews. Review-only changes are this report, index and required roadmap entries. No application/test/fixture/configuration or historical report was edited. No build, pull, installation, real credential, paid API request, model-generated RTL execution, policy adoption, commit, push or tag change occurred.

## 1. Snapshot, runtime and preservation

HEAD is `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; L3 is uncommitted working-tree code. Submitted source hashes match the handoff:

| File | SHA-256 |
| --- | --- |
| `sandbox/Dockerfile` | `3a19411c23a477f1e65d12ca15b6723ea32aaafd875e3f85419e115cb27a87e8` |
| `sandbox/worker.py` | `b9beacd9cdc8f34e876d79734cd2996bc9303da822452cd5aa16c959669bf795` |
| `tools/isolation.py` | `d894c450f6876b08f13d2cb1ec061b74ca73613703dd3f9586eeb14db485a13e` |
| `tools/isolated_simulation.py` | `8fe5662ee8579f32df560d3776e7251229081b9e8f191742dcf1e08ed85573f4` |

The last two paths are under `src/verilog_copilot/`. Relative to the last L2b review inventory, only the seven new submitted L3 files and DECISIONS/index/roadmap updates were present; nothing was removed. Earlier source, contracts, budget amounts, trusted fixtures and historical reports are preserved. `ADOPTED_EXECUTION_POLICIES` and `QUALIFIED_EXECUTION_PROFILES` remain empty.

Read-only/local-runtime checks independently confirmed:

- Engine **`docker 29.9.3 linux/arm64`**, CLI `/Users/ycw/.docker/bin/docker`, local per-user Unix socket.
- Existing worker image ID **`bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a`**.
- Proposed profile digest **`01d3127cec0cee165cda1a2a4c26cd2d3b56a1a146b9c6ceb7a09c13b71e523f`**.
- Worker bytes copied from a **stopped**, temporary image container match the reviewed `sandbox/worker.py` SHA exactly. That container was removed without starting it. No image was rebuilt/pulled.
- No labelled worker container was present at the initial inventory. Normal qualification tests check removal at module exit; post-review inventory is retained with the evidence.

Evidence directory: **`/private/tmp/capstone-m3l3-review.1lngisyw`**, called `S` below. It contains file/ref inventories, logs/XML, independent probe source, `real-profile-probe.json`, image-worker comparison and cleanup evidence. Scratch files are local evidence, not committed artifacts.

## 2. Independently executed tests

Existing macOS environment, Python 3.14.6, pytest 9.2.0, host Icarus 13.0 and the existing Docker image with Icarus 11.0. No installation or other-host qualification is claimed.

All pytest commands use literal options, with the selection/environment variants listed below:

```sh
S=/private/tmp/capstone-m3l3-review.1lngisyw
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output goes to matching `<name>.log`. Existing signal tests and Docker socket access required execution outside the filesystem sandbox. Actual Docker suites were serialized to avoid overlapping their global labelled-container teardown assertion. The Docker-disabled suite could run independently.

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite, existing Docker/image and host Icarus | **2015 passed**, 134.07 s | `full` |
| Entire suite, `VC_ISOLATION_TESTS=off` | **1990 passed, 25 skipped**, 105.13 s; skips identify disabled isolation tests | `docker-off` |
| Entire suite, `PATH=/usr/bin:/bin`; bundled Docker CLI still available | **1920 passed, 95 skipped**, 68.02 s; all skips identify missing host Icarus, including four new host comparisons | `no-icarus` |
| `tests/unit/test_isolation.py`, `PYTHONPATH="$S/sdk-hidden"` with a scratch SDK stub raising `ImportError` | **69 passed**; no optional SDK needed | `hidden-unit` |
| `$S/test_review_probes.py`, final `--basetemp "$S/probes-final-tmp"`, XML/log `probes-final.*` | **12 defect-assertion failures, 1 valid control passed**, 0.21 s | `probes-final` |

An earlier 11-case version of the scratch probe is superseded by the final 13-case run; counts are not added together. Claude's full SDK-hidden suite, timing experiment, rebuild reproducibility and 20 safeguard-revert rows were read but **not independently rerun**. The full passing suite includes all 69 submitted unit and 25 real-Docker cases; they are not claimed as another independent 94-test run.

All verification inputs were the reviewed synthetic fixtures. Qualification controls use the existing trusted worker's probe modes, including attempted external connections/DNS from the restricted container and bounded memory/process/scratch tests. No real API key or model-produced design was used. The separate runtime-mismatch experiment below ran only `correct.v` and confirmed cleanup.

## 3. Critical finding

### M3L3-R1-C1 — Failed Docker attach/capture can still produce a receipted pass

**References:** `isolation.py:315`–318, `CliResult.ok` at `:110`; `isolated_simulation.py:268`–284 and `:340`–355.

`launch` copies only stdout and the truncation flag from `docker start --attach`. It discards that CLI process's capture errors, nonzero exit, signal and other failure evidence. `_final_state` subsequently supplies the **container's** exit status. A normal container exit is not a substitute for a successful host capture/attach operation.

**Independent reproduction:** use the real launcher and verifier over a fake Docker CLI, retaining the actual host-selected nonce, valid inspected limits, correct fixture, matching tool versions, passing checker line and successful removal. Change only the attach process record:

| Attach process fault | Actual verifier outcome |
| --- | --- |
| `capture_errors=["scripted capture close error"]` | **pass / none**, receipt present |
| CLI exit code **125** | **pass / none**, receipt present |
| CLI terminated by signal **9** | **pass / none**, receipt present |

The same setup without the injected fault passes its control. These are infrastructure-integrity false passes, not a test of wrong RTL's functional behavior. They violate the explicit rule that capture/tool infrastructure failure must never count as a pass.

**Fix first:** retain/propagate the Docker attach `ProcessResult` or equivalent failure evidence in `LaunchResult`. Require successful spawn, exit, capture and output bounds before allowing a verification pass. Return `unknown / infrastructure_error` for failed attach/capture while still attempting cleanup. Distinguish pre-start refusal from post-start failure so receipts and “nothing ran” claims remain truthful. Do not merely add a worker JSON flag or trust the container exit code. Add the three host-capture regressions plus timeout/truncation and successful controls.

## 4. Important findings

### M3L3-R1-I1 — Receipts trust the supplied runtime identity rather than the actual engine

**References:** `isolation.py:272`–318 (`launch`), `:372`–380 (`proposed_profile`); `isolated_simulation.py:148`–151 and `:342`–348; LD-P19's runtime/host qualification claims.

The actual engine version is queried when **constructing** a proposed profile, but it is not compared with the supplied profile during verification. `check_container` checks the low-level runtime string `runc`; it does not bind the engine version/platform or demo-host identity in the qualification profile to the daemon receiving this launch.

**Independent real-Docker reproduction:** derive the matching proposed profile, confirm its expected digest, then change only `runtime_version` to **`docker 0.0.0 linux/amd64`**. Keep the existing pinned image and reviewed `correct.v`; no gate is changed. `check_execution_profile` accepts its structure. On the actual **29.9.3/linux-arm64** engine, verification returns **pass / none**, `check_isolated_result` returns no problems, and the receipt endorses the altered profile digest **`11449c8fe7c597f42bed88b7af2da7c6fb46e5ebb2b59e52ed341a698ddd29a4`**. No worker container remained. See `real-profile-probe.json`. A separate fake-daemon probe also shows that verification never asks for its mismatching server version.

**Consequence:** the claim that a runtime upgrade/different host automatically requires requalification is not enforced by this backend. The current model-output registries are empty, so this is **not a current production gate bypass**. It becomes material when L4 trusts populated registries and these receipts. We did not test a second machine; lack of single-host binding is a source/design concern, distinct from the directly reproduced engine-version mismatch.

**Fix:** validate the actual runtime version/platform within the bounded launch path and bind qualification to the intended trusted runtime/host evidence. Reject mismatches/unavailable identity before starting. For the proposed single-host policy, define how that host/daemon qualification is recognized; do not infer it from caller-supplied profile labels or a shared profile digest alone. Keep the solution small—a reviewed local qualification record/binding is sufficient; no distributed attestation service is requested. Update LD-P19's enforcement claims and add actual mismatch/upgrade controls before adoption.

### M3L3-R1-I2 — A cleanup exception skips removal and can mask cancellation

**Reference:** `isolation.py:319`–324 and `:328`–345.

The outer `finally` performs `_final_state` and then `_remove` sequentially. If state inspection raises, removal is never attempted. Likewise, an error in the removal call can prevent its confirmation call. Timeouts represented as normal `ProcessResult`s are covered, but thrown I/O errors or a signal during cleanup are not isolated.

**Independent reproductions:**

- Inject `PermissionError` only in the final state-inspection call. Observed calls stop at `[image inspect, create, container inspect, start, container inspect]`: **neither `rm` nor `ps` is called**.
- Interrupt start with `KeyboardInterrupt`, then inject that same state-read error. **PermissionError replaces the interruption**, and removal is skipped.

These cleanup fault probes use a fake CLI, so they do not deliberately leave an actual container running. The normal real-Docker cleanup tests pass; the defect is the untested exceptional path.

**Fix:** make best-effort force-removal independent of collecting final state, and confirmation independent of the removal command's reporting. Preserve the primary exception/cancellation and record cleanup uncertainty rather than asserting success. Keep each cleanup attempt within the documented allowance and do not hide cleanup failure behind a pass. Add state-read, remove and confirmation exceptions, cancellation-plus-cleanup-failure and normal timeout controls. “Guaranteed removal” should be qualified: with an unavailable daemon, the host can guarantee bounded attempts and fail closed, not that an unreachable runtime actually removed anything.

### M3L3-R1-I3 — Malformed worker process facts escape normalization or are accepted

**References:** `isolated_simulation.py:232`–250 and `:354`–357; `isolation.py:402`–411.

`_process` partially checks process facts, then converts duration to float. It accepts boolean durations (`bool` is an `int`) and non-finite values. Some contradictions are discovered only by final result validation, which labels foreign malformed evidence as a **host bug** and raises. The claimed strict JSON decoder uses ordinary `json.loads`, accepting duplicate keys and non-finite JSON constants.

**Independent reproductions:**

| Envelope mutation | Observed behavior |
| --- | --- |
| Compile duration `NaN` | Raises `IsolationError` from final consistency validation, rather than returning normalized infrastructure failure |
| Compile exit absent with no signal/timeout/spawn error | Same escaping “host bug” outcome |
| Compile exit 0 **and** signal 9 | Same escaping “host bug” outcome |
| Compile duration **`true`** | Converted to 1.0; **pass / none** |
| Duplicate `compiled_output` key in the JSON object | Accepted; **pass / none** |

**Fix:** strictly decode the envelope (reject duplicate keys/non-finite constants) and validate canonical typed process facts, finite durations, exclusive exit/signal/timeout/spawn states, counts and truncation semantics before constructing/publishing evidence. Reuse the existing strict JSON and process-validation logic where appropriate. Malformed worker/runtime input should return `unknown / infrastructure_error` with sanitized diagnostics and truthful cleanup/receipt state; reserve “host bug” assertions for actual internal invariant errors. Keep integer-negative-exit canonicalization deliberate, and never coerce a boolean into valid numeric evidence. Add all five cases and valid controls.

## 5. Minor finding

### M3L3-R1-N1 — Caller output-directory precondition is not enforced

**Reference:** `isolated_simulation.py:225`–227 and imported-log reads at `:328`–332.

The docstring requires an existing **empty** output directory, but the API does not check it and writes logs with `Path.write_bytes`, following an existing destination symlink and overwriting files. In the independent probe, `out/compile.stdout.log` points to an outside scratch sentinel; verification truncates that sentinel to empty bytes. No container is involved in the overwrite.

This probe deliberately violates the documented caller precondition. It demonstrates missing fault containment for reused/nonprivate caller directories, **not a container escape or model-controlled output path**; therefore it is Minor for the current internal qualification API.

**Recommendation:** before launch, require a plain, appropriately empty/private output directory; publish allowlisted fixed logs exclusively without following existing symlinks. Normalize collisions/I/O failures into infrastructure outcomes and retain prior evidence. A small existing exclusive-write pattern is sufficient. Add a reused-file/symlink sentinel test before L4 accepts general run directories. Fix now or explicitly retain this precondition obligation for the integrating caller.

## 6. What the independent normal tests establish

- All nine reviewed candidate fixtures produce the expected isolated outcomes; admitted correct/syntax/mismatch/hang cases are compared with host M1. Icarus 11.0/13.0 parity here is **adder4 fixture evidence**, not benchmark qualification.
- Identity tests observe non-root uid/gid 10001, zero capability sets, no-new-privileges and seccomp filter mode, read-only root, restricted mounts and absence of provider variables/runtime socket paths.
- Network, 256 MiB scratch, 64-process and 512 MiB no-swap tests include successful controls and rejected/limited counterparts. Normal host-deadline and interruption tests remove their containers.
- Image ID, requested flags and inspection deviations are checked. The worker file in the existing image independently matches source.
- The model-output gate and reviewed-fixture restriction are retained. No model-generated candidate ran; no production policy/profile was adopted.

This is useful qualification evidence. It does not compensate for C1's discarded capture failure, I1's missing live identity binding or I2's exceptional cleanup gap. No general sandbox escape resistance, seccomp rule-by-rule audit, per-run VM isolation, Linux-host qualification or reproducible rebuild was independently established. Worker process facts still originate inside the same container as the candidate; that disclosed limitation remains.

## 7. Decision and action handoff

**LD-P19: Modify; do not adopt yet.** Retain the simple pinned-image/non-root/no-network/resource-limited container design and its successful normal controls. Correct host-side evidence validation, identity binding and cleanup, then repeat qualification on this actual host. Keep all other hosts and model-generated RTL blocked. Single-host demo qualification is a reasonable proposed scope, but the team must confirm it and the implementation must accurately enforce the chosen scope.

Prioritized corrections for Claude Code:

1. **C1:** propagate Docker attach/capture failures and prevent any pass on them.
2. **I2:** independently attempt bounded removal/confirmation despite state-read errors; preserve primary cancellation/error.
3. **I1:** bind actual runtime identity and qualification evidence, rejecting the reproduced mismatching engine profile.
4. **I3:** normalize strict JSON/process-fact failures before constructing a valid result.
5. **N1:** protect the output directory/files, or explicitly document/track the integrating caller's obligation.

Use exact-file ownership claims and small correction batches; preserve worker/checker bytes and existing gates unless a separately reviewed change is necessary. Save `M3L3_ISOLATION_HANDOFF_R2.md` with issue-by-issue status, exact changes, tests and limitations; update the index and release ownership. Do not rewrite this report or the first handoff.

**Next re-review acceptance:** C1 fault cases must yield unknown infrastructure outcomes, not pass; cleanup fault cases must make independent bounded removal attempts while retaining the original exception; actual engine/profile mismatches must be refused; malformed envelope/process cases must normalize without false validity; the valid control and normal real-Docker fixtures/security controls must still pass. Reproduce no-Icarus and Docker-disabled behavior, verify no leftover review containers, and demonstrate new regressions discriminate against this exact snapshot. N1 can be fixed or explicitly deferred with a private-empty-output precondition enforced by L4. No paid call or model-generated RTL is needed to verify these corrections.

L2b/offline approvals remain unchanged. L3/Q05 is **not technically approved**; L4 must not rely on it yet. Live smoke/Q02, proposal adoption and physical FPGA G1/AC13–AC14 remain outstanding.

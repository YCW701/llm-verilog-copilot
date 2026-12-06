# M3 Live Demo L3 Independent Correction Review R2

**Date:** November 30, 2026  
**Milestone / round:** M3 live demo, L3 isolated Icarus corrections and host qualification, R2  
**Reviewer:** Codex; independent of this implementation and submitted tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — reviewed L3 backend and the specific daemon-bound profile on this demo host.**

Original **M3L3-R1-C1, I1, I2, I3 and N1 are independently verified fixed** for their reported reproductions. No original blocking issue remains. One new Minor follow-up concerns late host log-write errors. The current gate remains closed: technical qualification **does not adopt Q05 or authorize filling the registries**. Team approval and a separately reviewed enablement change are still required before production model-RTL execution.

Reviewed [handoff R2](M3L3_ISOLATION_HANDOFF_R2.md), [review R1](M3L3_ISOLATION_REVIEW_R1.md), the live-demo plan and shared contracts. This task edited review documentation only. No application/test/fixture/configuration or historical report was changed. No image build/pull, installation, real credential, paid API request, model-generated RTL execution, policy adoption, commit, push or tag change occurred.

## 1. Snapshot and qualification identity

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review applies to the uncommitted working tree. Source hashes match the handoff:

| File under `src/verilog_copilot/tools/` | SHA-256 |
| --- | --- |
| `isolation.py` | `cdbc8e044aae4dc90c03f769cda2f706ebe509cf0278717bf4f1dbbe3758ad9d` |
| `isolated_simulation.py` | `259e538c832929e78adb257c0d3ece8786abb890821bb159677299002e6b9f49` |

The inventory comparison with R1 shows only these two source files, two L3 test files, DECISIONS/index/roadmap changes and the new handoff. No file was removed. The worker/Dockerfile/image, L1 contracts, process runner, L2b/offline code, budget/profile limits, trusted fixtures and historical reports remain unchanged.

**Independently verified profile:**

- Profile: `docker-desktop-icarus-v1`, policy version `1`.
- Runtime: `docker-desktop daemon a891c321-e764-4601-9158-4ccb514bb081`.
- Engine/platform: `docker 29.9.3 linux/arm64`.
- Existing image ID: `bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a`.
- **Profile digest: `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952`.** This supersedes the earlier identity-unbound `01d3127c…` proposal for future adoption; historical records remain intact.

Only this actual daemon/engine/image combination was qualified. Other hosts, engine versions, images and Python/platform combinations are not approved by this review. The daemon identity is the trusted local daemon's own report; it is not cryptographic remote attestation.

Evidence directory: **`/private/tmp/capstone-m3l3-r2-review.piue_lib`**, called `S` below. It holds inventories/ref snapshots, logs/XML, adapted-probe source/diff, the late-write probe, real profile checks and cleanup evidence. These are local evidence, not committed artifacts.

## 2. Independently executed tests and experiments

Existing macOS environment: Python 3.14.6, pytest 9.2.0, host Icarus 13.0, Docker Desktop engine 29.9.3 and the existing worker image with Icarus 11.0. Every actual verification uses reviewed synthetic fixtures. Security probes run the existing trusted worker; no model-generated RTL or real API key is involved.

All pytest commands use literal options and the selections/environment variants below:

```sh
S=/private/tmp/capstone-m3l3-r2-review.piue_lib
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching `<name>.log`. Actual Docker suites were serialized so their labelled-container teardown checks did not overlap. The Docker-disabled suite could run independently. Docker/socket and existing signal tests used the necessary sandbox exception; nothing was installed or downloaded.

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite, Docker and host Icarus available | **2057 passed**, 154.79 s | `full` |
| Entire suite, `VC_ISOLATION_TESTS=off` | **2029 passed, 28 skipped**, 123.46 s; skips identify disabled isolation tests | `docker-off` |
| Entire suite, `PATH=/usr/bin:/bin`; bundled Docker still available | **1962 passed, 95 skipped**, 79.41 s; every skip identifies missing host Icarus, including four host comparisons | `no-icarus` |
| `tests/unit/test_isolation.py`, `PYTHONPATH="$S/sdk-hidden"` with a scratch SDK stub raising `ImportError` | **108 passed**, 0.46 s; optional SDK not required | `hidden-unit` |
| Original unchanged `/private/tmp/capstone-m3l3-review.1lngisyw/test_review_probes.py` | **10 passed, 3 failed**; the three stop at the newly enforced identity refusal, explained below | `unmodified` |
| `$S/test_identity_adapted_probes.py` | **13 passed**, 0.20 s; identity fixture adapted, assertions unchanged | `adapted` |
| `$S/test_extra_io.py` | **1 failed**, 0.14 s; new Minor R2-N1 below | `extra-io` |

The full suite includes all **108 unit + 28 real-Docker L3 cases**; this is not another separately executed 136-test selection. Claude's whole-suite SDK-hidden run, old-source test matrix and safeguard reverts were read but **not independently rerun**. No performance benchmark, Python 3.10 run, Linux-host test or clean rebuild is claimed.

### Why the original probe needed an identity-fixture adaptation

The original file's fake daemon always reports `999.0.0 linux/amd64`, including for its nominal passing control and cleanup cases. Correct I1 enforcement now refuses that daemon before create/start. Thus its three failures are the control and the two tests that expected post-start cleanup/interruption; they do not establish residual C1/I2 defects.

The original SHA is **`ad35af21426ff369768cc22da5ed083406a8e95d7cb825e0161dce2b26b8fb8e`** and the file is unchanged. A scratch copy was adapted only to:

1. Answer the newly required `docker info` daemon query with the profile's test identity.
2. Report the profile's matching version for normal/fault scenarios.
3. Select the wrong-version answer explicitly in the runtime-mismatch test.

**No assertion was removed or weakened.** `probe-adaptation.diff` records the changes. The valid control reaches pass; capture/exit/signal faults reach attach and normalize to infrastructure failure; cleanup probes reach their intended state/remove paths; malformed-envelope and output-sentinel assertions still pass. This avoids crediting early identity refusal as proof that a later fault was fixed.

### Real-Docker profile checks

An independent script constructs the current profile, asserts its exact `f7a96dc7…` digest, and runs reviewed `correct.v` in three fresh output directories:

| Profile | Observed result |
| --- | --- |
| Actual daemon and engine | **pass / none**, receipt present, four allowlisted logs, cleanup confirmed |
| Same profile with engine `docker 0.0.0 linux/amd64` | **unknown / infrastructure_error**, no receipt, no imported logs |
| Same profile naming `review-other-daemon` | **unknown / infrastructure_error**, no receipt, no imported logs |

All structured-result checks and leftover-container checks pass. See `real-profile-probes.json`. The production policy/profile registries are asserted empty during this experiment. The real integration suite also covers engine/daemon refusals and the actual profile identity.

## 3. Original issue closure

| Original finding | Status and verified mechanism |
| --- | --- |
| **M3L3-R1-C1 — attach/capture failure could pass** | **Fixed.** `LaunchResult` retains `attach` and `started`; `_finish` at `isolated_simulation.py:321`–324 rejects missing/failed attach, spawn/capture errors, timeout, signal and nonzero exit. The container's own status no longer substitutes for successful host capture. The adapted independent capture/exit/signal probes return unknown infrastructure results, retaining a valid normal pass. Permanent tests also cover missing attach and never-started cases. |
| **M3L3-R1-I1 — runtime identity not bound** | **Fixed for this host/profile.** `launch` compares the actual daemon ID and engine/platform with the supplied profile before create, within the overall deadline (`isolation.py:329`–343). The new digest binds both values. The independent real mismatches that passed at R1 are now refused; a matching control succeeds. |
| **M3L3-R1-I2 — cleanup skipped / primary cancellation masked** | **Fixed.** `_cleanup` (`isolation.py:383`) attempts state, force removal and confirmation independently. Ordinary errors fail closed; cleanup cancellation is delayed until remaining steps were attempted, and the original exception wins. Adapted original probes pass; permanent tests cover all three cleanup steps, interruption during cleanup and two interruptions. Removal is accurately described as bounded attempts/confirmation, not a guarantee against an unreachable daemon. |
| **M3L3-R1-I3 — malformed facts accepted or escape** | **Fixed for the reported cases.** Strict JSON rejects duplicate keys/non-finite constants; `_process` validates non-boolean finite duration, canonical exclusive endings, positive signals, sizes and truncation before construction. All five original malformed-data assertions pass with structured unknown infrastructure outcomes. Permanent tests cover additional related mutations. A final internal consistency assertion remains reserved for true internal faults. |
| **M3L3-R1-N1 — output precondition / overwrite** | **Fixed for the reported overwrite/collision cases.** `verify_isolated` rejects a missing, nonempty or symlinked output directory before launch. `_write_new` uses exclusive, no-follow creation, preserving existing files/sentinel targets. The independent sentinel and permanent direct-writer tests pass. Late write failure is a narrower new follow-up below, rather than an overwrite regression. |

The normal real-Docker qualification controls also pass again: reviewed fixture outcomes and host parity, model-output gate, no network beyond loopback, non-root/capability/seccomp/environment checks, scratch/process/memory bounds, host deadline and interruption cleanup. `sandbox/worker.py`, Dockerfile and image are unchanged from the version whose image/source identity was verified at R1. No failed control was relaxed and no gate registry was populated.

## 4. New non-blocking finding

### M3L3-R2-N1 — Minor: a late imported-log write error escapes as raw OSError

**Status:** verified, unresolved follow-up for L4 integration. **References:** `isolated_simulation.py:231`–239 and `_finish`'s exception handling after `_process`.

`_write_new` normalizes failure to **open/create** a log into `ValueError`, but the subsequent buffered `handle.write`/close is outside that guard. `_finish` catches malformed-data exceptions, not an `OSError` from this write. Later imported-file hashing has a similar expectation of readable local files.

**Independent reproduction:** use a valid passing fake launch with cleanup already confirmed. Wrap the real `os.fdopen` file handle so its `write` raises a scripted `OSError`; keep all staging, exclusive creation and other paths unchanged. `verify_isolated` raises the raw error rather than returning a structured unknown infrastructure outcome. `extra-io.log/xml` records the failure.

**Impact/severity:** expected disk/write errors are poorly normalized for the future live controller, but this occurs after container cleanup, does not overwrite a prior file, bypass a gate or produce a pass, and does not reopen the original capture false-pass. Hence Minor, not a blocker to the observed isolation qualification.

**Recommendation:** normalize late log write/close/hash I/O errors into the existing infrastructure/error contract, or explicitly handle the backend's I/O exception at the L4 boundary and persist an unknown infrastructure stop with partial evidence. Preserve cancellation and original errors; do not reinterpret missing logs as a design failure or pass. Add a low-level write/close failure test and cover it before L4 claims complete failure-path handling. This requires no storage framework or worker rewrite.

## 5. Profile adoption, limitations and next bounded task

**LD-P19 recommendation:** technically acceptable for the independently tested **`f7a96dc7…` daemon-bound profile on this Mac**, with the revised cleanup/evidence semantics. Team adoption remains pending. Do not adopt the older identity-unbound digest, automatically qualify another daemon/image/version, or infer an account/host security guarantee beyond the tested controls. A Docker reinstall/reset/upgrade that changes the bound identity requires requalification.

The engine/daemon identity is reported over the trusted local Docker socket. Containers share the Docker Desktop Linux VM kernel; this is not a VM per run. Default seccomp was observed in filter mode, not audited rule by rule. Worker process facts remain inside-container reports, now strictly checked alongside host attach/container evidence. Host timing/cleanup overhead and other platforms remain qualification limits; the bounded-attempt cleanup wording is retained.

**L4 can proceed under its own exact-file claim**, with R2-N1 included in its integration error handling. Before any real model RTL executes, the team must adopt the concrete Q05 policy/scope and a **separately reviewed change** must enable the approved policy/profile registries. This review leaves both empty and does not perform that adoption or enablement. Keep the M1 gate, model provenance, trusted checker boundaries and no-host-fallback rule intact.

Separately, Q02 account/quota/data readiness and the authorized live text-only smoke evidence remain due. Live inference, repair integration, webpage/rehearsal and physical FPGA G1/AC13–AC14 are not completed by L3 qualification. Adopted spending policy LD-D4 and earlier offline/L2b approvals remain unchanged.

**Follow-up acceptance:** inject a real late log write/close fault and verify the backend/controller records unknown infrastructure failure, retains partial artifacts and confirmed cleanup, and never passes. Preserve the adapted 13-case controls, exact daemon/engine rejection, strict process/envelope validation, exclusive output publication and normal real-Docker qualification tests. Any registry enablement or material runtime/worker change needs its own handoff and review. No paid call or model-generated RTL is needed for the remaining correction.

# M3 Live Demo L3 Registry Enablement — Independent Review R1

**Date:** December 1, 2026  
**Milestone / round:** M3 live demo L3, LD-D5 registry enablement, R1  
**Reviewer:** Codex, independent of this implementation and submitted tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — exact LD-D5 single-Mac Icarus registry enablement.**

No blocking enablement defect was found. The code enables exactly the adopted policy and independently qualified profile. It preserves the reviewed launcher, host evidence checks, admission screen, trusted fixtures, and M1's separate model-output refusal. This approves the registry change, not completion of L4, a live-model demonstration, other execution hosts, synthesis, or FPGA acceptance.

Reviewed [registry handoff R1](M3L3_REGISTRY_HANDOFF_R1.md), [isolation review R2](M3L3_ISOLATION_REVIEW_R2.md), [LD-D5](../DECISIONS.md#ld-d5--single-mac-q05-icarus-execution-policy-adopted-november-30-2026), and the shared project/live-demo contracts. Historical reviews and handoffs remain unchanged. This review edits only this report, its index, and the required roadmap ownership/current-status entries. No application/test/configuration/fixture edits, model-generated RTL execution, paid API call, installation, image build/pull, commit, push, or tag change occurred.

## 1. Reviewed snapshot and change scope

HEAD is `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. The review applies to the uncommitted working tree, not a new commit.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_models.py` | `d84e24129e60978d351085171169ccf44a623afd9097f05380cee34db69dba76` |
| `tests/unit/test_live_models.py` | `36374462d50668969352eb6203e4fbba8a7f11b36fbaf881d1b1b56246454845` |
| `tests/unit/test_isolation.py` | `322b93409cd09d4dcde67a7ef0a032dd0787f090e250977fcd218692a0ad4869` |
| `tests/integration/test_isolated_icarus.py` | `a06165c133d40c32bcf6c9487a5f0bb9c43d6f243645b4cc28d03f1bc471e675` |

The preserved pre-enablement `live_models.py` was hash-checked against the previous independent inventory. Its diff is only the two registry initializers and their comment (`live_models.py:666`–678). Removing those two assignments from the old/new ASTs produces identical trees. No executable logic, signatures, default-argument wiring, authority rules or repairability rules changed.

The enabled values are exactly:

```python
ADOPTED_EXECUTION_POLICIES = frozenset({"1"})
QUALIFIED_EXECUTION_PROFILES = frozenset({
    "f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952"
})
```

That digest binds `docker-desktop-icarus-v1`, policy `"1"`, daemon `a891c321-e764-4601-9158-4ccb514bb081`, engine/platform `docker 29.9.3 linux/arm64`, worker image `bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a`, the recorded Icarus versions and all profile controls. It is the corrected LD-D5 profile, not the superseded identity-unbound profile.

`tools/isolation.py`, `tools/isolated_simulation.py`, `sandbox/`, the image inputs, fixtures and earlier application modules match the prior reviewed inventory. M1 `tools/simulation.py` also matches HEAD. The three submitted test-file diffs match the handoff: necessary old empty-registry assertions are updated, explicit empty-registry coverage is retained, and 17 tests are added. No checker, expected RTL behavior, existing worker-control test or historical report was relaxed.

## 2. Acceptance checks

| Requirement | Independent assessment |
| --- | --- |
| Adopt only LD-D5 policy/profile | **Met.** Exact registry-content assertions pass; reconstructing the adopted profile reproduces its digest; actual-host qualification test passes without skipping. |
| Other profiles remain refused before execution | **Met.** Submitted tests cover 13 variations; 20 additional reviewer variations exercise the actual verifier, checking no launcher call, receipt, process or imported artifact. A different daemon/engine is also still refused by the unchanged real launcher tests. |
| Enabled path retains model origin and host authority | **Met with a fake launcher.** Reviewer control reaches the real verifier, keeps `model_generated`, emits the correct bound receipt, and passes authority checks only with matching host context. Altered candidate hash, trusted files, checker count, profile and empty registries are rejected. This is not real model execution. |
| No false pass from forged or incomplete evidence | **Met for tested cases.** Additional enabled-profile probes keep forged checker nonce, host capture errors and failed cleanup as unknown, never pass. The 13 previous fault probes also pass unchanged. |
| M1's gate and reviewed backend stay intact | **Met.** Hash/AST comparisons and the executable M1 refusal regression confirm no broadened host execution path. |
| Tests detect the intended enablement | **Met.** Current focused tests pass; the same tests with the hash-verified pre-enablement module yield 19 expected failures and 352 passes. |
| Review-only and no paid/model execution scope | **Met.** Real Docker tests use reviewed synthetic fixtures/worker probes. Enabled model-origin tests use fake launchers. No live credentials or provider request is needed. |

The integration change from unconditional model-output blocking to **unqualified-profile** blocking is correct after adoption. The permitted profile must now pass the gate, while altered profiles remain blocked. Requiring an unconditional refusal would contradict LD-D5. The positive enabled test uses a fake launcher deliberately; it does not establish a live baseline.

## 3. Independently executed evidence

Evidence directory: `/private/tmp/capstone-l3-registry-review-llsj6qqx` (`S` below). It contains before/after inventories and Git refs, source/test diffs, pytest logs/XML, reviewer probe source, the isolated old-source copy, and final preservation/cleanup checks. These are local scratch evidence, not committed artifacts.

Existing environment: macOS arm64, Python 3.14.6, pytest 9.2.0, host Icarus 13.0 and the previously qualified Docker Desktop/worker image. Nothing was installed, built or downloaded. Suites using Docker were serialized; the Docker-disabled suite could overlap. Docker/socket and existing process-cleanup tests used the necessary sandbox exception.

The common command was:

```sh
S=/private/tmp/capstone-l3-registry-review-llsj6qqx
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Stdout/stderr was redirected to the matching log. The environment/selection substitutions were:

| Selection / environment | Independently observed result | Evidence |
| --- | --- | --- |
| Full suite, Docker and host Icarus available | **2074 passed**, 142.38 s | `full.log/xml` |
| Full suite, `VC_ISOLATION_TESTS=off` | **2046 passed, 28 skipped**, 110.00 s; skips identify deliberately disabled isolation tests | `docker-off.log/xml` |
| Full suite, `PATH=/usr/bin:/bin`; Docker Desktop still available | **1979 passed, 95 skipped**, 69.00 s; all skips identify missing host Icarus | `no-icarus.log/xml` |
| `tests/unit/test_isolation.py tests/unit/test_live_models.py`, with `PYTHONPATH="$S/sdk-hidden"` | **371 passed**, 0.68 s; scratch `anthropic` module raises `ImportError` | `hidden-unit.log/xml` |
| `$S/test_registry_probes.py` | **24 passed**, 0.12 s; independent probes described above, fake launcher only | `probes.log/xml` |
| `/private/tmp/capstone-m3l3-r2-review.piue_lib/test_identity_adapted_probes.py` | **13 passed**, 0.13 s; previous identity-adapted fault assertions unchanged | `adapted.log/xml` |
| Focused unit files with `-o pythonpath="$S/old-src"` | **19 failed, 352 passed**, 0.91 s, expected discrimination against hash-verified empty-registry source | `old-confirmed.log/xml` |
| `/private/tmp/capstone-m3l3-r2-review.piue_lib/test_extra_io.py` | **1 failed**, 0.09 s; reproduces deferred M3L3-R2-N1 below | `late-io.log/xml` |

The full suite includes the focused unit cases and all 28 real-Docker integration cases; these are not another separately executed 399-case selection. Claude's entire SDK-hidden suite and additional mutation/revert matrix were read but **not independently rerun**. Optional-SDK absence was independently checked only for the 371 focused units.

**Old-source experiment correction:** the initial shadow-copy attempt used `PYTHONPATH` alone; pytest's configured `pythonpath = ["src"]` took precedence and it ran current code (371 passes). That attempt is retained as `shadow-path-attempt.*` but excluded from the sensitivity claim. The corrected command explicitly overrides pytest's path with `-o pythonpath="$S/old-src"`; its failure messages show the empty registries, giving the 19 failures above. The scratch package has only `live_models.py` replaced, and a scratch symlink supplies unchanged fixture inputs. No repository file was reverted.

**Actual-host recheck:** after both Docker-enabled suites completed, `isolation.proposed_profile` reproduced the exact adopted `f7a96dc7…` digest and the real default `execution_gate` returned no blocking reason. The final labelled-container listing was empty (`actual-profile.json`). This was metadata/cleanup inspection, not a model-RTL run.

## 4. Prior issues and remaining findings

| Issue | Status in this review | Evidence / action |
| --- | --- | --- |
| M3L3-R1-C1 — attach/capture false pass | **Fixed, closure retained** | Backend unchanged from approved R2; original fault assertions and additional enabled-profile capture probe pass. |
| M3L3-R1-I1 — actual runtime/profile binding | **Fixed, closure retained** | Binding implementation unchanged; exact digest adopted; real host positive test and real mismatching-identity rejection tests pass. |
| M3L3-R1-I2 — exceptional cleanup | **Fixed, closure retained** | Cleanup implementation unchanged; prior cleanup/cancellation probes pass; enabled-profile failed cleanup cannot pass. |
| M3L3-R1-I3 — process/envelope validation | **Fixed, closure retained** | Strict validation unchanged; original malformed-fact probes pass. |
| M3L3-R1-N1 — output-directory precondition | **Fixed, closure retained** | Exclusive-output implementation unchanged; original sentinel/symlink probe passes. |
| M3L3-R2-N1 — late imported-log I/O | **Deferred, still verified unresolved; Minor** | Prior write-fault probe reproduces raw `OSError`; handle during L4, as LD-D5 already requires. This change does not claim to fix it. |

### M3L3REG-R1-N1 — Minor: current-state comments still claim empty registries

**Verified references:** `tools/isolated_simulation.py:10`–11 states Q05 is open and both registries are empty; `tests/integration/test_isolated_icarus.py:10` gives that as the reason no model RTL executes; `docs/contracts/live_demo_v1/README.md:11` says no profile is qualified because the registry is empty. Related comments in `live_models.py:21`–22 and `tests/unit/test_live_models.py:437` describe the former state.

**Consequence:** contributors can misunderstand the actual execution boundary after this deliberate enablement. These comments do not change executable policy; the exact-content and refusal tests pass. This is non-blocking documentation cleanup.

**Recommendation:** in the next claimed documentation/code-comment update, describe LD-D5's one enabled profile and explain that real-runtime tests avoid model execution by using reviewed fixtures and an unqualified model-origin negative case. Mark L1 descriptions explicitly historical. Preserve historical reports and placeholder JSON examples; the examples still must not be described as actual runs. No new framework or interface refactor is needed.

### Carried M3L3-R2-N1 — Minor: late imported-log write errors

**Reference:** `tools/isolated_simulation.py:231`–239 (`_write_new`) and `_finish`'s exception handling around `_process`. Creation errors are normalized, but a buffered write/close `OSError` escapes. The independent prior probe wraps an actual file handle's write and still fails with that raw error.

**Impact:** no false pass or isolation bypass; cleanup has already completed. The future controller nevertheless needs a truthful infrastructure stop and partial-evidence handling. Before L4 claims complete failure-path coverage, catch/normalize these errors at the backend or service boundary, preserve cancellation, and test write/close failure without relabeling it as an RTL defect. This remains a bounded integration obligation, not a reason to block the narrow registry change.

## 5. Next task, limits and follow-up acceptance

**Claude may proceed to L4 under its own exact-file claim.** Use the approved isolated backend, retain actual model provenance and host-supplied authority context, implement linked live storage/inspection/controller/CLI integration, and include M3L3-R2-N1 handling. Test first with fake API transport and the real isolated backend as specified by the live-demo plan. No host fallback or expansion of the qualified registry is permitted by this approval.

Q05 is adopted and the narrow enablement is now technically reviewed. This does not resolve Q02 account/quota/data readiness, adopt unrelated pending live-limit/schema/UI proposals, authorize an unassigned paid rehearsal, or claim a live result. Live tests still follow the explicit assignment, readiness and spending rules. L5 webpage, L6 rehearsal, and required physical FPGA G1/AC13–AC14 remain outstanding.

Qualification remains host/daemon/engine/image-specific. Default seccomp and Docker Desktop's shared Linux VM kernel retain the previously recorded limits. A reset/upgrade, new image or another host needs separate qualification and reviewed registry changes. Synthesis and vendor FPGA tools are not qualified by this Icarus policy.

**L4 review acceptance:** correct origin and exact profile/receipt/context binding; no extra inference or retries; refusal without execution on unqualified runtime; bounded repair and infrastructure/unknown stops; late write/close errors recorded with partial artifacts; legacy reader/M1 isolation; offline integration tests plus separately labeled, explicitly authorized real inference evidence when available. Do not equate a fake-launcher pass with actual live verification or full M3 completion.

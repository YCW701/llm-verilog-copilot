# M3 Live Demo L4a — Independent Service Review R1

**Date:** December 1, 2026  
**Milestone / round:** M3 live demo L4a, isolated verification and live repair service, R1  
**Reviewer:** Codex, independent of this implementation and submitted tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — L4a service/writer/feedback and the prior backend fix, on the tested host.**

No blocking defect was found in this slice. The service connects live-origin generation to the adopted isolated backend and bounded repair without broadening M1's gate. Prior M3L3-R2-N1 is independently verified fixed; the named M3L3REG-R1-N1 documentation corrections are verified. One Minor follow-up is to persist the combined adapter/mock-HTTP/real-worker regression exercised by this reviewer. **L4b inspection and CLI, actual live inference, L5/L6 and FPGA acceptance remain incomplete.**

Reviewed [handoff R1](M3L4A_SERVICE_HANDOFF_R1.md), [registry review R1](M3L3_REGISTRY_REVIEW_R1.md), [isolation review R2](M3L3_ISOLATION_REVIEW_R2.md), the shared project contracts, [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md) and LD-D4/LD-D5/LD-P20–LD-P23 in [DECISIONS](../DECISIONS.md). Technical review does not adopt the new proposals or authorize an unassigned paid call.

This review changed only this report, the review index and roadmap ownership/current-status entries. No application/test/fixture/configuration edits, installation, image build/pull, real API key, paid request, real model output, commit, push or tag change occurred. Docker executions used **reviewed synthetic fixture RTL**, including fixtures delivered through fake providers or mocked HTTP and labelled `model_generated` to exercise the production gate. That is offline integration evidence, not actual model performance.

## 1. Scope and snapshot

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review covers the submitted uncommitted working tree.

| Application file | Reviewed SHA-256 |
| --- | --- |
| `live_service.py` | `94a2e03d71cceb602c88adf708634e7b9ac5ef23b0839f7066b0692495d33caa` |
| `live_storage.py` | `8dc18b49cd1a79489d0b9153c87024ce4371f82eb9cb796bfc53c6e3997867e6` |
| `live_feedback.py` | `1d5e47d72b3db42d977620c655de88f4af84ee6947b5864d120052e91a583d30` |
| `tools/isolated_simulation.py` | `10bc00ae4bc60c782da80a677b6702fe10d4cf6e48adae1f763d9d4be6c1e65e` |
| `live_models.py` | `263e11b7f1e9ab440add0b6606d6a898c9221d613ad674fe73025ddc8ee4352f` |

Paths are relative to `src/verilog_copilot/`. Hash comparisons with the preceding independent inventory match the handoff's changed-file scope. The supplied pre-L4a source/test copies were themselves hash-verified before diffing. `live_models.py` and the existing Docker integration file have identical executable ASTs after removing module docstrings; the existing model tests change only a comment.

The launcher `tools/isolation.py`, worker/Dockerfile, CLI, offline feedback/prompts/controller/records and trusted fixtures are unchanged. LD-D5's exact policy/profile registries and M1's separate refusal remain intact. The final actual-host metadata check reproduces profile digest `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952`; no labelled worker containers remain.

The L4a/L4b split is reasonable: this slice exposes the Python service and writer; L4b must add the live reader, legacy-reader refusal checks and CLI. The current `live-generate` command still has no host verifier and does not silently turn into verified generation.

## 2. Acceptance assessment

| Review criterion | Independent result |
| --- | --- |
| Host-owned context and pre-reservation gate | **Met.** `live_service.py:136`, `:198`, `:336`: a qualified host verifier is required before spend reservation. Configuration names a profile but cannot construct authority; missing/altered profiles and mismatched task/profile IDs are refused. |
| Origin and authority binding | **Met.** `live_service.py:628` reads back allowlisted logs as bounded regular files, checks their hashes, and binds definite outcomes to pinned trusted files, checker count and the measured profile. Bad evidence becomes the host's own unknown infrastructure result and cannot trigger repair. Fixture bytes remain model-origin when supplied through the live provider boundary. |
| Bounded inference, repair and stops | **Met in tested cases.** One token-count and one inference per attempt, no retries; repair requests use `generate_repair`. Pass, repetition, exhaustion, insufficient time/artifacts, blocked execution and non-repairable unknowns stop correctly. Zero-repair configuration sends one inference only. Verification time/cleanup reserves are kept before inference (`:178`, `:458`, `:690`). |
| Feedback privacy and architecture | **Met.** `live_feedback.py` reuses the reviewed sanitizer, without relabelling isolated records or importing tool/provider/storage execution. Only eligible candidate-line diagnostics survive; mismatch feedback contains aggregate counts. Sentinels and the run nonce do not reach repair requests. Provider-specific code stays in the adapter; launches remain in tools. |
| Artifacts and failure handling | **Met within the writer contract.** `live_storage.py:134`, `:156`, `:205`: repair requests, feedback, listed logs and isolated records are stored per attempt; result publication retains exact inventory/hash and hard-budget checks. Cancellation leaves an open reservation/no completion. Publication errors leave an incomplete run and settle known usage instead of inventing a design result. Reading/inspection is L4b. |
| Prior late-log I/O error | **Fixed.** `isolated_simulation.py:238`, `:244`, `:393`: open/write/close errors normalize to `LogWriteError` and unknown infrastructure outcome; completed log pairs are listed, partial files are not imported as evidence; cancellation propagates. The service rechecks actual files before relying on a result. |
| Legacy and live evidence claims | **Met for L4a.** Existing CLI/offline source is preserved and tests pass. Real containers consume reviewed fixtures, not actual generated model output. No actual inference or live repair claim is established here. |

The byte/artifact allowances are conservative prechecks, with publication as the hard cap. The documented heavy-JSON-escaping case may still produce a storage error/incomplete run rather than a graceful budget-stop result. This is a disclosed limitation, not evidence of a budget bypass or false pass. Do not describe these estimates as a universal guarantee of completion.

## 3. Independently executed checks

Evidence directory: `/private/tmp/capstone-l4a-review-uwgcdmqp` (`S`). It contains inventories/ref snapshots, diffs, pytest logs/XML, reviewer probe source, a scratch old-backend package and final Docker cleanup evidence. These are local scratch artifacts, not committed results.

Existing environment: Python 3.14.6, pytest 9.2.0, macOS arm64, host Icarus 13.0 and the adopted Docker Desktop/worker image. Docker-enabled suites and supplemental Docker checks were serialized. The Docker-disabled suite could overlap. No dependency was installed and no image was built/pulled. Necessary sandbox exceptions permitted local Docker and existing process-cleanup tests.

Common command, with the environment and selections below:

```sh
S=/private/tmp/capstone-l4a-review-uwgcdmqp
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to the matching log.

| Selection / environment | Independent result | Evidence |
| --- | --- | --- |
| Full suite, Docker and host Icarus | **2135 passed**, 145.60 s | `full.log/xml` |
| Full suite, `PATH=/usr/bin:/bin`; Docker still available | **2040 passed, 95 skipped**, 76.92 s; all skips identify missing host Icarus | `no-icarus.log/xml` |
| Full suite, `VC_ISOLATION_TESTS=off` | **2103 passed, 32 skipped**, 110.83 s; all skips identify deliberately disabled isolation tests | `docker-off.log/xml` |
| SDK hidden via scratch `anthropic` module raising `ImportError`; `test_isolation.py`, `test_live_verify.py`, `test_live_feedback.py`, `test_live_service.py`, `test_live_models.py` | **467 passed, 16 skipped**, 6.58 s; skips identify missing optional SDK | `hidden.log/xml` |
| `$S/test_review_probes.py` | **20 passed**, 4.10 s; fake provider/launcher, actual service/backend/writer | `probes.log/xml` |
| Previous identity-adapted fault probes plus unchanged original late-write probe | **14 passed**, 0.23 s | `prior.log/xml` |
| Same previous 14 probes with hash-verified pre-L4a backend only | **1 expected failure, 13 passed**, 0.28 s; raw late-write OSError returns on the old backend | `old-backend.log/xml` |
| `$S/test_sdk_worker.py`: actual adapter/SDK, mocked HTTP, actual isolated worker | **3 passed**, 5.88 s | `sdk-worker.log/xml` |

The full suite includes all 515 handoff-focused tests; those 515 were not separately rerun as another selection. Claude's whole-suite SDK-hidden run and eight mutant matrix were read but **not independently rerun**. SDK absence was independently checked for the 483 focused tests above. No real API call, measured model success rate, benchmark evaluation, other-host qualification, FPGA build or minimum-Python-version run is claimed.

### Additional probe details

The 20 reviewer assertions use submitted scripted input/worker helpers, but independently exercise new conditions against the actual service:

- Ten cases replace a backend log with a FIFO, directory, symlink, oversized file or missing file, for both pass and compile-error claims. The service returns a published unknown infrastructure result, makes no repair, and imports none of the bad evidence; FIFO reads do not hang.
- Eight cases inject actual buffered write/close failures for each of the four imported logs. The service publishes infrastructure stops with only valid listed evidence, confirmed backend cleanup and settled known-usage records.
- A zero-repair configuration sends exactly one inference and creates no repair request.
- An isolated-publication storage exception leaves no `result.json` and retains known-usage ledger settlement.

The three supplemental SDK/worker checks connect **actual `AnthropicProvider` and SDK → MockTransport → actual service → actual isolated worker**. They cover correct-first generation, syntax-error then repair, and mismatch then repair. Each uses reviewed fixture text returned by mocked SSE, a fake test key and network/host-HDL guards. Count/message HTTP call order, inference totals, model-origin receipts, cleanup and private-term absence in repair payloads are asserted. Usage/cost fields from mocked HTTP are simulated test inputs, not actual billed usage.

For the old-backend discrimination run, `-o pythonpath="$S/old-src"` explicitly overrides pytest's configured source path. Only `tools/isolated_simulation.py` is replaced with its hash-verified previous version (`259e538c…`); scratch fixture links preserve the original inputs. No repository source was reverted.

## 4. Issue tracking and finding

| Prior issue | Status | Independent evidence |
| --- | --- | --- |
| M3L3-R2-N1 — late imported-log I/O | **Fixed** | Original reviewer probe now passes and fails on the exact old backend; eight additional service-level write/close cases pass. |
| M3L3REG-R1-N1 — named stale empty-registry statements | **Fixed at the referenced locations** | The backend/model module statements, integration docstring, named test comment and contract-example status now distinguish LD-D5's enabled profile from historical L1/placeholder state. Historical reports and JSON examples are preserved. This is not a blanket rewrite of all older planning text. |
| M3L3-R1-C1/I1/I2/I3/N1 | **Fixed, closure retained** | Launcher unchanged; original 13 fault assertions, current worker-control tests and final host identity/cleanup checks pass. |

### M3L4A-R1-N1 — Minor: preserve combined adapter/worker regression coverage

**Verified references:** `tests/integration/test_live_verify_icarus.py:103` uses a scripted provider, including its repair test at `:161`; `tests/unit/test_live_verify.py:51` also uses a scripted provider. The existing actual-SDK service test is generate-only (`tests/unit/test_live_service.py:188`). Thus submitted tests cover the relevant halves separately, while this review's three combined tests remain scratch-only.

**Consequence:** the current combined workflow works, independently verified above, but a later repair-payload/adapter/service change could break the joint path without the same persistent regression protection. This is a test-maintenance gap, not an observed functional failure or a reason to block L4a.

**Recommendation:** during L4b's claimed integration-test work, retain at least a compile-error → sanitized repair → pass test using the real adapter with mocked HTTP and the qualified real worker. Assert bounded request counts, live request settings, lineage, host-bound evidence and no private material in the actual outbound repair payload. Continue clear optional-SDK/runtime skip reasons and network guards. No real key, paid call or new framework is required.

## 5. Next bounded task and acceptance

**L4b may proceed under a new exact-file claim:** live run inspection, explicit legacy-reader refusal tests, and the verify-isolated CLI path using the measured host verifier and shared service. Preserve one runtime/provider policy and LD-D4/LD-D5 limits; do not duplicate repair logic in the CLI. Include the non-blocking combined regression above.

Before approving full L4, independently verify the reader's strict schemas, bounded/no-symlink reads, manifest/config/request/response/candidate/feedback/receipt/log/result cross-bindings, candidate lineage, inventory/hashes, handling of incomplete runs and refusal to treat deserialized evidence as new execution authority. Check the public CLI's configuration, refusal/no-spend ordering, exits, cancellation, recorded stops and preservation of offline commands.

LD-P20–LD-P23 remain technical proposals pending the appropriate adoption; this review recommends the host-context, time-reserve, evidence-binding and sanitizer approach within the recorded limitations. It does not silently convert all live-demo proposals into team decisions. Q02 account/quota/data readiness and an explicit budgeted assignment still precede actual inference. The live webpage, rehearsal and real-model evidence remain pending. Required FPGA G1/AC13–AC14 and unqualified synthesis/vendor-tool execution are unchanged.

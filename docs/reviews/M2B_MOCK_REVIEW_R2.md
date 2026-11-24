# M2-B Correction Verification — Round 2

Date: **November 16, 2026** (America/New_York)  
Milestone: **M2-B**, including M2-C's delivered public-task/registry prerequisite  
Reviewer: **Codex**  
Verdict: **APPROVED WITH NON-BLOCKING ISSUES** — this slice only  
Previous review: [M2B_MOCK_REVIEW_R1.md](M2B_MOCK_REVIEW_R1.md)  
Correction handoff: [M2B_MOCK_HANDOFF_R2.md](M2B_MOCK_HANDOFF_R2.md)

## 1. Independent result

**M2B-R1-I1 is fixed.** The registry now converts filesystem `OSError` failures into `RegistryIntegrityError`, allowing the unchanged mock provider to return its normalized, bounded `INTERNAL_ERROR` response. The original six failing fault cases now pass. An actual unreadable copied fixture also returns an error record instead of raising. Additional independent resolve/stat/read, cancellation and message-bound checks pass.

No new Critical or Important finding was identified in this bounded correction. The inherited minor version-log collision remains deferred. This approves the public task, reviewed registry, prompt/request builder and mock-provider slice for dependent offline work. **It does not approve a complete M2 or establish an end-to-end generation path.** Extraction/interface algorithms, generation storage, controller/CLI and replay remain unimplemented.

This review changes documentation only. Application code, tests, fixtures, pins, example JSON, earlier reports/handoffs, personal instructions and Git references are preserved. No dependency installation, live API call, generated-RTL execution, implementation of later slices, commit, push or tag change is performed.

## 2. Reviewed source and preservation

Local working tree on `main`, HEAD **`726ceafc5b09e4ed8ba352a556ca60731f4b93bc`**. The correction and earlier M2 work remain uncommitted; approval is for this inspected snapshot, not a claim of remote publication.

Corrected `src/verilog_copilot/benchmarks/generation_registry.py` SHA-256:

```text
e9331c728a81305e8b6c2ea230af76fb32d01c4c2b5e6fc8806c7fc493c46793
```

Independent hash comparison against the R1 review snapshot finds only three implementation/test files changed: the registry loader, `tests/unit/test_generation_registry.py`, and `tests/unit/test_providers.py`. The following source files remain byte-identical to the hashes published in R1:

- `providers/mock.py`: `f11ea37e6c36bf9db3d48d9ac09ffe7f59e47b0768c10fe662fb44b08b4992ab`
- `providers/base.py`: `7fe27e55697d1e99df9dc3d14f11821f9e00aa8d8258a0eb9305838b9b610cb3`
- `prompts.py`: `32026ea5de5a0fe60e4a07507eece07e2c7cffa555deb6bd38effd8c21f049a3`
- `benchmarks/local_tasks.py`: `da3eec5c6d62ab406084952ddb52db8f2437d7aa98430bda69d53fef4c035652`

All fixture files/pins, M2-A model/configuration and their tests are unchanged from R1. A separate `git diff --quiet HEAD --` check passes for the original M1 fixture/checker files, tool modules, CLI, RTL screen, storage, private fixture adapter, project configuration, contract JSON and example builder. Existing generation schema **1**, M1 schema **3**, adopted decisions and origin gate are preserved.

## 3. Independently executed checks

Environment: macOS, existing `.venv`, **Python 3.14.6**, **pytest 9.2.0**, **Icarus 13.0**, non-root user. No dependencies were installed. All pytest commands used `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.

| Command / check | Independent result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2b-r2-with-20261116` | **588 passed**, 0 skipped, **31.10 s**, exit 0. Includes real Icarus fixture checks and real unreadable-file tests. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2b-r2-without-20261116` | **540 passed, 48 skipped**, **5.01 s**, exit 0. All skips identify missing `iverilog`/`vvp`; skips are not passes. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs tests/unit/test_generation_registry.py tests/unit/test_providers.py tests/unit/test_local_tasks.py tests/unit/test_prompts.py --basetemp /private/tmp/capstone-m2b-r2-yrdo6l_h/pytest-focused` | **106 passed**, **0.36 s**, exit 0. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2b-r1-gqpbawqa/test_independent_m2b.py --basetemp /private/tmp/capstone-m2b-r2-probes-20261116` | **8 passed**, **0.05 s**, exit 0. These are the original six negative cases and two controls, unchanged. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2b-r2-yrdo6l_h/test_extra_io.py --basetemp /private/tmp/capstone-m2b-r2-yrdo6l_h/pytest-extra-corrected` | **5 passed**, **0.06 s**, exit 0. Resolve error, explicit stat error, bounded read error, cancellation propagation and long-error truncation through the provider. |
| The R1 real unreadable-fixture reproduction, run independently on a temporary copy | **Passed:** `error / internal_error`, one invocation, null raw text and valid `check_response`; no escaping `PermissionError`. Permission restored in `finally`. |
| Registry/provider tests against reconstructed, hash-verified R1 source | **11 failed, 76 passed**, **0.34 s**, exit 1 as expected; details below. |

Extra-probe setup correction: an initial probe expected `Path.is_file()` to call the patched `Path.stat()` before the explicit stat. That assumption is false on this Python version, producing one probe-assertion failure with four passes. After targeting the actual explicit stat call, all five pass. This was a reviewer test assumption, not an implementation defect or a weakened product assertion.

Not executed: live API, arbitrary/model-generated RTL, other platforms or privileged users, extraction/interface algorithms, generation storage/controller/replay integration, benchmark campaigns, synthesis or FPGA programming. These remain outside this correction's implementation and evidence.

## 4. Fix and regression evidence

**Locations:** `generation_registry.py:124` documents the loader boundary; filesystem operations are inside the `try` beginning at `:139`, with the narrow `except OSError` at `:148`. The original exception is chained as the cause. Hash/size and strict decoding checks still run after successful bounded reading. `providers/mock.py:87` retains its existing `RegistryIntegrityError` handler; it was not rewritten.

Permanent coverage:

- `tests/unit/test_generation_registry.py:228`: permission, vanished-file and generic open failures; original exception preserved as `__cause__`.
- `:239`, `:245`, `:258`, `:268`: read, stat, symlink-loop and real unreadable-file cases.
- `:281`: cancellation remains unconverted.
- `tests/unit/test_providers.py:211`, `:221`, `:239`, `:253`: normalized open/read/real-permission errors and valid/tampered controls. Assertions cover one call, null raw text/hash/size, bounded error text and a valid response record.

The original real-file failure now returns:

```text
status = error
error.code = internal_error
calls = 1
message = registry integrity failure: response for 'raw-correct' could not be read: PermissionError: Permission denied
```

The R1 report contains the full reproducible temporary-file example. Rerunning that operation no longer raises. The five extra independent probes additionally verify the provider path for resolve/stat/read errors, no swallowed `KeyboardInterrupt`, a read bound of pinned size + 1, and a 500-character normalized-message cap. They do not execute response text.

For test sensitivity, only the loader function was reverted in a copied package. The reconstructed old registry hash exactly equals R1:

```text
ba3b4ae2b652493074e314c3c7ee7ee8dafd10275f4ca8f1f06a8cc42a35a46a
```

Executed command:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider --noconftest \
  -o pythonpath=/private/tmp/capstone-m2b-r2-yrdo6l_h/old-source \
  -q -rs tests/unit/test_generation_registry.py tests/unit/test_providers.py \
  --basetemp /private/tmp/capstone-m2b-r2-yrdo6l_h/pytest-old-source
```

All **11 failures are behavioral**, not absent-symbol failures: six loader failures and five provider failures among the new regressions. Normal/cancellation/symlink-loop controls may already pass on old code; they are guards, not evidence that the old defect existed. Unlike Claude's scratch run, this run used the original checkout's test files and Git-attribute check, so it has **76 passes and no Git skip**, rather than 75 passes/1 skip. The old package's fixture tree was copied unchanged to its expected scratch location. No repository source was replaced.

## 5. Findings and prior-issue disposition

| Issue | Severity | Status | Independent evidence |
| --- | --- | --- | --- |
| **M2B-R1-I1** fixture I/O failures escape normalized response | Important | **Fixed** | Original six fault cases, real unreadable file, additional error/cancellation controls and regression sensitivity above. |
| **M2A-R4-N1** adopted-status labels | Minor | **Fixed, retained** | Already closed in M2-B R1; relevant source/tests are unchanged by this correction. |
| **M2A-R1-I1–I4/N1**, **M2A-R3-I1** | Important/Minor | **Fixed, retained** | Model/configuration implementation and tests unchanged since R1; full current suite passes. Earlier scratch probes for these issues were not separately rerun in this round. |
| **FU-M1-2 / M1-R3-N2** verdict docstring | Minor | **Fixed, retained** | Unchanged from the earlier verified snapshot. |
| **FU-M1-1 / M1-R3-N1** same-basename version-log collision | Minor | **Deferred** | Original tool code unchanged. Separate fix still required before relying on explicit wrapper paths with identical basenames. Not a blocker for these qualified offline tools or M2-C/D. |

**New Critical/Important findings: none.** No additional refactor or framework is recommended.

Remaining limits are unchanged: fixture containment is not a race-proof host sandbox; injected test registries are not trust authorities; fixture expected outcomes are not measured controller results; packaging assumes the source-checkout/editable workflow. The controller must still derive origin from the closed registry, exact bytes and linked provenance. Model-generated execution stays blocked pending adopted/validated Q05 isolation. Technical slice approval neither authorizes live API access nor establishes professor-checkpoint completion.

## 6. Acceptance and next bounded assignment

| Re-review requirement from R1 | Disposition |
| --- | --- |
| Unreadable/disappearing/general-I/O cases normalize at loader/provider boundaries | **Met**, including real file permissions and direct fault injection. |
| Read/stat/resolve failures normalize; diagnostics bounded; cause retained | **Met** for independently executed probes and permanent tests. |
| No retry/fallback execution; cancellation propagates | **Met** within the tested synchronous provider contract. |
| Normal/tampered controls, pins, M1/M2-A contracts and origin gate preserved | **Met** by tests, snapshot hashes and preservation diff. |
| Honest handoff, test/skip results, history preservation and released implementation ownership | **Met**. This report provides independent closure. |

The next implementation work is now **remaining M2-C and M2-D**, under new exact-file claims:

1. **M2-C — Role 3, cross-review Role 2:** implement deterministic raw/single-fenced extraction and ANSI-only interface checks in the assigned `rtl.py` boundary with `tests/unit/test_rtl_generation.py`. Preserve M1 screen behavior and original fixtures. Record exact byte spans/hashes and line endings; reject ambiguity/truncation without rewriting. Distinguish definite mismatch from unsupported legal forms. A valid header/body syntax error must remain available for later M1 compilation. Claim individual new fixture/registry files separately before adding malformed/truncated/encoding cases.
2. **M2-D — Role 4, cross-review Role 1:** implement the small `generation_storage.py` coordinator and `tests/unit/test_generation_storage.py` using existing storage primitives and adopted records. Preserve raw response/candidate evidence, IDs/hashes, exclusive writes, containment and partial-failure evidence. Keep the verifier directory new and empty; do not introduce verdict selection or controller behavior into storage.
3. C/D may proceed with disjoint ownership. Serialize shared model, registry, documentation and ledger changes; the plan's path list is not an editing claim. Save unique implementation handoffs and obtain independent reviews before integration.
4. Then **M2-E controller/CLI**, followed by **M2-F replay**. Run response/candidate/link checks together, independently resolve origin, preserve M1 public verification semantics and count one call/zero retries/repairs. Full **M2-AC1–AC12** remain the milestone gate; they are not all satisfied by M2-B approval.

No M2-C/D application work is performed by this verification task. Final checks passed: **109 local documentation links/anchors**, source-reference bounds, `git diff --check`, and pre/post file hashes plus Git refs. Only this new review and the seven claimed active documentation files changed in this task. Documentation ownership is released in ROADMAP. No commit or push is authorized by this report.

# M2-B Prompt, Mock and Registry Review — Round 1

Date: **November 16, 2026** (America/New_York)  
Milestone: **M2-B**, including **M2-C's public-task/registry prerequisite**  
Reviewer: **Codex**  
Verdict: **CHANGES REQUIRED**  
Implementation handoff: [M2B_MOCK_HANDOFF_R1.md](M2B_MOCK_HANDOFF_R1.md)  
Prior contract review: [M2A_CONTRACTS_REVIEW_R4.md](M2A_CONTRACTS_REVIEW_R4.md)

## 1. Independent result

The implementation supplies the promised public `adder4` task, closed hash-pinned fixture registry, provider protocol, deterministic mock and public-only prompt/request builder. The scope is appropriately small, uses the existing dataclasses/configuration, preserves M1, and adds no dependencies or live calls. The registry design and Role 3 custodianship are already recorded in DECISIONS; a named student is still pending.

The reported suite results are independently confirmed: **573 passed**, or **525 passed / 48 explicitly labeled skips without Icarus**; the new slice's **91 tests pass**. One Important issue is not covered: fixture filesystem failures can escape `MockProvider.generate()` instead of becoming the promised normalized error response. An actual unreadable copied fixture produces `PermissionError`, and six focused fault probes fail. This is **M2B-R1-I1**, requiring a small correction before M2-B technical approval and controller integration.

No Critical finding or demonstrated trusted-execution bypass was found in this slice. Passing registry evidence recognizes reviewed bytes; it does not establish origin or authorize execution. **M2 remains incomplete**: no extraction/interface algorithm, generation storage coordinator, controller, `generate` CLI or replay adapter exists. No generated candidate was executed by these reviewer probes.

The review changes documentation only, including current status that the handoff identified as stale. It preserves implementation, tests, trusted fixtures, response fixtures, example JSON, historical reports/handoffs, personal instructions and Git history. No dependency installation, commit, push, tag change, M2-C/D implementation or live API call is performed.

## 2. Snapshot and review coverage

Reviewed local working tree on `main`, HEAD **`726ceafc5b09e4ed8ba352a556ca60731f4b93bc`**, with uncommitted M2-A corrections and the new M2-B slice. These results do not establish that the reviewed source has been committed or published.

| Source | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/benchmarks/local_tasks.py` | `da3eec5c6d62ab406084952ddb52db8f2437d7aa98430bda69d53fef4c035652` |
| `src/verilog_copilot/benchmarks/generation_registry.py` | `ba3b4ae2b652493074e314c3c7ee7ee8dafd10275f4ca8f1f06a8cc42a35a46a` |
| `src/verilog_copilot/providers/base.py` | `7fe27e55697d1e99df9dc3d14f11821f9e00aa8d8258a0eb9305838b9b610cb3` |
| `src/verilog_copilot/providers/mock.py` | `f11ea37e6c36bf9db3d48d9ac09ffe7f59e47b0768c10fe662fb44b08b4992ab` |
| `src/verilog_copilot/prompts.py` | `32026ea5de5a0fe60e4a07507eece07e2c7cffa555deb6bd38effd8c21f049a3` |

Read the shared specification/collaboration rules, architecture, adopted decisions, roadmap/ownership, team responsibilities, M2 plan, prior review, latest handoff, all six new source files, four new test modules and the registry/fixture relationships. Checked `.gitattributes`, existing compatibility evidence and the actual available suite.

Independent compatibility checks:

- `models.py` and `config.py` behavior ASTs, excluding docstrings, equal the model/config snapshots independently saved at R4. The M2A-R4-N1 adoption-label cleanup has no behavior change in those modules. Current source/test labels reflect adoption; the previous issue is closed. The handoff's separate four-file AST claim is not substituted for independent evidence.
- `git diff --quiet HEAD --` over original `tests/fixtures/adder4`, contract JSON files, the example builder, `cli.py`, `rtl.py`, `storage.py`, `tools/`, `benchmarks/local_fixtures.py` and `pyproject.toml` exited **0**. M1 runtime/checker/fixtures and approved illustrative JSON are unchanged.
- `git check-attr text -- tests/fixtures/generation/adder4/*.response` reports **`text: unset` for all nine files**. Pin/file equality and candidate-byte relationships pass the focused tests. Expected future outcomes are still expectations, not executed extractor/controller results.
- All 15 previous independent M2-A negative/control probes pass on the current code, retaining the earlier provenance and record-consistency closures.

## 3. Independently executed checks

Environment: macOS, existing `.venv`, **Python 3.14.6**, **pytest 9.2.0**, **Icarus 13.0** available on the normal PATH. No packages were installed. Pytest commands used `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.

| Command / check | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2b-r1-with-20261116` | **573 passed**, 0 skipped, **29.31 s**, exit 0. Includes real-Icarus M1 tests. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2b-r1-without-20261116` | **525 passed, 48 skipped**, **4.69 s**, exit 0. Every skip identifies missing `iverilog`/`vvp`; skips are not passes. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_local_tasks.py tests/unit/test_generation_registry.py tests/unit/test_prompts.py tests/unit/test_providers.py --basetemp /private/tmp/capstone-m2b-r1-gqpbawqa/pytest-focused` | **91 passed**, **0.35 s**, exit 0. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2b-r1-gqpbawqa/test_independent_m2b.py --basetemp /private/tmp/capstone-m2b-r1-gqpbawqa/pytest-probes` | **6 failed, 2 passed**, **0.08 s**, pytest exit 1. All six failures are two layers of the same I/O-normalization defect; controls pass. Output saved in scratch `probes.log`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2a-r3-original-probes-20261116.py /private/tmp/capstone-m2a-r3-replay-probes-20261116.py --basetemp /private/tmp/capstone-m2b-r1-gqpbawqa/pytest-prior-probes` | **15 passed**, **0.06 s**, exit 0. |
| Real copied fixture with mode `000`, restored in `finally` | **Reproduced:** `PermissionError [Errno 13] Permission denied`; `mock.calls == 1`, no response returned. Only a temporary copy was changed. |
| Preservation diff, Git attributes and `git diff --check` | Passed. Final documentation/preservation checks are recorded at handoff below. |

The six new negative cases inject `PermissionError`, `FileNotFoundError` after the pre-read checks, and generic `OSError` at the registry module's `open` call. Each error is tested through the loader (expected `RegistryIntegrityError`) and through the provider (expected normalized `INTERNAL_ERROR` response). All escape. A valid default mock and an injected arbitrary-content case that cannot obtain closed-registry trust evidence are the two passing controls.

The real unreadable-file check corroborates the fault injection without mocking. The stat/resolve/read variants are additional paths identified by source inspection; their complete runtime regression matrix has not yet been executed. The handoff's seven mutation experiments were **reported by Claude and not independently rerun**; they are not counted as this review's test evidence.

Not executed: extraction/interface behavior, candidate storage/controller/replay integration (not implemented), live API calls, arbitrary/model-generated RTL, non-macOS platforms, benchmark scores, synthesis or FPGA programming. Probe scripts remain local scratch artifacts; the important reproduction is included below and should become a permanent regression.

## 4. Findings

### M2B-R1-I1 — Fixture I/O exceptions bypass the normalized provider-error contract

**Severity: Important — fix before M2-B approval and M2-E integration. Verified.**

**Locations:** `src/verilog_copilot/benchmarks/generation_registry.py:134`, `:139`, `:141` and `:142`; `src/verilog_copilot/providers/mock.py:87`–`:90`. The provider contract in `src/verilog_copilot/providers/base.py:3` promises normalized provider-side failures rather than escaping exceptions.

**Cause:** `load_response_text()` explicitly raises `RegistryIntegrityError` for known policy/hash/encoding checks, but does not wrap filesystem `OSError` failures from path resolution, stat, open or read. `MockProvider.generate()` catches only `RegistryIntegrityError`. A file can be present and have the correct pinned size yet be unreadable, disappear between stat and open, or fail during I/O.

**Observed consequences:** a legitimate typed request increments the provider call count, then raises without a `GenerationResponse`. The future controller cannot rely on the adapter contract to save a normalized failed attempt. Without another guard, this can become a traceback or incomplete run rather than `unknown` / `provider_error`. No false pass was observed, and no executing-controller behavior is claimed.

**Concrete reproduction** from the root with `.venv/bin/python` (temporary copy only):

```python
import shutil
import tempfile
from pathlib import Path
from verilog_copilot.benchmarks import generation_registry as reg, local_tasks
from verilog_copilot.config import GenerationConfig
from verilog_copilot.models import GenerationMode
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.mock import MockProvider

cfg = GenerationConfig(
    task_id="adder4", provider="mock", model_label="offline-mock",
    mode=GenerationMode.GENERATE_ONLY, output_dir=Path("runs/unused-review"),
    mock_case_id="raw-correct",
)
request = build_generation_request(local_tasks.get_task_spec("adder4"), cfg)
case = reg.get_case("raw-correct")
with tempfile.TemporaryDirectory() as scratch:
    root = Path(scratch)
    target = root / case.response_ref
    target.parent.mkdir(parents=True)
    shutil.copyfile(reg.GENERATION_FIXTURE_ROOT / case.response_ref, target)
    target.chmod(0)
    mock = MockProvider("raw-correct", fixture_root=root)
    try:
        mock.generate(request)  # observed PermissionError, not a response
    finally:
        target.chmod(0o600)
```

For a portable deterministic regression, patch the registry module's `open` with `unittest.mock.patch.object(reg, "open", create=True, side_effect=PermissionError(...))` or pytest monkeypatch while keeping a valid registered case. Do not rely only on chmod, which may behave differently under privileged test users.

**Recommended fix:** narrowly catch filesystem `OSError` around the loader's resolve/stat/open/read operations and convert it to a contextual `RegistryIntegrityError`, preserving the cause. The existing provider handler can then return bounded `INTERNAL_ERROR` with null raw text. Keep traversal, size/hash, strict UTF-8, and no-execution checks intact. Do not catch `BaseException`, swallow cancellation, retry, return fallback RTL, or redesign the provider. An adapter-level narrow catch is another possible boundary, but the documented loader exception contract should also be consistent.

**Required regressions:** permission/open failure; disappearance between checks and open; read/stat/resolve `OSError` paths as applicable to the chosen boundary. Assert the loader's documented exception and the provider's valid error response, `calls == 1`, null raw/hash/size, bounded message, no retries or execution. Retain normal and tampered-fixture controls.

### Other severity categories

- **Critical:** none found in the reviewed scope.
- **Important:** only M2B-R1-I1 above.
- **Minor:** inherited FU-M1-1 remains deferred (same-basename explicit-tool version-log collision). No new minor implementation refactor is requested. Stale active implementation-status prose identified in the handoff is corrected by this documentation-only review; historical reports remain unchanged.

## 5. Architecture, integrity and limitations

The architecture is appropriate for this stage:

- Public `local_tasks` data is separate from private `local_fixtures`; prompt construction serializes public task fields and excludes fixture/checker/config paths. New tests check field allowlists and sentinel/private-text exclusion. This is evidence for the local task, not proof that arbitrary future task text is safe to publish.
- `Provider` is a small protocol. Mock response text remains data, including the policy-violation fixture. Invocation counts, null real token/cost claims, unsupported-setting rejection and byte caps are exercised. No unnecessary framework or unused factory is required before the controller/replay integration.
- Hash-pinned response loading, byte-exact candidate evidence and changed-byte rejection are tested. The evidence function accepts no caller registry or external hash. The independent injected-content control confirms that returning arbitrary text through test injection does not make the closed registry recognize it as reviewed.
- `MockProvider(registry=..., fixture_root=...)` remains injectable for tests; it is **not an authority source**. Production integration must construct it from trusted application configuration, resolve evidence from the closed module registry, verify request/case/task links and keep live/replayed model provenance. Do not infer origin merely from `adapter_id == "mock"`, equal RTL bytes or a stored origin field.
- Containment checks and bounded reads are useful fixture hygiene, not a race-proof host sandbox. Concurrent malicious filesystem replacement was not tested. This offline module uses a trusted checkout and does not execute generated text. Q05 remains mandatory before any model-generated execution.
- Prompt import-boundary tests are direct-import checks. The handoff correctly acknowledges that `prompts -> config -> tools.simulation` imports tool modules transitively; no tool invocation is established by imports. Provider import and runtime no-process/no-socket tests pass. No broad dependency refactor is needed here.
- Fixtures intentionally include RTL expected to compile-fail, hang, mismatch or violate admission policy. Their `expected_outcome` fields are reviewed future expectations, not measured M2-C/E outcomes. Truncated/malformed-fence/unsupported-language/encoding scenarios need their assigned later coverage.
- The registry loads source-checkout fixture data; the existing editable-install development workflow remains necessary. Wheel/source distribution support is not established.

## 6. Previously identified issues

| ID | Status | Evidence / boundary |
| --- | --- | --- |
| **M2A-R4-N1** adoption labels | **Fixed** | Current model/config/test labels reflect adopted decisions. Independent model/config AST comparison excludes docstrings and shows unchanged behavior; existing and prior reviewer tests pass. |
| **M2A-R1-I1–I4, N1** | **Fixed, retained** | Current full suite and the earlier independent negative/control cases pass. No regression of malformed config, extraction bounds, record links/task identity, response schema or integer diagnostic-count fixes found. |
| **M2A-R3-I1** nested replay contradiction | **Fixed, retained** | Prior replay negative and both valid controls pass; no replay implementation or execution permission added. |
| **FU-M1-2 / M1-R3-N2** verdict docstring | **Fixed, retained** | Documentation clarification remains; M1 source/runtime assets preserved. |
| **FU-M1-1 / M1-R3-N1** version-log collision | **Deferred** | Unchanged and still tracked. Fix before relying on same-basename explicit wrappers. |

The pre-handoff caller-registry trust defect described in handoff section 4a is **verified absent in the submitted interface**: permanent signature/forgery tests and the independent injected-content control pass. No claim is made about running Claude's historical intermediate implementation or mutation copies.

## 7. Slice acceptance and full-M2 status

| Criterion | Independent disposition |
| --- | --- |
| Public adder4 task matches adopted contract and excludes private bundle data | **Met** for this registry/task; tests pass and imports reviewed. |
| Reviewed response/candidate pins, exact-byte evidence, contained/bounded loading | **Met for tested normal/tamper/policy cases**; I/O normalization correction still required. |
| Provider protocol/mock deterministic behavior, capabilities, one invocation, null real usage, no network/tool execution | **Met for tested valid inputs and existing error cases**. |
| All provider-side fixture failures normalize to a response | **Not met: M2B-R1-I1.** |
| Versioned public-only prompt/request, stable content fingerprint, distinct IDs and configured size caps | **Met** within the supported task profile. |
| M2A-R4-N1 cleanup and M1/M2-A compatibility | **Met** within the executed evidence above. |
| Implementation handoff, truthful limitations, ownership release | **Met**; handoff preserved as implementation evidence. |

Full M2 gates are not waived: AC1 saved generation path and AC3 second adapter are not met; AC2/AC6/AC8 have component support but still need integration. AC4/AC5 extractor/interface behavior, AC7 real verified generation, AC9 failure/cancellation integration, AC10 generation artifacts and AC12 complete handoff/reproduction remain future evidence. AC11 existing M1 compatibility is exercised, but production generation integration does not yet exist. The mock does not satisfy the professor's real-model baseline.

## 8. Prioritized handoff and next re-review gate

1. **Claude correction first:** claim `generation_registry.py` and the needed registry/provider test files (plus any genuinely necessary adapter edit), implement the narrow M2B-R1-I1 normalization fix and permanent regressions. Preserve fixtures/pins, adopted contracts, origin gate and old evidence.
2. Run focused/full available tests and the no-Icarus mode; save a unique **`M2B_MOCK_HANDOFF_R2.md`** referencing this report, exact changes, results and ownership release. Codex then independently verifies as **`M2B_MOCK_REVIEW_R2.md`**. Approval requires the reproduced unreadable/racing/I/O paths to normalize, valid controls to remain accepted and compatibility to hold.
3. Continue **remaining M2-C** extraction/ANSI-only interface checks and **M2-D** generation storage against the adopted contracts, using disjoint exact-file claims. C owns `rtl.py`/extraction tests and any separately claimed new fixture/registry entries; D owns its new storage module/tests. Serialize shared model, registry, documentation and ledger changes. Add boundary/tampering tests rather than broad parser or storage infrastructure.
4. After C/D are reviewed, proceed to **M2-E** controller/CLI and **M2-F** replay. Run response, candidate and cross-record validation together, derive origin independently, preserve empty verifier-directory requirements and record every failed attempt. No live provider, repair loop, benchmark campaign, FPGA implementation or generated-RTL execution is added by this sequence.

The correction blocks M2-B approval and integration, not read-only planning or genuinely disjoint later-slice preparation. No application files are modified by this reviewer. Final checks passed: **105 local documentation links/anchors**, report source-reference bounds, `git diff --check`, and pre/post content hashes plus Git refs. Existing implementation, tests, fixtures, examples, old reports/handoffs and personal instructions are unchanged by this task. Documentation ownership is released in ROADMAP; this report/index preserve prior evidence.

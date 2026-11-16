# M2-A Independent Contract Review — Round 1

Date: **November 16, 2026** (America/New_York)
Milestone: **M2 — Provider contract and one-shot path**, slice **M2-A — Contracts and decisions**
Reviewer: **Codex**, independent of the implementation
Verdict: **CHANGES REQUIRED** for approval/freezing of this contract slice
Reviewed handoff: [M2A_CONTRACTS_HANDOFF_R1.md](M2A_CONTRACTS_HANDOFF_R1.md)

## 1. Progress and scope

M2-A is implemented as a reviewable draft: additive generation records/validators in `models.py`, new configuration validation, 136 new tests and 12 JSON examples representing four attempts. **M2 as a whole is incomplete.** There are no provider adapters, production prompt builder, extractor/interface checker, generation artifact coordinator, controller, `generate` CLI or repair loop. The planned live provider is Claude Messages API; no live implementation or API test exists in this slice.

The original 423-test suite passes independently, including M1 regressions. However, additional malformed/inconsistent-record tests expose four important validation gaps and one minor type gap. Fix the important findings before freezing these interfaces and advancing dependent implementation against an approved contract. No critical runtime execution bypass was demonstrated: this slice validates data and introduces no production verifier invocation.

This is a **review-only** task. Application code, tests, fixtures, contract examples, personal instruction files and historical reports/handoffs were not edited. Only this report, the review index and the permitted roadmap review/status entries are updated. No dependencies were installed, credentials inspected, API calls made, Git commits/pushes performed or baseline tag changed.

Review snapshot: working tree on `main`, HEAD `c67954f92ba64d285f009740fbd4bb83958e6d00`, with the existing uncommitted M2-A implementation and planning edits. This is not a clean committed M2 revision. Source SHA-256:

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/models.py` | `c3f18fc3dfab902e8b5d994551e1a5da734fdff41eb42a5959197a00cf548725` |
| `src/verilog_copilot/config.py` | `99bff3663203099030b7fd176ca8776f998768cb45e02c8d560f83e13a93f59c` |

## 2. Independently executed checks

Environment: macOS, existing `.venv`, Python **3.14.6**, pytest **9.2.0**, Icarus **13.0** integration available. No installation or environment modification.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  --basetemp /private/tmp/capstone-m2a-r1-with-icarus-20261116
```

**423 passed in 30.53 s**, exit 0; zero skips. This confirms the reported suite count, including all 136 new contract/config tests and the original 287 M1 tests. It is not an end-to-end M2 generation result.

```bash
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m pytest -p no:cacheprovider -rs \
  --basetemp /private/tmp/capstone-m2a-r1-without-icarus-20261116
```

**375 passed, 48 skipped in 4.22 s**, exit 0. All skip reasons identify unavailable `iverilog`/`vvp`; skips are not passes.

Additional reviewer tests were written **outside the repository**:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  /private/tmp/capstone-m2a-review-probes-20261116.py
```

Final observed result: **7 failed, 5 passed in 0.08 s**, exit 1. Six failed cases cover I1–I4; one covers N1. Four original coherent scenarios and a valid raw extraction pass as controls. The initially drafted scratch tests were corrected to use the actual scenario key and a raw-response span; their setup errors are not findings. The final failures below reproduce product behavior.

Additional executed preservation checks:

- Compared all **12 original M1 class/function ASTs** with `m1-baseline`, ignoring docstrings: all match. Existing enum values, record fields and `to_jsonable` behavior are preserved.
- `git diff --quiet m1-baseline -- tests/fixtures src/verilog_copilot/cli.py src/verilog_copilot/rtl.py src/verilog_copilot/storage.py src/verilog_copilot/tools src/verilog_copilot/benchmarks pyproject.toml`: exit 0.
- Verified the published baseline tag/HEAD and pre-review file hashes are preserved by this review; documentation link/whitespace checks are part of final handoff validation.

The implementer's separate mutation experiments were **not independently rerun**. No new live provider, benchmark, synthesis, FPGA or full M2 CLI test was run because those paths are not implemented.

## 3. Verified findings

No new **Critical** finding is established. The four **Important** findings below block contract approval; they need small local fixes and negative tests, not a new validation framework or application rewrite.

### M2A-R1-I1 — Invalid provider types escape normalized configuration errors

**Severity: Important.** References: [config.py:144](../../src/verilog_copilot/config.py#L144), [config.py:166](../../src/verilog_copilot/config.py#L166), [config.py:232](../../src/verilog_copilot/config.py#L232).

**Verified evidence:** taking an otherwise valid configuration and setting `provider=[]` or `provider={}` raises an uncaught `TypeError` at the dictionary-membership test instead of `ConfigError`. Both values are representable in parsed JSON. The loader advertises normalized rejection of wrong types.

**Consequence:** future CLI/adapter consumers that handle `ConfigError` receive an unexpected exception rather than a clear usage/configuration result. This is an input-validation failure, not evidence of RTL execution.

**Fix:** validate the provider is a supported string before any dictionary/set membership or indexing, including the later settings branch. Keep structured `ConfigError` diagnostics. Add array/object provider cases to the config tests; preserve valid mock/replay behavior. Check comparable membership inputs while making this bounded fix; avoid catching every exception indiscriminately.

### M2A-R1-I2 — Extraction span validation accepts an end beyond the response

**Severity: Important.** Reference: [models.py:779](../../src/verilog_copilot/models.py#L779), especially the slice/hash check at line 789.

**Verified evidence:** the raw correct fixture is **189 UTF-8 bytes**. An `OK`/`RAW` extraction with span `[0, 1189)`, `candidate_size=1189`, and the SHA-256 of the actual 189 bytes passes `check_extraction(..., raw)` with `[]`. Python silently clamps an oversized slice end to EOF, so matching the hash does not validate the recorded span/size. An in-range raw extraction passes as the positive control.

**Consequence:** malformed extraction metadata can be accepted as consistent with the raw response, undermining byte-exact evidence and later candidate-size checks. This does not demonstrate an implemented extractor rewriting RTL; the extractor itself is not present.

**Fix:** when raw bytes are available, explicitly require integer/non-boolean offsets and `0 <= start < end <= len(raw_bytes)`, then verify both the actual slice length and SHA-256. Add raw and fenced negative cases for out-of-range ends and malformed spans, retaining valid UTF-8 byte-offset behavior. No parser refactor is needed.

### M2A-R1-I3 — Cross-record links omit provider provenance and verifier task identity

**Severity: Important.** References: [models.py:1046](../../src/verilog_copilot/models.py#L1046), [models.py:1080](../../src/verilog_copilot/models.py#L1080), [models.py:1103](../../src/verilog_copilot/models.py#L1103).

Two independently verified cases:

1. In `reviewed_generation_only`, change only the response to `provider_kind=LIVE`, `adapter_id="anthropic-messages"`. The candidate still claims a reviewed mock source, mock adapter and `TEAM_AUTHORED` origin. `check_request`, `check_response`, `check_candidate_consistency`, `check_one_shot_result` **and** `check_attempt_links` all return `[]`.
2. In `replayed_model_blocked`, change only the embedded M1 `VerificationResult.task_id` to `unrelated_task`. The outer task remains `adder4`; result and link validators still return `[]`.

**Consequence:** these are internally contradictory records that pass the consistency contract. Future integration can attach incorrect provenance or another task's verification evidence. **This is not a demonstrated host-execution bypass or an observed false functional pass**: the probes only validate records, and the second case remains execution-blocked/unknown. The controller must still independently derive trust from the registry even after this validator is corrected.

**Fix:** link the actual response kind/adapter/source provenance to the candidate provenance and resolved origin; compare embedded M1 task identity with the outer task as well as the existing origin/hash checks. Cover live-as-mock, contradictory replay source metadata and swapped verifier-task records with negative tests. Preserve valid direct mock, reviewed-mock replay and replayed-model/blocked scenarios. Do not treat a validator's success as execution authorization.

### M2A-R1-I4 — Response schema versions are not checked

**Severity: Important.** Reference: [models.py:714](../../src/verilog_copilot/models.py#L714); schema field at [models.py:711](../../src/verilog_copilot/models.py#L711).

**Verified evidence:** `check_response(replace(ex.response_ok(), generation_schema_version="999"))` returns `[]`. Request, candidate and result validators do check the generation schema, making response handling inconsistent.

**Consequence:** producers/consumers can mark an unsupported response document validated. This weakens the versioned contract before mock/replay integration. Strict replay deserialization is legitimately future work; that does not make an unsupported schema valid in this existing validator.

**Fix:** require the supported generation schema in `check_response`, add supported/unsupported-version tests, and retain strict schema validation when the later replay parser is added. This needs no JSON parser in M2-A.

### M2A-R1-N1 — Fractional diagnostic-count configuration is accepted

**Severity: Minor, non-blocking on its own.** Reference: [config.py:113](../../src/verilog_copilot/config.py#L113).

**Verified evidence:** an otherwise valid mapping with `limits={"max_diagnostics": 20.0}` is accepted and stores a float. Equality with `20` is checked, but integer type is not; other count-policy fields do check integer type.

**Consequence:** the fixed count's documented type is not enforced. A future consumer using it as an integer slice/index could fail; no such runtime consumer is implemented/tested here.

**Fix:** apply the existing non-boolean integer check to this count too. Add float/bool/string rejection cases without changing the configured value of 20. This can accompany I1.

## 4. Reproduction snippets

Run from the repository root with the existing interpreter. These snippets inspect data only; they never invoke a provider or simulator.

```python
import sys
from dataclasses import replace
sys.path.insert(0, "tests/unit")
import generation_examples as ex
from verilog_copilot import models as m
from verilog_copilot.config import load_generation_config

base = dict(task_id="adder4", provider="mock", model_label="offline-mock",
            mode="verify", output_dir="runs/review-unused",
            mock_case_id="fenced-correct")

# I1: each raises TypeError, not ConfigError.
# load_generation_config(dict(base, provider=[]))
# load_generation_config(dict(base, provider={}))

# N1: returns 20.0 instead of rejecting it.
print(load_generation_config(dict(base, limits={"max_diagnostics": 20.0})).limits.max_diagnostics)

# I2: returns [] despite the span extending 1000 bytes beyond EOF.
raw = (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_text()
n = len(raw.encode("utf-8"))
ext = m.ExtractionResult(m.ExtractionStatus.OK, m.ExtractionMethod.RAW,
                         "review-1", 0, n + 1000, m.sha256_text(raw), n + 1000)
print(m.check_extraction(ext, raw))

# I3a: all five lists are empty despite LIVE response + reviewed-mock origin.
req, rsp, cand, result = ex.scenarios()["reviewed_generation_only"]
rsp = replace(rsp, provider_kind=m.ProviderKind.LIVE, adapter_id="anthropic-messages")
print(m.check_request(req), m.check_response(rsp),
      m.check_candidate_consistency(cand), m.check_one_shot_result(result),
      m.check_attempt_links(req, rsp, cand, result))

# I3b: returns [] despite unrelated embedded verifier task.
req, rsp, cand, result = ex.scenarios()["replayed_model_blocked"]
result = replace(result, verification=replace(result.verification, task_id="unrelated_task"))
print(m.check_attempt_links(req, rsp, cand, result))

# I4: returns [] for an unsupported schema.
print(m.check_response(replace(ex.response_ok(), generation_schema_version="999")))
```

The external pytest probe file adds expected-rejection assertions around these same cases and positive controls. Its temporary path is not a repository artifact; the snippets and issue descriptions retain the reproduction independently of that file's lifetime. Implementer corrections should add permanent tests under an owned implementation assignment.

## 5. M2 acceptance and remaining implementation

This review applies to **M2-A**, not all M2. The [M2 plan](../milestones/M2_PLAN.md) still governs completion.

| Acceptance | Independently assessed current state |
| --- | --- |
| AC1 — Offline one-shot generation | Not implemented: provider/prompt/controller path missing. |
| AC2 — Public/private boundary | Structural contract support verified; allowlists and provider-view tests pass. Actual prompt builder/provider integration missing. |
| AC3 — Two interchangeable adapters | Not implemented. Mock + replay remains proposed; no adapter implementation or substitution result. |
| AC4 — Extraction | Records/hash checks only; I2 needs correction. No extractor implementation. |
| AC5 — Interface checks | Task/port records and statuses only; no RTL interface checker. ANSI/non-ANSI scope remains open. |
| AC6 — IDs/lineage/schema links | Partial support verified; I3/I4 block a reliable approved contract. Candidate IDs and canonical fingerprints have tests. |
| AC7 — M1 integration | M1 regressions pass; no generation-to-verifier controller path. |
| AC8 — Provenance/execution gate | Existing model-origin gate retained and tested; I3 needs correction. Closed registry/controller enforcement is not implemented. |
| AC9 — Failure handling | Outcome tables supported and tested; I1 needs correction. No provider/controller failure or cancellation path exists yet. |
| AC10 — Evidence/collision safety | Relative-ref shape and illustrative records only. Generation storage, containment and collision enforcement remain future work. |
| AC11 — M1 compatibility | Verified for this slice: original behavior ASTs, preserved fixtures/tools and full M1 regression coverage. |
| AC12 — Reproducible handoff/review | Slice handoff exists and this independent review is saved. End-to-end M2 usage examples/approval remain outstanding. |

The task hash as a function, derived port width, extraction byte-span representation and a tagged generation/M1 category union are reasonable small adaptations of the plan. They do not require architectural rework. The span must be valid (I2), and the single result must link to coherent evidence (I3/I4). No additional framework or wholesale module split is requested.

M1-D1–D6 were adopted by the user on November 15, after the handoff's pending-status snapshot. Preserve that historical handoff; use current DECISIONS section 6. M2-P1–P5 are **still proposed**, with ANSI/non-ANSI scope, registry details and oversize policy among the choices to settle. Passing tests/review recommendations do not adopt them. C16 selects Claude Messages API for future live generation, not the Claude Agent SDK; API access/model/budget and Q05 isolation remain unresolved.

## 6. Previous issue tracking and limitations

| Earlier issue | Independent status in this slice | Evidence / limit |
| --- | --- | --- |
| FU-M1-2 / M1-R3-N2 | **Fixed (docstring only)** | `Verdict` now distinguishes policy rejection from functional mismatch; the M1 AST comparison confirms no enum/runtime change. |
| FU-M1-1 / M1-R3-N1 | **Deferred, unchanged** | Same-basename explicit tools can still collide in version-probe logs. Do not rely on that configuration until separately corrected. |
| Original M1-C1/C2/C3/I1/I2 | **Previously fixed; retained within prior scope** | Their original implementation files/fixtures remain unchanged, and all baseline tests pass. No renewed universal RTL-security claim. |

Known handoff limitations retained: no strict response/replay deserializer, filesystem containment at the future I/O boundary, unvalidated timestamp format, and unqualified live-model usage metadata. These are not newly claimed completed features. Candidate provenance validation remains consistency support, not proof of authorship. M1's screen is not a sandbox; model-origin execution stays blocked. Neither benchmark pass metrics, synthesis results nor a required-M7 physical FPGA demonstration exists in this slice.

## 7. Prioritized handoff and re-review gates

1. **Claude: fix I1 and N1** locally in config validation and add malformed JSON-value/type tests.
2. **Fix I2** with explicit byte bounds/actual-length checks and raw/fenced span regressions.
3. **Fix I3** with response-to-provenance and M1-task linkage checks and negative cross-record tests. Retain the controller's independent trust responsibility.
4. **Fix I4** with response-schema rejection and regression tests.
5. Run focused tests, the full suite with Icarus and the explicit no-Icarus path. Preserve M1 records/schema/fixtures and positive contract scenarios. Report actual new counts; do not pin success to 423 or weaken assertions.
6. Save a uniquely named correction handoff addressing these issue IDs, update the review index and release exact-file ownership. Do not overwrite the original handoff or this report. Codex independently re-reviews and records each issue as fixed/unresolved/deferred.
7. Record team choices on M2-P1–P5 before freezing dependent interfaces. After correction review and the relevant decisions, proceed to the smallest M2-B prompt/mock slice with its reviewed-registry dependency. **Do not begin M3, a live API integration, benchmark/synthesis campaigns or FPGA implementation as part of these fixes.**

Re-review acceptance: all I1–I4 cases must be rejected appropriately, all valid scenarios remain accepted, original M1 compatibility remains, tests distinguish skipped from executed, and production code still imports no test-only verifier bypass. N1 should be corrected with I1 or explicitly deferred with rationale. The new report must state a scoped slice verdict; M2 completion still requires AC1–AC12 end-to-end evidence.

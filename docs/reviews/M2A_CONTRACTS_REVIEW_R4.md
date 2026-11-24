# M2-A Correction Review — Round 4

Date: **November 16, 2026** (America/New_York)  
Milestone: **M2**, slice **M2-A — Contracts and decisions**  
Reviewer: **Codex**  
Verdict: **APPROVED WITH NON-BLOCKING ISSUES** — records/configuration slice only  
Previous review: [R3](M2A_CONTRACTS_REVIEW_R3.md); original findings: [R1](M2A_CONTRACTS_REVIEW_R1.md)  
Correction handoff reviewed: [M2A_CONTRACTS_HANDOFF_R3.md](M2A_CONTRACTS_HANDOFF_R3.md)

## 1. Result and scope

Claude's bounded provenance correction resolves **M2A-R3-I1**. A replay cannot consistently claim a live original provider and mock original provenance, whether its candidate is labeled team-authored or model-generated. Valid reviewed-mock and live-model replay controls still pass. Replay-of-replay is explicitly rejected rather than assigned ambiguous trust semantics.

No critical or important blocking issue was found in this corrected M2-A slice. Original issue regressions remain fixed. This approves pure records, configuration and their validation contract; **it does not approve full M2 or establish a working RTL generation pipeline**. Providers, prompt construction, extraction/interface algorithms, storage integration, controller and generation CLI remain unimplemented. No model performance, benchmark, synthesis or FPGA result is established.

Separately from technical review, the user instructed Codex to adopt its five preceding recommendations. **M2-P1–P5 are recorded as adopted on November 16 in DECISIONS section 7**, including ANSI-only initial interfaces and the correction's single-hop replay restriction. Authority is the user's project-conversation instruction, not an inferred faculty approval or vote by all four students.

This review changed documentation only: this report, review index, ownership/status notes and the adopted-decision/plan text. Existing application code, tests, fixtures, example JSON, historical reports/handoffs and personal instruction files were preserved. No dependency installation, live request, implementation, commit, push or tag change was performed.

## 2. Reviewed snapshot and compatibility

Working tree on `main`, HEAD **`726ceafc5b09e4ed8ba352a556ca60731f4b93bc`**, with uncommitted Claude corrections and documentation changes. This report does not establish that the corrected source has been published.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/models.py` | `3e3b5371f444292f2bc3c950dded5d3e01e38ffa7ef821553f7a761fccbac3a4` |
| `src/verilog_copilot/config.py` | `0151057293916af340e41fbd07848d14a550e750db35d43807302e38978d1461` |

Independent checks:

- All **41 top-level record/enum class definitions** match HEAD by Python AST. No record-shape or enum change was introduced by these corrections. Generation schema remains **"1"**, embedded M1 schema **"3"**.
- All **12 original M1 top-level class/function definitions** match `m1-baseline` by AST after removing docstrings. The verdict clarification changes documentation only.
- `git diff --quiet HEAD -- tests/fixtures docs/contracts/generation_v1/*.json src/verilog_copilot/cli.py src/verilog_copilot/rtl.py src/verilog_copilot/storage.py src/verilog_copilot/tools src/verilog_copilot/benchmarks tests/unit/generation_examples.py pyproject.toml` exited **0**. Existing verification/tool behavior, fixture/checker assets and illustrative JSON are preserved.
- The correction retains provider logic outside tool execution and adds no I/O or dependency to the data model. The public M1 verifier still gates model-generated origin; passing a consistency validator does not grant execution authority.

## 3. Independently executed tests

Environment: macOS, existing `.venv`, **Python 3.14.6**, **pytest 9.2.0**, available **Icarus 13.0**. No packages were installed. All pytest commands used `PYTHONDONTWRITEBYTECODE=1` and disabled the pytest cache. Scratch files were under `/private/tmp/capstone-m2a-r4-n582v9al/`; no scratch source replaced repository files.

| Command / check | Independent result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider --basetemp /private/tmp/capstone-m2a-r4-n582v9al/pytest-with` | **482 passed**, 0 skipped, **29.41 s**, exit 0. Includes real Icarus fixture execution and existing M1 policy/capture/cleanup regressions. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2a-r4-n582v9al/pytest-without` | **434 passed, 48 skipped**, **4.17 s**, exit 0. All skips explicitly identify missing `iverilog`/`vvp`. Skips are not passes. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_generation_models.py tests/unit/test_generation_config.py --basetemp /private/tmp/capstone-m2a-r4-n582v9al/pytest-focused` | **195 passed**, **0.21 s**, exit 0. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2a-r3-original-probes-20261116.py /private/tmp/capstone-m2a-r3-replay-probes-20261116.py --basetemp /private/tmp/capstone-m2a-r4-n582v9al/pytest-probes` | **15 passed**, **0.06 s**, exit 0: 12 earlier independent negative/control cases plus the R3 contradictory replay and two valid controls. |
| Same three independent replay cases against reconstructed, hash-verified R3 source, using `/private/tmp/capstone-m2a-r4-n582v9al/test_replay_old.py` | **1 failed, 2 passed**, **0.05 s**, exit 1 as expected. The contradictory source is accepted by old code; both valid controls pass. |
| `.venv/bin/python -m pytest -p no:cacheprovider --noconftest -o pythonpath=/private/tmp/capstone-m2a-r4-n582v9al/r3-source -q tests/unit/test_generation_models.py tests/unit/test_generation_config.py --basetemp /private/tmp/capstone-m2a-r4-n582v9al/pytest-old-focused-with-fixtures` | **15 failed, 180 passed**, **0.37 s**, exit 1 as expected on old code. These are the 15 new tests. |

The reconstructed R3 model SHA-256 equals the earlier report: **`739ca3f7458ba839cc6671ab91a07b94ee4a21e35f3a084c54883a8b20414641`**. Reconstruction reverses only this correction in a copied package. The 15 old-source regression failures consist of **2 behavioral failures** (the original contradiction and relabeling case) and **13 missing-new-table/function failures**. The latter pin the new contract but are not independent evidence of old behavioral defects.

Sensitivity setup limitations: a preliminary `PYTHONPATH`-only run still selected current source through pytest's configured `pythonpath` and passed 195 tests; it was not counted as old-source evidence. The first correctly isolated run lacked the copied package's fixture tree and produced 17 failures (15 regressions plus 2 fixture-location failures). After copying the unchanged fixture tree to the scratch layout, the qualified run above produced exactly 15/180. These setup failures are not product findings.

Not executed: live Anthropic calls, provider/controller runtime tests for components that do not exist, arbitrary generated RTL, other OS/Python/tool versions, benchmark campaigns, synthesis or board programming. Temporary probe paths are local evidence, not new repository dependencies; the core reproduction is included below and permanent tests cover it.

## 4. Prior-issue disposition

| Issue | Severity when reported | R4 status | Independent evidence |
| --- | --- | --- | --- |
| **M2A-R1-I1** malformed config provider types escape as `TypeError` | Important | **Fixed** | `config.py:145` guards the provider type before membership; config regressions and original probes pass. |
| **M2A-R1-I2** out-of-response extraction span accepted by slice clamping | Important | **Fixed** | `models.py:821` checks integer fields, explicit EOF bounds and hash with raw text; raw/fenced negative cases and controls pass (`test_generation_models.py:577`). |
| **M2A-R1-I3** contradictory direct response/provenance and unrelated verifier task | Important | **Fixed** | `models.py:1137` links response kind/adapter/source; `models.py:1081` and `:1173` check verifier task identity. Permanent tests and original probes pass. |
| **M2A-R1-I4** response generation schema unchecked | Important | **Fixed** | `models.py:783` rejects incompatible generation schema; `test_generation_models.py:659` and original probes pass. |
| **M2A-R1-N1** floating-point diagnostic count accepted | Minor | **Fixed** | `test_generation_config.py:197` rejects `20.0`, boolean, string and null; integer control and original probes pass. |
| **M2A-R3-I1** contradictory original replay kind/provenance | Important | **Fixed** | New source-consistency check runs from response and candidate validation; old negative case rejects, both valid controls pass; new regressions detect old code. Details below. |
| **FU-M1-2 / M1-R3-N2** verdict docstring | Minor | **Fixed** | `models.py:43` distinguishes admission failure from functional mismatch; baseline runtime AST comparison passes. |
| **FU-M1-1 / M1-R3-N1** same-basename version-log collision | Minor | **Deferred**, unchanged | `tools/icarus.py:75` and `:76` still use executable basename. Do not rely on same-basename explicit wrappers until the separate backlog fix and regression are completed. Not a blocker for current qualified tools or M2-A. |

## 5. R3-I1 reproduction and correction evidence

Relevant implementation: `models.py:462` (allowed original pairs), `:737` (source consistency), `:779` (response validation), `:916` (team-origin eligibility), `:964` (candidate source/live checks). Permanent regression coverage begins at `tests/unit/test_generation_models.py:678`; the specific contradiction is at `:706`, relabeling at `:716`, reverse contradiction at `:724`, replay-of-replay at `:734`, and valid controls at `:742`.

Run this from the repository root with `.venv/bin/python`; it operates on records only and executes no RTL:

```python
import sys
from dataclasses import replace
sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
import generation_examples as ex
from verilog_copilot import models as m

req, rsp, cand, result = ex.scenarios()["reviewed_generation_only"]
source = m.ResponseSource(
    "runs/prior-live", "rsp-" + "f" * 32, "anthropic-messages",
    m.ProviderKind.LIVE, "example-model", rsp.raw_sha256,
    m.ProvenanceSource.MOCK_CASE,
)
rsp = replace(rsp, provider_kind=m.ProviderKind.OFFLINE_REPLAY,
              adapter_id="replay", source=source)
cand = replace(cand, provenance=replace(
    cand.provenance, source=m.ProvenanceSource.REPLAY_RECORD,
    adapter_id="replay", replay_source=source,
))
print(m.check_response(rsp))
print(m.check_candidate_consistency(cand))
```

Independently observed on corrected source:

```text
["original provenance 'mock_case' contradicts original kind 'live' (expected 'live_response')"]
['team_authored origin requires a reviewed mock case (directly or replayed)',
 "original provenance 'mock_case' contradicts original kind 'live' (expected 'live_response')",
 'live model output (direct or replayed) is always model_generated']
```

The old source returns empty lists. New validation also rejects the reverse mock/live contradiction, rejects nested replay and rejects the same contradiction relabeled model-generated. All nine enum-kind/provenance pairs are exercised; exactly mock/mock-case and live/live-response are supported. A consistent reviewed mock replay may remain team-authored; a consistent live replay stays model-generated. These are consistency/control results, **not proof that an untrusted serialized origin can be trusted**.

`check_attempt_links` intentionally does not repeat source validation: equal bad sources can still compare equal. Its caller must also run `check_response` and `check_candidate_consistency`. This separation is acceptable for pure contract helpers; the controller/storage integrations must enforce the combined validation sequence.

## 6. Non-blocking findings and remaining limits

**M2A-R4-N1 — draft-status labels lag the adoption record (Minor, verified).** `models.py:197`, `config.py:3`, `tests/unit/test_generation_models.py:3`, and `tests/unit/test_generation_config.py:3` still describe the original draft/pending status. This can confuse the next implementer, but does not affect behavior. DECISIONS section 7 and active documentation now explicitly supersede those labels. **Recommendation:** clarify these comments/docstrings during the next authorized edit of those files; do not change record shapes or behavior as a documentation cleanup. This reviewer did not edit code/tests.

Other limitations are tracked boundaries, not newly demonstrated failures:

- **Trust authority is future work.** M2-C must establish the closed reviewed-fixture registry; M2-E must independently derive origin from registered evidence and exact bytes. Hash matches, serialized `origin` fields and mutually consistent forged records alone cannot authorize execution.
- **Strict untrusted input parsing is not implemented.** Pure typed record validators are not complete JSON parsers. Enum/type/schema validation and bounded filesystem reads, containment, symlink policy and source/hash verification must be enforced by later replay/storage components before use.
- **Extraction evidence requires raw bytes/text.** Callers must supply raw text to `check_extraction` for full bound/hash checks. No extraction/interface algorithm has been implemented or approved. ANSI-only support is an adopted future scope, not a tested parser feature.
- **Generated-RTL execution remains blocked.** A lexical screen and process timeouts do not establish host isolation or eliminate shared-simulator interference. Neither mock/replay adoption nor record validation lifts M1-D5/Q05.
- **Inherited wrapper-log issue:** FU-M1-1 remains deferred as above. The exact live model, credentials, budget/data policy, named student assignments and registry custodian remain open. No assumptions about API access or GPU availability are made.

## 7. Acceptance and next handoff

R3's re-review gate is satisfied:

| Acceptance criterion | R4 disposition |
| --- | --- |
| Original I1–I4/N1 fixes retained | **Met:** fresh full/focused runs and independent original probes pass. |
| Contradictory original replay rejected; origin relabeling cannot launder it | **Met:** response and candidate checks reject; behavioral regressions detect old source. |
| Reviewed mock and consistent live replay controls remain valid | **Met:** independent controls pass; model origin retained. |
| Replay-of-replay semantics explicit | **Met:** unsupported and rejected, adopted as initial scope. |
| M1 records/schemas, checker/fixtures and origin gate preserved | **Met** within the tested platform/scope: AST/diff checks and full available suite pass. |
| Honest test/skip/handoff history and released implementation ownership | **Met:** handoff preserved, independent results recorded, old reports unchanged. |
| Dependent decisions recorded before freezing M2-A baseline | **Met:** user acceptance recorded in DECISIONS section 7; remaining future gates explicit. |

For the next implementation assignment:

1. Resolve the M2-C public `adder4` task and reviewed-fixture registry prerequisite (format, entries/change review and custodian), claim exact files, then implement the smallest M2-B prompt/mock slice against the adopted contract. Keep one call and no network/simulator access inside providers.
2. Preserve separate response, candidate and cross-record checks at every later ingestion/integration boundary. Add tampering tests for bytes, registry evidence, task identity and replay source; repeat the valid controls.
3. Add ANSI-only extraction/interface behavior in its assigned slice, with non-ANSI `unsupported` controls and definite mismatch distinctions. No silent rewriting or weakening M1 admission.
4. Maintain M2-AC1–AC12 as the **full milestone** gate. They are not all met by M2-A; live API, repair, evaluation and FPGA remain separate scope. Save each implementation handoff and obtain independent review before claiming completion.

No additional correction is required before the next bounded offline slice. Minor comment cleanup and FU-M1-1 stay tracked without unnecessary refactoring. Final checks passed: 95 local documentation links/anchors, report source-reference bounds, `git diff --check`, and pre/post hashes for existing files plus Git refs. Documentation ownership is released in ROADMAP. This report gives no commit/push authorization.

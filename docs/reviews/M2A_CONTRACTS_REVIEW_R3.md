# M2-A Correction Review — Round 3

Date: **November 16, 2026** (America/New_York)
Milestone: **M2**, slice **M2-A — Contracts and decisions**
Reviewer: **Codex**
Verdict: **CHANGES REQUIRED** — original reproductions fixed; one related nested replay-consistency finding remains
Prior review: [R2](M2A_CONTRACTS_REVIEW_R2.md), with original issue details in [R1](M2A_CONTRACTS_REVIEW_R1.md)
Reviewed correction handoff: [M2A_CONTRACTS_HANDOFF_R2.md](M2A_CONTRACTS_HANDOFF_R2.md)

## 1. Independent result

Claude made bounded corrections to generation/configuration validators and added 44 regression tests. All original reported cases now reject the invalid records, and the existing valid examples remain accepted. The new tests demonstrably detect the earlier implementation's defects. Original record/enum shapes, schemas, M1 behavior and trusted fixtures are preserved.

One additional related case still passes every validator: a replay's source describes its original provider as `LIVE`, its original provenance as `MOCK_CASE`, and the candidate as `TEAM_AUTHORED`. Equal contradictory source objects pass the new link check. This is **M2A-R3-I1**, an important data-consistency issue to correct before contract approval. It is not a demonstrated executed RTL bypass; no provider/controller execution path exists in M2-A and none was invoked by these probes.

This review edits this report, the history index, permitted roadmap review/status/ownership text and current review-status links/notes in the README, architecture, decisions, M2 plan and contract-example README. It does not change adopted choices or milestone acceptance requirements. Application code, tests, examples, original reviews/handoffs and private instruction files remain unchanged by the reviewer. No dependency installation, live API call, hardware run, implementation, commit, push or tag change is performed. Semester/weekly documents remain outside the repository.

## 2. Reviewed source and compatibility

Working tree on `main`, HEAD **`726ceafc5b09e4ed8ba352a556ca60731f4b93bc`** with uncommitted R2 corrections; this is not a committed corrected release. The reviewed SHA-256 values are:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/models.py` | `739ca3f7458ba839cc6671ab91a07b94ee4a21e35f3a084c54883a8b20414641` |
| `src/verilog_copilot/config.py` | `0151057293916af340e41fbd07848d14a550e750db35d43807302e38978d1461` |

Independent AST comparison: all **41 record/enum class definitions** match the published R2 source. All **12 original M1 class/function definitions** match `m1-baseline` after docstrings are excluded. These checks support unchanged field layouts, enum values and original M1 behavior, not universal application correctness.

Executed `git diff --quiet HEAD -- tests/fixtures docs/contracts src/verilog_copilot/cli.py src/verilog_copilot/rtl.py src/verilog_copilot/storage.py src/verilog_copilot/tools src/verilog_copilot/benchmarks tests/unit/generation_examples.py pyproject.toml`: exit 0. Fixtures, tool execution, CLI, package configuration, JSON examples and their builder are preserved. Generation schema remains **1** and embedded M1 schema remains **3**.

## 3. Independently executed tests

Environment: existing macOS `.venv`, Python **3.14.6**, pytest **9.2.0**, Icarus **13.0** available. No installation. All tests use disabled bytecode/cache and external scratch directories.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  --basetemp /private/tmp/capstone-m2a-r3-with-icarus-20261116
```

**467 passed in 29.00 s**, exit 0, zero skips. The full suite includes the 180 focused generation/configuration tests.

```bash
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m pytest -p no:cacheprovider -rs \
  --basetemp /private/tmp/capstone-m2a-r3-without-icarus-20261116
```

**419 passed, 48 skipped in 4.50 s**, exit 0. All skip reasons identify unavailable Icarus tools; skips are not passes.

### Original reproductions

The unmodified R1 scratch probe initially gave **11 passed / 1 failed in 0.07 s**. That failure is a stale reviewer precondition: it expected `check_one_shot_result` to accept the wrong-task record before `check_attempt_links` rejected it. The corrected implementation now rejects it earlier, as desired. This is not an application regression.

A separate scratch copy changed that precondition to require rejection by both functions:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  /private/tmp/capstone-m2a-r3-original-probes-20261116.py
```

**12 passed in 0.05 s**, exit 0. All seven original malformed/inconsistent cases and five positive controls pass their intended assertions. The original R1 probe and historical reports were not overwritten.

### Regression sensitivity independently checked

Exported `git archive HEAD` into a separate scratch checkout, copied only the two corrected generation test files into that checkout, and ran them with the existing workspace interpreter and that checkout's `src/` configuration:

```text
<workspace>/.venv/bin/python -m pytest -p no:cacheprovider -q
  tests/unit/test_generation_models.py tests/unit/test_generation_config.py
```

With `PYTHONDONTWRITEBYTECODE=1`, on the old R2-reviewed implementation: **23 failed, 157 passed in 0.42 s**, pytest exit 1 as expected. This independently confirms the handoff's sensitivity claim. Every original issue has a behavioral failing case; one additional failure pins the new provenance table. The finite malformed-value matrix is useful regression coverage, not a claim of exhaustive/property-based fuzzing.

Scratch checkout/log: `/var/folders/cg/krdhc7ws45g8drmlcnpm093w0000gn/T/capstone-m2a-r3-xi7e1n9p/r2-source-new-tests` and adjacent `r2-source-new-tests.log`. These are local review artifacts; the findings and reproduction below do not depend on their permanence.

### New replay probe

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  /private/tmp/capstone-m2a-r3-replay-probes-20261116.py
```

**1 failed, 2 passed in 0.05 s**, exit 1: the contradictory LIVE-original/mock-source/team-origin case is accepted; valid reviewed-mock replay and live-model replay remain accepted as controls. No RTL is executed by these tests.

No live provider, production prompt/controller, benchmark, synthesis or FPGA test is claimed. The earlier implementer's other mutation experiments were not rerun beyond the explicit old-source regression check above.

## 4. Prior issue closure

| Previous issue | Independent disposition | Evidence |
| --- | --- | --- |
| **M2A-R1-I1** | **Fixed for reported configuration paths** | Lists/dicts become `ConfigError` before membership checks. Both provider/settings branches use the guarded value; non-string setting names are rejected before sorting. Permanent tests and original reproductions pass. |
| **M2A-R1-I2** | **Fixed** | Offsets/size require non-boolean nonnegative integers and a valid hash; EOF bound is explicit when raw text is supplied. Original raw/fenced overshoot, malformed-field tests and valid controls pass. |
| **M2A-R1-I3** | **Fixed for the original reported vectors** | Direct LIVE response + mock candidate now fails kind/adapter checks; mismatched source objects are rejected; wrong verifier task fails both result/link validators. The new nested contradiction below is tracked separately, not treated as an original uncorrected reproduction. |
| **M2A-R1-I4** | **Fixed** | `check_response` rejects unsupported generation schemas; ok/error/replay version cases and positive examples pass. |
| **M2A-R1-N1** | **Fixed** | `max_diagnostics=20.0`, bool/string/null inputs rejected; integer 20 remains valid. Fixed one-shot count type tests pass. |
| **FU-M1-2 / M1-R3-N2** | **Previously fixed; retained** | Verdict docstring remains clarified; no runtime/enum change. |
| **FU-M1-1 / M1-R3-N1** | **Deferred, unchanged** | Same-basename explicit tool version logs remain a separately tracked limitation. |

These closures are limited to executed evidence and the reviewed contract scope. They do not assert that all arbitrary Python object types or every possible replay record have been validated.

## 5. New finding — M2A-R3-I1: contradictory original replay kind/provenance is accepted

**Severity: Important; blocks contract approval.** No Critical execution finding is established.

References: [ResponseSource at models.py:693](../../src/verilog_copilot/models.py#L693), [team-origin evidence at models.py:890](../../src/verilog_copilot/models.py#L890), [live-origin check at models.py:936](../../src/verilog_copilot/models.py#L936), [replay-source equality at models.py:1118](../../src/verilog_copilot/models.py#L1118).

**Verified behavior:** construct a replay whose source has `original_kind=ProviderKind.LIVE` and `original_provenance=ProvenanceSource.MOCK_CASE`. Use that exact same source in response and candidate, and retain the example's matching reviewed-fixture evidence and `TEAM_AUTHORED` candidate origin. Request, response, candidate, one-shot and link validators all return `[]`.

The corrections compare the two source objects for equality, but do not check their internal semantic consistency. Both the team-authored eligibility check and the live-output rule trust `original_provenance`; neither notices the contradictory `original_kind=LIVE`. These are valid enum values in typed dataclasses, so enforcing JSON field types alone will not fix this case.

**Consequence:** model-origin replay metadata can be accepted as internally consistent with team origin. That undermines the stated contract used by future mock/replay/controller integration. It is **not** proof of an executed gate bypass: the reproduction validates data, produces no functional pass and runs no model or RTL. The future controller must still derive execution trust independently from the reviewed registry.

**Recommended bounded fix:** validate the semantic compatibility of original provider kind and provenance in `ResponseSource`, and apply that check to the response/candidate paths. At minimum, an original LIVE provider cannot claim mock-case provenance or qualify for team-authored origin. Consult the existing kind/source mapping where applicable; explicitly define any supported replay-of-replay semantics rather than guessing. Do not fix this by silently rewriting provenance or granting execution to hash matches. Add negative tests plus the two valid controls. No framework, schema-shape change, full deserializer or controller implementation is required.

### Self-contained reproduction

Run from the repository root with the existing interpreter. This only inspects records.

```python
import sys
from dataclasses import replace
sys.path.insert(0, "tests/unit")
import generation_examples as ex
from verilog_copilot import models as m

req, rsp, cand, result = ex.scenarios()["reviewed_generation_only"]
source = m.ResponseSource(
    "runs/prior-live", "rsp-" + "f" * 32, "anthropic-messages",
    m.ProviderKind.LIVE, "example-model", rsp.raw_sha256,
    m.ProvenanceSource.MOCK_CASE,  # contradicts original_kind=LIVE
)
rsp = replace(rsp, provider_kind=m.ProviderKind.OFFLINE_REPLAY,
              adapter_id="replay", source=source)
cand = replace(cand, provenance=replace(
    cand.provenance, source=m.ProvenanceSource.REPLAY_RECORD,
    adapter_id="replay", replay_source=source,
))
print(cand.origin.value)  # team_authored
print(m.check_request(req), m.check_response(rsp),
      m.check_candidate_consistency(cand), m.check_one_shot_result(result),
      m.check_attempt_links(req, rsp, cand, result))
# Observed: [] [] [] [] []
```

## 6. Boundaries, decisions and re-review acceptance

The original fixes are small and appropriate; retain them and their tests. No application refactor is requested. Remaining known boundaries: raw-text extraction bounds/hash checks require callers to supply the raw text; strict replay parsing and filesystem containment belong to their later I/O components; general enum/type/timestamp validation is not exhaustively established here. These limitations do not excuse the verified contradictory enum combination in R3-I1.

M1-D1–D6 are adopted. M2-P1–P5 remain proposed, including the interface subset, registry responsibilities and other contract choices. This review does not adopt them. M2-A is still only records/configuration/examples: it supplies no provider/prompt/controller path, live API evidence, benchmark score, synthesis result or required-M7 FPGA demo. Model-generated execution remains blocked.

Next bounded assignment for Claude:

1. Correct **M2A-R3-I1** in the provenance consistency checks; add a permanent regression rejecting the contradictory original kind/provenance pair and team-origin claim.
2. Preserve acceptance of a reviewed mock replay and a consistently model-generated live replay. If replay-of-replay is unsupported, document/reject it explicitly under the contract decision rather than broaden scope.
3. Rerun focused/full available tests and explicit no-Icarus checks; preserve the original issue regressions, M1 shapes/schemas/fixtures, examples and origin gate.
4. Save a unique correction handoff addressing R3; keep historical reports/handoffs unchanged and release file ownership. Codex verifies the fix in the next unused review round.

Approval gate: original issue closures remain valid, the new contradictory replay case is rejected without provenance laundering, valid controls still pass, tests/skips are accurately reported, and dependent M2 contract decisions are recorded before the interfaces are frozen. Do not start M2-B implementation, M3, a live adapter or FPGA work as part of this validation correction. This report gives no commit/push authorization.

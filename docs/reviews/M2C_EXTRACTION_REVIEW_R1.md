# M2-C Extraction and Interface Review — Round 1

Date: **November 22, 2026** (America/Los_Angeles)  
Milestone: **M2-C**, remaining extraction/interface scope  
Reviewer: **Codex**  
Verdict: **CHANGES REQUIRED**  
Implementation handoff: [M2C_EXTRACTION_HANDOFF_R1.md](M2C_EXTRACTION_HANDOFF_R1.md)  
Prior approved dependency: [M2B_MOCK_REVIEW_R2.md](M2B_MOCK_REVIEW_R2.md)

## 1. Independent result

The submitted slice implements pure raw/single-fenced RTL extraction, an exact-byte accessor and an ANSI-only interface checker. It preserves the M1 admission-screen functions and trusted assets. The normal fixture cases, byte offsets/line endings and existing negative cases pass; the full suite independently returns **704 passed**, or **656 passed / 48 labeled skips without Icarus**.

Additional review finds **three Important M2-C issues**: a long decimal range raises instead of producing an interface result; an escaped spelling of the required top name is incorrectly classified as a missing module; and duplicate-port detection is quadratic for inputs below the adopted byte ceiling. These need narrow corrections before M2-C approval. No full parser, new framework or simulator rewrite is requested.

The handoff also correctly reports a pre-existing `check_response` surrogate-text exception. It is independently reproduced here and tracked separately as **M2C-R1-F1**, an integration prerequisite before M2-E (and relevant storage/replay ingestion), not a regression introduced by this slice. No Critical issue or executed verification false pass is established by these probes.

**M2-D may proceed under disjoint ownership**, while M2-C is corrected. Controller/CLI integration must wait for corrected/reviewed dependencies. M2-A/B approvals remain scoped and valid; full M2 is not complete. This review changes documentation only, preserving source/tests/fixtures, historical reports/handoffs and personal instructions. No dependency installation, live request, RTL execution by reviewer probes, commit, push or tag change is performed.

## 2. Reviewed snapshot and compatibility

Working tree on `main`, HEAD **`726ceafc5b09e4ed8ba352a556ca60731f4b93bc`**, with uncommitted M2 work. Approval/publication of a new commit is not claimed.

| File | Reviewed SHA-256 |
| --- | --- |
| `src/verilog_copilot/rtl.py` | `8df21ac0689cb834d18be66909272d0f2e2782053096112da313954920da84c0` |
| `src/verilog_copilot/models.py` | `9ce2a7862eec217a57008ae5bd97c2212e8dd4d211a96988bbd35ac398f8abc9` |
| `tests/unit/test_rtl_generation.py` | `4369d9334d3cc04cfdb649ca19beba4965bd00d4da65389a83252bbc21bfa0ff` |

Read the handoff, new implementation/tests and adopted M2-P3/P5 requirements against the specification, architecture, roadmap, decisions, role boundaries and M2 plan. Independent AST comparison confirms all **five original M1 top-level function definitions** in `rtl.py` equal HEAD. The in-suite preservation check also covers original non-import declarations.

`git diff --quiet HEAD --` passes for original M1 candidate/checker fixtures, tool modules, CLI/storage, private fixture adapter, project configuration, `test_rtl_policy.py`, contract JSON and its builder. M1 policy and generated-origin gate are unchanged. New helpers remain pure; no storage, controller, generation CLI or replay adapter is implemented. Registry expectations still describe future integrated outcomes.

## 3. Independently executed checks

Environment: macOS, existing `.venv`, **Python 3.14.6**, **pytest 9.2.0**, **Icarus 13.0**. No dependencies installed. All pytest commands used `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.

| Command / check | Independent result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2c-r1-with-20261122` | **704 passed**, 0 skipped, **38.79 s**, exit 0. Includes actual M1/Icarus fixture checks. |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp /private/tmp/capstone-m2c-r1-without-20261122` | **656 passed, 48 skipped**, **6.84 s**, exit 0. All skips explicitly identify missing `iverilog`/`vvp`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_rtl_generation.py tests/unit/test_rtl_policy.py --basetemp /private/tmp/capstone-m2c-r1-_31uon2s/pytest-focused` | **292 passed**, **0.70 s**, exit 0. Collection independently confirms **116 generation + 176 policy tests**. The handoff's combined count of 291 is off by one; its 704 full-suite count is confirmed. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m2c-r1-_31uon2s/test_independent_m2c.py --basetemp /private/tmp/capstone-m2c-r1-_31uon2s/pytest-probes` | **3 failed, 1 passed**, **0.07 s**, pytest exit 1. Two new interface defects and the reported pre-existing surrogate defect reproduce; the valid raw/fenced byte-preserving control passes. |
| Pure interface-check timing probes, described under I3 | Measured 2,000 / 4,000 / 8,000 / 16,000 distinct ports; timings below. No candidate compiled or simulated. |
| AST, fixture/example/policy-test preservation checks and `git diff --check` | Passed. Final documentation/preservation checks are recorded at release. |

Temporary scripts and logs are under `/private/tmp/capstone-m2c-r1-_31uon2s/`; minimal reproductions below do not depend on those paths. The handoff's 6,000 random mutations and eight mutation experiments were **not independently rerun** and are not counted as reviewer evidence. They did not establish coverage of the new cases.

Not executed: a generated-candidate controller pipeline, generation storage/replay, live API, arbitrary/model-generated RTL, benchmark metrics, synthesis, FPGA or other platforms. This review does not claim end-to-end correctness from interface `ok`.

## 4. Findings requiring M2-C correction

### M2C-R1-I1 — Decimal range conversion can raise on bounded candidate text

**Severity: Important. Verified; fix before M2-C approval.**

**Location:** `src/verilog_copilot/rtl.py:394`, inside `_parse_port_item`; `_parse_module` at `:450` does not catch this conversion failure.

`int()` converts decimal range bounds without a supported-length/value guard. A 5,000-digit bound, in a candidate of roughly 5 KB, passes token recognition but raises Python's integer-string conversion `ValueError` (default limit 4,300 digits). It is far below M2's 1 MiB candidate cap. The future controller would receive an exception instead of a classified interface result.

```python
from verilog_copilot import rtl
from verilog_copilot.benchmarks.local_tasks import get_task_spec

candidate = (b"module adder4(input [" + b"9" * 5000 +
             b":0] a,b,output [4:0] sum); endmodule\n")
rtl.validate_interface(candidate, get_task_spec("adder4"))
# ValueError: Exceeds the limit (4300 digits) for integer string conversion
```

**Recommendation:** reject range literals beyond a documented bounded supported representation before conversion, or catch conversion failure and return `unsupported` with bounded diagnostics. Preserve supported ordinary constant ranges and definite range mismatches. Do not raise/disable the interpreter's global integer limit or attempt unbounded integer construction.

**Regression:** long decimal literal below the byte cap must produce a terminal interface record without raising; normal, orientation-mismatch, signed and non-constant controls remain correct.

### M2C-R1-I2 — Escaped required top name is reported as absent

**Severity: Important. Verified classification defect; fix before M2-C approval.**

**Location:** `src/verilog_copilot/rtl.py:554` accepts a module declaration only when its name token has kind `ident`; the no-module branch at `:567` then returns `mismatch`.

```python
candidate = (rb"module \adder4 (input [3:0] a,b,output [4:0] sum); "
             b"assign sum=a+b; endmodule\n")
check = rtl.validate_interface(candidate, get_task_spec("adder4"))
print(check.status.value, check.diagnostics)
# mismatch: required top module 'adder4' is not declared
```

The escaped spelling ends at the whitespace and denotes `adder4`. The checker is allowed to reject escaped identifiers as outside its subset, but cannot infer a missing required module from its own unsupported name-token form. The handoff already describes escaped names as unsupported; existing tests cover escaped **ports**, not escaped **module names**.

**Consequence:** a legal form outside the supported subset becomes `interface_mismatch` / fail rather than `unsupported_interface` / unknown, distorting downstream failure accounting. This is not a proven compile/simulation false pass. M1 admission may also reject such syntax; this finding concerns the earlier interface classification under adopted M2-P3.

**Recommendation:** recognize declaration-shaped escaped names sufficiently to report `unsupported`, with no need to implement full escaped-name support. Preserve prose/no-module mismatch and genuine ordinary wrong-top mismatch controls. Do not rename/rewrite source or relax the M1 screen.

### M2C-R1-I3 — Duplicate-port detection is quadratic below the byte cap

**Severity: Important for bounded analysis; fix before M2-C approval.**

**Location:** `src/verilog_copilot/rtl.py:487`, `{n for n in names if names.count(n) > 1}`.

`names.count` scans the whole list for every port. Diagnostic truncation happens after this work and does not bound it. With distinct ports, measured pure-check results were:

| Ports | Candidate bytes | Wall time |
| --- | --- | --- |
| 2,000 | 10,921 | 0.0407 s |
| 4,000 | 22,921 | 0.1529 s |
| 8,000 | 46,921 | 0.6161 s |
| 16,000 | 100,921 | 2.2139 s |

The measurements and source demonstrate near-quadratic growth. Larger allowed inputs can consume substantial controller time; maximum-cap runtime was **not measured**, and no specific timeout or denial-of-service duration is claimed.

Reproduce without tool execution:

```python
import time
for n in (2000, 4000, 8000, 16000):
    source = ("module adder4(input " +
              ",".join("p" + str(i) for i in range(n)) + "); endmodule").encode()
    start = time.perf_counter()
    rtl.validate_interface(source, get_task_spec("adder4"))
    print(n, len(source), time.perf_counter() - start)
```

**Recommendation:** count names in one pass using a dictionary/`Counter` or seen/duplicate sets. Keep deterministic diagnostics, duplicate detection and exact port comparison. This needs a small algorithm correction, not new infrastructure. Add a large-list correctness/scaling check without a fragile machine-specific microsecond threshold; an explicit parser work cap is an alternative only if its unsupported outcome is documented.

## 5. Pre-existing integration follow-up

### M2C-R1-F1 — `check_response` raises for unencodable surrogate text

**Severity: Important integration gate, pre-existing and disclosed. Unresolved; address before M2-E/affected ingestion.**

**Location:** `src/verilog_copilot/models.py:761` calls `sha256_text` (`:273`) before handling UTF-8 encoding failure.

Starting from any valid response, `dataclasses.replace(response, raw_text="module adder4;\ud800\n")` makes `check_response` raise `UnicodeEncodeError` rather than return a problem list. The independent probe reproduces this. Escaped surrogate strings can arise from JSON decoding; no live provider/adapter behavior is inferred here.

`extract_rtl` catches encoding failure before calling this validator, so its direct invalid-encoding test works. That does not protect the planned controller/storage/replay sequence when it validates records first.

**Recommendation:** separately claim `models.py` and its tests, make response validation reject unencodable text with a problem/normalized failure, and preserve `extract_rtl`'s `invalid_encoding` behavior. Add valid non-ASCII UTF-8 and malformed-record controls. No schema or enum change is needed. This issue is outside Claude's M2-C editing claim and should not be silently marked fixed by the extractor guard.

## 6. Architecture and decisions

The additive interfaces are reasonable: explicit size limits keep extraction pure, and `extracted_bytes` centralizes checked slicing. Preserve these boundaries. BOM rejection and the column-zero, case-sensitive fence grammar are conservative implementation choices consistent with the narrow prompt; document their exact rejection behavior rather than claim broader Markdown support. No adoption of a broader language/parser is made by this review.

Normal extraction correctly preserves UTF-8 byte offsets and LF/CRLF/CR content. It does not silently select among multiple blocks or rewrite RTL. It is acceptable to leave body syntax errors, missing `endmodule` and stray raw text for compilation when the interface is recognizable. Interface `ok` does not mean syntax-correct, functionally correct, synthesizable or admitted for execution.

Policy screening must remain a separate stage on exact candidate bytes. The unchanged M1 lexer/security screen and checked fixtures are a preserved boundary, not a host sandbox. Controller integration still needs request/response/candidate/link validation together, independent closed-registry origin resolution and a new empty verifier directory. No caller-supplied origin/hash can lift the model-generated gate.

Internally inconsistent response records yield extraction `not_run`; the future controller must normalize the validation error at the provider boundary, not assume `classify_response` alone explains every malformed record. General strict replay parsing and filesystem containment remain later I/O responsibilities.

## 7. Acceptance and prior-issue tracking

| Criterion / prior issue | Independent disposition |
| --- | --- |
| Registry fixtures, raw/single-fenced extraction, exact spans/hashes/line endings, normal limits and negative forms | **Component evidence passes** in current tests and valid independent control. No integrated storage/verifier path exists. |
| ANSI interface controls and supported mismatch/unsupported categories | **Partial**: existing controls pass; I1/I2 are gaps. |
| Bounded analysis and terminal results for below-cap input | **Not met**: I1 exception and I3 quadratic work. |
| M1 screen functions, assets, policy tests and origin gate | **Preserved** by independent AST/diff and full suite. |
| **M2B-R1-I1** I/O normalization | **Fixed, retained**: registry/provider modules unchanged by this slice; regressions remain in the passing suite. |
| **M2A-R1-I1–I4/N1**, **M2A-R3-I1**, **M2A-R4-N1**, **FU-M1-2** | **Earlier fixes retained**, with unchanged implementation outside additive `rtl.py`; current regressions pass. Their older scratch probes were not rerun this round. |
| **FU-M1-1** same-basename tool version-log collision | **Deferred**, unchanged; fix before relying on such wrappers. |
| Full M2-AC1–AC12 | **Not established**. AC4/AC5 have component evidence with gaps; storage/controller/CLI/replay and integrated acceptance remain future work. |

**Critical: none found.** Important findings are I1–I3 plus the separate disclosed F1 integration follow-up. The handoff's one-test count discrepancy is documentation accuracy only; it does not change the test verdict. No other refactor is requested.

## 8. Prioritized correction and re-review criteria

1. Correct **I1** (terminal result for oversized decimal representation), **I2** (unsupported declaration-name form classification), and **I3** (one-pass duplicate detection) under exact-file ownership. Preserve existing interfaces, ordinary controls, fixture pins and M1 functions. Add focused permanent regressions.
2. Track **F1** under a separate model/test claim and resolve it before integration relies on response validation. It may be corrected in the same bounded handoff only after explicitly claiming those additional files; no unrelated schema/refactor changes.
3. Rerun new reproductions, extraction/policy tests, full available suite and no-Icarus checks. Report actual counts/skips and sensitivity of new regressions; do not change expected categories to hide the defects.
4. Save a unique **`M2C_EXTRACTION_HANDOFF_R2.md`**, update the index and release ownership. Codex independently verifies as **`M2C_EXTRACTION_REVIEW_R2.md`**. Approval requires no numeric-conversion exception, correct unsupported/no-module/wrong-top controls, bounded duplicate analysis and preservation of existing behavior. F1 must have an explicit fixed/deferred integration-gate disposition.
5. **M2-D generation storage** can proceed with disjoint files and the adopted schema; it must account for malformed/unencodable input and not assume M2-C is approved. After corrected C and reviewed D, proceed to **M2-E controller/CLI**, then **M2-F replay**. Full M2 acceptance remains a separate gate.

Only review/status documentation is edited here; prior evidence is immutable. Final checks passed: **119 local documentation links/anchors**, `git diff --check`, pre/post file hashes and Git refs. Only this new report and the seven claimed active documentation files changed in this task. Documentation ownership is released in ROADMAP. This review provides no commit/push authorization and starts no application implementation.

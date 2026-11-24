# M2-B Implementation Handoff — Reviewed Registry Prerequisite and Prompt/Mock Slice (Round 1)

Date: **November 16, 2026**<br>
Milestone slices: **M2-C prerequisite** (public `adder4` task and the reviewed generation registry) and **M2-B** (provider contract, deterministic mock, public-only prompt)<br>
Builds on: [M2A_CONTRACTS_REVIEW_R4.md](M2A_CONTRACTS_REVIEW_R4.md) (M2-A APPROVED WITH NON-BLOCKING ISSUES) and the adopted decisions in [DECISIONS §7](../DECISIONS.md#7-m2-a-generation-contract-choices-adopted-november-16-2026)<br>
Also addresses: **M2A-R4-N1** (stale draft-status labels)<br>
Implementer: **Claude Code**<br>
Document type: **implementation handoff. This is not an independent review or approval.**

**M2 is not complete.**
- No extractor, interface checker, generation storage, controller, `generate` CLI or replay adapter exists.
- The mock returns a raw response that nothing yet extracts, saves or verifies.
- Model-generated RTL execution remains blocked.
- No commit, push or tag change; no dependency installed.

## 1. Scope decisions made for this round

Before implementation I asked the user two questions:

- **Registry.** The user chose a **reviewed, hash-pinned Python module** with **Role 3 as role-level custodian**; every change needs an exact-file claim plus independent review. This resolves the registry details that DECISIONS §7 listed as open. It is recorded as a dated note appended to §7; nothing else in §7 was changed. The named custodian stays open under Q01.
- **Scope.** The user chose to do the **registry prerequisite and the M2-B mock slice together**, matching Week 1 of the semester target.

## 2. What was implemented

| Component | File | Behavior |
| --- | --- | --- |
| Public task registry | `src/verilog_copilot/benchmarks/local_tasks.py` | `task_ids()` and `get_task_spec("adder4")`. Public data only, and it imports nothing from the private `local_fixtures` bundle. The adder4 `TaskSpec` equals the approved M2-A example, so its hash `6352f609…` is unchanged. |
| Reviewed mock registry | `src/verilog_copilot/benchmarks/generation_registry.py` | Closed registry `adder4-generation-v1` with 10 cases (§3); each pins its response file size and SHA-256 and its expected candidate SHA-256. `load_response_text` is bounded and contained (§4). `reviewed_evidence(case_id, bytes)` returns evidence only for exact pinned bytes. |
| Response fixtures | `tests/fixtures/generation/adder4/*.response` (9 files) | Written as exact bytes. The reviewed M1 candidates are reused as content, never modified. `fenced-correct` and `wrong-interface` are byte-identical to the approved M2-A example responses. |
| Provider contract | `src/verilog_copilot/providers/__init__.py`, `providers/base.py` | A `Provider` protocol (`capabilities`, `generate`). `request_problem` applies the shared pre-checks: an invalid request and unsupported settings both become normalized errors. `error_response` builds a bounded `ProviderError`. |
| Mock adapter | `src/verilog_copilot/providers/mock.py` | `MockProvider(case_id)` gives one counted invocation per `generate()`. Every outcome is a `GenerationResponse` and nothing raises, except a `TypeError` when the request isn't a `GenerationRequest`. Behavior: unknown case, or a case for another task, gives `case_not_found`; a response over the request's limit gives `response_too_large` with no text; a tampered fixture gives `internal_error` (an integrity failure), never ok. Usage, cost and provider request ID are null. Clock and ID factory are injectable. |
| Prompt builder | `src/verilog_copilot/prompts.py` | `PROMPT_VERSION = "rtl-oneshot-v1"`. `render_prompt(task)` is deterministic and built only from `TaskSpec` fields, with ANSI-style port instructions and the admission rules. `build_generation_request(task, config)` validates the config, task match, and task/prompt byte limits, allocates IDs, fingerprints the request, and runs `check_request`. Config-only values are never copied into it. |
| M2A-R4-N1 | `models.py`, `config.py`, `test_generation_models.py`, `test_generation_config.py` | "DRAFT / pending / proposed" labels are replaced by the adopted status. An AST comparison with docstrings excluded (comments aren't in the AST) is **identical** for all four files, so behavior and test logic are unchanged. |
| Byte exactness | `.gitattributes` | Adds `tests/fixtures/generation/** -text`. `git check-attr` reports `text: unset` for every response file; a test checks this. |

## 3. Registry cases

`expected_extraction` and `expected_outcome` are **reviewed expectations for M2-C and M2-E**. They can't be executed yet, so M2-B checks only what it can: pins, exact candidate placement, fence counts, and empty length.

| Case | Response | Expected candidate | Expected outcome |
| --- | --- | --- | --- |
| `raw-correct` | `correct.v` bytes, raw | `correct.v` (`a2aa7671…`) | `none` (pass) |
| `fenced-correct` | One ```` ```verilog ```` fence plus a prose line | `correct.v` | `none` |
| `fenced-wrong-behavior` | Fenced `wrong_behavior.v` | that file | `test_mismatch` |
| `fenced-syntax-error` | Fenced `syntax_error.v` (valid header) | that file | `compile_error` |
| `fenced-silent-hang` | Fenced `hang_silent.v` | that file | `simulation_timeout` |
| `fenced-policy-violation` | Fenced `nonce_forgery.v` | that file | `candidate_policy_violation` |
| `wrong-interface` | Synthetic `s[3:0]` output, fenced (the M2-A example bytes) | `504381a6…` (in the response file) | `interface_mismatch` |
| `empty` | 0 bytes | — | `extraction_error` (`empty_response`) |
| `multiple-blocks` | Two fences | — | `extraction_error` (`multiple_blocks`) |
| `provider-unavailable` | None (`service_unavailable`) | — | `provider_error` |

`missing-case`, used in the approved provider-error example, is deliberately **not** registered.

## 4. Trust and boundary properties

- **Registry recognition is exact.** `reviewed_evidence` hashes the candidate bytes itself and compares the result with the pinned value; it accepts no hash from outside. Tests show it returns `None` for:
  - a changed byte;
  - a CRLF copy;
  - an added or removed byte;
  - empty input;
  - an unknown case;
  - a case without a candidate;
  - a `str` instead of `bytes`.

  Its evidence equals the evidence in the approved example candidate exactly. **Deciding origin is still the controller's job (M2-E).**
- **No caller registry for evidence.** `reviewed_evidence(case_id, candidate_bytes)` has no registry parameter and always consults the module's pinned `REGISTRY`. A test checks the signature and shows that a caller-built case carrying the hash of arbitrary bytes can't be passed in (§4a). `get_case` and `MockProvider(registry=...)` still accept an injected registry. That is test-time content injection only: it never yields trust evidence.
- **Bounded, contained loading.**
  - Safe-relative-reference check, then resolution and an `is_relative_to` check on the fixture root. This rejects `../`, absolute paths, `a//b` and a symlink escaping the root.
  - A `stat` against `min(limit, pinned size)`, then a read of at most limit+1 bytes.
  - Exact size and SHA-256 checks, then strict UTF-8 decoding.
  - Tests cover a same-size tamper, a grown file, a low limit, each unsafe reference, a symlink escape, invalid UTF-8 and a missing file.
- **No private data in prompts or requests** (contract support for M2-AC2). Neither the prompt, the request JSON nor `provider_view()` contains:
  - the checker path, hash or source;
  - `tb_adder4`, the nonce plusarg, `CHECKER_RESULT` or `CHECKER_MISMATCH`;
  - the repository path;
  - the sentinel output directory or the mock case ID.

  The import boundaries are tested two ways. An AST scan confirms that `prompts.py` imports no `local_fixtures`, `tools`, `rtl`, `storage`, `subprocess` or `socket`, and that `providers/*` additionally imports no `config` or `importlib`. A fresh interpreter confirms that importing `prompts` doesn't load `local_fixtures`, and that importing `providers.mock` loads no `tools`, `rtl`, `storage` or `local_fixtures` module.
- **No execution.** A runtime spy replaces `subprocess.Popen`/`run`, `os.system`, `socket.socket` and `socket.create_connection` with functions that fail; every registered case (and `missing-case`) still generates. The policy-violation response is returned verbatim as text.

## 4a. Defect found and fixed before handoff

The first version of `reviewed_evidence` accepted an optional `registry` argument. A caller could pass a `MockCase` whose pinned candidate hash was the hash of arbitrary bytes and receive "matched" evidence. That contradicted the function's own docstring, the DECISIONS §7 registry note and §4 above. A pre-handoff review caught it. The parameter was removed, a signature and forgery regression was added, and mutation G (restoring the parameter) fails that test.

## 4b. Deviations from M2_PLAN and known gaps

| Plan item | What this slice did | Note |
| --- | --- | --- |
| §6: `providers/__init__.py` as a small explicit mock/replay factory | Docstring only, no factory | A factory with one adapter and nothing calling it would be unused code. It belongs with M2-E (controller) or M2-F (replay). |
| Import-boundary evidence | The AST checks cover **direct** imports | `prompts` imports `config`, which imports `tools.simulation`, so `tools.*` and the `subprocess` module load *transitively* when `prompts` is imported. They are not called. The fresh-interpreter test proves only that `local_fixtures` stays unloaded for `prompts`. For `providers.mock` it proves that no `tools`, `rtl`, `storage` or `local_fixtures` module loads. |
| §4: mock data set | Has the cases the plan lists | Not yet registered: a truncated response (`finish_reason=length`), an unclosed fence, an unsupported fence language, and invalid encoding. M2-C (AC4) and M2-E (AC9) will need them. Add them only under a registry claim, with review. |

## 4c. Active status text this slice made outdated (for the documents' owner)

These files carry Codex's uncommitted M2-A review edits, so this slice didn't change them. Each line now understates the implementation. Please update them in the next owned documentation edit.

| File:line | Outdated statement |
| --- | --- |
| `docs/contracts/generation_v1/README.md:9` | "No provider, prompt builder, extractor, controller or `generate` CLI exists yet." The mock and prompt builder now exist; the extractor, controller and CLI do not. |
| `README.md:64` | "providers, extraction and controller are not implemented". The mock provider and prompt now exist. |
| `docs/DECISIONS.md:291` (M2-P1 row) | "Neither adapter exists yet." The mock exists; replay does not. |
| `docs/milestones/M2_PLAN.md:17` | "No provider, prompt builder, extractor, controller or generation CLI exists yet." |
| `docs/ARCHITECTURE.md:11` | The same sentence as M2_PLAN. |

## 5. Executed commands and results

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories.

| Command (from the project root) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_local_tasks.py tests/unit/test_generation_registry.py tests/unit/test_prompts.py tests/unit/test_providers.py` | **91 passed** (all new) |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-with` | **573 passed**, 0 skipped, exit 0 (482 before plus 91 new) |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs --basetemp <scratch>/pt-without` | **525 passed, 48 skipped**, exit 0. Every skip is labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `git diff --quiet HEAD -- tests/fixtures/adder4 docs/contracts/generation_v1/*.json tests/unit/generation_examples.py src/verilog_copilot/{cli.py,rtl.py,storage.py} src/verilog_copilot/tools src/verilog_copilot/benchmarks/local_fixtures.py pyproject.toml` | No differences. M1 fixtures, the checker, M1 modules, the approved examples and their builder are unchanged. |
| AST comparison (docstrings excluded) of the four N1 files against the reviewed snapshot | Identical for all four. |
| `git check-attr text -- tests/fixtures/generation/adder4/*.response` | `unset` for all 9. |

### Mutation checks

These ran on scratch copies without `.git`, so the one Git-attribute test was a labeled skip in each run. They are not part of the suite.

| Mutation | Tests failed |
| --- | --- |
| A: evidence returned without the hash comparison | 7 |
| B: response hash check skipped | 2 |
| C: fixture-root containment removed | 1 |
| D: unsupported settings ignored | 1 |
| E: checker text leaked into the prompt | 3 |
| F: mock ignores the case's task | 1 |
| G: a caller-supplied registry is accepted again by `reviewed_evidence` (see §4a) | 1 |

## 6. Changed files

- **New source:**
  - `src/verilog_copilot/benchmarks/local_tasks.py`
  - `src/verilog_copilot/benchmarks/generation_registry.py`
  - `src/verilog_copilot/providers/__init__.py`, `base.py`, `mock.py`
  - `src/verilog_copilot/prompts.py`
- **New fixtures:** `tests/fixtures/generation/adder4/{raw-correct,fenced-correct,fenced-wrong-behavior,fenced-syntax-error,fenced-silent-hang,fenced-policy-violation,wrong-interface,empty,multiple-blocks}.response`
- **New tests:** `tests/unit/test_local_tasks.py`, `test_generation_registry.py`, `test_prompts.py`, `test_providers.py` (91 tests in total)
- **Modified** (docstrings and comments only, for N1): `src/verilog_copilot/models.py`, `src/verilog_copilot/config.py`, `tests/unit/test_generation_models.py`, `tests/unit/test_generation_config.py`
- **Modified (other):**
  - `.gitattributes`: one rule plus a comment.
  - `docs/DECISIONS.md`: a dated registry note appended after §7. The earlier bytes are identical.
  - `docs/reviews/README.md`: handoff row only.
  - `docs/ROADMAP.md`: this slice's ledger row only.
  - New: `docs/reviews/M2B_MOCK_HANDOFF_R1.md` (this file).

The uncommitted documentation edits from Codex's M2-A reviews (README, ARCHITECTURE, M2_PLAN, the contract-example README, and earlier review-index and ROADMAP text) were not modified, apart from the two rows above. The shared documents were hash-snapshotted before this slice.

## 7. Acceptance status and limitations

| Acceptance criterion | Status after this slice |
| --- | --- |
| M2-AC1: mock path produces saved RTL | **Not met.** The mock returns the raw response; extraction (M2-C), storage (M2-D) and the controller (M2-E) don't exist yet. |
| M2-AC2: public/private split | **Contract and module support only:** prompt, request and import boundaries are tested. Full criterion needs the controller. |
| M2-AC3: two interchangeable adapters | **Not met.** Replay (M2-F) is missing. The provider tests are written against the protocol so replay can reuse them. |
| M2-AC8: no untrusted trust | **Registry half only:** `reviewed_evidence` recognizes exact bytes. Origin derivation is M2-E. |

Other limitations:
- The mock's model label echoes the request (`offline-mock` in the tests). Mock output demonstrates no model ability.
- `wrong-interface` is a synthetic, reviewed case with no M1 fixture; its trust anchor is the pinned bytes inside its response file.
- The registry module reads fixture files from the source checkout (an editable install is required, as in M1).
- FU-M1-1 (same-basename version logs) remains deferred.

## 8. Released ownership and next bounded task

The editing claim is **released** in the [ROADMAP ledger](../ROADMAP.md#3-collaboration-and-file-ownership-ledger).

Next:
1. **Independent review of this slice.** Suggested name: `M2B_MOCK_REVIEW_R1.md`.
2. **M2-C extraction and ANSI-only interface checks** in `rtl.py`, using the registry's reviewed expectations; in parallel after review, **M2-D generation storage**.
3. **M2-E controller and CLI**, then **M2-F replay**.

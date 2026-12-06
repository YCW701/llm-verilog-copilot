# M3 Live Demo L7 — Custom-Specification Contract Handoff R1

**Date:** December 4, 2026 (America/New_York)
**Implementer:** Claude Code
**Responds to:**
- the user's December 4, 2026 request: continue with a custom-specification, generation-only contract, contract first;
- [UI redesign review R1 §5](M3L6_UI_REDESIGN_REVIEW_R1.md#5-why-there-is-no-prompt-box-and-the-next-custom-input-slice);
- [UI redesign review R2 §5–§6](M3L6_UI_REDESIGN_REVIEW_R2.md).

**Status:** contract proposed, documentation only. It awaits independent Codex review. It is not an adoption, an approval or an implementation.

## 1. Deliverable

**[docs/contracts/custom_spec_v1/README.md](../contracts/custom_spec_v1/README.md)**, the proposed contract. It defines:

| Topic | Contract section | What it defines |
| --- | --- | --- |
| User input | §2 | The `CustomSpec` record: a strict UTF-8 description, canonicalized only by CRLF/CR→LF and a trim, limited to 2,000 code points and 4,000 bytes, with control-character, delimiter and credential-pattern refusals. A non-reserved top-module name. 1–32 ports from one linear line grammar, with a 1-bit port only as a scalar. Optional 1-bit clock and reset. |
| Interface | §3 | User-declared only in v1, so the existing exact interface check applies. |
| Identity and transport | §2, §4 | A `custom-<16 hex>` id from the canonical spec hash. `live-generate --spec FILE`. `check_live_config` allows a custom id only in generate-only mode with no profile. `live-verify` refuses one. The service takes `custom_spec` and requires that there is no verifier. |
| Provider request | §5 | A new prompt version, `rtl-custom-v1`, with the description verbatim between delimiter lines. `rtl-oneshot-v1` stays byte-identical. The largest prompt is under 8 KB, about 3,000 tokens or fewer, against the 16,384-token limit. |
| Metadata and storage | §6 | No new run file. An optional manifest key `task_source`, read as `registry` when absent. Inspector rules for custom runs: generate-only, no execution records, the spec hash rebuilt, the prompt re-rendered and compared, and no pass/fail. A new registry binding for adder4 runs. |
| Spend and execution | §7 | LD-D4 and LD-D5 unchanged, with no HDL execution for custom output. |
| Webpage | §8 | A "Describe a circuit" live mode posting `mode=custom` with every existing control. It shows "Generated — not verified" (a distinct fifth status), "No usable candidate", or NO VERDICT, and never PASS or FAIL. |
| Tests and slices | §9, §10 | Acceptance tests using fake providers only, and later slices C1 (backend), C2 (webpage) and C3 (an optional paid rehearsal, separately authorized), each with exact files. |

DECISIONS §10 gains a **proposed** subsection, LD-P29 to LD-P36. It records that the user's new request changes the earlier "no arbitrary task submission" boundary, for generation only and only under this contract once it is reviewed.

## 2. Code facts the contract rests on (read during this slice)

- **Task binding.**
  - `live_models.LIVE_SUPPORTED_TASKS = ("adder4",)`, and `check_live_config` enforces it.
  - `live_service.run_live_demo` gets the task from `local_tasks.get_task_spec(config.task_id)`.
  - `demo/jobs.py` pins `TASK_ID = "adder4"`.
- **The existing generate-only path.**
  - `live-generate` exists; it makes one paid inference and exits 3 when a candidate is saved.
  - `GENERATED_NOT_VERIFIED` is its stop reason.
- **Task record and prompt.**
  - `TaskSpec` already carries a description, top module, ports, clock, reset and constraints.
  - `prompts.py` imports only `config` and `models`.
- **Inspector.**
  - `live_inspection` requires **exact** manifest and config key sets.
  - It checks the manifest's prompt version and hash against the stored request, but never re-renders the prompt.
  - It does not compare `public_task.json` with the registry; LD-P34 proposes closing that gap.
- **Interface comparison.** `rtl._compare_ports` compares `(msb, lsb)` exactly, so a scalar and `[0:0]` differ. The contract therefore allows only the scalar form for 1-bit ports.
- **Webpage form parsing.** `demo/app.py` decodes the form body with `parse_qs`, whose default replacement turns invalid UTF-8 into U+FFFD. It allows `max_num_fields=8` and a `MAX_BODY_BYTES` of 4096. The custom form needs strict decoding and larger bounds (Q-C1).

## 3. Decisions for the user or Codex

These are listed in the contract's §11, with a recommendation for each:

| Question | Recommendation |
| --- | --- |
| **Q-C1:** form size | `/jobs` body cap 32 KiB and `max_num_fields` 12; `/cancel` unchanged. |
| **Q-C2:** rejected forms | Answer with 422 and the form rendered again: the submitter's own values escaped, a fixed message per field and a fresh nonce. This is a narrow exception to "no request text is reflected". |
| **Q-C3:** request preview | An offline "Preview request" that renders the prompt with no provider call, ledger access or run directory. |
| **Q-C4:** description limit | 2,000 code points and 4,000 bytes. |

## 4. Validation

This slice is documentation only, so no test suite was run. Checks actually run:

- The quoted code facts in §2 were read in the current working tree with `grep` and `sed`, against these files:
  - `live_models.py`, `live_service.py`, `live_inspection.py`, `prompts.py`, `models.py`, `rtl.py`, `cli.py`;
  - `demo/jobs.py` and `demo/app.py`.
- Every relative link in the new contract, this handoff and the DECISIONS subsection resolves to an existing file (a local link check; see the review-index row).
- No file under `src/`, `demo/` or `tests/`, and no fixture, gate, ledger or run evidence changed. The application file hashes match the [R2 handoff](M3L6_UI_REDESIGN_HANDOFF_R2.md) values.
- No API call, paid request, HDL execution, install, FPGA work, commit or push.

## 5. Limitations

- **Proposal only.** Nothing is implemented. The bounds and grammar are proposals, sized against the current limits, and may change in review.
- **No verification of custom designs.** By construction there is no checker for them. A later verification route would need a suitable trusted checker, a declared interface and the LD-D5 isolation gate, and it would be a separate contract. Model-written testbenches would not count as independent proof.
- **Real live repair is still undemonstrated**, as review R2 says. That is a separate authorization.
- **Physical FPGA acceptance (M3 AC13/AC14) is still open.**

## 6. Ownership

- **Claimed and edited:**
  - `docs/contracts/custom_spec_v1/README.md` (new);
  - this handoff (new);
  - `docs/DECISIONS.md` (one new proposed subsection at the end of §10);
  - `docs/reviews/README.md` (one status line and one handoff row);
  - `docs/ROADMAP.md` (the claim row and one dated sentence).
- **Ownership is released.** No active editing claim remains.

**Next bounded task:** Codex review of the contract. After approval, and after the open questions are answered, slice **C1 (backend)** goes under its own exact-file claim, followed by **C2 (webpage)**. Each slice gets its own handoff and review. No paid call is authorized by this work.

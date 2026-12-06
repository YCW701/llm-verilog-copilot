"""Deterministic builder for the live-schema-1 contract examples (live demo L1).

The JSON files in docs/contracts/live_demo_v1/ are generated from these records
and checked byte-for-byte by tests/unit/test_live_models.py. They are
ILLUSTRATIONS with fixed IDs, timestamps and hashes -- not output of any run. No
API call, isolated worker or execution of model-generated RTL produced them:

* the response text is written here by hand; usage is null (never invented);
* the execution profile, image digest and receipts are invented placeholders. A
  passing isolated example is not evidence that isolation works, and no profile
  is qualified (``QUALIFIED_EXECUTION_PROFILES`` is empty in L1).

Regenerate after a deliberate, reviewed contract change:

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/live_examples.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":  # allow running as a script without installing
    sys.path.insert(0, str(REPO_ROOT / "src"))

from verilog_copilot import live_models as L  # noqa: E402
from verilog_copilot import models as m  # noqa: E402
from verilog_copilot import repair_models as r  # noqa: E402
from verilog_copilot.benchmarks import local_tasks  # noqa: E402
from verilog_copilot.prompts import PROMPT_VERSION, render_prompt  # noqa: E402

EXAMPLES_DIR = REPO_ROOT / "docs" / "contracts" / "live_demo_v1"
T0 = "2026-11-23T00:00:00+00:00"
T1 = "2026-11-23T00:00:30+00:00"
TASK = local_tasks.get_task_spec("adder4")
LIMITS = L.PROPOSED_LIVE_LIMITS
ADAPTER_ID, ADAPTER_VERSION = "anthropic-messages", "l1-example"

# Hand-written stand-ins for model text (no API call). The first does not compile.
BROKEN_RTL = (b"module adder4 (input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n"
              b"  assign sum = a + b\nendmodule\n")
REPAIRED_RTL = (b"module adder4 (input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n"
                b"  assign sum = {1'b0, a} + {1'b0, b};\nendmodule\n")


def _sha(data: bytes | str) -> str:
    return m.sha256_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def ids(n: int, attempt: int = 0) -> dict[str, str]:
    """Fixed IDs; scenario ``n`` and attempt index keep every ID distinct."""
    tag = f"{n:016x}{attempt:016x}"
    return {k: f"{p}-{tag}" for k, p in (("run_id", "run"), ("sample_id", "smp"), ("trajectory_id", "trj"),
                                         ("request_id", "req"), ("response_id", "rsp"),
                                         ("candidate_id", "cand"))}


def _fenced(body: bytes) -> str:
    return "```verilog\n" + body.decode("utf-8") + "```\n"


# --- configuration and profile ---------------------------------------------------------------------


# The L1 examples were written under LD-D4's US$25 total and stay as historical contract records
# (demo_v1 contract §10 item 6): a new run refuses these configurations; the results stay inspectable.
HISTORICAL_SPEND = L.HISTORICAL_SPEND_BOUNDS


def config_generate_only() -> L.LiveRunConfig:
    return L.LiveRunConfig("adder4", L.LiveMode.GENERATE_ONLY, Path("runs/live-example-generate"),
                           spend=HISTORICAL_SPEND)


def config_verify_isolated() -> L.LiveRunConfig:
    return L.LiveRunConfig("adder4", L.LiveMode.VERIFY_ISOLATED, Path("runs/live-example-verify"),
                           execution_profile_id=PROFILE.profile_id, spend=HISTORICAL_SPEND)


PROFILE = L.ExecutionProfile(
    profile_id="example-icarus-worker", policy_version=L.EXECUTION_POLICY_VERSION,
    runtime="example-vm-container-runtime", runtime_version="example-0",
    image_digest=_sha("illustrative image; not built"), iverilog_version="Icarus Verilog version 13.0 (stable)",
    vvp_version="Icarus Verilog runtime version 13.0 (stable)")
PROFILE_SHA256 = L.execution_profile_sha256(PROFILE)
TRUSTED = (m.FileRecord("trusted/tb_adder4.v", _sha("illustrative trusted checker hash")),)


# --- request and response --------------------------------------------------------------------------


def live_request() -> m.GenerationRequest:
    i, prompt = ids(3), render_prompt(TASK)
    settings = L.live_settings(LIMITS)
    return m.GenerationRequest(
        request_id=i["request_id"], run_id=i["run_id"], sample_id=i["sample_id"],
        trajectory_id=i["trajectory_id"], attempt_index=0, task=TASK, task_sha256=m.task_content_sha256(TASK),
        prompt_version=PROMPT_VERSION, prompt_text=prompt, prompt_sha256=m.sha256_text(prompt),
        model_label=L.LIVE_MODEL, max_response_bytes=LIMITS.max_response_bytes, settings=settings,
        fingerprint_version=m.FINGERPRINT_VERSION,
        fingerprint=m.request_fingerprint(TASK, prompt_version=PROMPT_VERSION, prompt_text=prompt,
                                          model_label=L.LIVE_MODEL, max_response_bytes=LIMITS.max_response_bytes,
                                          settings=settings),
        created_at=T0)


def live_response(n: int = 3, attempt: int = 0, body: bytes = BROKEN_RTL) -> m.GenerationResponse:
    i, raw = ids(n, attempt), _fenced(body)
    encoded = raw.encode("utf-8")
    return m.GenerationResponse(
        response_id=i["response_id"], request_id=i["request_id"], adapter_id=ADAPTER_ID,
        adapter_version=ADAPTER_VERSION, provider_kind=m.ProviderKind.LIVE, model_label=L.LIVE_MODEL,
        status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=raw, raw_sha256=_sha(encoded),
        raw_bytes=len(encoded), error=None, latency_s=12.5, provider_request_id=None, usage=None, source=None,
        created_at=T0)


def live_candidate(n: int = 3, attempt: int = 0, body: bytes = BROKEN_RTL) -> r.RepairCandidate:
    """A live candidate reuses the M3 RepairCandidate record unchanged."""
    i = ids(n, attempt)
    return r.RepairCandidate(
        candidate_id=i["candidate_id"], run_id=ids(n)["run_id"], task_id="adder4", sample_id=ids(n)["sample_id"],
        trajectory_id=ids(n)["trajectory_id"], attempt_index=attempt,
        parent_candidate_id=ids(n, attempt - 1)["candidate_id"] if attempt else None,
        request_id=i["request_id"], response_id=i["response_id"],
        candidate_ref=r.candidate_file_ref("adder4", ids(n)["sample_id"], attempt),
        candidate_sha256=_sha(body), candidate_size=len(body),
        extraction=m.ExtractionStatus.OK, interface=m.InterfaceStatus.OK, admission=m.StageStatus.OK,
        origin=m.CandidateOrigin.MODEL_GENERATED,
        provenance=m.Provenance(m.ProvenanceSource.LIVE_RESPONSE, ADAPTER_ID, None, None, None,
                                "live model output; always model_generated"))


# --- isolated verification -------------------------------------------------------------------------


def _process(stage: str, exit_code: int) -> m.ProcessResult:
    argv = (["iverilog", "-g2005", "-s", "tb_adder4", "-o", "sim.vvp", "candidate.v", "trusted/tb_adder4.v"]
            if stage == "compile" else ["vvp", "-n", "sim.vvp", "+checker_nonce=<per-run>"])
    return m.ProcessResult(argv, "/work/scratch", exit_code, None, 0.05, False, f"{stage}.stdout.log",
                           f"{stage}.stderr.log", 0, 64 if exit_code else 0, False, False)


def _receipt(n: int, attempt: int, body: bytes, imported: tuple[str, ...]) -> L.ExecutionReceipt:
    return L.ExecutionReceipt(
        receipt_id=f"rcpt-{n:016x}{attempt:016x}", profile_id=PROFILE.profile_id, profile_sha256=PROFILE_SHA256,
        policy_version=L.EXECUTION_POLICY_VERSION, image_digest=PROFILE.image_digest,
        iverilog_version=PROFILE.iverilog_version, vvp_version=PROFILE.vvp_version,
        candidate_sha256=_sha(body), staged_candidate_sha256=_sha(body), trusted_files=TRUSTED,
        trusted_files_after=TRUSTED,
        enforced=L.EnforcedLimits(1.0, PROFILE.memory_bytes, 0, PROFILE.pids_limit, PROFILE.scratch_bytes, 45.0,
                                  True, True, True, True, True),
        imported_files=tuple(m.FileRecord(name, _sha(f"illustrative {name}")) for name in imported),
        cleanup_ok=True, started_at=T0, duration_s=1.5)


def isolated_blocked(body: bytes = BROKEN_RTL) -> L.IsolatedVerificationResult:
    return L.IsolatedVerificationResult(
        task_id="adder4", candidate_sha256=_sha(body), candidate_origin=m.CandidateOrigin.MODEL_GENERATED,
        blocked_reason=L.IsolationBlockedReason.NO_ADOPTED_POLICY, rtl_screen=m.StageStatus.NOT_RUN,
        policy_violations=(), compile=m.StageResult(), simulation=m.StageResult(), checker=None,
        verdict=m.Verdict.UNKNOWN, failure_category=m.FailureCategory.EXECUTION_POLICY_BLOCKED,
        message="no adopted isolation policy (Q05 open); nothing was executed", receipt=None,
        started_at=T0, duration_s=0.0)


def isolated_compile_error(n: int = 5) -> L.IsolatedVerificationResult:
    return L.IsolatedVerificationResult(
        task_id="adder4", candidate_sha256=_sha(BROKEN_RTL), candidate_origin=m.CandidateOrigin.MODEL_GENERATED,
        blocked_reason=None, rtl_screen=m.StageStatus.OK, policy_violations=(),
        compile=m.StageResult(m.StageStatus.FAILED, PROFILE.iverilog_version, _process("compile", 1)),
        simulation=m.StageResult(), checker=None, verdict=m.Verdict.FAIL,
        failure_category=m.FailureCategory.COMPILE_ERROR, message="illustrative compile error",
        receipt=_receipt(n, 0, BROKEN_RTL, ("compile.stdout.log", "compile.stderr.log")),
        started_at=T0, duration_s=1.5)


def isolated_pass(n: int = 5, attempt: int = 1) -> L.IsolatedVerificationResult:
    return L.IsolatedVerificationResult(
        task_id="adder4", candidate_sha256=_sha(REPAIRED_RTL), candidate_origin=m.CandidateOrigin.MODEL_GENERATED,
        blocked_reason=None, rtl_screen=m.StageStatus.OK, policy_violations=(),
        compile=m.StageResult(m.StageStatus.OK, PROFILE.iverilog_version, _process("compile", 0)),
        simulation=m.StageResult(m.StageStatus.OK, PROFILE.vvp_version, _process("simulation", 0)),
        checker=m.CheckerSummary(m.Verdict.PASS, m.FailureCategory.NONE, 1, 256, 0, 256, ""),
        verdict=m.Verdict.PASS, failure_category=m.FailureCategory.NONE,
        message="illustrative pass; not evidence that any isolation works",
        receipt=_receipt(n, attempt, REPAIRED_RTL, L.IMPORTABLE_OUTPUTS), started_at=T1, duration_s=2.0)


# --- attempts and results --------------------------------------------------------------------------


def _stages(terminal: m.GenerationStage, status: m.StageStatus, category: str) -> tuple[m.StageRecord, ...]:
    records, reached = [], False
    for stage in m.GENERATION_STAGE_ORDER:
        if stage is terminal:
            records.append(m.StageRecord(stage, status, category))
            reached = True
        else:
            records.append(m.StageRecord(stage, m.StageStatus.NOT_RUN if reached else m.StageStatus.OK))
    return tuple(records)


FEEDBACK = r.SanitizedFeedback(
    category=m.FailureCategory.COMPILE_ERROR.value,
    entries=(r.FeedbackEntry(r.FeedbackKind.COMPILER_DIAGNOSTIC, "syntax error", r.PUBLIC_CANDIDATE_LABEL, 3),),
    truncated=False)


def _attempt(n: int, index: int, body: bytes, *, terminal, status, verdict, category,
             isolated=None) -> L.LiveAttempt:
    i = ids(n, index)
    return L.LiveAttempt(
        attempt_index=index, outcome=r.AttemptOutcome.COMPLETED, request_id=i["request_id"],
        request_fingerprint=live_request().fingerprint if index == 0 else _sha(f"illustrative repair request {n}"),
        response_id=i["response_id"], candidate_id=i["candidate_id"],
        parent_candidate_id=ids(n, index - 1)["candidate_id"] if index else None, candidate_sha256=_sha(body),
        origin=m.CandidateOrigin.MODEL_GENERATED, stages=_stages(terminal, status, category),
        terminal_stage=terminal, verdict=verdict, category=category, isolated=isolated,
        isolated_ref=L.isolated_verification_ref("adder4", ids(n)["sample_id"], index) if isolated else None,
        feedback_sha256=r.feedback_sha256(FEEDBACK) if index else None,
        token_count_calls=1, counted_input_tokens=600 + 400 * index, usage=None)


def _result(n: int, mode: L.LiveMode, attempts: tuple[L.LiveAttempt, ...], stop: L.LiveStopReason) -> L.LiveResult:
    i, last = ids(n), attempts[-1]
    return L.LiveResult(
        run_id=i["run_id"], task_id="adder4", sample_id=i["sample_id"], trajectory_id=i["trajectory_id"],
        mode=mode, profile=L.SELECTED_PROFILE, attempts=attempts, stop_reason=stop, final_verdict=last.verdict,
        final_category=last.category, final_candidate_id=last.candidate_id, inference_calls=len(attempts),
        token_count_calls=len(attempts), repairs_invoked=len(attempts) - 1, prepared_not_invoked=0,
        transport_retries=0, usage_input_tokens=None, usage_output_tokens=None,
        reserved_microusd=L.PROPOSED_SPEND_POLICY.trajectory_reservation_microusd, estimated_microusd=None,
        limits=LIMITS, spend=HISTORICAL_SPEND, started_at=T0, finished_at=T1, duration_s=30.0)


def result_generate_only() -> L.LiveResult:
    attempt = _attempt(3, 0, BROKEN_RTL, terminal=m.GenerationStage.VERIFICATION, status=m.StageStatus.NOT_RUN,
                       verdict=m.Verdict.UNKNOWN, category=m.GenerationCategory.GENERATION_ONLY.value)
    return _result(3, L.LiveMode.GENERATE_ONLY, (attempt,), L.LiveStopReason.GENERATED_NOT_VERIFIED)


def result_execution_blocked() -> L.LiveResult:
    attempt = _attempt(4, 0, BROKEN_RTL, terminal=m.GenerationStage.VERIFICATION, status=m.StageStatus.OK,
                       verdict=m.Verdict.UNKNOWN, category=m.FailureCategory.EXECUTION_POLICY_BLOCKED.value,
                       isolated=isolated_blocked())
    return _result(4, L.LiveMode.VERIFY_ISOLATED, (attempt,), L.LiveStopReason.EXECUTION_BLOCKED)


def result_repaired() -> L.LiveResult:
    first = _attempt(5, 0, BROKEN_RTL, terminal=m.GenerationStage.VERIFICATION, status=m.StageStatus.OK,
                     verdict=m.Verdict.FAIL, category=m.FailureCategory.COMPILE_ERROR.value,
                     isolated=isolated_compile_error())
    second = _attempt(5, 1, REPAIRED_RTL, terminal=m.GenerationStage.VERIFICATION, status=m.StageStatus.OK,
                      verdict=m.Verdict.PASS, category=m.FailureCategory.NONE.value, isolated=isolated_pass())
    return _result(5, L.LiveMode.VERIFY_ISOLATED, (first, second), L.LiveStopReason.PASSED)


def examples() -> dict[str, object]:
    return {
        "live_config.generate_only.json": config_generate_only(),
        "live_config.verify_isolated.json": config_verify_isolated(),
        "execution_profile.example.json": PROFILE,
        "generation_request.live.json": live_request(),
        "generation_response.live.json": live_response(),
        "candidate.live.json": live_candidate(),
        "isolated_verification.blocked.json": isolated_blocked(),
        "isolated_verification.compile_error.json": isolated_compile_error(),
        "isolated_verification.pass.json": isolated_pass(),
        "live_result.generate_only.json": result_generate_only(),
        "live_result.execution_blocked.json": result_execution_blocked(),
        "live_result.repaired.json": result_repaired(),
    }


def render(obj: object) -> str:
    return json.dumps(m.to_jsonable(obj), indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    if argv != ["--write"]:
        print(__doc__)
        return 2
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, obj in examples().items():
        (EXAMPLES_DIR / name).write_text(render(obj), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))


__all__ = ["EXAMPLES_DIR", "HISTORICAL_SPEND", "PROFILE", "PROFILE_SHA256", "TRUSTED", "examples", "render"]

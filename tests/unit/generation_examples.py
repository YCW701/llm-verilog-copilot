"""Deterministic builder for the generation-schema-1 contract examples.

The JSON files in docs/contracts/generation_v1/ are generated from these records
and checked by tests/unit/test_generation_models.py. They are illustrative
contract examples with fixed IDs and timestamps -- NOT output of any run. M2-A
implements no provider, prompt builder, extractor, controller or CLI.

Regenerate after a deliberate, reviewed contract change:

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/unit/generation_examples.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":  # allow running as a script without installing
    sys.path.insert(0, str(REPO_ROOT / "src"))

from verilog_copilot.config import GenerationConfig  # noqa: E402
from verilog_copilot.models import (  # noqa: E402
    FINGERPRINT_VERSION,
    AdmissionCheck,
    ArtifactRef,
    Candidate,
    CandidateOrigin,
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
    FailureCategory,
    FileRecord,
    FinishReason,
    GenerationCategory,
    GenerationMode,
    GenerationRequest,
    GenerationResponse,
    GenerationStage,
    InterfaceStatus,
    OneShotResult,
    PortDirection,
    PortSpec,
    Provenance,
    ProvenancePolicy,
    ProvenanceSource,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderKind,
    ResponseSource,
    ResponseStatus,
    ReviewedFixtureEvidence,
    StageRecord,
    StageResult,
    StageStatus,
    TaskSpec,
    Verdict,
    VerificationResult,
    request_fingerprint,
    sha256_bytes,
    sha256_text,
    task_content_sha256,
    to_jsonable,
)

EXAMPLES_DIR = REPO_ROOT / "docs" / "contracts" / "generation_v1"
CORRECT_FIXTURE_REF = "tests/fixtures/adder4/candidates/correct.v"
CHECKER_REF = "tests/fixtures/adder4/tb_adder4.v"
T0 = "2026-11-15T00:00:00+00:00"
T1 = "2026-11-15T00:00:01+00:00"

def ids(n: int) -> dict[str, str]:
    """Distinct, fixed IDs per scenario: IDs identify attempts, so no two
    scenarios share one."""
    return {k: f"{p}-{n:032x}" for k, p in (("run_id", "run"), ("sample_id", "smp"), ("trajectory_id", "trj"),
                                            ("request_id", "req"), ("response_id", "rsp"),
                                            ("candidate_id", "cand"))}


def attempt_dir(n: int) -> str:
    return f"tasks/adder4/samples/{ids(n)['sample_id']}/attempts/000"


# Illustrative public task. The reviewed task registry is M2-C's
# benchmarks/local_tasks.py; this record only shows the contract shape.
ADDER4_TASK = TaskSpec(
    task_id="adder4",
    revision="r1",
    description=("Combinational 4-bit unsigned adder. Output sum is the 5-bit unsigned sum of "
                 "inputs a and b; sum[4] is the carry out."),
    top_module="adder4",
    ports=(
        PortSpec("a", PortDirection.INPUT, False, 3, 0),
        PortSpec("b", PortDirection.INPUT, False, 3, 0),
        PortSpec("sum", PortDirection.OUTPUT, False, 4, 0),
    ),
    constraints=("Verilog-2005 RTL", "single module, no parameters", "combinational: no clock or reset"),
)

# Placeholder prompt text; the versioned template is M2-B's prompts.py.
PROMPT_VERSION = "example-0"
PROMPT_TEXT = ("EXAMPLE ONLY (M2-B defines the real template). Write a synthesizable Verilog-2005 module "
               "named adder4 with inputs a[3:0], b[3:0] and output sum[4:0] where sum = a + b. "
               "Return one verilog code block.")
MODEL_LABEL = "offline-mock"
MAX_RESPONSE_BYTES = 1024 * 1024
# Synthetic wrong-interface module for the interface-mismatch scenario (never compiled).
WRONG_INTERFACE_RTL = (b"module adder4 (input wire [3:0] a, input wire [3:0] b, output wire [3:0] s);\n"
                       b"  assign s = a + b;\nendmodule\n")


def _correct_bytes() -> bytes:
    return (REPO_ROOT / CORRECT_FIXTURE_REF).read_bytes()


def _fenced(body: bytes) -> str:
    return "Here is the module:\n```verilog\n" + body.decode("utf-8") + "```\n"


def capabilities() -> ProviderCapabilities:
    return ProviderCapabilities("mock", "1", ProviderKind.OFFLINE_MOCK, (), MAX_RESPONSE_BYTES,
                                ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY)


def config() -> GenerationConfig:
    """Private configuration matching scenario 1 (generation-only mock run)."""
    return GenerationConfig(task_id="adder4", provider="mock", model_label=MODEL_LABEL,
                            mode=GenerationMode.GENERATE_ONLY, output_dir=Path("runs/m2-example"),
                            mock_case_id="fenced-correct")


def request(n: int = 1) -> GenerationRequest:
    i = ids(n)
    return GenerationRequest(
        request_id=i["request_id"], run_id=i["run_id"], sample_id=i["sample_id"],
        trajectory_id=i["trajectory_id"], attempt_index=0, task=ADDER4_TASK,
        task_sha256=task_content_sha256(ADDER4_TASK), prompt_version=PROMPT_VERSION, prompt_text=PROMPT_TEXT,
        prompt_sha256=sha256_text(PROMPT_TEXT), model_label=MODEL_LABEL, max_response_bytes=MAX_RESPONSE_BYTES,
        settings=(), fingerprint_version=FINGERPRINT_VERSION,
        fingerprint=request_fingerprint(ADDER4_TASK, prompt_version=PROMPT_VERSION, prompt_text=PROMPT_TEXT,
                                        model_label=MODEL_LABEL, max_response_bytes=MAX_RESPONSE_BYTES,
                                        settings=()),
        created_at=T0,
    )


def raw_response_text(n: int = 1) -> str:
    return _fenced(WRONG_INTERFACE_RTL if n == 3 else _correct_bytes())


def replay_source_live(raw_sha256: str = "0" * 64) -> ResponseSource:
    return ResponseSource("runs/earlier-live-run", "rsp-" + "f" * 32, "anthropic-messages", ProviderKind.LIVE,
                          "example-model", raw_sha256, ProvenanceSource.LIVE_RESPONSE)


def response_ok(n: int = 1) -> GenerationResponse:
    raw = raw_response_text(n)
    replay = n == 4
    return GenerationResponse(
        response_id=ids(n)["response_id"], request_id=ids(n)["request_id"],
        adapter_id="replay" if replay else "mock", adapter_version="1",
        provider_kind=ProviderKind.OFFLINE_REPLAY if replay else ProviderKind.OFFLINE_MOCK,
        model_label=MODEL_LABEL, status=ResponseStatus.OK, finish_reason=FinishReason.STOP, raw_text=raw,
        raw_sha256=sha256_text(raw), raw_bytes=len(raw.encode("utf-8")), error=None, latency_s=0.0,
        provider_request_id=None, usage=None,
        source=replay_source_live(sha256_text(raw)) if replay else None, created_at=T1,
    )


def response_error(n: int = 2) -> GenerationResponse:
    return GenerationResponse(
        response_id=ids(n)["response_id"], request_id=ids(n)["request_id"], adapter_id="mock",
        adapter_version="1", provider_kind=ProviderKind.OFFLINE_MOCK, model_label=MODEL_LABEL,
        status=ResponseStatus.ERROR, finish_reason=FinishReason.ERROR, raw_text=None, raw_sha256=None,
        raw_bytes=None,
        error=ProviderError(ProviderErrorCode.CASE_NOT_FOUND, "mock case 'missing-case' is not registered"),
        latency_s=0.0, provider_request_id=None, usage=None, source=None, created_at=T1,
    )


def extraction(n: int = 1) -> ExtractionResult:
    raw = raw_response_text(n).encode("utf-8")
    body = WRONG_INTERFACE_RTL if n == 3 else _correct_bytes()
    start = raw.index(body)
    return ExtractionResult(ExtractionStatus.OK, ExtractionMethod.FENCED, "example-0", start, start + len(body),
                            sha256_bytes(body), len(body))


def _candidate(n: int, *, body: bytes, interface: InterfaceStatus, admission: StageStatus,
               origin: CandidateOrigin | None, provenance: Provenance) -> Candidate:
    i = ids(n)
    return Candidate(
        candidate_id=i["candidate_id"], run_id=i["run_id"], task_id="adder4", sample_id=i["sample_id"],
        trajectory_id=i["trajectory_id"], attempt_index=0, parent_candidate_id=None,
        request_id=i["request_id"], response_id=i["response_id"], candidate_ref=f"{attempt_dir(n)}/candidate.v",
        candidate_sha256=sha256_bytes(body), candidate_size=len(body), extraction=ExtractionStatus.OK,
        interface=interface, admission=admission, origin=origin, provenance=provenance,
    )


def candidate_reviewed() -> Candidate:
    """Scenario 1: registered reviewed mock case; bytes match the fixture."""
    digest = sha256_bytes(_correct_bytes())
    return _candidate(1, body=_correct_bytes(), interface=InterfaceStatus.OK, admission=StageStatus.OK,
                      origin=CandidateOrigin.TEAM_AUTHORED, provenance=Provenance(
                          source=ProvenanceSource.MOCK_CASE, adapter_id="mock", case_id="fenced-correct",
                          reviewed_fixture=ReviewedFixtureEvidence("adder4-generation-v1", "fenced-correct",
                                                                   CORRECT_FIXTURE_REF, digest, digest),
                          replay_source=None,
                          basis="registered reviewed mock case; extracted bytes match the reviewed fixture"))


def candidate_wrong_interface() -> Candidate:
    """Scenario 3: stopped at the interface check; origin never resolved."""
    return _candidate(3, body=WRONG_INTERFACE_RTL, interface=InterfaceStatus.MISMATCH,
                      admission=StageStatus.NOT_RUN, origin=None, provenance=Provenance(
                          source=ProvenanceSource.MOCK_CASE, adapter_id="mock", case_id="wrong-interface",
                          reviewed_fixture=None, replay_source=None,
                          basis="pipeline stopped before provenance resolution"))


def candidate_replayed_model() -> Candidate:
    """Scenario 4: replayed live-model output. Its bytes equal the reviewed
    correct.v fixture, but model output stays model_generated regardless."""
    return _candidate(4, body=_correct_bytes(), interface=InterfaceStatus.OK, admission=StageStatus.OK,
                      origin=CandidateOrigin.MODEL_GENERATED, provenance=Provenance(
                          source=ProvenanceSource.REPLAY_RECORD, adapter_id="replay", case_id=None,
                          reviewed_fixture=None, replay_source=response_ok(4).source,
                          basis="replay of recorded live model output; equal bytes do not confer team origin"))


def _stages(terminal: GenerationStage, status: StageStatus, category: str) -> tuple[StageRecord, ...]:
    out, reached = [], False
    for stage in GenerationStage:
        if stage is terminal:
            out.append(StageRecord(stage, status, category))
            reached = True
        else:
            out.append(StageRecord(stage, StageStatus.NOT_RUN if reached else StageStatus.OK))
    return tuple(out)


def _attempt_artifacts(n: int, *names: str) -> tuple[ArtifactRef, ...]:
    return tuple(ArtifactRef(name.split(".")[0], f"{attempt_dir(n)}/{name}") for name in names)


def _result(n: int, *, mode, terminal, status, verdict, category, has_candidate=True,
            verification=None, verification_ref=None, artifacts=()) -> OneShotResult:
    i = ids(n)
    return OneShotResult(
        run_id=i["run_id"], task_id="adder4", sample_id=i["sample_id"], trajectory_id=i["trajectory_id"],
        request_id=i["request_id"], response_id=i["response_id"],
        candidate_id=i["candidate_id"] if has_candidate else None, mode=mode,
        stages=_stages(terminal, status, category), terminal_stage=terminal, verdict=verdict, category=category,
        verification=verification, verification_ref=verification_ref, provider_calls=1, transport_retries=0,
        repair_attempts=0, started_at=T0, finished_at=T1, duration_s=1.0, artifacts=artifacts,
    )


_FULL = ("request.json", "response.json", "candidate.json", "candidate.v")


def result_generation_only() -> OneShotResult:
    return _result(1, mode=GenerationMode.GENERATE_ONLY, terminal=GenerationStage.VERIFICATION,
                   status=StageStatus.NOT_RUN, verdict=Verdict.UNKNOWN,
                   category=GenerationCategory.GENERATION_ONLY.value, artifacts=_attempt_artifacts(1, *_FULL))


def result_provider_error() -> OneShotResult:
    return _result(2, mode=GenerationMode.VERIFY, terminal=GenerationStage.PROVIDER, status=StageStatus.TOOL_ERROR,
                   verdict=Verdict.UNKNOWN, category=GenerationCategory.PROVIDER_ERROR.value, has_candidate=False,
                   artifacts=_attempt_artifacts(2, "request.json", "response.json"))


def result_interface_mismatch() -> OneShotResult:
    return _result(3, mode=GenerationMode.VERIFY, terminal=GenerationStage.INTERFACE, status=StageStatus.FAILED,
                   verdict=Verdict.FAIL, category=GenerationCategory.INTERFACE_MISMATCH.value,
                   artifacts=_attempt_artifacts(3, *_FULL))


def blocked_m1_record() -> VerificationResult:
    """Shape of what public M1 verify() returns for MODEL_GENERATED input (no tool
    runs). test_generation_models checks it against a real verify() call."""
    return VerificationResult(
        task_id="adder4",
        candidate_source=FileRecord(f"{attempt_dir(4)}/candidate.v", sha256_bytes(_correct_bytes())),
        candidate_copy=FileRecord(f"{attempt_dir(4)}/verification/candidate.v", None),
        trusted_files=[FileRecord(CHECKER_REF, "0436fdfb2619d1308bd923ef7808fcb73e09751aabcba65ea2c80157e3048774")],
        compile=StageResult(), simulation=StageResult(), verdict=Verdict.UNKNOWN,
        failure_category=FailureCategory.EXECUTION_POLICY_BLOCKED,
        message=("execution of model_generated RTL is blocked until an execution-safety policy is adopted "
                 "and validated (DECISIONS Q05); nothing was compiled or simulated"),
        started_at=T1, duration_s=0.0, candidate_origin=CandidateOrigin.MODEL_GENERATED,
    )


def result_model_blocked() -> OneShotResult:
    return _result(4, mode=GenerationMode.VERIFY, terminal=GenerationStage.VERIFICATION, status=StageStatus.OK,
                   verdict=Verdict.UNKNOWN, category=FailureCategory.EXECUTION_POLICY_BLOCKED.value,
                   verification=blocked_m1_record(),
                   verification_ref=f"{attempt_dir(4)}/verification/verification.json",
                   artifacts=_attempt_artifacts(4, *_FULL))


def scenarios() -> dict[str, tuple[GenerationRequest, GenerationResponse, Candidate | None, OneShotResult]]:
    """Each scenario is one coherent attempt (request, response, candidate, result)."""
    return {
        "reviewed_generation_only": (request(1), response_ok(1), candidate_reviewed(), result_generation_only()),
        "provider_error": (request(2), response_error(2), None, result_provider_error()),
        "interface_mismatch": (request(3), response_ok(3), candidate_wrong_interface(), result_interface_mismatch()),
        "replayed_model_blocked": (request(4), response_ok(4), candidate_replayed_model(), result_model_blocked()),
    }


def examples() -> dict[str, object]:
    return {
        "task_spec.adder4.json": ADDER4_TASK,
        "provider_capabilities.mock.json": capabilities(),
        "generation_config.mock.json": config(),
        "generation_request.adder4.json": request(1),
        "generation_response.ok.json": response_ok(1),
        "generation_response.provider_error.json": response_error(2),
        "candidate.mock_reviewed.json": candidate_reviewed(),
        "candidate.replayed_model.json": candidate_replayed_model(),
        "one_shot_result.generation_only.json": result_generation_only(),
        "one_shot_result.provider_error.json": result_provider_error(),
        "one_shot_result.interface_mismatch.json": result_interface_mismatch(),
        "one_shot_result.model_blocked.json": result_model_blocked(),
    }


def render(obj: object) -> str:
    return json.dumps(to_jsonable(obj), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def main(argv: list[str]) -> int:
    if argv != ["--write"]:
        print(__doc__)
        return 2
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, obj in examples().items():
        (EXAMPLES_DIR / name).write_text(render(obj), encoding="utf-8")
        print(f"wrote {EXAMPLES_DIR / name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

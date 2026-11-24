"""Read one recorded response from a completed generation run."""

from __future__ import annotations

import errno
import json
import math
import os
import re
import stat
import time
from contextlib import ExitStack
from dataclasses import fields, replace
from datetime import datetime, timezone
from pathlib import Path

from verilog_copilot import models as m
from verilog_copilot.providers.base import error_response, request_problem

ADAPTER_ID = "replay"
MAX_RESPONSE_BYTES = 1024 * 1024
# JSON can take six bytes to represent one byte of raw text (e.g. '\u0000').
MAX_RESPONSE_RECORD_BYTES = 6 * MAX_RESPONSE_BYTES + 64 * 1024
_MAX_METADATA_BYTES = 8 * 1024 * 1024
_SHA256 = re.compile(r"[0-9a-f]{64}")
_CAPABILITIES = m.ProviderCapabilities(ADAPTER_ID, "1", m.ProviderKind.OFFLINE_REPLAY, (),
                                       MAX_RESPONSE_BYTES, m.ProvenancePolicy.PRESERVE_RECORDED_ORIGIN)


class _InvalidRecord(ValueError):
    pass


class _FingerprintMismatch(ValueError):
    pass


class _ResponseTooLarge(ValueError):
    pass


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise _InvalidRecord("record contains duplicate JSON keys")
        obj[key] = value
    return obj


def _reject_constant(value: str) -> None:
    raise _InvalidRecord("record contains a nonstandard JSON number")


def _int(value: str) -> int:
    if len(value) > 20:
        raise _InvalidRecord("record contains an oversized JSON integer")
    return int(value)


def _float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise _InvalidRecord("record contains a non-finite JSON number")
    return number


def _open_directory(path: str | Path, *, dir_fd: int | None = None) -> int:
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dir_fd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise _InvalidRecord("source run directories must be real directories, without symbolic links") from exc
        raise


def _read(root_fd: int, relative: str, limit: int, *, response: bool = False) -> tuple[dict, str]:
    if not m.is_safe_relative_ref(relative):
        raise _InvalidRecord("record path is outside the attempt layout")
    # Open each component relative to the preceding directory's descriptor. A
    # path replaced with a symlink cannot be followed between check and read.
    *parents, leaf = Path(relative).parts
    with ExitStack() as opened:
        parent_fd = root_fd
        for part in parents:
            parent_fd = _open_directory(part, dir_fd=parent_fd)
            opened.callback(os.close, parent_fd)
        if not stat.S_ISREG(os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False).st_mode):
            raise _InvalidRecord("record is not a contained regular file")
        fd = os.open(leaf, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent_fd)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise _InvalidRecord("record is not a contained regular file")
            data = handle.read(limit + 1)
    if len(data) > limit:
        error = _ResponseTooLarge if response else _InvalidRecord
        raise error("record exceeds its read limit")
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_constant,
                     parse_int=_int, parse_float=_float)
    if not isinstance(doc, dict) or doc.get("generation_schema_version") != m.GENERATION_SCHEMA_VERSION:
        raise _InvalidRecord("expected a generation-schema-1 record")
    # Re-check decoded strings. JSON escape sequences can produce lone surrogates.
    m.canonical_json_bytes(doc)
    return doc, m.sha256_bytes(data)


def _layout(record_source: Path) -> tuple[Path, str, str, str]:
    path = record_source.absolute()
    if ".." in path.parts or len(path.parts) < 8:
        raise _InvalidRecord("expected response.json inside a completed run")
    tasks, task_id, samples, sample_id, attempts, index, leaf = path.parts[-7:]
    if ((tasks, samples, attempts, index, leaf) != ("tasks", "samples", "attempts", "000", "response.json")
            or not m.is_safe_id(task_id) or not m.is_safe_id(sample_id)):
        raise _InvalidRecord("expected response.json in a one-shot attempt 000")
    root = path.parents[6]
    return root, f"tasks/{task_id}/samples/{sample_id}/attempts/000", task_id, sample_id


def _artifact_hashes(result: dict, required: dict[str, tuple[str, str]]) -> None:
    artifacts = result.get("artifacts")
    if not isinstance(artifacts, list):
        raise _InvalidRecord("source result has no artifact references")
    seen: set[str] = set()
    for item in artifacts:
        if not isinstance(item, dict) or set(item) != {"name", "path", "sha256"}:
            raise _InvalidRecord("source result contains malformed artifact references")
        path, name, digest = item["path"], item["name"], item["sha256"]
        if not m.is_safe_relative_ref(path) or not m.is_safe_id(name) or not isinstance(digest, str) \
                or not _SHA256.fullmatch(digest) or path in seen:
            raise _InvalidRecord("source result contains invalid or duplicate artifact references")
        seen.add(path)
        if path in required and (name, digest) != required[path]:
            raise _InvalidRecord("source artifact hash or role differs from its result reference")
    if not required.keys() <= seen:
        raise _InvalidRecord("source result does not reference the manifest, request and response")


def _timestamp(value: object) -> str:
    if not isinstance(value, str) or len(value) > 64:
        raise _InvalidRecord("record has an invalid timestamp")
    iso = value[:-1] + "+00:00" if value.endswith("Z") else value
    if datetime.fromisoformat(iso).tzinfo is None:
        raise _InvalidRecord("record timestamp needs a timezone")
    return value


def _original_response(doc: dict) -> m.GenerationResponse:
    if set(doc) != {f.name for f in fields(m.GenerationResponse)}:
        raise _InvalidRecord("source response fields differ from schema 1")
    kind = m.ProviderKind(doc["provider_kind"])
    if kind not in m.SUPPORTED_REPLAY_ORIGINS or doc["source"] is not None:
        raise _InvalidRecord("single-hop replay requires an original mock or live response")
    for key in ("response_id", "request_id", "adapter_id", "adapter_version"):
        if not m.is_safe_id(doc[key]):
            raise _InvalidRecord("source response has an invalid ID")
    model = doc["model_label"]
    if not isinstance(model, str) or not model or len(model) > 128:
        raise _InvalidRecord("source response has an invalid model label")
    provider_id = doc["provider_request_id"]
    if provider_id is not None and (not isinstance(provider_id, str) or len(provider_id) > 500):
        raise _InvalidRecord("source response has an invalid provider request ID")
    raw, digest, size = doc["raw_text"], doc["raw_sha256"], doc["raw_bytes"]
    if raw is not None and not isinstance(raw, str):
        raise _InvalidRecord("source response text is not a string")
    if digest is not None and (not isinstance(digest, str) or not _SHA256.fullmatch(digest)):
        raise _InvalidRecord("source response has an invalid raw SHA-256")
    if size is not None and (type(size) is not int or size < 0):
        raise _InvalidRecord("source response has an invalid raw byte count")
    latency = doc["latency_s"]
    if type(latency) not in (int, float) or latency < 0 or not math.isfinite(latency):
        raise _InvalidRecord("source response has an invalid latency")
    error = doc["error"]
    if error is not None:
        if (not isinstance(error, dict) or set(error) != {"code", "message"}
                or not isinstance(error["message"], str) or len(error["message"]) > m.MAX_PROVIDER_ERROR_MESSAGE_CHARS):
            raise _InvalidRecord("source response has malformed error metadata")
        error = m.ProviderError(m.ProviderErrorCode(error["code"]), error["message"])
    usage = doc["usage"]
    if usage is not None:
        if (not isinstance(usage, dict) or set(usage) != {"input_tokens", "output_tokens", "simulated"}
                or type(usage["simulated"]) is not bool or any(
                    n is not None and (type(n) is not int or n < 0)
                    for n in (usage["input_tokens"], usage["output_tokens"]))):
            raise _InvalidRecord("source response has malformed token usage")
        usage = m.Usage(**usage)
    response = m.GenerationResponse(**{**doc, "provider_kind": kind, "status": m.ResponseStatus(doc["status"]),
                                       "finish_reason": m.FinishReason(doc["finish_reason"]), "usage": usage,
                                       "error": error, "created_at": _timestamp(doc["created_at"])})
    if m.check_response(response):
        raise _InvalidRecord("source response failed byte or record validation")
    return response


def _load(record_source: Path, request: m.GenerationRequest) -> tuple[m.GenerationResponse, m.ResponseSource]:
    root, attempt, task_id, sample_id = _layout(record_source)
    req_path, rsp_path = f"{attempt}/request.json", f"{attempt}/response.json"
    if os.name != "posix":
        raise _InvalidRecord("contained replay requires a POSIX filesystem")
    root_fd = _open_directory(root)
    try:
        result, _ = _read(root_fd, "result.json", _MAX_METADATA_BYTES)
        manifest, manifest_hash = _read(root_fd, "manifest.json", _MAX_METADATA_BYTES)
        stored, req_hash = _read(root_fd, req_path, MAX_RESPONSE_BYTES)
        response_data, rsp_hash = _read(root_fd, rsp_path, MAX_RESPONSE_RECORD_BYTES, response=True)
    finally:
        os.close(root_fd)
    _artifact_hashes(result, {"manifest.json": ("manifest", manifest_hash), req_path: ("request", req_hash),
                              rsp_path: ("response", rsp_hash)})
    original = _original_response(response_data)

    wanted = m.to_jsonable(request)
    if set(stored) != set(wanted):
        raise _InvalidRecord("source request fields differ from schema 1")
    ids = ("request_id", "run_id", "sample_id", "trajectory_id")
    if any(not m.is_safe_id(stored[key]) or stored[key] != result.get(key) for key in ids):
        raise _InvalidRecord("source request IDs do not match the source result")
    _timestamp(stored["created_at"])
    identity = (stored["sample_id"], original.request_id, original.response_id, stored["run_id"])
    if identity != (sample_id, stored["request_id"], result.get("response_id"), manifest.get("run_id")) \
            or task_id != result.get("task_id") or original.model_label != stored["model_label"]:
        raise _InvalidRecord("source attempt identity does not match its records")
    provider = manifest.get("provider")
    if not isinstance(provider, dict) or any(provider.get(key) != value for key, value in (
        ("kind", original.provider_kind.value), ("adapter_id", original.adapter_id),
        ("adapter_version", original.adapter_version),
        ("provenance_policy", m.PROVIDER_PROVENANCE_POLICIES[original.provider_kind].value),
    )):
        raise _InvalidRecord("source response disagrees with the original provider metadata")
    fingerprint = {"version": stored["fingerprint_version"], "value": stored["fingerprint"]}
    if manifest.get("request_fingerprint") != fingerprint:
        raise _InvalidRecord("source request fingerprint disagrees with its manifest")
    if original.raw_bytes is not None and original.raw_bytes > min(request.max_response_bytes, MAX_RESPONSE_BYTES):
        raise _ResponseTooLarge("recorded response exceeds the current byte budget")
    ignored = {*ids, "created_at"}
    if task_id != request.task.task_id or any(
            m.canonical_json_bytes(stored[key]) != m.canonical_json_bytes(wanted[key])
            for key in wanted.keys() - ignored):
        raise _FingerprintMismatch("recorded request differs from the current request fingerprint or content")

    source = m.ResponseSource(stored["run_id"], original.response_id, original.adapter_id, original.provider_kind,
                              original.model_label, original.raw_sha256 or rsp_hash,
                              m.SUPPORTED_REPLAY_ORIGINS[original.provider_kind])
    return original, source


class ReplayProvider:
    """Replay an original response via a fresh event without inference or execution."""

    def __init__(self, record_source: Path) -> None:
        self.record_source = Path(record_source)
        self.calls = 0

    @property
    def capabilities(self) -> m.ProviderCapabilities:
        return _CAPABILITIES

    def generate(self, request: m.GenerationRequest) -> m.GenerationResponse:
        if not isinstance(request, m.GenerationRequest):
            raise TypeError(f"expected GenerationRequest, got {type(request).__name__}")
        self.calls += 1
        start = time.monotonic()
        response_id = m.new_id("rsp")

        def fail(code: m.ProviderErrorCode, message: str) -> m.GenerationResponse:
            return error_response(request, self.capabilities, m.ProviderError(code, message),
                                  response_id=response_id, latency_s=time.monotonic() - start,
                                  created_at=datetime.now(timezone.utc).isoformat())

        problem = request_problem(request, self.capabilities)
        if problem is not None:
            return fail(problem.code, problem.message)
        try:
            original, source = _load(self.record_source, request)
        except _ResponseTooLarge as exc:
            return fail(m.ProviderErrorCode.RESPONSE_TOO_LARGE, str(exc))
        except _FingerprintMismatch as exc:
            return fail(m.ProviderErrorCode.REPLAY_FINGERPRINT_MISMATCH, str(exc))
        except _InvalidRecord as exc:
            return fail(m.ProviderErrorCode.REPLAY_RECORD_INVALID, str(exc))
        except (OSError, ValueError, TypeError, RecursionError):
            return fail(m.ProviderErrorCode.REPLAY_RECORD_INVALID, "could not read a valid source run record")
        return replace(original, response_id=response_id, request_id=request.request_id,
                       provider_kind=self.capabilities.kind, adapter_id=self.capabilities.adapter_id,
                       adapter_version=self.capabilities.adapter_version, provider_request_id=None,
                       usage=None, source=source, latency_s=time.monotonic() - start,
                       created_at=datetime.now(timezone.utc).isoformat())

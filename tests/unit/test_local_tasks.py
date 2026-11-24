"""Public task registry (M2-C prerequisite). Offline."""

from __future__ import annotations

import ast
import json

import pytest

import generation_examples as ex
from verilog_copilot.benchmarks import local_fixtures, local_tasks
from verilog_copilot.models import PortDirection, PortSpec, check_task_spec, task_content_sha256, to_jsonable

SRC = ex.REPO_ROOT / "src" / "verilog_copilot"


def test_registered_tasks():
    assert local_tasks.task_ids() == ["adder4"]
    with pytest.raises(KeyError):
        local_tasks.get_task_spec("missing-task")


def test_adder4_public_task_matches_the_approved_contract_example():
    task = local_tasks.get_task_spec("adder4")
    assert check_task_spec(task) == []
    assert task == ex.ADDER4_TASK
    assert task_content_sha256(task) == "6352f6090fe7ee83890df4eb489a819aaf90a7925a50d2a5da0711a72ee923d0"


def test_adder4_interface_matches_the_trusted_fixture_task():
    task = local_tasks.get_task_spec("adder4")
    bundle = local_fixtures.get_bundle("adder4")
    assert task.top_module == bundle.dut_top
    assert task.ports == (PortSpec("a", PortDirection.INPUT, False, 3, 0),
                          PortSpec("b", PortDirection.INPUT, False, 3, 0),
                          PortSpec("sum", PortDirection.OUTPUT, False, 4, 0))
    assert task.parameters == () and task.clock is None and task.reset is None


def test_public_task_contains_no_private_verification_material():
    bundle = local_fixtures.get_bundle("adder4")
    checker = bundle.trusted_files[0]
    text = json.dumps(to_jsonable(local_tasks.get_task_spec("adder4")))
    for secret in (str(checker.path), checker.sha256, bundle.testbench_top, bundle.nonce_plusarg, "CHECKER_RESULT"):
        assert secret not in text


def test_local_tasks_does_not_import_private_verification_code():
    tree = ast.parse((SRC / "benchmarks" / "local_tasks.py").read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert imported <= {"__future__", "verilog_copilot.models"}, imported

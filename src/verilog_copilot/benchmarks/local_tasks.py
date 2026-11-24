"""Public task registry for the local fixture tasks (M2-C prerequisite).

This module holds ONLY public task data: what a provider may be told. The
private verification bundle (checker path, hash, nonce protocol) stays in
``local_fixtures.py`` and is never imported here, so a task cannot be derived by
serializing private verification material.
"""

from __future__ import annotations

from verilog_copilot.models import PortDirection, PortSpec, TaskSpec, check_task_spec

_TASKS: dict[str, TaskSpec] = {
    "adder4": TaskSpec(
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
    ),
}

for _task in _TASKS.values():  # registry entries are reviewed code; fail at import if malformed
    if check_task_spec(_task):
        raise RuntimeError(f"invalid public task {_task.task_id}: {check_task_spec(_task)}")


def task_ids() -> list[str]:
    return sorted(_TASKS)


def get_task_spec(task_id: str) -> TaskSpec:
    """Public task by ID. Raises KeyError for an unknown task."""
    return _TASKS[task_id]

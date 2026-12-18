# SPDX-License-Identifier: GPL-3.0-or-later
"""Dispatch-scoped HydroAgent constraints for the single-step CLI."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
from typing import Iterator, NoReturn

from symfluence.core.exceptions import ModelExecutionError
from symfluence.workflow_steps import WORKFLOW_STEP_NAMES


class ExecutionProhibited(ModelExecutionError):
    """A user prohibition or an unsupported check prevented dispatch."""


def _block(reason: str) -> NoReturn:
    raise ExecutionProhibited(f"Execution blocked: {reason}. Clarify the workflow with the user")


_MODEL_STEPS = frozenset({"model_specific_preprocessing", "run_model", "postprocess_results"})
# These steps have been inspected for the routing constraint. Calibration has
# separate workers and cannot be authorized by ModelManager's resolution.
_ROUTING_CHECKED_STEPS = _MODEL_STEPS | {
    "setup_project", "create_pour_point", "define_domain", "discretize_domain",
    "acquire_attributes", "acquire_forcings", "process_observed_data",
    "model_agnostic_preprocessing",
}


@dataclass(frozen=True)
class ExecutionProhibitions:
    steps: frozenset[str]
    routing_models: frozenset[str]


_active: ContextVar[ExecutionProhibitions | None] = ContextVar("execution_prohibitions", default=None)


def _read(value: str) -> ExecutionProhibitions:
    try:
        data = json.loads(value)
    except ValueError:
        _block("invalid execution prohibitions")
    if not isinstance(data, dict) or set(data) != {"steps", "routing_models"}:
        _block("unrecognized execution prohibition format")
    for items in data.values():
        if not isinstance(items, list) or any(not isinstance(x, str) or not x.strip() for x in items):
            _block("invalid execution prohibition value")
    steps = frozenset(x.strip().casefold() for x in data["steps"])
    routing = frozenset(x.strip().casefold() for x in data["routing_models"])
    if steps.difference(WORKFLOW_STEP_NAMES):
        _block("the backend cannot verify an unknown prohibited operation")
    if routing - {"mizuroute"}:
        _block("the backend cannot verify the supplied routing prohibition")
    return ExecutionProhibitions(steps, routing)


@contextmanager
def execution_prohibitions(step: str, payload: str | None) -> Iterator[None]:
    """Validate and bind intent for the duration of a single CLI dispatch."""
    if payload is None:
        yield
        return

    restrictions = _read(payload)
    if step in restrictions.steps or (step == "calibrate_model" and "run_model" in restrictions.steps):
        _block(f"operation {step} is prohibited")
    if restrictions.routing_models and step not in _ROUTING_CHECKED_STEPS:
        _block(f"cannot verify the effective routing workflow for {step}")
    token = _active.set(restrictions)
    try:
        yield
    finally:
        _active.reset(token)


def check_operation(step: str) -> None:
    """Guard an implicit operation reached inside an otherwise permitted step."""
    restrictions = _active.get()
    if restrictions is not None and step in restrictions.steps:
        _block(f"effective operation {step} is prohibited")


def check_model_workflow(workflow: list[str], *, coupling_mode: str | None = None) -> None:
    """Check the exact model list the caller will consume, before its first action."""
    restrictions = _active.get()
    if restrictions is None or not restrictions.routing_models:
        return

    names = {name.casefold() for name in workflow}
    conflicts = names & restrictions.routing_models
    if conflicts:
        path = " -> ".join(workflow)
        _block(f"resolved model workflow {path} includes prohibited {', '.join(sorted(conflicts))}")
    # Other models may route internally, and dCoupler can build a separate
    # graph. Neither is covered by the controlled SUMMA sequence.
    if names != {"summa"} or coupling_mode == "dcoupler":
        _block("cannot verify the routing prohibition outside the SUMMA-only sequential workflow")

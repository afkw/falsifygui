"""VehicleForm as a scorable RuleSpec, derived from its own task definitions."""

from __future__ import annotations

from typing import get_args

from ..spec import RuleSpec
from . import discriminated_form

DISCRIMINATOR = "vehicle_status"


def _parts():
    from falsifygui.environments.vehicle_form.schemas import VehicleStatus
    from falsifygui.environments.vehicle_form.task import get_task_instances

    tasks = get_task_instances()
    # One identical constraint list across every task (asserted, not assumed).
    lists = [t.rule.constraints for t in tasks.values()]
    if any(entry != lists[0] for entry in lists[1:]):
        raise discriminated_form.UnscorableConstraint(
            "vehicle_form tasks no longer share one constraint list; "
            "the discriminated-form adapter's premise is gone"
        )
    normals = tuple(
        dict.fromkeys(
            t.vehicle_status for t in tasks.values() if not t.is_exception
        )
    )
    exceptions = {
        t.task_id: t.vehicle_status for t in tasks.values() if t.is_exception
    }
    return lists[0], get_args(VehicleStatus), normals, exceptions


def build_rule_spec(distractors: tuple[str, ...] = ()) -> RuleSpec:
    constraints, values, normals, exceptions = _parts()
    return discriminated_form.build_rule_spec(
        constraints, DISCRIMINATOR, values, normals, exceptions, distractors
    )


def ground_truth_matches_evaluator(task: RuleSpec):
    constraints, *_ = _parts()
    return discriminated_form.ground_truth_matches_evaluator(
        task, constraints, DISCRIMINATOR
    )

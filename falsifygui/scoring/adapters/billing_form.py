"""BillingForm as a scorable RuleSpec, derived from its own task definitions."""

from __future__ import annotations

from typing import get_args

from ..spec import RuleSpec
from . import discriminated_form

DISCRIMINATOR = "delivery_method"


def _parts():
    from falsifygui.environments.billing_form.schemas import DeliveryMethod
    from falsifygui.environments.billing_form.task import get_task_instances

    tasks = get_task_instances()
    # One identical constraint list across every task (asserted, not assumed).
    lists = [t.rule.constraints for t in tasks.values()]
    if any(entry != lists[0] for entry in lists[1:]):
        raise discriminated_form.UnscorableConstraint(
            "billing_form tasks no longer share one constraint list; "
            "the discriminated-form adapter's premise is gone"
        )
    normals = tuple(
        dict.fromkeys(
            t.delivery_method for t in tasks.values() if not t.is_exception
        )
    )
    exceptions = {
        t.task_id: t.delivery_method for t in tasks.values() if t.is_exception
    }
    return lists[0], get_args(DeliveryMethod), normals, exceptions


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

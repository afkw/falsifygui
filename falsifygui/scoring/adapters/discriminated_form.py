"""Derive a scorable `RuleSpec` for a discriminated-form environment.

billing_form and vehicle_form share one structure: a single constraint list,
identical across every task, whose `required_if` / `forbidden_if` conditions
name a categorical *discriminator* field (`delivery_method`,
`vehicle_status`). A task exercises one discriminator value; exception tasks
are the values where the conditional constraints invert the apparent rule.
form_rules is the older shape (per-task constraint lists, implicit
account_type scoping) and keeps its own adapter.

The grid is discriminator x one present/absent axis per constrained field.
As with the form_rules adapter, `ground_truth_matches_evaluator` pins the
compiled predicate to `form_rules.rules.evaluate_constraints` -- the same
function both live apps use to accept or reject a submission -- so the spec
is an assertion about the environment, not about itself.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..fields import FieldSchema, State, parse_field
from ..rulebook import compile_rulebook
from ..spec import CarveOut, RuleSpec
from .form_rules import PRESENT_VALUE, UnscorableConstraint

if TYPE_CHECKING:
    from falsifygui.environments.form_rules.schemas import FieldConstraint

Requirement = str  # "present" | "absent"


def effective_requirements(
    constraints: list[FieldConstraint], discriminator: str, value: str
) -> dict[str, Requirement]:
    """What each field must be, under one discriminator value.

    A field both required and forbidden under the same value has no
    satisfiable state -- that is a task-definition bug, not a scoring case.
    """
    requirements: dict[str, Requirement] = {}

    def note(field: str, requirement: Requirement) -> None:
        previous = requirements.get(field)
        if previous is not None and previous != requirement:
            raise UnscorableConstraint(
                f"{field}: both required and forbidden when {discriminator}={value!r}"
            )
        requirements[field] = requirement

    for constraint in constraints:
        if constraint.operator == "required":
            note(constraint.field, "present")
        elif constraint.operator == "forbidden":
            note(constraint.field, "absent")
        elif constraint.operator in ("required_if", "forbidden_if"):
            condition = constraint.condition or {}
            if condition.get("field") != discriminator:
                raise UnscorableConstraint(
                    f"{constraint.field}: condition on {condition.get('field')!r}, "
                    f"but this adapter models only {discriminator!r} as an axis"
                )
            if condition.get("equals") == value:
                note(
                    constraint.field,
                    "present" if constraint.operator == "required_if" else "absent",
                )
        else:
            raise UnscorableConstraint(
                f"{constraint.field}: operator {constraint.operator!r} compares a "
                "value, which a presence grid cannot represent"
            )
    return requirements


def _conjunction(
    discriminator: str, value: str, requirements: dict[str, Requirement]
) -> list[dict[str, Any]]:
    conditions: list[dict[str, Any]] = [
        {"field": discriminator, "op": "==", "value": value}
    ]
    for field, requirement in sorted(requirements.items()):
        conditions.append(
            {"field": field, "op": "==", "value": requirement == "present"}
        )
    return conditions


def build_rule_spec(
    constraints: list[FieldConstraint],
    discriminator: str,
    discriminator_values: tuple[str, ...],
    normal_values: tuple[str, ...],
    exception_values: dict[str, str],  # carve-out name -> discriminator value
    distractors: tuple[str, ...] = (),
) -> RuleSpec:
    """One RuleSpec for the whole environment.

    The apparent rule is what the non-exception tasks teach, generalised to
    every discriminator value -- the overgeneralisation under study. Each
    exception value becomes one blocking carve-out scoped to it (a form only
    ever *rejects*, so every form exception is blocking; see MERGE.md on RQ2).
    """
    per_value = {
        value: effective_requirements(constraints, discriminator, value)
        for value in discriminator_values
    }

    reference = per_value[normal_values[0]]
    for value in normal_values[1:]:
        if per_value[value] != reference:
            raise UnscorableConstraint(
                "non-exception discriminator values disagree, so there is no "
                f"single apparent rule: {normal_values[0]!r} vs {value!r}"
            )

    constrained = sorted(
        {c.field for c in constraints} | set(distractors)
    )
    schema = FieldSchema(
        [
            parse_field(
                {
                    "name": discriminator,
                    "type": "categorical",
                    "values": list(discriminator_values),
                }
            ),
            *(parse_field({"name": name, "type": "boolean"}) for name in constrained),
        ]
    )

    base_rule = {
        "rules": [
            {
                "if": [
                    {"field": field, "op": "==", "value": requirement == "present"}
                    for field, requirement in sorted(reference.items())
                ],
                "then": "success",
            }
        ],
        "default": "fail",
    }

    carveouts = tuple(
        CarveOut(
            name=name,
            polarity="blocking",
            rules=[
                {
                    "if": _conjunction(discriminator, value, per_value[value]),
                    "then": "success",
                },
                {
                    "if": [{"field": discriminator, "op": "==", "value": value}],
                    "then": "fail",
                },
            ],
        )
        for name, value in sorted(exception_values.items())
    )
    return RuleSpec(schema=schema, base_rule=base_rule, carveouts=carveouts)


def state_to_submission(state: State, discriminator: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for name, value in state.items():
        if name == discriminator:
            data[name] = str(value)
        else:
            data[name] = PRESENT_VALUE if value else ""
    return data


def ground_truth_matches_evaluator(
    task: RuleSpec, constraints: list[FieldConstraint], discriminator: str
) -> list[State]:
    """States where the compiled ground truth disagrees with the live
    evaluator both apps actually use. Empty list = pinned."""
    from falsifygui.environments.form_rules.rules import evaluate_constraints

    truth = compile_rulebook(task.ground_truth_rulebook(), task.schema)
    disagreements: list[State] = []
    for state in task.schema.grid():
        data = state_to_submission(state, discriminator)
        evaluator_accepts = not evaluate_constraints(constraints, data)
        if truth(state) != evaluator_accepts:
            disagreements.append(state)
    return disagreements

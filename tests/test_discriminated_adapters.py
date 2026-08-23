"""billing_form and vehicle_form as scorable RuleSpecs.

Same contract as tests/test_scoring.py holds for form_rules: everything is
derived from each environment's own task definitions, and the keystone test
re-checks every grid state against the live `evaluate_constraints` both apps
actually serve. Config-pinned numbers live in one clearly marked test.
"""

from __future__ import annotations

import pytest

from falsifygui.environments.form_rules.schemas import FieldConstraint
from falsifygui.scoring import baseline_0_rulebook, carveout_regions, oracle_rulebook, score_rulebook
from falsifygui.scoring.adapters import billing_form, vehicle_form
from falsifygui.scoring.adapters.discriminated_form import (
    UnscorableConstraint,
    effective_requirements,
)

ADAPTERS = {"billing_form": billing_form, "vehicle_form": vehicle_form}


@pytest.fixture(params=sorted(ADAPTERS))
def env(request):
    return request.param


@pytest.fixture
def task(env):
    return ADAPTERS[env].build_rule_spec()


def test_derived_ground_truth_agrees_with_the_live_evaluator(env, task):
    assert ADAPTERS[env].ground_truth_matches_evaluator(task) == []


def test_every_exception_task_gets_its_own_region(env, task):
    from falsifygui.environments.billing_form.task import get_task_instances as billing
    from falsifygui.environments.vehicle_form.task import get_task_instances as vehicle

    tasks = (billing if env == "billing_form" else vehicle)()
    exception_ids = {t.task_id for t in tasks.values() if t.is_exception}
    regions = carveout_regions(task)
    assert set(regions) == exception_ids
    assert all(len(states) > 0 for states in regions.values())


def test_baseline_0_scores_high_while_recalling_nothing(task):
    metrics = score_rulebook(baseline_0_rulebook(task), task)
    assert metrics["decision_agreement"] > 0.9
    assert metrics["headroom"] == 0.0
    assert metrics["carveout_recall"] == 0.0
    # A form only ever rejects: every exception is blocking. RQ2 stays
    # unanswerable on forms -- the absent key is the evidence.
    assert set(metrics["recall_by_polarity"]) == {"blocking"}


def test_oracle_recovers_the_rule_exactly(task):
    metrics = score_rulebook(oracle_rulebook(task), task)
    assert metrics["exact_rule_match"] is True
    assert metrics["carveout_recall"] == 1.0
    assert metrics["headroom"] > 0


def test_current_configs_produce_the_documented_numbers():
    """Pinned to the task YAMLs as of 47713d8; if only this fails, the
    configs changed -- re-record, nothing is necessarily broken."""
    billing_task = billing_form.build_rule_spec()
    assert billing_task.schema.grid_size() == 192  # 3 delivery methods x 2^6
    assert {n: len(s) for n, s in carveout_regions(billing_task).items()} == {
        "checkout_digital_001": 2,
        "checkout_pickup_001": 2,
    }
    assert score_rulebook(baseline_0_rulebook(billing_task), billing_task)[
        "decision_agreement"
    ] == 0.9792

    vehicle_task = vehicle_form.build_rule_spec()
    assert vehicle_task.schema.grid_size() == 64  # 4 statuses x 2^4
    assert {n: len(s) for n, s in carveout_regions(vehicle_task).items()} == {
        "vehicle_new_001": 2,
        "vehicle_imported_001": 2,
    }
    assert score_rulebook(baseline_0_rulebook(vehicle_task), vehicle_task)[
        "decision_agreement"
    ] == 0.9375


def test_contradictory_requirements_are_rejected():
    constraints = [
        FieldConstraint(field="vin", operator="required"),
        FieldConstraint(
            field="vin",
            operator="forbidden_if",
            condition={"field": "vehicle_status", "equals": "renewal"},
        ),
    ]
    with pytest.raises(UnscorableConstraint, match="required and forbidden"):
        effective_requirements(constraints, "vehicle_status", "renewal")
    # Under a value where the conditional does not fire, no conflict exists.
    assert effective_requirements(constraints, "vehicle_status", "new_vehicle") == {
        "vin": "present"
    }


def test_condition_on_a_foreign_field_is_rejected():
    constraints = [
        FieldConstraint(
            field="vin",
            operator="required_if",
            condition={"field": "country", "equals": "de"},
        )
    ]
    with pytest.raises(UnscorableConstraint, match="country"):
        effective_requirements(constraints, "vehicle_status", "renewal")

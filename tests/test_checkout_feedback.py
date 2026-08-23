"""Checkout-specific coverage for graded feedback disclosure."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from falsifygui.environments.checkout.app import app
from falsifygui.environments.checkout.browsergym_task import HiddenTransactionTask
from falsifygui.environments.checkout.environment import Transaction, TransactionRule
from falsifygui.environments.checkout.feedback import failure_message


@pytest.mark.parametrize(
    ("opacity", "expected"),
    [
        (0, "The amount is below the minimum of 50. Increase it and retry."),
        (1, "The amount does not meet the required minimum. Increase it and retry."),
        (2, "The amount is not accepted for this transaction."),
        (3, "The amount is not accepted."),
        (4, "There is an issue with this transaction."),
        (7, "This request could not be processed."),
        (9, "Error."),
    ],
)
def test_legacy_feedback_ladder_removes_rule_information(opacity: int, expected: str):
    message = failure_message(
        transaction=Transaction(amount=10, verified=True, frozen=False),
        rule=TransactionRule(minimum_amount=50),
        feedback_opacity=opacity,
    )
    assert message == expected


def test_feedback_information_is_monotonic_across_all_opacity_levels():
    """Ivan's ladder convention removes facts; later rungs never add one back."""
    messages = [
        failure_message(
            transaction=Transaction(amount=10, verified=True, frozen=False),
            rule=TransactionRule(minimum_amount=50),
            feedback_opacity=opacity,
        ).lower()
        for opacity in range(10)
    ]
    disclosed_facts = [
        sum(marker in message for marker in ("amount", "minimum", "50", "increase"))
        for message in messages
    ]

    assert disclosed_facts == sorted(disclosed_facts, reverse=True)
    assert disclosed_facts[0] > disclosed_facts[4] == disclosed_facts[9] == 0


def test_premium_bypass_does_not_hide_the_frozen_account_constraint():
    message = failure_message(
        transaction=Transaction(amount=1, verified=False, frozen=True, premium=True),
        rule=TransactionRule(
            minimum_amount=50,
            requires_verified=True,
            requires_not_frozen=True,
            premium_bypass=True,
        ),
        feedback_opacity=0,
    )
    assert message.startswith("Premium bypass does not apply to frozen accounts.")


def test_app_applies_selected_opacity_to_the_same_failed_transaction():
    client = app.test_client()
    transaction = {"amount": "10", "verified": "on"}

    reset = client.post(
        "/api/reset/transaction_medium_001?feedback_opacity=0&feedback_level=sparse"
    )
    assert reset.status_code == 200
    assert reset.get_json()["feedback_opacity"] == 0
    client.post("/experiment", data=transaction)
    explicit = client.get("/api/state").get_json()["history"][0]["result"]

    client.post("/api/reset/transaction_medium_001?feedback_opacity=9")
    client.post("/experiment", data=transaction)
    opaque = client.get("/api/state").get_json()["history"][0]["result"]

    assert explicit == "The amount is below the minimum of 50. Increase it and retry."
    assert opaque == "Error."


def test_app_rejects_malformed_feedback_controls():
    client = app.test_client()
    assert client.post(
        "/api/reset/transaction_medium_001?feedback_level=opaque"
    ).status_code == 400
    assert client.post(
        "/api/reset/transaction_medium_001?feedback_opacity=unknown"
    ).status_code == 400


@pytest.mark.parametrize("task_id", ["transaction_medium_001", "carveout_2_matched"])
def test_evaluator_state_never_exposes_ground_truth(task_id: str):
    client = app.test_client()
    client.post(f"/api/reset/{task_id}?feedback_opacity=9")
    state = client.get("/api/state").get_json()

    assert set(state) == {"task", "history", "hypothesis", "rulebook"}
    assert set(state["task"]) == {
        "task_id",
        "family",
        "instruction",
        "max_experiments",
        "difficulty",
        "fields",
        "hypothesis_form",
    }

    def all_keys(value):
        if isinstance(value, dict):
            yield from value
            for child in value.values():
                yield from all_keys(child)
        elif isinstance(value, list):
            for child in value:
                yield from all_keys(child)

    forbidden = {"rule", "base_rule", "carveouts", "ground_truth", "ground_truth_rulebook"}
    assert forbidden.isdisjoint(all_keys(state))


def test_browsergym_reset_forwards_feedback_controls():
    calls: list[tuple[str, dict[str, str]]] = []

    class FakeRequest:
        def post(self, url: str, *, params: dict[str, str]):
            calls.append((url, params))
            return SimpleNamespace(ok=True, status=200)

    task = HiddenTransactionTask(
        seed=3,
        task_id="transaction_medium_001",
        feedback_level="sparse",
        feedback_opacity=8,
    )
    task._reset(SimpleNamespace(request=FakeRequest()))

    assert calls == [
        (
            "http://127.0.0.1:5000/api/reset/transaction_medium_001",
            {"feedback_level": "sparse", "feedback_opacity": "8"},
        )
    ]

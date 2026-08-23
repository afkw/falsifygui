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

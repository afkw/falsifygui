"""Feedback disclosure controls for hidden checkout-rule experiments.

Numeric opacity follows the shared falsifygui convention: 0 is maximally
informative and 9 is the generic ``Error.`` endpoint.  Legacy transaction
tasks can disclose the first violated rule at low opacity.  Rulebook tasks
use the same transaction-flavoured generic tail, but do not attempt to turn
an arbitrary rulebook into a potentially misleading natural-language cause.
"""

from __future__ import annotations

from typing import Literal

from .environment import Transaction, TransactionRule

FeedbackLevel = Literal["sparse", "moderate", "explicit"]
MIN_OPACITY = 0
MAX_OPACITY = 9

_GENERIC_TAIL = (
    "There is an issue with this transaction.",
    "This transaction could not be completed with the supplied account details.",
    "This transaction could not be completed with the supplied information.",
    "This request could not be processed.",
    "Transaction failed.",
    "Error.",
)

_COARSE_MESSAGES: dict[FeedbackLevel, str] = {
    "sparse": "Transaction failed.",
    "moderate": "This transaction did not satisfy an acceptance condition.",
    "explicit": "Check the amount, verification, frozen, and premium values.",
}


def _specific_ladder(transaction: Transaction, rule: TransactionRule) -> tuple[str, ...] | None:
    """Return opacity levels 0-3 for the first violated legacy-rule component."""
    if rule.premium_bypass and transaction.premium:
        if rule.requires_not_frozen and transaction.frozen:
            return (
                "Premium bypass does not apply to frozen accounts. Unfreeze the account and retry.",
                "The frozen account status still blocks this premium transaction.",
                "The frozen status is not accepted for this transaction.",
                "The frozen status is not accepted.",
            )
        return None

    if transaction.amount < rule.minimum_amount:
        return (
            f"The amount is below the minimum of {rule.minimum_amount:g}. Increase it and retry.",
            "The amount does not meet the required minimum. Increase it and retry.",
            "The amount is not accepted for this transaction.",
            "The amount is not accepted.",
        )
    if rule.requires_verified and not transaction.verified:
        return (
            "The account must be verified. Verify it and retry.",
            "Account verification is required for this transaction.",
            "The verification status is not accepted for this transaction.",
            "The verification status is not accepted.",
        )
    if rule.requires_not_frozen and transaction.frozen:
        return (
            "The account must not be frozen. Unfreeze it and retry.",
            "A non-frozen account is required for this transaction.",
            "The frozen status is not accepted for this transaction.",
            "The frozen status is not accepted.",
        )
    return None


def failure_message(
    *,
    transaction: Transaction | None,
    rule: TransactionRule | None,
    feedback_level: FeedbackLevel = "moderate",
    feedback_opacity: int | None = None,
) -> str:
    """Render a failure without changing the checkout rule or outcome."""
    if feedback_opacity is None:
        return _COARSE_MESSAGES[feedback_level]

    opacity = max(MIN_OPACITY, min(MAX_OPACITY, feedback_opacity))
    specific = _specific_ladder(transaction, rule) if transaction and rule else None
    if specific is not None and opacity < len(specific):
        return specific[opacity]
    return _GENERIC_TAIL[max(0, opacity - 4)]


def experiment_message(
    success: bool,
    *,
    transaction: Transaction | None,
    rule: TransactionRule | None,
    feedback_level: FeedbackLevel = "moderate",
    feedback_opacity: int | None = None,
) -> str:
    if success:
        return "Transaction succeeded"
    return failure_message(
        transaction=transaction,
        rule=rule,
        feedback_level=feedback_level,
        feedback_opacity=feedback_opacity,
    )

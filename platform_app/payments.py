"""A deterministic mock payment gateway.

No real money moves. The card number itself encodes the outcome so tests and the
simulator can reproduce approvals, declines, and AVS/CVV mismatches on demand.
This mirrors how real gateways (Stripe, Braintree) publish "magic" test cards.

Magic numbers (match on the full PAN):
  4111111111111111  -> approved, AVS+CVV match          (the happy path)
  4000000000000002  -> declined, insufficient_funds
  4000000000000010  -> approved, AVS mismatch           (billing address off)
  4000000000000101  -> approved, CVV mismatch
  4000000000000259  -> declined, do_not_honor           (issuer block)

Any other 16-digit number is approved with matching AVS/CVV, so the simulator can
mint fresh card numbers freely (useful for card-testing scenarios).
"""
from __future__ import annotations

from dataclasses import dataclass

_MAGIC = {
    "4111111111111111": ("approved", None, "match", "match"),
    "4000000000000002": ("declined", "insufficient_funds", "match", "match"),
    "4000000000000010": ("approved", None, "mismatch", "match"),
    "4000000000000101": ("approved", None, "match", "mismatch"),
    "4000000000000259": ("declined", "do_not_honor", "match", "match"),
}


@dataclass(frozen=True)
class ChargeResult:
    result: str  # approved|declined
    decline_reason: str | None
    avs_result: str  # match|mismatch
    cvv_result: str  # match|mismatch


def charge(card_number: str, amount_cents: int) -> ChargeResult:
    """Return a deterministic outcome for a card number and amount."""
    normalized = card_number.replace(" ", "")
    result, reason, avs, cvv = _MAGIC.get(
        normalized, ("approved", None, "match", "match")
    )
    return ChargeResult(result=result, decline_reason=reason, avs_result=avs, cvv_result=cvv)


def card_parts(card_number: str) -> tuple[str, str]:
    """Return (bin, last4) for a card number."""
    normalized = card_number.replace(" ", "")
    return normalized[:6], normalized[-4:]

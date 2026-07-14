"""A card-testing bot: the one worked fraud example that ships with the testbed.

Card testing is how criminals validate stolen card numbers: they run many small
authorizations in quick succession, each with a different card, keeping the ones
that approve. The tell-tale signals this persona deliberately produces:

  - one device / session firing many checkouts in a burst,
  - a different card number on every attempt (rotating BINs),
  - low-value orders,
  - a high decline rate mixed with occasional approvals.

It registers a fresh throwaway account (as attackers do) and hammers checkout.
"""
from __future__ import annotations

from ..client import ApiClient
from .base import Persona

# A pool of magic cards weighted toward declines, mimicking a batch of mostly-dead
# stolen numbers with a few live ones.
_CARD_POOL = [
    "4000000000000002",  # declined: insufficient_funds
    "4000000000000259",  # declined: do_not_honor
    "4000000000000002",
    "4111111111111111",  # approved (a "live" card)
    "4000000000000010",  # approved but AVS mismatch (stolen card, wrong address)
]


class CardTester(Persona):
    label = "card_testing"

    def __init__(self, base_url: str, seed: int, attempts: int = 5):
        super().__init__(base_url, seed)
        self.attempts = attempts

    async def run(self, client: ApiClient) -> dict:
        # Throwaway account for this burst.
        email = f"cardtester_{self.seed}@burner.test"
        await client.register(email, "x")

        products = (await client.get("/products")).json()
        cheapest = min(products, key=lambda p: p["price_cents"])

        results = []
        for n in range(self.attempts):
            # A fresh card each attempt; cycle the magic pool.
            card = _CARD_POOL[n % len(_CARD_POOL)]
            # Small basket, one cheap item — classic card-testing footprint.
            await client.post("/cart/items", {"product_id": cheapest["id"], "quantity": 1})
            resp = await client.post(
                "/checkout",
                {
                    "card_number": card,
                    "shipping_address": "1 Nowhere Rd",
                    "billing_address": "999 Elsewhere Ave",  # mismatched on purpose
                    "coupon_code": None,
                },
            )
            if resp.status_code == 200:
                results.append(resp.json()["payment_result"])
            else:
                results.append("error")

        approvals = sum(1 for r in results if r == "approved")
        return {
            "persona": "card_tester",
            "email": email,
            "attempts": self.attempts,
            "approvals": approvals,
            "results": results,
        }

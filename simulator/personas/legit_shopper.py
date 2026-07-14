"""A legitimate shopper: browses, adds a couple of items, usually buys once.

Uses a valid magic card (the happy path), a real seeded account, matching billing
and shipping addresses, and one consistent device. This is the "negative class"
that a detector must NOT flag.
"""
from __future__ import annotations

from ..client import ApiClient
from .base import Persona

_GOOD_CARD = "4111111111111111"


class LegitShopper(Persona):
    label = "legit"

    async def run(self, client: ApiClient) -> dict:
        user_n = (self.seed % 20) + 1
        email = f"user{user_n}@example.com"
        await client.login(email, "password123")

        # Browse the catalog like a real user.
        products = (await client.get("/products")).json()

        # Add a small, deterministic selection to the cart.
        chosen = [products[self.seed % len(products)], products[(self.seed + 7) % len(products)]]
        for product in chosen:
            await client.post(
                "/cart/items", {"product_id": product["id"], "quantity": 1}
            )

        address = f"{100 + user_n} Main St, Springfield"
        resp = await client.post(
            "/checkout",
            {
                "card_number": _GOOD_CARD,
                "shipping_address": address,
                "billing_address": address,
                "coupon_code": None,
            },
        )
        outcome = resp.json() if resp.status_code == 200 else {"status": "error"}
        return {"persona": "legit_shopper", "email": email, "order": outcome.get("status")}

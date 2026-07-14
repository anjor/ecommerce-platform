"""Seed the database with a catalog, some users, and coupons.

Run with `python -m platform_app.seed`. Idempotent-ish: it wipes and recreates
the domain tables so repeated runs give a clean, deterministic starting state.
No randomness is used, so the seed is reproducible across machines.
"""
from __future__ import annotations

from .database import Base, SessionLocal, engine, init_db
from .models import Coupon, Product, User

# A small fixed catalog spanning price points, so scenarios can target cheap
# card-testing buys or expensive high-value fraud.
_CATEGORIES = [
    ("Widget", 1299),
    ("Gadget", 2499),
    ("Gizmo", 4999),
    ("Doohickey", 799),
    ("Contraption", 8999),
]


def seed() -> None:
    init_db()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # ~50 products: 10 variants of each category.
        for cat, base_price in _CATEGORIES:
            for n in range(1, 11):
                db.add(
                    Product(
                        name=f"{cat} Model {n}",
                        description=f"A fine {cat.lower()}, variant {n}.",
                        price_cents=base_price + n * 100,
                        inventory=100,
                    )
                )

        # ~20 users with predictable credentials for the simulator to reuse.
        for n in range(1, 21):
            db.add(User(email=f"user{n}@example.com", password="password123"))

        # Coupons: one generous single-use, one limited multi-use.
        db.add(Coupon(code="WELCOME10", percent_off=10, max_redemptions=1000))
        db.add(Coupon(code="FLASH50", percent_off=50, max_redemptions=5))

        db.commit()
        print("Seeded 50 products, 20 users, 2 coupons.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()

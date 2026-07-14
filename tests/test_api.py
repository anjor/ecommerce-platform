"""End-to-end API tests covering auth, checkout, coupons, refunds, and events."""
from __future__ import annotations

import json

from tests.conftest import auth_headers


def _add_cheap_item(client, headers):
    products = client.get("/products").json()
    cheapest = min(products, key=lambda p: p["price_cents"])
    client.post(
        "/cart/items", json={"product_id": cheapest["id"], "quantity": 1}, headers=headers
    )
    return cheapest


# --- auth ---------------------------------------------------------------


def test_register_and_login(client):
    resp = client.post("/register", json={"email": "new@example.com", "password": "pw"})
    assert resp.status_code == 200
    assert resp.json()["user_id"] > 0

    resp = client.post("/login", json={"email": "new@example.com", "password": "pw"})
    assert resp.status_code == 200


def test_failed_login_is_tracked(client):
    # Two bad attempts then a good one; the success event carries the failed count.
    client.post("/login", json={"email": "user1@example.com", "password": "wrong"})
    client.post("/login", json={"email": "user1@example.com", "password": "wrong"})
    resp = client.post("/login", json={"email": "user1@example.com", "password": "password123"})
    assert resp.status_code == 200

    events = client.get("/events?action=login").json()
    success = next(e for e in events if e["metadata"].get("outcome") == "success")
    assert success["metadata"]["failed_login_count"] == 2


def test_protected_route_requires_session(client):
    resp = client.post("/cart/items", json={"product_id": 1, "quantity": 1})
    assert resp.status_code == 401


# --- checkout -----------------------------------------------------------


def test_checkout_approved_decrements_inventory(client):
    headers = auth_headers(client)
    product = _add_cheap_item(client, headers)
    before = client.get(f"/products/{product['id']}").json()["inventory"]

    resp = client.post(
        "/checkout",
        json={
            "card_number": "4111111111111111",
            "shipping_address": "1 A St",
            "billing_address": "1 A St",
        },
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "paid"
    assert resp.json()["payment_result"] == "approved"

    after = client.get(f"/products/{product['id']}").json()["inventory"]
    assert after == before - 1


def test_checkout_declined_keeps_inventory(client):
    headers = auth_headers(client)
    product = _add_cheap_item(client, headers)
    before = client.get(f"/products/{product['id']}").json()["inventory"]

    resp = client.post(
        "/checkout",
        json={
            "card_number": "4000000000000002",  # declined
            "shipping_address": "1 A St",
            "billing_address": "1 A St",
        },
        headers=headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "declined"
    assert body["decline_reason"] == "insufficient_funds"

    after = client.get(f"/products/{product['id']}").json()["inventory"]
    assert after == before  # no inventory consumed on decline


def test_checkout_avs_mismatch_is_surfaced(client):
    headers = auth_headers(client)
    _add_cheap_item(client, headers)
    resp = client.post(
        "/checkout",
        json={
            "card_number": "4000000000000010",  # approved but AVS mismatch
            "shipping_address": "1 A St",
            "billing_address": "2 B Rd",
        },
        headers=headers,
    )
    body = resp.json()
    assert body["payment_result"] == "approved"
    assert body["avs_result"] == "mismatch"


def test_empty_cart_cannot_checkout(client):
    headers = auth_headers(client, email="user2@example.com")
    resp = client.post(
        "/checkout",
        json={"card_number": "4111111111111111", "shipping_address": "x", "billing_address": "x"},
        headers=headers,
    )
    assert resp.status_code == 400


# --- coupons ------------------------------------------------------------


def test_coupon_applies_discount(client):
    headers = auth_headers(client)
    _add_cheap_item(client, headers)
    resp = client.post(
        "/checkout",
        json={
            "card_number": "4111111111111111",
            "shipping_address": "1 A St",
            "billing_address": "1 A St",
            "coupon_code": "WELCOME10",
        },
        headers=headers,
    )
    body = resp.json()
    assert body["discount_cents"] > 0
    assert body["total_cents"] == body["subtotal_cents"] - body["discount_cents"]


def test_coupon_redemption_limit_enforced(client):
    # FLASH50 allows 5 redemptions; the 6th must be rejected.
    for n in range(1, 6):
        headers = auth_headers(client, email=f"user{n}@example.com")
        _add_cheap_item(client, headers)
        resp = client.post(
            "/checkout",
            json={
                "card_number": "4111111111111111",
                "shipping_address": "a",
                "billing_address": "a",
                "coupon_code": "FLASH50",
            },
            headers=headers,
        )
        assert resp.status_code == 200, resp.text

    headers = auth_headers(client, email="user6@example.com")
    _add_cheap_item(client, headers)
    resp = client.post(
        "/checkout",
        json={
            "card_number": "4111111111111111",
            "shipping_address": "a",
            "billing_address": "a",
            "coupon_code": "FLASH50",
        },
        headers=headers,
    )
    assert resp.status_code == 400
    assert "exhausted" in resp.json()["detail"]


# --- refunds ------------------------------------------------------------


def test_refund_paid_order(client):
    headers = auth_headers(client)
    _add_cheap_item(client, headers)
    order_id = client.post(
        "/checkout",
        json={"card_number": "4111111111111111", "shipping_address": "a", "billing_address": "a"},
        headers=headers,
    ).json()["order_id"]

    resp = client.post("/refunds", json={"order_id": order_id, "reason": "changed mind"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "requested"


def test_cannot_refund_declined_order(client):
    headers = auth_headers(client)
    _add_cheap_item(client, headers)
    order_id = client.post(
        "/checkout",
        json={"card_number": "4000000000000002", "shipping_address": "a", "billing_address": "a"},
        headers=headers,
    ).json()["order_id"]

    resp = client.post("/refunds", json={"order_id": order_id}, headers=headers)
    assert resp.status_code == 400


# --- telemetry ----------------------------------------------------------


def test_events_are_emitted_to_table_and_jsonl(client):
    headers = auth_headers(client)
    _add_cheap_item(client, headers)

    events = client.get("/events").json()
    actions = {e["action"] for e in events}
    assert "login" in actions
    assert "add_to_cart" in actions

    # The JSONL mirror should contain the same kinds of records.
    lines = client.event_log.read_text().strip().splitlines()
    logged_actions = {json.loads(line)["action"] for line in lines}
    assert "add_to_cart" in logged_actions


def test_event_captures_device_and_ip(client):
    headers = auth_headers(client)
    headers["x-device-fingerprint"] = "fp-test-123"
    client.post("/cart/items", json={"product_id": 1, "quantity": 1}, headers=headers)

    events = client.get("/events?action=add_to_cart").json()
    assert events[0]["device_fingerprint"] == "fp-test-123"
    assert events[0]["ip_address"]  # populated from the socket

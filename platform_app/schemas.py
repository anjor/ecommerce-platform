"""Pydantic request/response schemas for the API."""
from __future__ import annotations

from pydantic import BaseModel


class RegisterRequest(BaseModel):
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class SessionResponse(BaseModel):
    session_id: str
    user_id: int


class ProductResponse(BaseModel):
    id: int
    name: str
    description: str
    price_cents: int
    inventory: int


class AddToCartRequest(BaseModel):
    product_id: int
    quantity: int = 1


class CartItemResponse(BaseModel):
    product_id: int
    name: str
    quantity: int
    unit_price_cents: int


class CartResponse(BaseModel):
    cart_id: int
    items: list[CartItemResponse]
    subtotal_cents: int


class CheckoutRequest(BaseModel):
    card_number: str
    shipping_address: str
    billing_address: str
    coupon_code: str | None = None


class CheckoutResponse(BaseModel):
    order_id: int
    status: str
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    payment_result: str
    decline_reason: str | None = None
    avs_result: str
    cvv_result: str


class RefundRequest(BaseModel):
    order_id: int
    reason: str = ""


class RefundResponse(BaseModel):
    refund_id: int
    order_id: int
    amount_cents: int
    status: str

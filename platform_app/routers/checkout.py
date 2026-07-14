"""Checkout, coupons, and refunds.

Checkout ties the domain together: it prices the active cart, optionally applies a
coupon (respecting redemption limits), charges the mock gateway, and — only on an
approved payment — decrements inventory and records the order as paid. Every
branch emits rich event metadata (payment result, AVS/CVV, address match) because
these are prime fraud signals.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import current_user
from ..models import (
    Cart,
    CartItem,
    Coupon,
    CouponRedemption,
    Order,
    OrderItem,
    PaymentAttempt,
    Product,
    Refund,
    User,
)
from ..payments import card_parts, charge
from ..schemas import (
    CheckoutRequest,
    CheckoutResponse,
    RefundRequest,
    RefundResponse,
)

router = APIRouter(tags=["checkout"])


@router.post("/checkout", response_model=CheckoutResponse)
def checkout(
    body: CheckoutRequest,
    request: Request,
    db: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    request.state.event_action = "checkout"

    cart = db.scalar(
        select(Cart).where(Cart.user_id == user.id, Cart.checked_out.is_(False))
    )
    items = (
        db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
        if cart is not None
        else []
    )
    if not items:
        raise HTTPException(status_code=400, detail="cart is empty")

    subtotal = sum(db.get(Product, i.product_id).price_cents * i.quantity for i in items)

    # Resolve coupon (if any) before charging.
    coupon, discount = _resolve_coupon(db, body.coupon_code, subtotal)
    total = subtotal - discount

    # Create the order in a pending state so the payment can reference it.
    order = Order(
        user_id=user.id,
        status="pending",
        subtotal_cents=subtotal,
        discount_cents=discount,
        total_cents=total,
        coupon_code=coupon.code if coupon else None,
        shipping_address=body.shipping_address,
        billing_address=body.billing_address,
    )
    db.add(order)
    db.flush()  # assign order.id

    for i in items:
        product = db.get(Product, i.product_id)
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=i.product_id,
                quantity=i.quantity,
                unit_price_cents=product.price_cents,
            )
        )

    result = charge(body.card_number, total)
    card_bin, last4 = card_parts(body.card_number)
    db.add(
        PaymentAttempt(
            order_id=order.id,
            card_last4=last4,
            card_bin=card_bin,
            amount_cents=total,
            result=result.result,
            decline_reason=result.decline_reason,
            avs_result=result.avs_result,
            cvv_result=result.cvv_result,
        )
    )

    if result.result == "approved":
        order.status = "paid"
        for i in items:
            product = db.get(Product, i.product_id)
            product.inventory = max(0, product.inventory - i.quantity)
        if coupon is not None:
            coupon.redeemed_count += 1
            db.add(
                CouponRedemption(
                    coupon_id=coupon.id, user_id=user.id, order_id=order.id
                )
            )
        cart.checked_out = True
    else:
        order.status = "declined"

    db.commit()

    request.state.event_metadata = {
        "order_id": order.id,
        "amount_cents": total,
        "payment_result": result.result,
        "decline_reason": result.decline_reason,
        "avs_result": result.avs_result,
        "cvv_result": result.cvv_result,
        "card_bin": card_bin,
        "card_last4": last4,
        "coupon_code": coupon.code if coupon else None,
        "address_match": body.shipping_address == body.billing_address,
    }

    return CheckoutResponse(
        order_id=order.id,
        status=order.status,
        subtotal_cents=subtotal,
        discount_cents=discount,
        total_cents=total,
        payment_result=result.result,
        decline_reason=result.decline_reason,
        avs_result=result.avs_result,
        cvv_result=result.cvv_result,
    )


@router.post("/refunds", response_model=RefundResponse)
def request_refund(
    body: RefundRequest,
    request: Request,
    db: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    request.state.event_action = "request_refund"
    order = db.get(Order, body.order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status != "paid":
        raise HTTPException(status_code=400, detail="only paid orders can be refunded")

    refund = Refund(
        order_id=order.id,
        user_id=user.id,
        amount_cents=order.total_cents,
        reason=body.reason,
        status="requested",
    )
    order.status = "refunded"
    db.add(refund)
    db.commit()

    request.state.event_metadata = {
        "order_id": order.id,
        "amount_cents": refund.amount_cents,
        "reason": body.reason,
    }
    return RefundResponse(
        refund_id=refund.id,
        order_id=order.id,
        amount_cents=refund.amount_cents,
        status=refund.status,
    )


def _resolve_coupon(
    db: Session, code: str | None, subtotal: int
) -> tuple[Coupon | None, int]:
    """Return (coupon, discount_cents), enforcing the redemption limit.

    An invalid or exhausted coupon is rejected with 400 rather than silently
    ignored, so the caller (and the event log) sees the failure explicitly.
    """
    if not code:
        return None, 0
    coupon = db.scalar(select(Coupon).where(Coupon.code == code))
    if coupon is None or not coupon.active:
        raise HTTPException(status_code=400, detail="invalid coupon")
    if coupon.redeemed_count >= coupon.max_redemptions:
        raise HTTPException(status_code=400, detail="coupon exhausted")
    discount = subtotal * coupon.percent_off // 100
    return coupon, discount

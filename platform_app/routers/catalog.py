"""Product catalog and cart management."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import current_user
from ..models import Cart, CartItem, Product, User
from ..schemas import (
    AddToCartRequest,
    CartItemResponse,
    CartResponse,
    ProductResponse,
)

router = APIRouter(tags=["catalog"])


@router.get("/products", response_model=list[ProductResponse])
def list_products(request: Request, db: Session = Depends(get_session)):
    request.state.event_action = "browse_products"
    products = db.scalars(select(Product)).all()
    return [ProductResponse(**_product_dict(p)) for p in products]


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, request: Request, db: Session = Depends(get_session)):
    request.state.event_action = "view_product"
    request.state.event_metadata = {"product_id": product_id}
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    return ProductResponse(**_product_dict(product))


@router.post("/cart/items", response_model=CartResponse)
def add_to_cart(
    body: AddToCartRequest,
    request: Request,
    db: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    request.state.event_action = "add_to_cart"
    request.state.event_metadata = {"product_id": body.product_id, "quantity": body.quantity}
    product = db.get(Product, body.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")

    cart = _active_cart(db, user.id)
    item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.product_id == body.product_id
        )
    )
    if item is None:
        item = CartItem(cart_id=cart.id, product_id=body.product_id, quantity=body.quantity)
        db.add(item)
    else:
        item.quantity += body.quantity
    db.commit()
    return _cart_response(db, cart)


@router.get("/cart", response_model=CartResponse)
def view_cart(
    request: Request,
    db: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    request.state.event_action = "view_cart"
    cart = _active_cart(db, user.id)
    return _cart_response(db, cart)


def _product_dict(p: Product) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "price_cents": p.price_cents,
        "inventory": p.inventory,
    }


def _active_cart(db: Session, user_id: int) -> Cart:
    """Return the user's open cart, creating one if needed."""
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user_id, Cart.checked_out.is_(False))
    )
    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
    return cart


def _cart_response(db: Session, cart: Cart) -> CartResponse:
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    rows = []
    subtotal = 0
    for item in items:
        product = db.get(Product, item.product_id)
        subtotal += product.price_cents * item.quantity
        rows.append(
            CartItemResponse(
                product_id=item.product_id,
                name=product.name,
                quantity=item.quantity,
                unit_price_cents=product.price_cents,
            )
        )
    return CartResponse(cart_id=cart.id, items=rows, subtotal_cents=subtotal)

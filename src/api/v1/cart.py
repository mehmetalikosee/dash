"""Shopping cart and checkout endpoints."""

from __future__ import annotations

import hashlib
import random
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from src.api.v1.auth import get_session
from src.repository.database import SessionFactory
from src.repository.models import (
    CartItem, Customer, Notification, Order, OrderItem, Payment, Product, Shipping,
)

router = APIRouter(prefix="/v1/cart", tags=["cart"])


def _require_auth(token: str) -> dict:
    sess = get_session(token)
    if not sess:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    return sess


class AddToCartReq(BaseModel):
    product_id: str
    quantity: int = 1
    selected_color: str | None = None
    selected_size: str | None = None


class UpdateCartReq(BaseModel):
    quantity: int


@router.get("")
async def get_cart(token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        items = (await session.execute(
            select(CartItem)
            .where(CartItem.customer_id == sess["customer_id"])
            .options(selectinload(CartItem.product))
            .order_by(CartItem.added_at.desc())
        )).scalars().all()

        cart_items = []
        subtotal = 0
        for ci in items:
            p = ci.product
            price = p.sale_price if (p.sale_price is not None and p.sale_price < p.price) else p.price
            line_total = round(price * ci.quantity, 2)
            subtotal += line_total
            cart_items.append({
                "id": ci.id,
                "product_id": p.product_id,
                "name": p.name,
                "brand": p.brand,
                "price": price,
                "original_price": p.price if (p.sale_price is not None and p.sale_price < p.price) else None,
                "quantity": ci.quantity,
                "line_total": line_total,
                "selected_color": ci.selected_color,
                "selected_size": ci.selected_size,
                "in_stock": (p.stock_quantity or 0) > 0,
                "image_url": p.image_url,
            })

        tax = round(subtotal * 0.08, 2)
        shipping = 0.0 if subtotal >= 50 else 5.99
        total = round(subtotal + tax + shipping, 2)

        return {
            "items": cart_items,
            "item_count": sum(ci.quantity for ci in items),
            "subtotal": subtotal,
            "tax": tax,
            "shipping": shipping,
            "total": total,
        }


@router.post("")
async def add_to_cart(req: AddToCartReq, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        product = await session.get(Product, req.product_id)
        if not product:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")

        existing = (await session.execute(
            select(CartItem).where(
                CartItem.customer_id == sess["customer_id"],
                CartItem.product_id == req.product_id,
                CartItem.selected_color == req.selected_color,
                CartItem.selected_size == req.selected_size,
            )
        )).scalar_one_or_none()

        if existing:
            existing.quantity += req.quantity
        else:
            session.add(CartItem(
                customer_id=sess["customer_id"],
                product_id=req.product_id,
                quantity=req.quantity,
                selected_color=req.selected_color,
                selected_size=req.selected_size,
            ))
        await session.commit()
        return {"ok": True}


@router.put("/{item_id}")
async def update_cart_item(item_id: int, req: UpdateCartReq, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        item = await session.get(CartItem, item_id)
        if not item or item.customer_id != sess["customer_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Cart item not found")
        if req.quantity <= 0:
            await session.delete(item)
        else:
            item.quantity = req.quantity
        await session.commit()
        return {"ok": True}


@router.delete("/{item_id}")
async def remove_cart_item(item_id: int, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        item = await session.get(CartItem, item_id)
        if not item or item.customer_id != sess["customer_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Cart item not found")
        await session.delete(item)
        await session.commit()
        return {"ok": True}


@router.post("/checkout")
async def checkout(token: str):
    sess = _require_auth(token)
    cid = sess["customer_id"]

    async with SessionFactory() as session:
        items = (await session.execute(
            select(CartItem)
            .where(CartItem.customer_id == cid)
            .options(selectinload(CartItem.product))
        )).scalars().all()

        if not items:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cart is empty")

        customer = await session.get(Customer, cid)
        now = datetime.now(timezone.utc)
        order_num = random.randint(20000, 29999)
        order_id = f"ORD-{order_num}"

        subtotal = 0.0
        order_items = []
        for ci in items:
            p = ci.product
            price = p.sale_price if (p.sale_price is not None and p.sale_price < p.price) else p.price
            line_total = round(price * ci.quantity, 2)
            subtotal += line_total
            order_items.append(OrderItem(
                order_id=order_id,
                product_id=p.product_id,
                product_name=p.name,
                quantity=ci.quantity,
                unit_price=price,
                total_price=line_total,
                selected_color=ci.selected_color,
                selected_size=ci.selected_size,
            ))

        tax = round(subtotal * 0.08, 2)
        ship_cost = 0.0 if subtotal >= 50 else 5.99
        total = round(subtotal + tax + ship_cost, 2)

        addr = {
            "name": f"{customer.first_name} {customer.last_name}",
            "line1": customer.address_line1,
            "city": customer.city, "state": customer.state,
            "zip": customer.zip_code, "country": customer.country,
        }

        order = Order(
            order_id=order_id, customer_id=cid, status="pending",
            subtotal=subtotal, tax_amount=tax, shipping_cost=ship_cost,
            total_amount=total, shipping_address=addr, billing_address=addr,
            created_at=now, updated_at=now,
        )
        session.add(order)
        await session.flush()

        for oi in order_items:
            session.add(oi)

        carrier = random.choice(["FedEx", "UPS", "USPS"])
        tracking = hashlib.md5(f"{order_id}-{carrier}".encode()).hexdigest()[:16].upper()
        session.add(Shipping(
            order_id=order_id, carrier=carrier, tracking_number=tracking,
            method="standard", status="pending", status_history=[],
        ))

        txn_id = f"TXN-{uuid.uuid4().hex[:12].upper()}"
        session.add(Payment(
            order_id=order_id, method="credit_card", transaction_id=txn_id,
            status="completed", amount=total, currency="USD",
            card_brand="Visa", last_four=f"4{random.randint(100,999)}",
            billing_name=f"{customer.first_name} {customer.last_name}",
        ))

        session.add(Notification(
            customer_id=cid, type="order_placed",
            title="Order Placed",
            body=f"Your order {order_id} for ${total:.2f} has been placed.",
            reference_id=order_id,
        ))

        customer.order_count += 1
        customer.total_spent = round(customer.total_spent + total, 2)

        await session.execute(
            delete(CartItem).where(CartItem.customer_id == cid)
        )

        await session.commit()

        return {
            "order_id": order_id,
            "total": total,
            "status": "pending",
            "message": f"Order {order_id} placed successfully!",
        }

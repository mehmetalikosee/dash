"""Account endpoints — orders, order detail, for logged-in customers."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.api.v1.auth import get_session
from src.repository.database import SessionFactory
from src.repository.models import Order, OrderItem, Payment, Return, Shipping

router = APIRouter(prefix="/v1/account", tags=["account"])


def _require_auth(token: str) -> dict:
    sess = get_session(token)
    if not sess:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    return sess


@router.get("/orders")
async def my_orders(
    token: str,
    page: int = 1,
    limit: int = Query(default=20, le=100),
):
    sess = _require_auth(token)
    cid = sess["customer_id"]

    async with SessionFactory() as session:
        base = select(Order).where(Order.customer_id == cid)

        total = (
            await session.execute(select(func.count()).select_from(base.subquery()))
        ).scalar() or 0

        orders = (
            await session.execute(
                base.options(
                    selectinload(Order.items).selectinload(OrderItem.product),
                    selectinload(Order.shipping),
                    selectinload(Order.payment),
                )
                .order_by(Order.created_at.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
        ).scalars().all()

        return {
            "orders": [_serialize_order(o) for o in orders],
            "total": total,
            "page": page,
            "pages": (total + limit - 1) // limit,
        }


@router.get("/orders/{order_id}")
async def order_detail(order_id: str, token: str):
    sess = _require_auth(token)
    cid = sess["customer_id"]

    async with SessionFactory() as session:
        order = (
            await session.execute(
                select(Order)
                .where(Order.order_id == order_id, Order.customer_id == cid)
                .options(
                    selectinload(Order.items).selectinload(OrderItem.product),
                    selectinload(Order.shipping),
                    selectinload(Order.payment),
                    selectinload(Order.returns),
                )
            )
        ).scalar_one_or_none()

        if not order:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")

        return _serialize_order_full(order)


def _serialize_order(o: Order) -> dict:
    ship = o.shipping
    pay = o.payment
    return {
        "order_id": o.order_id,
        "status": o.status,
        "total_amount": o.total_amount,
        "item_count": len(o.items),
        "items_preview": [
            {"name": i.product_name, "qty": i.quantity, "price": i.total_price}
            for i in o.items[:3]
        ],
        "created_at": str(o.created_at) if o.created_at else "",
        "carrier": ship.carrier if ship else None,
        "tracking_number": ship.tracking_number if ship else None,
        "shipping_status": ship.status if ship else None,
        "payment_method": f"{pay.card_brand} ••{pay.last_four}" if pay and pay.last_four else (pay.method if pay else None),
        "payment_status": pay.status if pay else None,
    }


def _serialize_order_full(o: Order) -> dict:
    ship = o.shipping
    pay = o.payment
    rets = o.returns or []

    return {
        "order_id": o.order_id,
        "customer_id": o.customer_id,
        "status": o.status,
        "subtotal": o.subtotal,
        "discount_amount": o.discount_amount,
        "tax_amount": o.tax_amount,
        "shipping_cost": o.shipping_cost,
        "total_amount": o.total_amount,
        "promo_code": o.promo_code,
        "notes": o.notes,
        "shipping_address": o.shipping_address,
        "billing_address": o.billing_address,
        "created_at": str(o.created_at) if o.created_at else "",
        "updated_at": str(o.updated_at) if o.updated_at else "",
        "items": [
            {
                "product_id": i.product_id,
                "product_name": i.product_name,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "total_price": i.total_price,
                "selected_color": i.selected_color,
                "selected_size": i.selected_size,
            }
            for i in o.items
        ],
        "shipping": {
            "carrier": ship.carrier,
            "tracking_number": ship.tracking_number,
            "method": ship.method,
            "status": ship.status,
            "shipped_date": str(ship.shipped_date) if ship.shipped_date else None,
            "estimated_delivery": str(ship.estimated_delivery) if ship.estimated_delivery else None,
            "delivered_date": str(ship.delivered_date) if ship.delivered_date else None,
            "current_location": ship.current_location,
            "status_history": ship.status_history or [],
        } if ship else None,
        "payment": {
            "method": pay.method,
            "transaction_id": pay.transaction_id,
            "status": pay.status,
            "amount": pay.amount,
            "currency": pay.currency,
            "card_brand": pay.card_brand,
            "last_four": pay.last_four,
            "billing_name": pay.billing_name,
        } if pay else None,
        "returns": [
            {
                "reason": r.reason,
                "status": r.status,
                "refund_amount": r.refund_amount,
                "refund_method": r.refund_method,
                "return_tracking": r.return_tracking,
                "created_at": str(r.created_at) if r.created_at else "",
            }
            for r in rets
        ],
    }

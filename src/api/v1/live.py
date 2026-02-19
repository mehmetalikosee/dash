"""Live feed API — returns all orders with real-time status for the demo dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.repository.database import SessionFactory
from src.repository.models import Order, OrderItem, Payment, Return, Shipping

router = APIRouter(prefix="/v1/live", tags=["live"])


@router.get("/orders")
async def live_orders(
    page: int = 1,
    limit: int = Query(default=50, le=200),
    status_filter: str = "",
):
    async with SessionFactory() as session:
        base = select(Order)

        if status_filter:
            base = base.where(Order.status == status_filter)

        total = (
            await session.execute(select(func.count()).select_from(base.subquery()))
        ).scalar() or 0

        orders = (
            await session.execute(
                base.options(
                    selectinload(Order.items),
                    selectinload(Order.shipping),
                    selectinload(Order.payment),
                    selectinload(Order.returns),
                )
                .order_by(Order.updated_at.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
        ).scalars().all()

        status_counts_rows = (
            await session.execute(
                select(Order.status, func.count()).group_by(Order.status)
            )
        ).all()

        return {
            "orders": [_serialize(o) for o in orders],
            "total": total,
            "page": page,
            "pages": (total + limit - 1) // limit,
            "status_counts": {row[0]: row[1] for row in status_counts_rows},
        }


def _serialize(o: Order) -> dict:
    ship = o.shipping
    pay = o.payment
    rets = o.returns or []
    return {
        "order_id": o.order_id,
        "customer_id": o.customer_id,
        "status": o.status,
        "total_amount": o.total_amount,
        "item_count": len(o.items),
        "created_at": str(o.created_at) if o.created_at else "",
        "updated_at": str(o.updated_at) if o.updated_at else "",
        "carrier": ship.carrier if ship else None,
        "tracking_number": ship.tracking_number if ship else None,
        "shipping_status": ship.status if ship else None,
        "payment_status": pay.status if pay else None,
        "payment_method": pay.method if pay else None,
        "has_return": len(rets) > 0,
        "return_status": rets[0].status if rets else None,
    }

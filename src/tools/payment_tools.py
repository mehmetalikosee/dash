"""Payment information tools."""

from __future__ import annotations

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Order, Payment


@tool
async def get_payment_details(order_id: str, customer_id: str = "") -> str:
    """Get payment information for an order including method, status, and transaction ID.

    Args:
        order_id: The order identifier (e.g., "ORD-10001").
        customer_id: The customer requesting this info. If provided, ownership is verified.

    Returns:
        Payment details for the order.
    """
    try:
        async with SessionFactory() as session:
            if customer_id:
                order = await session.get(Order, order_id)
                if order and order.customer_id != customer_id:
                    return f"Order {order_id} does not belong to your account."

            stmt = select(Payment).where(Payment.order_id == order_id)
            result = await session.execute(stmt)
            pay = result.scalar_one_or_none()

            if not pay:
                return f"No payment record found for order {order_id}."

            last4_display = f"ending in {pay.last_four}" if pay.last_four else ""
            info = {
                "order_id": order_id,
                "payment_method": f"{pay.card_brand} {last4_display}".strip() if pay.card_brand else pay.method,
                "transaction_id": pay.transaction_id,
                "status": pay.status,
                "amount": f"${pay.amount:.2f} {pay.currency}",
                "billing_name": pay.billing_name,
                "date": str(pay.created_at),
            }

            return json.dumps(info, indent=2)

    except Exception as exc:
        logger.exception("Payment lookup failed for {}", order_id)
        return f"I couldn't retrieve payment info for {order_id}: {exc}."

"""Order management tools — status, cancellation, full details."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select, update

from src.repository.database import SessionFactory
from src.repository.models import Order, OrderItem, Payment, Shipping


@tool
async def check_order_status(order_id: str, customer_id: str = "") -> str:
    """Look up the current status and summary of an order.

    Args:
        order_id: The order identifier (e.g., "ORD-10001").
        customer_id: The customer requesting this info. If provided, ownership is verified.

    Returns:
        Order summary with status, items, and tracking info.
    """
    try:
        async with SessionFactory() as session:
            order = await session.get(Order, order_id)
            if not order:
                return f"Order {order_id} was not found. Please double-check the order ID."

            if customer_id and order.customer_id != customer_id:
                return f"Order {order_id} does not belong to your account. You can only view your own orders."

            items_stmt = select(OrderItem).where(OrderItem.order_id == order_id)
            items_result = await session.execute(items_stmt)
            items = items_result.scalars().all()

            shipping = await session.get(Shipping, order_id) if False else None
            ship_stmt = select(Shipping).where(Shipping.order_id == order_id)
            ship_result = await session.execute(ship_stmt)
            shipping = ship_result.scalar_one_or_none()

            result = {
                "order_id": order.order_id,
                "status": order.status,
                "placed_on": str(order.created_at),
                "items": [
                    {
                        "product": i.product_name,
                        "qty": i.quantity,
                        "price": f"${i.total_price:.2f}",
                        "color": i.selected_color,
                        "size": i.selected_size,
                    }
                    for i in items
                ],
                "subtotal": f"${order.subtotal:.2f}",
                "discount": f"-${order.discount_amount:.2f}" if order.discount_amount else None,
                "tax": f"${order.tax_amount:.2f}",
                "shipping_cost": f"${order.shipping_cost:.2f}",
                "total": f"${order.total_amount:.2f}",
                "promo_code": order.promo_code,
            }

            if shipping:
                result["shipping"] = {
                    "carrier": shipping.carrier,
                    "tracking_number": shipping.tracking_number,
                    "tracking_url": shipping.tracking_url,
                    "method": shipping.method,
                    "status": shipping.status,
                    "estimated_delivery": str(shipping.estimated_delivery) if shipping.estimated_delivery else None,
                    "current_location": shipping.current_location,
                }

            return json.dumps(result, indent=2)

    except Exception as exc:
        logger.exception("Failed to check order {}", order_id)
        return f"I had trouble looking up order {order_id}: {exc}. Please verify the order ID."


@tool
async def get_customer_orders(customer_id: str) -> str:
    """Retrieve all orders for a customer. Use when user asks about 'my orders' and you know their customer ID.

    Args:
        customer_id: The customer identifier (e.g., "CUST-0001").

    Returns:
        List of orders with status and totals.
    """
    try:
        async with SessionFactory() as session:
            stmt = (
                select(Order)
                .where(Order.customer_id == customer_id)
                .order_by(Order.created_at.desc())
                .limit(10)
            )
            result = await session.execute(stmt)
            orders = result.scalars().all()

            if not orders:
                return f"No orders found for customer {customer_id}."

            items = []
            for o in orders:
                items.append({
                    "order_id": o.order_id,
                    "status": o.status,
                    "total": f"${o.total_amount:.2f}",
                    "items_count": len(o.items) if o.items else 0,
                    "placed": str(o.created_at)[:10],
                })

            return json.dumps(items, indent=2)

    except Exception as exc:
        logger.exception("Failed to fetch orders for {}", customer_id)
        return f"I couldn't retrieve orders for {customer_id}: {exc}."


@tool
async def cancel_order(order_id: str, customer_id: str = "", reason: str = "Customer requested cancellation") -> str:
    """Cancel an order. Only works if the order hasn't shipped yet.

    Args:
        order_id: The order to cancel (e.g., "ORD-10001").
        customer_id: The customer requesting cancellation. If provided, ownership is verified.
        reason: Why the customer wants to cancel.

    Returns:
        Cancellation result — success or explanation of why it can't be cancelled.
    """
    try:
        async with SessionFactory() as session:
            order = await session.get(Order, order_id)
            if not order:
                return f"Order {order_id} not found."

            if customer_id and order.customer_id != customer_id:
                return f"Order {order_id} does not belong to your account. You can only cancel your own orders."

            non_cancellable = {"shipped", "out_for_delivery", "delivered", "cancelled", "returned"}
            if order.status in non_cancellable:
                if order.status == "cancelled":
                    return f"Order {order_id} is already cancelled."
                if order.status in ("shipped", "out_for_delivery"):
                    return (
                        f"Order {order_id} has already been {order.status} and cannot be cancelled. "
                        f"Once delivered, you can initiate a return instead."
                    )
                if order.status == "delivered":
                    return f"Order {order_id} has been delivered. You can request a return/refund instead."
                return f"Order {order_id} is in '{order.status}' status and cannot be cancelled."

            order.status = "cancelled"
            order.updated_at = datetime.now(timezone.utc)
            order.notes = f"Cancelled: {reason}"

            ship_stmt = select(Shipping).where(Shipping.order_id == order_id)
            ship_result = await session.execute(ship_stmt)
            shipping = ship_result.scalar_one_or_none()
            if shipping:
                shipping.status = "cancelled"

            pay_stmt = select(Payment).where(Payment.order_id == order_id)
            pay_result = await session.execute(pay_stmt)
            payment = pay_result.scalar_one_or_none()

            await session.commit()

            refund_msg = ""
            if payment and payment.status == "completed":
                refund_msg = f" A refund of ${order.total_amount:.2f} will be processed to your {payment.method} within 5-7 business days."

            return f"Order {order_id} has been successfully cancelled.{refund_msg}"

    except Exception as exc:
        logger.exception("Failed to cancel order {}", order_id)
        return f"I encountered an issue cancelling {order_id}: {exc}. Please try again or I can escalate this."

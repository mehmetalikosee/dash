"""Shipping and tracking tools."""

from __future__ import annotations

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Order, Shipping


@tool
async def track_shipment(order_id: str, customer_id: str = "") -> str:
    """Get detailed shipping and tracking information for an order.

    Args:
        order_id: The order identifier (e.g., "ORD-10001").
        customer_id: The customer requesting this info. If provided, ownership is verified.

    Returns:
        Detailed shipping status, tracking URL, carrier info, and status history.
    """
    try:
        async with SessionFactory() as session:
            if customer_id:
                order = await session.get(Order, order_id)
                if order and order.customer_id != customer_id:
                    return f"Order {order_id} does not belong to your account. You can only track your own orders."

            stmt = select(Shipping).where(Shipping.order_id == order_id)
            result = await session.execute(stmt)
            ship = result.scalar_one_or_none()

            if not ship:
                order = await session.get(Order, order_id) if not customer_id else (order or await session.get(Order, order_id))
                if not order:
                    return f"Order {order_id} not found."
                if order.status in ("pending", "confirmed"):
                    return f"Order {order_id} hasn't shipped yet. Current status: {order.status}. It's being prepared."
                return f"No shipping information available for order {order_id}."

            info = {
                "order_id": order_id,
                "carrier": ship.carrier,
                "tracking_number": ship.tracking_number,
                "tracking_url": ship.tracking_url,
                "shipping_method": ship.method,
                "status": ship.status,
                "shipped_date": str(ship.shipped_date) if ship.shipped_date else "Not yet shipped",
                "estimated_delivery": str(ship.estimated_delivery) if ship.estimated_delivery else "TBD",
                "delivered_date": str(ship.delivered_date) if ship.delivered_date else None,
                "current_location": ship.current_location or "Awaiting pickup",
                "package_weight": f"{ship.weight} lbs" if ship.weight else "N/A",
                "package_dimensions": ship.dimensions or "N/A",
                "status_history": ship.status_history or [],
            }

            return json.dumps(info, indent=2)

    except Exception as exc:
        logger.exception("Shipping lookup failed for {}", order_id)
        return f"I couldn't retrieve shipping info for {order_id}: {exc}."


@tool
async def track_by_tracking_number(tracking_number: str) -> str:
    """Look up shipment details using a tracking number directly.

    Args:
        tracking_number: The carrier tracking number.

    Returns:
        Shipment details for the given tracking number.
    """
    try:
        async with SessionFactory() as session:
            stmt = select(Shipping).where(Shipping.tracking_number == tracking_number)
            result = await session.execute(stmt)
            ship = result.scalar_one_or_none()

            if not ship:
                return f"No shipment found for tracking number {tracking_number}. Please verify the number."

            info = {
                "order_id": ship.order_id,
                "carrier": ship.carrier,
                "tracking_number": ship.tracking_number,
                "tracking_url": ship.tracking_url,
                "status": ship.status,
                "current_location": ship.current_location or "In transit",
                "estimated_delivery": str(ship.estimated_delivery) if ship.estimated_delivery else "TBD",
                "status_history": ship.status_history or [],
            }

            return json.dumps(info, indent=2)

    except Exception as exc:
        logger.exception("Tracking lookup failed for {}", tracking_number)
        return f"I couldn't find that tracking number: {exc}."

"""Return and refund processing tools — two-step flow with policy check."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Order, Payment, Return

RETURN_WINDOW_DAYS = 30
DEFECT_WINDOW_DAYS = 90


@tool
async def check_return_eligibility(order_id: str, customer_id: str = "") -> str:
    """Check whether an order is eligible for return based on our return policy.
    Call this FIRST before processing any return. It checks the return window,
    order status, and existing returns, then reports eligibility to the customer
    so they can confirm before you proceed.

    Args:
        order_id: The order to check (e.g., "ORD-10001").
        customer_id: The customer requesting the return. If provided, ownership is verified.

    Returns:
        Eligibility details including policy info, window status, and next steps.
    """
    try:
        async with SessionFactory() as session:
            order = await session.get(Order, order_id)
            if not order:
                return f"Order {order_id} not found. Please check the order ID."

            if customer_id and order.customer_id != customer_id:
                return f"Order {order_id} does not belong to your account. You can only return your own orders."

            result = {"order_id": order_id, "status": order.status, "total_amount": order.total_amount}

            if order.status == "cancelled":
                result["eligible"] = False
                result["reason"] = "Order was already cancelled and cannot be returned."
                return json.dumps(result, indent=2)

            if order.status not in ("delivered", "out_for_delivery"):
                result["eligible"] = False
                if order.status in ("pending", "confirmed", "processing"):
                    result["reason"] = (
                        f"Order is currently '{order.status}' and hasn't been delivered yet. "
                        f"You can cancel this order instead since it hasn't shipped."
                    )
                elif order.status == "shipped":
                    result["reason"] = (
                        "Order is currently in transit and hasn't been delivered yet. "
                        "Please wait until delivery to request a return, or contact us "
                        "if you'd like to refuse delivery."
                    )
                else:
                    result["reason"] = f"Order status '{order.status}' is not eligible for return."
                return json.dumps(result, indent=2)

            existing = (await session.execute(
                select(Return).where(Return.order_id == order_id)
            )).scalar_one_or_none()
            if existing:
                result["eligible"] = False
                result["reason"] = (
                    f"A return for this order already exists. "
                    f"Return status: {existing.status}. "
                    f"Refund amount: ${existing.refund_amount:.2f}."
                )
                return json.dumps(result, indent=2)

            days_since_order = 0
            within_standard_window = True
            within_defect_window = True

            if order.created_at:
                created = order.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                days_since_order = (datetime.now(timezone.utc) - created).days
                within_standard_window = days_since_order <= RETURN_WINDOW_DAYS
                within_defect_window = days_since_order <= DEFECT_WINDOW_DAYS

            pay = (await session.execute(
                select(Payment).where(Payment.order_id == order_id)
            )).scalar_one_or_none()
            refund_method = f"{pay.card_brand} ending in {pay.last_four}" if pay and pay.last_four else (pay.method if pay else "original payment method")

            result["days_since_order"] = days_since_order
            result["refund_to"] = refund_method
            result["refund_amount"] = order.total_amount

            if within_standard_window:
                result["eligible"] = True
                result["window"] = f"Within {RETURN_WINDOW_DAYS}-day return window ({days_since_order} days since order)"
                result["policy"] = (
                    f"Standard return: items must be unused and in original packaging. "
                    f"Refund of ${order.total_amount:.2f} will be processed to {refund_method} "
                    f"within 5-7 business days. A prepaid return shipping label will be emailed."
                )
                result["next_step"] = (
                    "Ask the customer for the reason for the return and confirm they want to proceed. "
                    "Then call confirm_return with the order_id and reason."
                )
            elif within_defect_window:
                result["eligible"] = "conditional"
                result["window"] = f"Past {RETURN_WINDOW_DAYS}-day standard window ({days_since_order} days) but within {DEFECT_WINDOW_DAYS}-day defect window"
                result["policy"] = (
                    f"The standard {RETURN_WINDOW_DAYS}-day return window has passed. However, if the item is "
                    f"defective or damaged, it may qualify for a return under our extended "
                    f"{DEFECT_WINDOW_DAYS}-day defect policy. The customer must provide a reason — "
                    f"only 'Defective product', 'Damaged during shipping', or 'Wrong item received' qualify."
                )
                result["next_step"] = (
                    "Inform the customer the standard window has passed, but defective/damaged items "
                    "may still qualify. Ask for the specific reason. If it qualifies, call confirm_return."
                )
            else:
                result["eligible"] = False
                result["reason"] = (
                    f"The {DEFECT_WINDOW_DAYS}-day maximum return window has passed "
                    f"({days_since_order} days since order). Unfortunately this order is no longer "
                    f"eligible for returns. The customer can contact support for possible exceptions."
                )

            return json.dumps(result, indent=2)

    except Exception as exc:
        logger.exception("Return eligibility check failed for {}", order_id)
        return f"Error checking return eligibility for {order_id}: {exc}"


@tool
async def confirm_return(order_id: str, reason: str, customer_id: str = "") -> str:
    """Process and confirm a return request AFTER the customer has agreed to proceed.
    Only call this after check_return_eligibility confirmed eligibility AND the
    customer explicitly confirmed they want to return.

    Args:
        order_id: The order to return (e.g., "ORD-10001").
        reason: The customer's reason (e.g., "Wrong size", "Defective product").
        customer_id: The customer requesting the return. If provided, ownership is verified.

    Returns:
        Confirmation of the return with refund details, or denial with explanation.
    """
    try:
        async with SessionFactory() as session:
            order = await session.get(Order, order_id)
            if not order:
                return f"Order {order_id} not found."

            if customer_id and order.customer_id != customer_id:
                return f"Order {order_id} does not belong to your account. You can only return your own orders."

            if order.status == "cancelled":
                return f"Order {order_id} was cancelled and cannot be returned."

            if order.status not in ("delivered", "out_for_delivery"):
                return (
                    f"Order {order_id} is '{order.status}' — returns are only available "
                    f"for delivered orders."
                )

            existing = (await session.execute(
                select(Return).where(Return.order_id == order_id)
            )).scalar_one_or_none()
            if existing:
                return (
                    f"A return already exists for {order_id} (status: {existing.status}, "
                    f"refund: ${existing.refund_amount:.2f})."
                )

            days_since_order = 0
            if order.created_at:
                created = order.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                days_since_order = (datetime.now(timezone.utc) - created).days

            defect_reasons = {"defective product", "damaged during shipping", "wrong item received"}
            is_defect_reason = reason.lower().strip() in defect_reasons

            if days_since_order > RETURN_WINDOW_DAYS and not is_defect_reason:
                return (
                    f"The {RETURN_WINDOW_DAYS}-day return window has passed for order {order_id} "
                    f"({days_since_order} days ago). Only defective, damaged, or wrong items "
                    f"qualify after the standard window. The customer's reason '{reason}' "
                    f"doesn't qualify for the extended policy."
                )

            if days_since_order > DEFECT_WINDOW_DAYS:
                return (
                    f"The {DEFECT_WINDOW_DAYS}-day maximum return window has passed for "
                    f"order {order_id} ({days_since_order} days ago). This order is no longer "
                    f"eligible for any returns."
                )

            pay = (await session.execute(
                select(Payment).where(Payment.order_id == order_id)
            )).scalar_one_or_none()
            refund_method = pay.method if pay else "original payment method"
            refund_display = (
                f"{pay.card_brand} ending in {pay.last_four}"
                if pay and pay.last_four
                else refund_method
            )

            new_return = Return(
                order_id=order_id,
                reason=reason,
                status="approved",
                refund_amount=order.total_amount,
                refund_method=refund_method,
                created_at=datetime.now(timezone.utc),
            )
            session.add(new_return)

            order.status = "returned"
            order.updated_at = datetime.now(timezone.utc)
            await session.commit()

            return (
                f"Return confirmed for order {order_id}.\n"
                f"• Reason: {reason}\n"
                f"• Refund amount: ${order.total_amount:.2f}\n"
                f"• Refund to: {refund_display}\n"
                f"• Processing time: 5-7 business days\n"
                f"• A prepaid return shipping label will be emailed within 24 hours.\n"
                f"• Please ship the item(s) back within 14 days of receiving the label."
            )

    except Exception as exc:
        logger.exception("Return confirmation failed for {}", order_id)
        return f"Error processing return for {order_id}: {exc}"


@tool
async def check_refund_status(order_id: str, customer_id: str = "") -> str:
    """Check the status of a return/refund request.

    Args:
        order_id: The order to check refund status for.
        customer_id: The customer requesting this info. If provided, ownership is verified.

    Returns:
        Refund status details.
    """
    try:
        async with SessionFactory() as session:
            order = await session.get(Order, order_id) if customer_id else None
            if customer_id and order and order.customer_id != customer_id:
                return f"Order {order_id} does not belong to your account."

            stmt = select(Return).where(Return.order_id == order_id)
            result = await session.execute(stmt)
            ret = result.scalar_one_or_none()

            if not ret:
                return f"No return/refund request found for order {order_id}."

            info = {
                "order_id": order_id,
                "return_status": ret.status,
                "reason": ret.reason,
                "refund_amount": f"${ret.refund_amount:.2f}",
                "refund_method": ret.refund_method,
                "return_tracking": ret.return_tracking,
                "requested_on": str(ret.created_at),
                "resolved_on": str(ret.resolved_at) if ret.resolved_at else "Pending",
            }

            return json.dumps(info, indent=2)

    except Exception as exc:
        logger.exception("Refund status check failed for {}", order_id)
        return f"I couldn't check the refund status for {order_id}: {exc}."

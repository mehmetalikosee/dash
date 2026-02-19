"""Customer profile and account tools."""

from __future__ import annotations

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Customer


@tool
async def get_customer_profile(customer_id: str) -> str:
    """Look up a customer's profile, membership tier, and account details.

    Args:
        customer_id: The customer identifier (e.g., "CUST-0001").

    Returns:
        Customer profile with address, membership, loyalty points, and spend history.
    """
    try:
        async with SessionFactory() as session:
            cust = await session.get(Customer, customer_id)
            if not cust:
                return f"Customer {customer_id} not found."

            info = {
                "customer_id": cust.customer_id,
                "name": f"{cust.first_name} {cust.last_name}",
                "email": cust.email,
                "phone": cust.phone,
                "address": {
                    "line1": cust.address_line1,
                    "line2": cust.address_line2,
                    "city": cust.city,
                    "state": cust.state,
                    "zip": cust.zip_code,
                    "country": cust.country,
                },
                "membership_tier": cust.membership_tier,
                "loyalty_points": cust.loyalty_points,
                "total_spent": f"${cust.total_spent:.2f}",
                "total_orders": cust.order_count,
                "member_since": str(cust.created_at)[:10] if cust.created_at else "N/A",
            }

            return json.dumps(info, indent=2)

    except Exception as exc:
        logger.exception("Customer lookup failed for {}", customer_id)
        return f"I couldn't retrieve the customer profile: {exc}."


@tool
async def find_customer_by_email(email: str) -> str:
    """Find a customer by their email address.

    Args:
        email: The customer's email (e.g., "john.doe@email.com").

    Returns:
        Customer ID and basic info if found.
    """
    try:
        async with SessionFactory() as session:
            stmt = select(Customer).where(Customer.email.ilike(email))
            result = await session.execute(stmt)
            cust = result.scalar_one_or_none()

            if not cust:
                return f"No customer found with email {email}."

            return json.dumps({
                "customer_id": cust.customer_id,
                "name": f"{cust.first_name} {cust.last_name}",
                "email": cust.email,
                "membership_tier": cust.membership_tier,
            }, indent=2)

    except Exception as exc:
        logger.exception("Customer email lookup failed for {}", email)
        return f"I couldn't find that customer: {exc}."

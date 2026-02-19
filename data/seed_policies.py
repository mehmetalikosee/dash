"""Seed script — loads policy documents into ChromaDB and sample orders into the DB.

Usage:
    python -m data.seed_policies
"""

from __future__ import annotations

import asyncio

from loguru import logger

from src.repository.chroma_adapter import ChromaAdapter
from src.repository.ports import PolicyDocument
from src.repository.postgres_adapter import Base, OrderTable, PostgresAdapter

POLICIES: list[PolicyDocument] = [
    PolicyDocument(
        id="policy-refund-001",
        content="Our refund policy allows returns within 14 days of delivery. Items must be unused and in original packaging. Refunds are processed within 5-7 business days to the original payment method.",
        metadata={"source": "Refund Policy", "category": "refunds"},
    ),
    PolicyDocument(
        id="policy-refund-002",
        content="Defective products may qualify for refund exceptions beyond the standard 14-day window. Contact support with photos of the defect for review. Manufacturer warranty claims are handled separately.",
        metadata={"source": "Refund Policy - Exceptions", "category": "refunds"},
    ),
    PolicyDocument(
        id="policy-refund-003",
        content="Clearance and final sale items are not eligible for returns or refunds. All clearance items are marked 'Final Sale' on the product page and receipt.",
        metadata={"source": "Refund Policy - Final Sale", "category": "refunds"},
    ),
    PolicyDocument(
        id="policy-shipping-001",
        content="Standard domestic shipping: 3-5 business days. Express shipping: 1-2 business days ($15-25 depending on weight). Free shipping on orders over $50.",
        metadata={"source": "Shipping Policy", "category": "shipping"},
    ),
    PolicyDocument(
        id="policy-shipping-002",
        content="International shipping to Europe: 7-14 business days. International shipping to Asia-Pacific: 10-21 business days. Customs delays are outside our control and may add 1-5 days.",
        metadata={"source": "Shipping Policy - International", "category": "shipping"},
    ),
    PolicyDocument(
        id="policy-shipping-003",
        content="Shipping address can be modified within 1 hour of placing the order if status is 'pending'. Once processing begins, address changes require contacting support directly.",
        metadata={"source": "Shipping Policy - Address Changes", "category": "shipping"},
    ),
    PolicyDocument(
        id="policy-shipping-004",
        content="Shipping upgrade available for orders in 'pending' status. Express shipping: 1-2 business days, additional $15-25 depending on weight.",
        metadata={"source": "Shipping Policy - Upgrades", "category": "shipping"},
    ),
    PolicyDocument(
        id="policy-warranty-001",
        content="Standard 1-year manufacturer warranty on all electronics. Warranty covers hardware defects, not accidental damage. Extended warranty plans available for purchase within 30 days of original order.",
        metadata={"source": "Warranty Policy", "category": "warranty"},
    ),
    PolicyDocument(
        id="policy-damage-001",
        content="Shipping damage: customer provides photos within 48 hours, replacement shipped same day. Carrier damage claims handled internally, customer keeps damaged item.",
        metadata={"source": "Damage Policy", "category": "returns"},
    ),
    PolicyDocument(
        id="policy-wrong-item-001",
        content="Wrong item received: free return shipping label provided. Replacement items are shipped with expedited delivery at no charge. Report incorrect items within 7 days of delivery.",
        metadata={"source": "Wrong Item Policy", "category": "returns"},
    ),
    PolicyDocument(
        id="policy-corporate-001",
        content="Bulk orders (50+ units): 10-15% discount. Enterprise orders (100+ units): 15-25% discount with dedicated account manager. Contact corporate-sales@example.com for custom quotes.",
        metadata={"source": "Corporate Sales Policy", "category": "sales"},
    ),
    PolicyDocument(
        id="policy-price-match-001",
        content="Price match guarantee: within 7 days of purchase for identical items from major authorized retailers. Customer must provide screenshot or link as proof. Price match does not apply to clearance items.",
        metadata={"source": "Price Match Policy", "category": "sales"},
    ),
    PolicyDocument(
        id="policy-promo-001",
        content="Retroactive promo codes: allowed within 24 hours if order not shipped. Price adjustment issued as refund to original payment method. Promo codes cannot be combined with other offers.",
        metadata={"source": "Promotion Policy", "category": "sales"},
    ),
    PolicyDocument(
        id="policy-eco-001",
        content="Eco-friendly packaging: opt-in at checkout, no additional cost. All standard packaging is 100% recyclable. Carbon-neutral shipping offset program: +$2 per order.",
        metadata={"source": "Sustainability Policy", "category": "shipping"},
    ),
    PolicyDocument(
        id="policy-fraud-001",
        content="Suspected fraud: immediately escalate to security team. Temporarily freeze account if unauthorized orders detected. Customer identity verification required before account restoration.",
        metadata={"source": "Security Policy", "category": "security"},
    ),
    PolicyDocument(
        id="policy-giftcard-001",
        content="Gift card balance: check at example.com/giftcards or call customer service. For security, gift card balances cannot be disclosed via chat without full card verification.",
        metadata={"source": "Gift Card Policy", "category": "payments"},
    ),
    PolicyDocument(
        id="policy-billing-001",
        content="Double charges: escalate to billing team within 24 hours. Refund for duplicate charges processed within 3-5 business days. Customer receives email confirmation.",
        metadata={"source": "Billing Policy", "category": "payments"},
    ),
]


async def seed_orders(adapter: PostgresAdapter) -> None:
    """Insert sample orders so the agent can look them up."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy.ext.asyncio import AsyncSession

    await adapter.init_tables()

    now = datetime.now(timezone.utc)

    sample_orders = [
        OrderTable(
            order_id="ORD-1001",
            user_id="test-user-1",
            status="delivered",
            items=[{"name": "Laptop Screen 15.6\"", "qty": 1, "price": 299.99}],
            tracking_url="https://track.example.com/ORD-1001",
            estimated_delivery=(now - timedelta(days=21)).strftime("%Y-%m-%d"),
            total_amount=299.99,
            created_at=now - timedelta(days=25),
        ),
        OrderTable(
            order_id="ORD-2045",
            user_id="test-user-1",
            status="shipped",
            items=[{"name": "Wireless Headphones", "qty": 1, "price": 79.99}],
            tracking_url="https://track.example.com/ORD-2045",
            estimated_delivery=(now + timedelta(days=2)).strftime("%Y-%m-%d"),
            total_amount=79.99,
            created_at=now - timedelta(days=5),
        ),
        OrderTable(
            order_id="ORD-3021",
            user_id="test-user-2",
            status="shipped",
            items=[{"name": "USB-C Hub", "qty": 2, "price": 45.00}],
            tracking_url="https://track.example.com/ORD-3021",
            estimated_delivery=(now + timedelta(days=1)).strftime("%Y-%m-%d"),
            total_amount=90.00,
            created_at=now - timedelta(days=3),
        ),
        OrderTable(
            order_id="ORD-5030",
            user_id="test-user-1",
            status="delivered",
            items=[{"name": "Blue XL T-Shirt", "qty": 1, "price": 29.99}],
            tracking_url="https://track.example.com/ORD-5030",
            estimated_delivery=(now - timedelta(days=2)).strftime("%Y-%m-%d"),
            total_amount=29.99,
            created_at=now - timedelta(days=7),
        ),
        OrderTable(
            order_id="ORD-4102",
            user_id="test-user-2",
            status="pending",
            items=[{"name": "Mechanical Keyboard", "qty": 1, "price": 149.99}],
            tracking_url=None,
            estimated_delivery=(now + timedelta(days=5)).strftime("%Y-%m-%d"),
            total_amount=149.99,
            created_at=now - timedelta(hours=2),
        ),
    ]

    async with adapter._session_factory() as session:
        for order in sample_orders:
            await session.merge(order)
        await session.commit()

    logger.info("Seeded {} sample orders", len(sample_orders))


async def main() -> None:
    logger.info("Seeding {} policy documents into ChromaDB", len(POLICIES))
    chroma = ChromaAdapter()
    await chroma.add_documents(POLICIES)
    logger.info("Policy seeding complete")

    logger.info("Seeding sample orders into database")
    pg = PostgresAdapter()
    await seed_orders(pg)
    await pg.close()
    logger.info("All seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())

"""Add 15 more pending/confirmed orders for better demo coverage."""

import asyncio
import hashlib
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.repository.models import (
    Base, Customer, Order, OrderItem, Payment, Product, Shipping,
)

random.seed(999)

CARRIERS = ["FedEx", "UPS", "USPS", "DHL"]
CARRIER_URLS = {
    "FedEx": "https://www.fedex.com/fedextrack/?trknbr=",
    "UPS": "https://www.ups.com/track?tracknum=",
    "USPS": "https://tools.usps.com/go/TrackConfirmAction?tLabels=",
    "DHL": "https://www.dhl.com/us-en/home/tracking.html?tracking-id=",
}
CITIES = [
    ("New York", "NY", "10001"), ("Los Angeles", "CA", "90001"),
    ("Chicago", "IL", "60601"), ("Houston", "TX", "77001"),
    ("Miami", "FL", "33101"), ("Seattle", "WA", "98101"),
    ("Denver", "CO", "80201"), ("Boston", "MA", "02101"),
    ("Austin", "TX", "73301"), ("Portland", "OR", "97201"),
]
PAY_METHODS = [
    ("credit_card", "Visa", "4"), ("credit_card", "Mastercard", "5"),
    ("credit_card", "Amex", "3"), ("debit_card", "Visa Debit", "4"),
    ("paypal", "PayPal", None), ("apple_pay", "Apple Pay", None),
]


async def main():
    engine = create_async_engine(settings.database_url, echo=False)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    now = datetime.now(timezone.utc)

    async with factory() as session:
        products = (await session.execute(select(Product).limit(250))).scalars().all()
        customers = (await session.execute(select(Customer))).scalars().all()

        new_orders = []
        new_items = []
        new_ships = []
        new_pays = []

        configs = [
            ("ORD-10201", "pending",    0.1),
            ("ORD-10202", "pending",    0.3),
            ("ORD-10203", "pending",    0.5),
            ("ORD-10204", "pending",    0.7),
            ("ORD-10205", "confirmed",  0.2),
            ("ORD-10206", "confirmed",  0.4),
            ("ORD-10207", "confirmed",  0.6),
            ("ORD-10208", "pending",    0.15),
            ("ORD-10209", "pending",    0.25),
            ("ORD-10210", "confirmed",  0.35),
            ("ORD-10211", "pending",    0.8),
            ("ORD-10212", "confirmed",  0.45),
            ("ORD-10213", "pending",    0.55),
            ("ORD-10214", "confirmed",  0.65),
            ("ORD-10215", "pending",    0.9),
        ]

        for order_id, status, day_frac in configs:
            cust = random.choice(customers)
            created = now - timedelta(hours=int(day_frac * 24))

            num_items = random.choice([1, 1, 2, 2, 3])
            chosen = random.sample(products, min(num_items, len(products)))
            subtotal = 0.0

            for prod in chosen:
                qty = random.choice([1, 1, 2])
                price = prod.sale_price or prod.price
                item_total = round(price * qty, 2)
                subtotal += item_total
                new_items.append(OrderItem(
                    order_id=order_id,
                    product_id=prod.product_id,
                    product_name=prod.name,
                    quantity=qty,
                    unit_price=price,
                    total_price=item_total,
                    selected_color=random.choice(prod.colors) if prod.colors else None,
                    selected_size=random.choice(prod.sizes) if prod.sizes else None,
                ))

            tax = round(subtotal * 0.08, 2)
            total = round(subtotal + tax, 2)
            city, state, zc = random.choice(CITIES)
            addr = {"name": f"{cust.first_name} {cust.last_name}", "line1": cust.address_line1, "city": city, "state": state, "zip": zc, "country": "US"}

            new_orders.append(Order(
                order_id=order_id,
                customer_id=cust.customer_id,
                status=status,
                subtotal=subtotal,
                discount_amount=0.0,
                tax_amount=tax,
                shipping_cost=0.0,
                total_amount=total,
                shipping_address=addr,
                billing_address=addr,
                created_at=created,
                updated_at=created + timedelta(minutes=random.randint(5, 60)),
            ))

            cust.order_count += 1
            cust.total_spent = round(cust.total_spent + total, 2)

            carrier = random.choice(CARRIERS)
            tracking = hashlib.md5(f"{order_id}-{carrier}".encode()).hexdigest()[:16].upper()
            new_ships.append(Shipping(
                order_id=order_id,
                carrier=carrier,
                tracking_number=tracking,
                tracking_url=f"{CARRIER_URLS[carrier]}{tracking}",
                method="standard",
                status="pending",
                status_history=[],
            ))

            pm, brand, prefix = random.choice(PAY_METHODS)
            last4 = f"{prefix}{random.randint(100,999)}" if prefix else None
            new_pays.append(Payment(
                order_id=order_id,
                method=pm,
                transaction_id=f"TXN-{uuid.uuid4().hex[:12].upper()}",
                status="pending" if status == "pending" else "completed",
                amount=total,
                currency="USD",
                last_four=last4,
                card_brand=brand,
                billing_name=f"{cust.first_name} {cust.last_name}",
                created_at=created,
            ))

        session.add_all(new_orders)
        await session.flush()
        session.add_all(new_items)
        await session.flush()
        session.add_all(new_ships)
        await session.flush()
        session.add_all(new_pays)
        await session.flush()
        await session.commit()

        print(f"Added {len(new_orders)} new pending/confirmed orders (ORD-10201 to ORD-10215)")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

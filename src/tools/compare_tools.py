"""Product comparison and wishlist tools for the agent."""

from __future__ import annotations

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Product, Review, Wishlist


@tool
async def compare_products(product_ids: str) -> str:
    """Compare 2-4 products side-by-side on specs, price, materials, and ratings.

    Args:
        product_ids: Comma-separated product IDs (e.g., "PROD-0001,PROD-0002,PROD-0003").

    Returns:
        Side-by-side comparison table in JSON format.
    """
    ids = [pid.strip() for pid in product_ids.split(",") if pid.strip()]
    if len(ids) < 2 or len(ids) > 4:
        return "Please provide 2 to 4 product IDs separated by commas."

    try:
        async with SessionFactory() as session:
            items = []
            for pid in ids:
                p = await session.get(Product, pid)
                if not p:
                    return f"Product {pid} not found."
                items.append({
                    "product_id": p.product_id,
                    "name": p.name,
                    "brand": p.brand,
                    "price": f"${p.price:.2f}",
                    "sale_price": f"${p.sale_price:.2f}" if p.sale_price else None,
                    "category": p.category,
                    "rating": f"{p.rating}/5 ({p.review_count} reviews)",
                    "dimensions": f"{p.length}x{p.width}x{p.height} {p.dimension_unit}" if p.length else "N/A",
                    "weight": f"{p.weight} {p.weight_unit}" if p.weight else "N/A",
                    "colors": p.colors or [],
                    "materials": p.materials or [],
                    "sizes": p.sizes or [],
                    "in_stock": (p.stock_quantity or 0) > 0,
                    "free_shipping": p.is_free_shipping,
                    "ship_days": p.estimated_ship_days,
                })
            return json.dumps({"comparison": items}, indent=2)
    except Exception as exc:
        logger.exception("Product comparison failed")
        return f"Comparison failed: {exc}"


@tool
async def get_product_reviews(product_id: str) -> str:
    """Get customer reviews for a product, including ratings and comments.

    Args:
        product_id: The product identifier (e.g., "PROD-0001").

    Returns:
        Recent reviews with ratings and comments.
    """
    try:
        async with SessionFactory() as session:
            from sqlalchemy.orm import selectinload
            from sqlalchemy import func

            avg_row = (await session.execute(
                select(func.avg(Review.rating), func.count()).where(Review.product_id == product_id)
            )).one()
            avg_rating = round(float(avg_row[0] or 0), 1)
            total = int(avg_row[1] or 0)

            reviews = (await session.execute(
                select(Review)
                .where(Review.product_id == product_id)
                .options(selectinload(Review.customer))
                .order_by(Review.created_at.desc())
                .limit(5)
            )).scalars().all()

            result = {
                "product_id": product_id,
                "average_rating": avg_rating,
                "total_reviews": total,
                "recent_reviews": [{
                    "rating": r.rating,
                    "title": r.title or "",
                    "body": r.body or "",
                    "author": f"{r.customer.first_name} {r.customer.last_name[0]}." if r.customer else "Anonymous",
                } for r in reviews],
            }
            if not reviews:
                result["note"] = "No reviews yet for this product."
            return json.dumps(result, indent=2)
    except Exception as exc:
        logger.exception("Review lookup failed for {}", product_id)
        return f"Could not fetch reviews: {exc}"

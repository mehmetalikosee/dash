"""Product search and detail tools for the agent."""

from __future__ import annotations

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import or_, select

from src.repository.database import SessionFactory
from src.repository.models import Product


@tool
async def search_products(query: str, category: str = "", max_price: float = 0, color: str = "", material: str = "") -> str:
    """Search the product catalog by name, category, price, color, or material.

    Args:
        query: Search term for product name or description (e.g., "laptop", "running shoes").
        category: Optional category filter (e.g., "Electronics", "Clothing", "Home & Kitchen").
        max_price: Optional maximum price filter. Use 0 for no limit.
        color: Optional color filter (e.g., "Black", "Red").
        material: Optional material filter (e.g., "Leather", "Cotton").

    Returns:
        JSON list of matching products with key details.
    """
    try:
        async with SessionFactory() as session:
            stmt = select(Product).where(Product.is_active.is_(True))

            if query:
                words = [w.strip() for w in query.split() if len(w.strip()) > 2]
                if words:
                    word_conditions = []
                    for word in words:
                        p = f"%{word}%"
                        word_conditions.append(
                            or_(
                                Product.name.ilike(p),
                                Product.description.ilike(p),
                                Product.brand.ilike(p),
                                Product.subcategory.ilike(p),
                                Product.category.ilike(p),
                            )
                        )
                    from sqlalchemy import and_
                    stmt = stmt.where(and_(*word_conditions))
            if category:
                stmt = stmt.where(Product.category.ilike(f"%{category}%"))
            if max_price > 0:
                stmt = stmt.where(Product.price <= max_price)

            stmt = stmt.order_by(Product.rating.desc()).limit(10)
            result = await session.execute(stmt)
            products = result.scalars().all()

            if color or material:
                filtered = []
                for p in products:
                    if color and not any(color.lower() in c.lower() for c in (p.colors or [])):
                        continue
                    if material and not any(material.lower() in m.lower() for m in (p.materials or [])):
                        continue
                    filtered.append(p)
                products = filtered

            if not products:
                return f"No products found matching your criteria. Try broadening your search."

            items = []
            for p in products:
                item = {
                    "product_id": p.product_id,
                    "name": p.name,
                    "brand": p.brand,
                    "price": f"${p.price:.2f}",
                    "sale_price": f"${p.sale_price:.2f}" if p.sale_price else None,
                    "category": f"{p.category} > {p.subcategory}",
                    "rating": f"{p.rating}/5 ({p.review_count} reviews)",
                    "colors": p.colors,
                    "in_stock": p.stock_quantity > 0,
                }
                items.append(item)

            return json.dumps(items, indent=2)

    except Exception as exc:
        logger.exception("Product search failed")
        return f"I had trouble searching our catalog: {exc}. Could you try rephrasing your search?"


@tool
async def get_product_details(product_id: str) -> str:
    """Get complete details for a specific product including dimensions, materials, colors, and shipping info.

    Args:
        product_id: The product identifier (e.g., "PROD-0001").

    Returns:
        Full product details in JSON format or a friendly error.
    """
    try:
        async with SessionFactory() as session:
            stmt = select(Product).where(Product.product_id == product_id)
            result = await session.execute(stmt)
            p = result.scalar_one_or_none()

            if p is None:
                return f"Product {product_id} not found. Please verify the product ID."

            details = {
                "product_id": p.product_id,
                "name": p.name,
                "brand": p.brand,
                "description": p.description,
                "category": f"{p.category} > {p.subcategory}",
                "price": f"${p.price:.2f}",
                "sale_price": f"${p.sale_price:.2f}" if p.sale_price else "No sale",
                "sku": p.sku,
                "dimensions": {
                    "length": f"{p.length} {p.dimension_unit}" if p.length else "N/A",
                    "width": f"{p.width} {p.dimension_unit}" if p.width else "N/A",
                    "height": f"{p.height} {p.dimension_unit}" if p.height else "N/A",
                },
                "weight": f"{p.weight} {p.weight_unit}" if p.weight else "N/A",
                "colors_available": p.colors or [],
                "materials": p.materials or [],
                "sizes_available": p.sizes or [],
                "stock_status": f"In stock ({p.stock_quantity} available)" if p.stock_quantity > 0 else "Out of stock",
                "rating": f"{p.rating}/5.0 ({p.review_count} reviews)",
                "shipping": {
                    "ships_from": p.ships_from,
                    "estimated_days": f"{p.estimated_ship_days} business days",
                    "free_shipping": p.is_free_shipping,
                },
            }

            return json.dumps(details, indent=2)

    except Exception as exc:
        logger.exception("Product detail lookup failed for {}", product_id)
        return f"I couldn't retrieve details for {product_id}: {exc}. Please try again."

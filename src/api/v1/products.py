"""REST endpoints for the product catalog — powers the storefront."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from src.repository.database import SessionFactory
from src.repository.models import Product

router = APIRouter(prefix="/v1", tags=["products"])


@router.get("/products")
async def list_products(
    q: str = "",
    category: str = "",
    max_price: float = 0,
    sort: str = "rating",
    page: int = 1,
    limit: int = Query(default=20, le=100),
):
    async with SessionFactory() as session:
        stmt = select(Product).where(Product.is_active.is_(True))

        if q:
            words = [w.strip() for w in q.split() if len(w.strip()) > 2]
            for word in words:
                p = f"%{word}%"
                stmt = stmt.where(
                    or_(
                        Product.name.ilike(p),
                        Product.description.ilike(p),
                        Product.brand.ilike(p),
                        Product.subcategory.ilike(p),
                        Product.category.ilike(p),
                    )
                )

        if category:
            stmt = stmt.where(Product.category == category)
        if max_price > 0:
            stmt = stmt.where(Product.price <= max_price)

        sort_map = {
            "rating": Product.rating.desc(),
            "price_asc": Product.price.asc(),
            "price_desc": Product.price.desc(),
            "newest": Product.created_at.desc(),
            "name": Product.name.asc(),
        }
        stmt = stmt.order_by(sort_map.get(sort, Product.rating.desc()))

        total_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await session.execute(total_stmt)).scalar() or 0

        offset = (page - 1) * limit
        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        products = result.scalars().all()

        return {
            "products": [_serialize(p) for p in products],
            "total": total,
            "page": page,
            "pages": (total + limit - 1) // limit,
        }


@router.get("/products/{product_id}")
async def get_product(product_id: str):
    async with SessionFactory() as session:
        p = await session.get(Product, product_id)
        if not p:
            return {"error": "Product not found"}
        return _serialize_full(p)


@router.get("/categories")
async def list_categories():
    async with SessionFactory() as session:
        stmt = (
            select(Product.category, func.count(Product.product_id))
            .where(Product.is_active.is_(True))
            .group_by(Product.category)
            .order_by(func.count(Product.product_id).desc())
        )
        result = await session.execute(stmt)
        return [{"name": row[0], "count": row[1]} for row in result.all()]


def _serialize(p: Product) -> dict:
    return {
        "product_id": p.product_id,
        "name": p.name,
        "brand": p.brand,
        "price": p.price,
        "sale_price": p.sale_price,
        "category": p.category,
        "subcategory": p.subcategory,
        "rating": p.rating,
        "review_count": p.review_count,
        "colors": p.colors or [],
        "in_stock": (p.stock_quantity or 0) > 0,
        "image_url": p.image_url,
        "is_free_shipping": p.is_free_shipping,
    }


def _serialize_full(p: Product) -> dict:
    return {
        **_serialize(p),
        "description": p.description,
        "sku": p.sku,
        "materials": p.materials or [],
        "sizes": p.sizes or [],
        "weight": p.weight,
        "weight_unit": p.weight_unit,
        "length": p.length,
        "width": p.width,
        "height": p.height,
        "dimension_unit": p.dimension_unit,
        "stock_quantity": p.stock_quantity,
        "ships_from": p.ships_from,
        "estimated_ship_days": p.estimated_ship_days,
        "tags": p.tags or [],
    }

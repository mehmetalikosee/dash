"""Feature endpoints: wishlist, reviews, notifications, chat sessions, autocomplete, status modifier."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import delete, distinct, func, or_, select, update

from src.api.v1.auth import get_session
from src.repository.database import SessionFactory
from src.repository.models import (
    CartItem, ChatSession, Customer, Notification, Order, Product, Review, Shipping, Wishlist,
)

router = APIRouter(prefix="/v1", tags=["features"])


def _require_auth(token: str) -> dict:
    sess = get_session(token)
    if not sess:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    return sess


# ─── WISHLIST ───

@router.get("/wishlist")
async def get_wishlist(token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        from sqlalchemy.orm import selectinload
        items = (await session.execute(
            select(Wishlist)
            .where(Wishlist.customer_id == sess["customer_id"])
            .options(selectinload(Wishlist.product))
            .order_by(Wishlist.added_at.desc())
        )).scalars().all()
        return {"items": [{
            "id": w.id,
            "product_id": w.product.product_id,
            "name": w.product.name,
            "brand": w.product.brand,
            "price": w.product.price,
            "sale_price": w.product.sale_price,
            "rating": w.product.rating,
            "in_stock": (w.product.stock_quantity or 0) > 0,
            "added_at": str(w.added_at),
        } for w in items]}


class WishlistReq(BaseModel):
    product_id: str


@router.post("/wishlist")
async def add_to_wishlist(req: WishlistReq, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        existing = (await session.execute(
            select(Wishlist).where(
                Wishlist.customer_id == sess["customer_id"],
                Wishlist.product_id == req.product_id,
            )
        )).scalar_one_or_none()
        if existing:
            return {"ok": True, "action": "already_exists"}
        session.add(Wishlist(
            customer_id=sess["customer_id"],
            product_id=req.product_id,
        ))
        await session.commit()
        return {"ok": True, "action": "added"}


@router.delete("/wishlist/{product_id}")
async def remove_from_wishlist(product_id: str, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        await session.execute(
            delete(Wishlist).where(
                Wishlist.customer_id == sess["customer_id"],
                Wishlist.product_id == product_id,
            )
        )
        await session.commit()
        return {"ok": True}


@router.get("/wishlist/check/{product_id}")
async def check_wishlist(product_id: str, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        exists = (await session.execute(
            select(Wishlist).where(
                Wishlist.customer_id == sess["customer_id"],
                Wishlist.product_id == product_id,
            )
        )).scalar_one_or_none()
        return {"in_wishlist": exists is not None}


# ─── REVIEWS ───

class ReviewReq(BaseModel):
    product_id: str
    rating: int
    title: str = ""
    body: str = ""
    order_id: str | None = None


@router.post("/reviews")
async def submit_review(req: ReviewReq, token: str):
    sess = _require_auth(token)
    if req.rating < 1 or req.rating > 5:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rating must be 1-5")
    async with SessionFactory() as session:
        existing = (await session.execute(
            select(Review).where(
                Review.customer_id == sess["customer_id"],
                Review.product_id == req.product_id,
            )
        )).scalar_one_or_none()
        if existing:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "You already reviewed this product")

        session.add(Review(
            product_id=req.product_id,
            customer_id=sess["customer_id"],
            order_id=req.order_id,
            rating=req.rating,
            title=req.title,
            body=req.body,
        ))

        avg_result = (await session.execute(
            select(func.avg(Review.rating), func.count()).where(Review.product_id == req.product_id)
        )).one()
        new_avg = round(float(avg_result[0] or req.rating), 1)
        new_count = int(avg_result[1] or 0) + 1

        product = await session.get(Product, req.product_id)
        if product:
            product.rating = new_avg
            product.review_count = new_count

        await session.commit()
        return {"ok": True, "new_rating": new_avg, "review_count": new_count}


@router.get("/reviews/{product_id}")
async def get_reviews(product_id: str, page: int = 1, limit: int = 10):
    async with SessionFactory() as session:
        from sqlalchemy.orm import selectinload
        base = select(Review).where(Review.product_id == product_id)
        total = (await session.execute(
            select(func.count()).select_from(base.subquery())
        )).scalar() or 0

        reviews = (await session.execute(
            base.options(selectinload(Review.customer))
            .order_by(Review.created_at.desc())
            .offset((page - 1) * limit).limit(limit)
        )).scalars().all()

        return {
            "reviews": [{
                "rating": r.rating,
                "title": r.title,
                "body": r.body,
                "author": f"{r.customer.first_name} {r.customer.last_name[0]}." if r.customer else "Anonymous",
                "date": str(r.created_at),
            } for r in reviews],
            "total": total,
            "page": page,
        }


# ─── NOTIFICATIONS ───

@router.get("/notifications")
async def get_notifications(token: str, limit: int = 20):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        notifs = (await session.execute(
            select(Notification)
            .where(Notification.customer_id == sess["customer_id"])
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )).scalars().all()

        unread = sum(1 for n in notifs if not n.is_read)
        return {
            "notifications": [{
                "id": n.id, "type": n.type, "title": n.title,
                "body": n.body, "reference_id": n.reference_id,
                "is_read": n.is_read,
                "created_at": str(n.created_at),
            } for n in notifs],
            "unread_count": unread,
        }


@router.post("/notifications/read")
async def mark_notifications_read(token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        await session.execute(
            update(Notification)
            .where(Notification.customer_id == sess["customer_id"], Notification.is_read.is_(False))
            .values(is_read=True)
        )
        await session.commit()
        return {"ok": True}


# ─── CHAT HISTORY ───

@router.get("/chat-sessions")
async def list_chat_sessions(token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        sessions = (await session.execute(
            select(ChatSession)
            .where(ChatSession.customer_id == sess["customer_id"])
            .order_by(ChatSession.updated_at.desc())
            .limit(20)
        )).scalars().all()
        return {"sessions": [{
            "session_id": s.session_id,
            "title": s.title or "Chat",
            "message_count": len(s.messages or []),
            "updated_at": str(s.updated_at),
        } for s in sessions]}


@router.get("/chat-sessions/{session_id}")
async def get_chat_session(session_id: str, token: str):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        cs = (await session.execute(
            select(ChatSession).where(
                ChatSession.session_id == session_id,
                ChatSession.customer_id == sess["customer_id"],
            )
        )).scalar_one_or_none()
        if not cs:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
        return {"session_id": cs.session_id, "title": cs.title, "messages": cs.messages or []}


@router.post("/chat-sessions/save")
async def save_chat_message(token: str, session_id: str, role: str, content: str, title: str = ""):
    sess = _require_auth(token)
    async with SessionFactory() as session:
        cs = (await session.execute(
            select(ChatSession).where(ChatSession.session_id == session_id)
        )).scalar_one_or_none()

        msg = {"role": role, "content": content, "time": datetime.now(timezone.utc).isoformat()}

        if cs:
            msgs = cs.messages or []
            msgs.append(msg)
            cs.messages = msgs
            cs.updated_at = datetime.now(timezone.utc)
            if title and not cs.title:
                cs.title = title[:100]
        else:
            cs = ChatSession(
                session_id=session_id,
                customer_id=sess["customer_id"],
                title=title[:100] if title else content[:60],
                messages=[msg],
            )
            session.add(cs)
        await session.commit()
        return {"ok": True}


# ─── SEARCH AUTOCOMPLETE ───

@router.get("/suggestions")
async def search_suggestions(q: str = "", limit: int = 8):
    if len(q) < 2:
        return {"suggestions": []}
    async with SessionFactory() as session:
        pattern = f"%{q}%"
        products = (await session.execute(
            select(Product.name, Product.category, Product.brand)
            .where(Product.is_active.is_(True), or_(
                Product.name.ilike(pattern),
                Product.brand.ilike(pattern),
                Product.category.ilike(pattern),
            ))
            .limit(limit)
        )).all()

        seen = set()
        suggestions = []
        for name, cat, brand in products:
            if name not in seen:
                suggestions.append({"text": name, "type": "product", "category": cat})
                seen.add(name)

        cats = (await session.execute(
            select(distinct(Product.category))
            .where(Product.is_active.is_(True), Product.category.ilike(pattern))
        )).scalars().all()
        for c in cats[:3]:
            if c not in seen:
                suggestions.append({"text": c, "type": "category"})
                seen.add(c)

        return {"suggestions": suggestions[:limit]}


# ─── ORDER STATUS MODIFIER (DEMO) ───

class StatusUpdateReq(BaseModel):
    status: str


@router.put("/demo/orders/{order_id}/status")
async def update_order_status(order_id: str, req: StatusUpdateReq):
    valid = {"pending", "confirmed", "processing", "shipped", "out_for_delivery", "delivered", "cancelled", "returned"}
    if req.status not in valid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Invalid status. Valid: {valid}")

    async with SessionFactory() as session:
        order = await session.get(Order, order_id)
        if not order:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")

        old_status = order.status
        order.status = req.status
        order.updated_at = datetime.now(timezone.utc)

        ship = (await session.execute(
            select(Shipping).where(Shipping.order_id == order_id)
        )).scalar_one_or_none()

        if ship:
            now = datetime.now(timezone.utc)
            if req.status == "shipped" and old_status != "shipped":
                ship.status = "in_transit"
                ship.shipped_date = now
                ship.estimated_delivery = now + __import__("datetime").timedelta(days=5)
                history = ship.status_history or []
                history.append({"status": "shipped", "location": "Origin warehouse", "date": now.isoformat()})
                ship.status_history = history
            elif req.status == "out_for_delivery":
                ship.status = "out_for_delivery"
                ship.current_location = "Local delivery facility"
            elif req.status == "delivered":
                ship.status = "delivered"
                ship.delivered_date = now
                ship.current_location = "Delivered"
            elif req.status == "cancelled":
                ship.status = "cancelled"

        session.add(Notification(
            customer_id=order.customer_id,
            type="status_change",
            title=f"Order {order_id} — {req.status.replace('_', ' ').title()}",
            body=f"Your order status changed from {old_status} to {req.status}.",
            reference_id=order_id,
        ))

        await session.commit()
        return {"ok": True, "order_id": order_id, "old_status": old_status, "new_status": req.status}


# ─── PRODUCT COMPARISON ───

@router.get("/compare")
async def compare_products(ids: str = ""):
    product_ids = [pid.strip() for pid in ids.split(",") if pid.strip()]
    if not product_ids or len(product_ids) > 4:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Provide 2-4 product IDs")

    async with SessionFactory() as session:
        products = []
        for pid in product_ids:
            p = await session.get(Product, pid)
            if p:
                products.append({
                    "product_id": p.product_id, "name": p.name, "brand": p.brand,
                    "price": p.price, "sale_price": p.sale_price,
                    "category": p.category, "subcategory": p.subcategory,
                    "rating": p.rating, "review_count": p.review_count,
                    "weight": p.weight, "weight_unit": p.weight_unit,
                    "length": p.length, "width": p.width, "height": p.height,
                    "dimension_unit": p.dimension_unit,
                    "colors": p.colors or [], "materials": p.materials or [],
                    "sizes": p.sizes or [], "is_free_shipping": p.is_free_shipping,
                    "stock_quantity": p.stock_quantity,
                    "estimated_ship_days": p.estimated_ship_days,
                })
        return {"products": products}

"""Authentication endpoints — simple token-based login for demo."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from src.repository.database import SessionFactory
from src.repository.models import Customer

router = APIRouter(prefix="/v1/auth", tags=["auth"])

_sessions: dict[str, dict] = {}


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    token: str
    customer_id: str
    name: str
    email: str


class MeResponse(BaseModel):
    customer_id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    zip_code: str
    country: str
    membership_tier: str
    loyalty_points: int
    total_spent: float
    order_count: int


TEST_ACCOUNTS = {
    "james.smith@email.com": "demo1234",
    "elizabeth.martinez@email.com": "demo1234",
    "patricia.brown@email.com": "demo1234",
    "jennifer.garcia@email.com": "demo1234",
}


def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest):
    expected = TEST_ACCOUNTS.get(req.email)
    if not expected or req.password != expected:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    async with SessionFactory() as session:
        cust = (
            await session.execute(
                select(Customer).where(Customer.email == req.email)
            )
        ).scalar_one_or_none()
        if not cust:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found")

    token = secrets.token_urlsafe(32)
    _sessions[token] = {
        "customer_id": cust.customer_id,
        "email": cust.email,
        "name": f"{cust.first_name} {cust.last_name}",
        "logged_in_at": datetime.now(timezone.utc).isoformat(),
    }

    return LoginResponse(
        token=token,
        customer_id=cust.customer_id,
        name=f"{cust.first_name} {cust.last_name}",
        email=cust.email,
    )


@router.get("/me", response_model=MeResponse)
async def get_me(token: str):
    sess = _sessions.get(token)
    if not sess:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    async with SessionFactory() as session:
        cust = await session.get(Customer, sess["customer_id"])
        if not cust:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

        return MeResponse(
            customer_id=cust.customer_id,
            first_name=cust.first_name,
            last_name=cust.last_name,
            email=cust.email,
            phone=cust.phone,
            address_line1=cust.address_line1,
            address_line2=cust.address_line2,
            city=cust.city,
            state=cust.state,
            zip_code=cust.zip_code,
            country=cust.country,
            membership_tier=cust.membership_tier,
            loyalty_points=cust.loyalty_points,
            total_spent=cust.total_spent,
            order_count=cust.order_count,
        )


@router.post("/logout")
async def logout(token: str):
    _sessions.pop(token, None)
    return {"ok": True}


def get_session(token: str) -> dict | None:
    return _sessions.get(token)

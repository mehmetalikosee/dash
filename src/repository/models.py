"""Full e-commerce database models — 250 products, customers, orders, shipping, payments, returns."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy import JSON
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    product_id = Column(String(32), primary_key=True)
    name = Column(String(256), nullable=False, index=True)
    description = Column(Text, nullable=False)
    category = Column(String(64), nullable=False, index=True)
    subcategory = Column(String(64), nullable=False)
    brand = Column(String(128), nullable=False, index=True)
    price = Column(Float, nullable=False)
    sale_price = Column(Float, nullable=True)
    sku = Column(String(32), unique=True, nullable=False)

    # Physical attributes
    weight = Column(Float, nullable=True)
    weight_unit = Column(String(8), default="lbs")
    length = Column(Float, nullable=True)
    width = Column(Float, nullable=True)
    height = Column(Float, nullable=True)
    dimension_unit = Column(String(8), default="in")

    # Variants & materials
    colors = Column(JSON, default=list)
    materials = Column(JSON, default=list)
    sizes = Column(JSON, default=list)

    # Inventory
    stock_quantity = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)

    # Ratings
    rating = Column(Float, default=0.0)
    review_count = Column(Integer, default=0)

    # Shipping info
    ships_from = Column(String(64), default="US Warehouse")
    shipping_weight = Column(Float, nullable=True)
    is_free_shipping = Column(Boolean, default=False)
    estimated_ship_days = Column(Integer, default=3)

    # Metadata
    tags = Column(JSON, default=list)
    image_url = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order_items = relationship("OrderItem", back_populates="product")


class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(String(32), primary_key=True)
    first_name = Column(String(64), nullable=False)
    last_name = Column(String(64), nullable=False)
    email = Column(String(128), unique=True, nullable=False, index=True)
    phone = Column(String(20), nullable=True)

    address_line1 = Column(String(256), nullable=False)
    address_line2 = Column(String(256), nullable=True)
    city = Column(String(64), nullable=False)
    state = Column(String(32), nullable=False)
    zip_code = Column(String(16), nullable=False)
    country = Column(String(32), default="US")

    membership_tier = Column(String(16), default="bronze")
    loyalty_points = Column(Integer, default=0)
    total_spent = Column(Float, default=0.0)
    order_count = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    orders = relationship("Order", back_populates="customer")


class Order(Base):
    __tablename__ = "orders"

    order_id = Column(String(32), primary_key=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="pending")

    subtotal = Column(Float, default=0.0)
    discount_amount = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    shipping_cost = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)

    shipping_address = Column(JSON, nullable=True)
    billing_address = Column(JSON, nullable=True)
    promo_code = Column(String(32), nullable=True)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")
    shipping = relationship("Shipping", back_populates="order", uselist=False)
    payment = relationship("Payment", back_populates="order", uselist=False)
    returns = relationship("Return", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(32), ForeignKey("orders.order_id"), nullable=False, index=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False)
    product_name = Column(String(256), nullable=False)
    quantity = Column(Integer, default=1)
    unit_price = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False)

    selected_color = Column(String(32), nullable=True)
    selected_size = Column(String(16), nullable=True)
    selected_material = Column(String(64), nullable=True)

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")


class Shipping(Base):
    __tablename__ = "shipping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(32), ForeignKey("orders.order_id"), unique=True, nullable=False)
    carrier = Column(String(32), nullable=False)
    tracking_number = Column(String(64), nullable=True, index=True)
    tracking_url = Column(String(512), nullable=True)
    method = Column(String(32), default="standard")

    status = Column(String(32), default="pending")
    shipped_date = Column(DateTime(timezone=True), nullable=True)
    estimated_delivery = Column(DateTime(timezone=True), nullable=True)
    delivered_date = Column(DateTime(timezone=True), nullable=True)
    current_location = Column(String(128), nullable=True)

    weight = Column(Float, nullable=True)
    dimensions = Column(String(64), nullable=True)
    status_history = Column(JSON, default=list)

    order = relationship("Order", back_populates="shipping")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(32), ForeignKey("orders.order_id"), unique=True, nullable=False)
    method = Column(String(32), nullable=False)
    transaction_id = Column(String(64), unique=True, nullable=False)
    status = Column(String(32), default="pending")

    amount = Column(Float, nullable=False)
    currency = Column(String(8), default="USD")
    last_four = Column(String(4), nullable=True)
    card_brand = Column(String(16), nullable=True)

    billing_name = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order = relationship("Order", back_populates="payment")


class Return(Base):
    __tablename__ = "returns"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(32), ForeignKey("orders.order_id"), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    status = Column(String(32), default="requested")

    refund_amount = Column(Float, default=0.0)
    refund_method = Column(String(32), nullable=True)
    return_tracking = Column(String(64), nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    admin_notes = Column(Text, nullable=True)

    order = relationship("Order", back_populates="returns")


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False)
    quantity = Column(Integer, default=1)
    selected_color = Column(String(32), nullable=True)
    selected_size = Column(String(16), nullable=True)
    added_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    product = relationship("Product")


class Wishlist(Base):
    __tablename__ = "wishlists"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False)
    added_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    product = relationship("Product")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False, index=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    order_id = Column(String(32), ForeignKey("orders.order_id"), nullable=True)
    rating = Column(Integer, nullable=False)
    title = Column(String(256), nullable=True)
    body = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    product = relationship("Product")
    customer = relationship("Customer")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    type = Column(String(32), nullable=False)
    title = Column(String(256), nullable=False)
    body = Column(Text, nullable=True)
    reference_id = Column(String(64), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), unique=True, nullable=False, index=True)
    customer_id = Column(String(32), ForeignKey("customers.customer_id"), nullable=False, index=True)
    title = Column(String(256), nullable=True)
    messages = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

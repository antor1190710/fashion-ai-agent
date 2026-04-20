"""ORM models for customers, conversation state, orders, and message log."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    messenger_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(128), default=None)
    phone: Mapped[str | None] = mapped_column(String(32), default=None)
    address: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    orders: Mapped[list[Order]] = relationship(back_populates="customer")
    state: Mapped[ConversationState | None] = relationship(
        back_populates="customer", uselist=False, cascade="all, delete-orphan"
    )


class ConversationState(Base):
    """Per-customer state machine + slot storage for the order flow."""

    __tablename__ = "conversation_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), unique=True)

    # One of: idle, ordering_product, ordering_size, ordering_color,
    # ordering_quantity, ordering_name, ordering_phone, ordering_address,
    # ordering_confirm
    stage: Mapped[str] = mapped_column(String(32), default="idle")

    # Pending order slots (serialized as JSON text to keep schema simple)
    pending_product_sku: Mapped[str | None] = mapped_column(String(64), default=None)
    pending_size: Mapped[str | None] = mapped_column(String(16), default=None)
    pending_color: Mapped[str | None] = mapped_column(String(32), default=None)
    pending_quantity: Mapped[int | None] = mapped_column(Integer, default=None)
    pending_delivery_zone: Mapped[str | None] = mapped_column(String(16), default=None)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow
    )

    customer: Mapped[Customer] = relationship(back_populates="state")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    product_sku: Mapped[str] = mapped_column(String(64))
    product_name: Mapped[str] = mapped_column(String(256))
    size: Mapped[str | None] = mapped_column(String(16))
    color: Mapped[str | None] = mapped_column(String(32))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(Integer)
    delivery_charge: Mapped[int] = mapped_column(Integer, default=0)
    total_price: Mapped[int] = mapped_column(Integer)
    address: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    customer: Mapped[Customer] = relationship(back_populates="orders")


class MessageLog(Base):
    __tablename__ = "message_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    direction: Mapped[str] = mapped_column(String(16))  # "in" or "out"
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

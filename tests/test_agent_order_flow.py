"""End-to-end test of the deterministic order flow state machine.

We patch out the LLM (Ollama) entirely — order taking should be fully
deterministic and work without an AI backend.
"""

from __future__ import annotations

import pytest

from app.agent import Agent
from app.models import Order


class FakeOllama:
    def __init__(self, intent: str = "order"):
        self.intent = intent

    async def chat(self, system: str, user: str, history=None, model=None) -> str:
        # When used as the intent classifier, return the configured intent.
        # When used for free-form answers, echo back a canned reply.
        if "ইন্টেন্ট ক্লাসিফায়ার" in system or "classifier" in system.lower():
            return self.intent
        return "(fake LLM reply)"

    async def health(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_full_order_flow(settings, catalog, db_session):
    agent = Agent(settings=settings, catalog=catalog, ollama=FakeOllama(intent="order"))
    mid = "user-123"

    r = await agent.handle_message(db_session, mid, "অর্ডার দিতে চাই")
    assert "প্রোডাক্ট" in r

    # Pick the T-shirt: TSH-001 has sizes and colors.
    r = await agent.handle_message(db_session, mid, "TSH-001")
    assert "সাইজ" in r

    r = await agent.handle_message(db_session, mid, "M")
    assert "রং" in r

    r = await agent.handle_message(db_session, mid, "কালো")
    assert "কয়টি" in r or "পরিমাণ" in r or "কয়" in r

    r = await agent.handle_message(db_session, mid, "২")
    assert "নাম" in r

    r = await agent.handle_message(db_session, mid, "আফজাল হোসেন")
    assert "ফোন" in r

    r = await agent.handle_message(db_session, mid, "01712345678")
    assert "ঠিকানা" in r

    r = await agent.handle_message(db_session, mid, "ধানমন্ডি ৩২, ঢাকা")
    assert "ঢাকার" in r

    r = await agent.handle_message(db_session, mid, "ভেতরে")
    assert "সারসংক্ষেপ" in r or "মোট" in r

    r = await agent.handle_message(db_session, mid, "হ্যাঁ")
    assert "কনফার্ম" in r

    orders = db_session.query(Order).all()
    assert len(orders) == 1
    o = orders[0]
    assert o.product_sku == "TSH-001"
    assert o.size == "M"
    assert o.color == "কালো"
    assert o.quantity == 2
    assert o.delivery_charge == settings.shop_delivery_charge_inside
    assert o.total_price == o.unit_price * 2 + o.delivery_charge
    assert o.status == "pending"


@pytest.mark.asyncio
async def test_cancel_order_midway(settings, catalog, db_session):
    agent = Agent(settings=settings, catalog=catalog, ollama=FakeOllama(intent="order"))
    mid = "user-cancel"
    await agent.handle_message(db_session, mid, "অর্ডার")
    await agent.handle_message(db_session, mid, "TSH-001")
    r = await agent.handle_message(db_session, mid, "বাতিল")
    assert "বাতিল" in r
    assert db_session.query(Order).count() == 0


@pytest.mark.asyncio
async def test_invalid_product_prompts_catalog(settings, catalog, db_session):
    agent = Agent(settings=settings, catalog=catalog, ollama=FakeOllama(intent="order"))
    mid = "user-xyz"
    await agent.handle_message(db_session, mid, "অর্ডার")
    r = await agent.handle_message(db_session, mid, "ZZZ-999")
    assert "খুঁজে পেলাম না" in r or "প্রোডাক্ট" in r

"""Core conversation agent: combines an intent classifier, a state machine for
order taking, and an LLM for free-form Bengali Q&A.

The state machine keeps the order flow reliable even if the LLM hallucinates —
the LLM only answers general questions; slot filling is deterministic.
"""

from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from app.catalog import Catalog, Product
from app.config import Settings
from app.models import ConversationState, Customer, MessageLog, Order
from app.ollama_client import OllamaClient
from app.prompts import INTENT_CLASSIFIER_PROMPT_BN, build_system_prompt

logger = logging.getLogger(__name__)

# Conversation stages
S_IDLE = "idle"
S_PRODUCT = "ordering_product"
S_SIZE = "ordering_size"
S_COLOR = "ordering_color"
S_QUANTITY = "ordering_quantity"
S_NAME = "ordering_name"
S_PHONE = "ordering_phone"
S_ADDRESS = "ordering_address"
S_ZONE = "ordering_zone"
S_CONFIRM = "ordering_confirm"


CANCEL_WORDS = {"বাতিল", "ক্যান্সেল", "cancel", "baatil", "batil"}
YES_WORDS = {"হ্যাঁ", "হা", "জি", "জ্বি", "জী", "ok", "okay", "yes", "confirm", "কনফার্ম"}
NO_WORDS = {"না", "no", "nope", "নাহ"}
INSIDE_DHAKA_WORDS = {"ঢাকা", "ঢাকার ভিতরে", "ভিতরে", "ঢাকার ভেতরে", "ভেতরে", "inside"}
OUTSIDE_DHAKA_WORDS = {"বাইরে", "ঢাকার বাইরে", "outside"}


class Agent:
    def __init__(self, settings: Settings, catalog: Catalog, ollama: OllamaClient):
        self.settings = settings
        self.catalog = catalog
        self.ollama = ollama

    # ------------------------------------------------------------------ utils
    def _get_or_create_customer(self, db: Session, messenger_id: str) -> Customer:
        customer = db.query(Customer).filter_by(messenger_id=messenger_id).one_or_none()
        if customer is None:
            customer = Customer(messenger_id=messenger_id)
            db.add(customer)
            db.flush()
            db.add(ConversationState(customer_id=customer.id, stage=S_IDLE))
            db.flush()
        if customer.state is None:
            db.add(ConversationState(customer_id=customer.id, stage=S_IDLE))
            db.flush()
        return customer

    def _log(self, db: Session, customer_id: int | None, direction: str, text: str) -> None:
        db.add(MessageLog(customer_id=customer_id, direction=direction, text=text))

    def _reset_state(self, state: ConversationState) -> None:
        state.stage = S_IDLE
        state.pending_product_sku = None
        state.pending_size = None
        state.pending_color = None
        state.pending_quantity = None
        state.pending_delivery_zone = None

    # ------------------------------------------------------------ intent
    async def classify_intent(self, message: str) -> str:
        """Ask the LLM to classify the message into a short intent label.

        Returns one of: order, question, greeting, cancel, other.
        Falls back to rule-based heuristics on any error.
        """
        lower = message.lower().strip()
        if any(w in lower for w in CANCEL_WORDS):
            return "cancel"
        try:
            prompt = INTENT_CLASSIFIER_PROMPT_BN.format(message=message)
            out = await self.ollama.chat(system="You are a terse classifier.", user=prompt)
            label = out.strip().lower().split()[0] if out.strip() else "other"
            label = re.sub(r"[^a-z]", "", label)
            if label not in {"order", "question", "greeting", "cancel", "other"}:
                label = "other"
            return label
        except Exception as exc:  # noqa: BLE001
            logger.warning("Intent classification failed (%s); using heuristic", exc)
            if any(k in lower for k in ["অর্ডার", "কিনব", "কিনবো", "order", "buy"]):
                return "order"
            if any(k in lower for k in ["হ্যালো", "হাই", "সালাম", "hi", "hello", "assalam"]):
                return "greeting"
            return "question"

    # ------------------------------------------------------------ LLM answer
    async def _llm_answer(self, user_text: str) -> str:
        s = self.settings
        system = build_system_prompt(
            shop_name=s.shop_name,
            currency=s.shop_currency,
            delivery_inside=s.shop_delivery_charge_inside,
            delivery_outside=s.shop_delivery_charge_outside,
            catalog_brief=self.catalog.brief_bn(s.shop_currency),
        )
        try:
            return await self.ollama.chat(system=system, user=user_text)
        except Exception as exc:  # noqa: BLE001
            logger.error("Ollama chat failed: %s", exc)
            return (
                "দুঃখিত, এই মুহূর্তে উত্তর দিতে একটু সমস্যা হচ্ছে। "
                "একটু পরে আবার চেষ্টা করুন, অথবা সরাসরি অর্ডার দিতে বলুন।"
            )

    # ----------------------------------------------------- order flow helpers
    def _match_product(self, text: str) -> Product | None:
        text = text.strip()
        # direct SKU
        direct = self.catalog.get(text)
        if direct:
            return direct
        results = self.catalog.search(text)
        if len(results) == 1:
            return results[0]
        return None

    def _parse_quantity(self, text: str) -> int | None:
        # Accept English and Bengali digits
        trans = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
        cleaned = text.translate(trans)
        m = re.search(r"\d+", cleaned)
        if not m:
            return None
        q = int(m.group(0))
        if q <= 0 or q > 100:
            return None
        return q

    def _parse_phone(self, text: str) -> str | None:
        trans = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
        cleaned = text.translate(trans)
        digits = re.sub(r"\D", "", cleaned)
        # Bangladesh mobile: 11 digits starting 01, or 13 digits with 880
        if len(digits) == 11 and digits.startswith("01"):
            return digits
        if len(digits) == 13 and digits.startswith("8801"):
            return "0" + digits[3:]
        return None

    def _catalog_intro(self) -> str:
        lines = ["আমাদের প্রোডাক্ট:"]
        for p in self.catalog.all():
            lines.append(
                f"• `{p.sku}` — {p.name} ({self.settings.shop_currency}{p.price})"
            )
        lines.append("\nকোন প্রোডাক্টটি নিতে চান? কোড বা নাম লিখুন।")
        return "\n".join(lines)

    # ------------------------------------------------------ state transitions
    async def _handle_order_flow(
        self, db: Session, customer: Customer, text: str
    ) -> str:
        state = customer.state
        assert state is not None
        s = self.settings
        stripped = text.strip()
        low = stripped.lower()

        if any(w in low for w in CANCEL_WORDS):
            self._reset_state(state)
            return "ঠিক আছে, অর্ডার বাতিল করা হলো। পরে আবার আসবেন 🙏"

        # ---- S_PRODUCT: user must pick a product
        if state.stage == S_PRODUCT:
            product = self._match_product(stripped)
            if product is None:
                matches = self.catalog.search(stripped)
                if len(matches) > 1:
                    names = "\n".join(f"• `{p.sku}` — {p.name}" for p in matches[:5])
                    return f"একাধিক প্রোডাক্ট পেলাম, কোনটি?\n{names}"
                return (
                    "এই প্রোডাক্টটি খুঁজে পেলাম না। সঠিক কোড বা নাম লিখুন।\n\n"
                    + self._catalog_intro()
                )
            if product.stock <= 0:
                return f"দুঃখিত, *{product.name}* এখন স্টকে নেই 😞 অন্য প্রোডাক্ট দেখবেন?"
            state.pending_product_sku = product.sku
            # Skip size if only one option (e.g. "Free")
            if len(product.sizes) <= 1:
                state.pending_size = product.sizes[0] if product.sizes else None
                state.stage = S_COLOR
                colors = "/".join(product.colors) if product.colors else "—"
                return (
                    f"দারুণ, আপনি *{product.name}* পছন্দ করেছেন।\n"
                    f"কোন রং নিবেন? (উপলব্ধ: {colors})"
                )
            state.stage = S_SIZE
            sizes = "/".join(product.sizes)
            return (
                f"দারুণ, আপনি *{product.name}* পছন্দ করেছেন।\n"
                f"কোন সাইজ নিবেন? (উপলব্ধ: {sizes})"
            )

        # ---- S_SIZE
        if state.stage == S_SIZE:
            product = self.catalog.get(state.pending_product_sku or "")
            if product is None:
                self._reset_state(state)
                return "কিছু একটা ভুল হয়েছে, আবার শুরু করুন। প্রোডাক্টের কোড লিখুন।"
            chosen = next(
                (sz for sz in product.sizes if sz.lower() == stripped.lower()), None
            )
            if chosen is None:
                return f"দয়া করে এই সাইজগুলো থেকে একটি বাছুন: {'/'.join(product.sizes)}"
            state.pending_size = chosen
            state.stage = S_COLOR
            colors = "/".join(product.colors) if product.colors else "—"
            return f"কোন রং নিবেন? (উপলব্ধ: {colors})"

        # ---- S_COLOR
        if state.stage == S_COLOR:
            product = self.catalog.get(state.pending_product_sku or "")
            if product is None:
                self._reset_state(state)
                return "কিছু একটা ভুল হয়েছে, আবার শুরু করুন।"
            if product.colors:
                chosen = next(
                    (c for c in product.colors if c.lower() == stripped.lower()), None
                )
                if chosen is None:
                    return f"দয়া করে এই রংগুলো থেকে একটি বাছুন: {'/'.join(product.colors)}"
                state.pending_color = chosen
            else:
                state.pending_color = None
            state.stage = S_QUANTITY
            return "কয়টি নিবেন? (সংখ্যায় লিখুন, যেমন: ১ বা 2)"

        # ---- S_QUANTITY
        if state.stage == S_QUANTITY:
            qty = self._parse_quantity(stripped)
            if qty is None:
                return "অনুগ্রহ করে ১ থেকে ১০০ এর মধ্যে একটি সংখ্যা লিখুন।"
            product = self.catalog.get(state.pending_product_sku or "")
            if product and qty > product.stock:
                return f"দুঃখিত, এই প্রোডাক্টের স্টকে মাত্র {product.stock} টি আছে।"
            state.pending_quantity = qty
            state.stage = S_NAME if not customer.name else S_PHONE
            if not customer.name:
                return "আপনার নাম লিখুন দয়া করে।"
            return "আপনার ফোন নম্বর লিখুন (১১ ডিজিটের বাংলাদেশি মোবাইল, যেমন 01XXXXXXXXX)।"

        # ---- S_NAME
        if state.stage == S_NAME:
            name = stripped[:128]
            if len(name) < 2:
                return "দয়া করে আপনার পূর্ণ নাম লিখুন।"
            customer.name = name
            state.stage = S_PHONE if not customer.phone else S_ADDRESS
            if not customer.phone:
                return "ধন্যবাদ! এবার আপনার ফোন নম্বর লিখুন (যেমন 01XXXXXXXXX)।"
            return "আপনার ডেলিভারি ঠিকানা লিখুন (থানা/এলাকা সহ)।"

        # ---- S_PHONE
        if state.stage == S_PHONE:
            phone = self._parse_phone(stripped)
            if phone is None:
                return "ফোন নম্বরটি সঠিক মনে হচ্ছে না। অনুগ্রহ করে ১১ ডিজিটের মোবাইল নম্বর লিখুন।"
            customer.phone = phone
            state.stage = S_ADDRESS
            return "ডেলিভারি ঠিকানা লিখুন (থানা/এলাকা সহ)।"

        # ---- S_ADDRESS
        if state.stage == S_ADDRESS:
            address = stripped[:1000]
            if len(address) < 5:
                return "দয়া করে বিস্তারিত ঠিকানা লিখুন।"
            customer.address = address
            state.stage = S_ZONE
            return (
                "ডেলিভারি ঢাকার ভেতরে নাকি বাইরে?\n"
                f"(ভেতরে: {s.shop_currency}{s.shop_delivery_charge_inside}, "
                f"বাইরে: {s.shop_currency}{s.shop_delivery_charge_outside})"
            )

        # ---- S_ZONE
        if state.stage == S_ZONE:
            if any(w in low for w in INSIDE_DHAKA_WORDS):
                state.pending_delivery_zone = "inside"
            elif any(w in low for w in OUTSIDE_DHAKA_WORDS):
                state.pending_delivery_zone = "outside"
            else:
                return "শুধু লিখুন 'ঢাকার ভেতরে' বা 'ঢাকার বাইরে'।"
            state.stage = S_CONFIRM
            return self._confirm_summary(customer)

        # ---- S_CONFIRM
        if state.stage == S_CONFIRM:
            if any(w in low for w in YES_WORDS):
                order = self._finalize_order(db, customer)
                self._reset_state(state)
                return (
                    f"✅ অর্ডার কনফার্ম হয়েছে! অর্ডার নম্বর: #{order.id}\n"
                    f"মোট: {s.shop_currency}{order.total_price}\n"
                    "আমরা শীঘ্রই যোগাযোগ করব। ধন্যবাদ 🙏"
                )
            if any(w in low for w in NO_WORDS):
                self._reset_state(state)
                return "ঠিক আছে, অর্ডার বাতিল করা হলো। প্রয়োজনে আবার জানাবেন।"
            return "অনুগ্রহ করে উত্তর দিন: 'হ্যাঁ' (কনফার্ম) অথবা 'না' (বাতিল)।"

        # Unknown stage — reset
        self._reset_state(state)
        return "কিছু একটা ভুল হয়েছে, আবার শুরু করা যাক। আপনি কী কিনতে চান?"

    def _confirm_summary(self, customer: Customer) -> str:
        s = self.settings
        state = customer.state
        assert state is not None
        product = self.catalog.get(state.pending_product_sku or "")
        if product is None:
            return "প্রোডাক্ট পাওয়া যায়নি, আবার শুরু করুন।"
        qty = state.pending_quantity or 1
        delivery = (
            s.shop_delivery_charge_inside
            if state.pending_delivery_zone == "inside"
            else s.shop_delivery_charge_outside
        )
        subtotal = product.price * qty
        total = subtotal + delivery
        lines = [
            "📋 অর্ডার সারসংক্ষেপ:",
            f"• প্রোডাক্ট: {product.name} ({product.sku})",
        ]
        if state.pending_size:
            lines.append(f"• সাইজ: {state.pending_size}")
        if state.pending_color:
            lines.append(f"• রং: {state.pending_color}")
        lines += [
            f"• পরিমাণ: {qty}",
            f"• সাব-টোটাল: {s.shop_currency}{subtotal}",
            f"• ডেলিভারি: {s.shop_currency}{delivery}",
            f"• মোট: *{s.shop_currency}{total}*",
            "",
            f"নাম: {customer.name}",
            f"ফোন: {customer.phone}",
            f"ঠিকানা: {customer.address}",
            "",
            "কনফার্ম করতে 'হ্যাঁ' লিখুন, বাতিল করতে 'না'।",
        ]
        return "\n".join(lines)

    def _finalize_order(self, db: Session, customer: Customer) -> Order:
        s = self.settings
        state = customer.state
        assert state is not None
        product = self.catalog.get(state.pending_product_sku or "")
        assert product is not None
        qty = state.pending_quantity or 1
        delivery = (
            s.shop_delivery_charge_inside
            if state.pending_delivery_zone == "inside"
            else s.shop_delivery_charge_outside
        )
        subtotal = product.price * qty
        total = subtotal + delivery
        order = Order(
            customer_id=customer.id,
            product_sku=product.sku,
            product_name=product.name,
            size=state.pending_size,
            color=state.pending_color,
            quantity=qty,
            unit_price=product.price,
            delivery_charge=delivery,
            total_price=total,
            address=customer.address or "",
            status="pending",
        )
        db.add(order)
        db.flush()
        return order

    # -------------------------------------------------------- main dispatcher
    async def handle_message(self, db: Session, messenger_id: str, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return "দুঃখিত, আপনার মেসেজটি খালি। আবার লিখুন দয়া করে।"

        customer = self._get_or_create_customer(db, messenger_id)
        self._log(db, customer.id, "in", text)

        state = customer.state
        assert state is not None

        # If already in an order flow, keep going
        if state.stage != S_IDLE:
            reply = await self._handle_order_flow(db, customer, text)
            self._log(db, customer.id, "out", reply)
            db.commit()
            return reply

        # Otherwise, classify intent
        intent = await self.classify_intent(text)

        if intent == "cancel":
            self._reset_state(state)
            reply = "আপনার কোনো চলমান অর্ডার নেই। নতুন অর্ডার দিতে বলুন।"
        elif intent == "greeting":
            reply = (
                f"আসসালামু আলাইকুম! 🌸 স্বাগতম *{self.settings.shop_name}*-এ।\n"
                "কীভাবে সাহায্য করতে পারি? আমাদের প্রোডাক্ট দেখতে 'ক্যাটালগ' লিখুন, "
                "অথবা সরাসরি অর্ডার দিতে 'অর্ডার' লিখুন।"
            )
        elif intent == "order":
            state.stage = S_PRODUCT
            reply = self._catalog_intro()
        else:
            lower = text.lower()
            if "ক্যাটালগ" in text or "catalog" in lower or "প্রোডাক্ট" in text:
                reply = self._catalog_intro()
            else:
                reply = await self._llm_answer(text)

        self._log(db, customer.id, "out", reply)
        db.commit()
        return reply

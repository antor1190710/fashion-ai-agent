"""Facebook Messenger webhook: GET verify + POST receive."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.agent import Agent
from app.config import get_settings
from app.db import get_session
from app.messenger import send_text, send_typing_on, verify_signature

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/webhook", response_class=PlainTextResponse)
async def verify_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    """Meta calls this once when you configure the webhook. Echo the challenge if the token matches."""
    settings = get_settings()
    if mode == "subscribe" and token == settings.verify_token and challenge:
        return PlainTextResponse(challenge, status_code=200)
    raise HTTPException(status_code=403, detail="verification failed")


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    db: Session = Depends(get_session),
):
    settings = get_settings()
    raw = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not verify_signature(settings.app_secret, signature, raw):
        logger.warning("Signature verification failed")
        raise HTTPException(status_code=403, detail="invalid signature")

    data = await request.json()
    if data.get("object") != "page":
        return {"status": "ignored"}

    agent: Agent = request.app.state.agent

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            sender_id = (event.get("sender") or {}).get("id")
            message = event.get("message") or {}
            text = message.get("text")
            if not sender_id or not text:
                continue  # ignore delivery/read receipts, attachments, etc.
            # Fire and forget — Meta expects a quick 200.
            asyncio.create_task(_process_and_reply(agent, db, sender_id, text, settings))

    return {"status": "ok"}


async def _process_and_reply(
    agent: Agent, db: Session, sender_id: str, text: str, settings
) -> None:
    try:
        await send_typing_on(settings.page_access_token, sender_id)
        reply = await agent.handle_message(db, sender_id, text)
        # Messenger limits single messages to ~2000 chars; chunk if longer.
        for chunk in _chunks(reply, 1800):
            await send_text(settings.page_access_token, sender_id, chunk)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to handle message: %s", exc)


def _chunks(text: str, size: int):
    for i in range(0, len(text), size):
        yield text[i : i + size]

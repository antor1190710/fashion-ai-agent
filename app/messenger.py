"""Facebook Messenger Send API + webhook signature verification."""

from __future__ import annotations

import hashlib
import hmac
import logging

import httpx

logger = logging.getLogger(__name__)

GRAPH_API = "https://graph.facebook.com/v19.0/me/messages"


def verify_signature(app_secret: str, signature_header: str | None, raw_body: bytes) -> bool:
    """Verify `X-Hub-Signature-256` header sent by Meta.

    If `app_secret` is empty, verification is skipped and True is returned.
    Useful for local development when you haven't set an app secret yet.
    """
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.split("=", 1)[1]
    return hmac.compare_digest(expected, provided)


async def send_text(page_access_token: str, recipient_id: str, text: str) -> None:
    """Send a plain-text message via Messenger Send API."""
    if not page_access_token:
        logger.warning("PAGE_ACCESS_TOKEN not set — skipping send (recipient=%s)", recipient_id)
        return
    payload = {
        "recipient": {"id": recipient_id},
        "message": {"text": text},
        "messaging_type": "RESPONSE",
    }
    params = {"access_token": page_access_token}
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(GRAPH_API, params=params, json=payload)
        if resp.status_code >= 400:
            logger.error(
                "Messenger send failed status=%s body=%s", resp.status_code, resp.text[:500]
            )
            resp.raise_for_status()


async def send_typing_on(page_access_token: str, recipient_id: str) -> None:
    if not page_access_token:
        return
    payload = {"recipient": {"id": recipient_id}, "sender_action": "typing_on"}
    params = {"access_token": page_access_token}
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            await client.post(GRAPH_API, params=params, json=payload)
        except httpx.HTTPError as exc:
            logger.debug("typing_on failed: %s", exc)

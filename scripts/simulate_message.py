"""Simulate a Messenger incoming message against a running local server.

Usage:
    python scripts/simulate_message.py "আমি একটা টি-শার্ট অর্ডার দিতে চাই"
    python scripts/simulate_message.py "TSH-001" --sender user-42
"""

from __future__ import annotations

import argparse
import json
import time

import httpx


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("text", help="message text")
    ap.add_argument("--sender", default="dev-user-1", help="Messenger PSID (any string)")
    ap.add_argument("--url", default="http://127.0.0.1:8000/webhook", help="webhook URL")
    args = ap.parse_args()

    body = {
        "object": "page",
        "entry": [
            {
                "id": "PAGE_ID",
                "time": int(time.time() * 1000),
                "messaging": [
                    {
                        "sender": {"id": args.sender},
                        "recipient": {"id": "PAGE_ID"},
                        "timestamp": int(time.time() * 1000),
                        "message": {"mid": f"mid.{time.time()}", "text": args.text},
                    }
                ],
            }
        ],
    }

    resp = httpx.post(args.url, content=json.dumps(body), headers={"content-type": "application/json"})
    print(f"HTTP {resp.status_code}: {resp.text}")


if __name__ == "__main__":
    main()

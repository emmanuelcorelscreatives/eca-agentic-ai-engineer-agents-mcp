"""CLI client to send HMAC-SHA256 signed (or forged) webhooks to EventPulse."""

from __future__ import annotations
import argparse, json, sys
import httpx
from webhook_server import sign_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a webhook event to EventPulse")
    parser.add_argument("--url", default="http://127.0.0.1:8032/webhooks/events")
    parser.add_argument("--event-type", default="github.issue_opened")
    parser.add_argument("--key", default="evt_gh_issue_401")
    parser.add_argument("--title", default="Checkout API 500 timeout under burst load")
    parser.add_argument("--forge", action="store_true", help="Send an invalid HMAC signature")
    args = parser.parse_args()

    body = json.dumps({
        "event_type": args.event_type,
        "payload": {"repo": "eca/commerce-api", "title": args.title},
    }).encode("utf-8")

    signature = "sha256=0000deadbeef_forged_signature" if args.forge else sign_payload(body)
    resp = httpx.post(
        args.url,
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": signature,
            "X-Idempotency-Key": args.key,
        },
        timeout=10.0,
    )
    print(f"HTTP {resp.status_code} | {resp.text}")


if __name__ == "__main__":
    main()

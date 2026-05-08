"""
server/webhook_server.py

FastAPI server that receives Monday.com webhook events
and triggers the paralegal LangGraph agent.

Monday.com sends a POST to /webhook when an item's status changes.
"""

import os
import hmac
import hashlib
import logging
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from dotenv import load_dotenv

load_dotenv()

# Add parent dir to path so we can import agent/tools
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.paralegal_agent import run_paralegal_agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Paralegal Agent Webhook Server")

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def verify_monday_signature(body: bytes, signature_header: str) -> bool:
    """Verify that the webhook actually came from Monday.com."""
    if not WEBHOOK_SECRET:
        logger.warning("WEBHOOK_SECRET not set — skipping signature verification")
        return True
    expected = hmac.new(
        WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header or "")


def process_event(item_id: str, new_status: str):
    """Run the paralegal agent (called in background)."""
    logger.info(f"Processing case update — item_id={item_id}, status='{new_status}'")
    result = run_paralegal_agent(item_id=item_id, new_status=new_status)

    if result.get("error"):
        logger.error(f"Agent error: {result['error']}")
    else:
        logger.info(
            f"Done — client_email_sent={result['client_email_sent']}, "
            f"manager_email_sent={result['manager_email_sent']}"
        )


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    """Quick health check — use this to confirm the server is running."""
    return {"status": "ok", "service": "paralegal-agent"}


@app.post("/webhook")
async def monday_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Receives Monday.com webhook events.

    Monday.com sends two kinds of POST:
      1. Challenge verification (one-time, when you register the webhook)
      2. Event payload (every time a status changes)
    """
    body = await request.body()

    # ── Monday.com challenge handshake ──────────────────────────────────────
    payload = await request.json()
    if "challenge" in payload:
        logger.info("Monday.com challenge received — responding")
        return {"challenge": payload["challenge"]}

    # ── Signature verification ───────────────────────────────────────────────
    signature = request.headers.get("Authorization", "")
    if not verify_monday_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    # ── Parse the event ─────────────────────────────────────────────────────
    event = payload.get("event", {})
    event_type = event.get("type", "")

    logger.info(f"Received Monday.com event: {event_type}")

    # Only act on status column changes
    if event_type == "update_column_value":
        column_title = event.get("columnTitle", "").lower()
        if "status" in column_title:
            item_id = str(event.get("pulseId", ""))
            new_status = event.get("value", {}).get("label", {}).get("text", "Unknown")

            if item_id:
                # Run agent in background so webhook returns immediately
                background_tasks.add_task(process_event, item_id, new_status)
                return {"received": True, "item_id": item_id, "new_status": new_status}

    return {"received": True, "action": "no_action_needed"}


# ─── Run ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    logger.info(f"Starting Paralegal Agent Webhook Server on port {port}")
    uvicorn.run("webhook_server:app", host="0.0.0.0", port=port, reload=False)

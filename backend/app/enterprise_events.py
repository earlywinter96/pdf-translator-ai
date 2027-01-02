"""Durable founder notifications. Only write events inside the wallet transaction."""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from .enterprise_email import credit_message
from .enterprise_otp import send_message
from .services.discord_notifier import notify_telegram

ENTERPRISE_OWNER = "founder@lipitranslate.in"
IST = timezone(timedelta(hours=5, minutes=30))
logger = logging.getLogger(__name__)


def enqueue(tx, wallet, key, kind, data):
    channels = ["telegram"] if kind == "usage" else ["telegram", "email"]
    for channel in channels:
        tx.create(wallet.collection("notifications").document(key + "_" + channel),
                  {"pending": True, "channel": channel, "kind": kind, "data": data})


def claim(ref):
    from .payment.enterprise_live import atomic, now

    def apply(tx):
        row = ref.get(transaction=tx).to_dict()
        if not row or not row["pending"] or row.get("lease", row["data"]["created"]) > now():
            return None
        tx.update(ref, {"lease": now() + timedelta(minutes=3)})
        return row
    return atomic(apply)


def alert(kind, data):
    fields = {"Account": ENTERPRISE_OWNER, "Balance": data["balance"]}
    if kind == "usage":
        fields.update({"Pages": data["pages"], "Free credits used": data["free"],
                       "Pack credits used": data["paid"]})
        title = "Translation completed"
    elif kind == "signup":
        title = "Signup · 3 free credits added"
    else:
        title = "Payment confirmed"
        fields.update({"Pack": data["name"], "Paid": f"₹{data['amount']}",
                       "Credits added": data["credits"], "Payment ID": data["payment_id"]})
    return "LipiTranslate Enterprise · " + title, fields


async def deliver(ref):
    try:
        row = await asyncio.to_thread(claim, ref)
        if not row:
            return
        kind, data = row["kind"], row["data"]
        if row["channel"] == "email":
            msg = credit_message(os.environ["ENTERPRISE_SMTP_FROM"], ENTERPRISE_OWNER, kind, data)
            await asyncio.to_thread(send_message, msg)
        elif not await notify_telegram(*alert(kind, data)):
            return
        await asyncio.to_thread(ref.update, {"pending": False, "sent": datetime.now(timezone.utc)})
    except Exception as exc:
        logger.error("Enterprise notification pending retry (%s)", type(exc).__name__)


async def drain(wallet):
    """Retry independent channels on subsequent authenticated activity."""
    try:
        query = wallet.collection("notifications").where("pending", "==", True).limit(10)
        docs = await asyncio.to_thread(query.get)
        await asyncio.gather(*(deliver(doc.reference) for doc in docs))
    except Exception as exc:
        logger.error("Enterprise delivery queue unavailable (%s)", type(exc).__name__)

"""Founder-only Enterprise purchases and credit-funded PDF jobs."""
import os
import uuid
from datetime import datetime, timezone, timedelta
from starlette.concurrency import run_in_threadpool
from app.enterprise_events import enqueue, drain, IST
from pathlib import Path

import fitz
from fastapi import APIRouter, BackgroundTasks, Depends, Form, Header, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from .enterprise import CHARS_PER_CREDIT, preview_catalog
from .payment_config import get_public_key, is_demo_mode
from .payment_service import razorpay_client

router = APIRouter(prefix="/api/enterprise")


async def owner(response: Response, authorization: str | None = Header(None), background_tasks: BackgroundTasks = None):
    from app import main

    response.headers["Cache-Control"] = "private, no-store"
    claims = await main._require_firebase_user(authorization)
    if not main._enterprise_owner(claims) or not claims.get("uid"):
        raise HTTPException(403, "Enterprise plans are coming soon")
    _, db = main._firebase_services()
    if db is None:
        raise HTTPException(503, "Enterprise account unavailable")
    wallet = db.collection("enterprise_wallets").document(claims["uid"])
    await run_in_threadpool(activate, wallet)
    background_tasks.add_task(drain, wallet)
    return wallet


def now():
    return datetime.now(timezone.utc)


def atomic(operation):
    from google.cloud import firestore
    from app.main import _firebase_services
    _, db = _firebase_services()
    return firestore.transactional(operation)(db.transaction())


def active_lots(data, at):
    if "lots" not in data and data.get("balance", 0):
        return [dict(key="legacy", label="Previous balance", remaining=data["balance"], expires=None)]
    return [dict(lot) for lot in data.get("lots", [])
            if lot["remaining"] and (not lot["expires"] or lot["expires"] > at)]


def balance(lots):
    return sum(lot["remaining"] for lot in lots)


def grant(key, label, amount, at):
    start = at.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    if key == "signup":
        end = start + timedelta(days=30)
    else:
        try:
            end = start.replace(year=start.year + 1)
        except ValueError:  # Leap day
            end = start.replace(year=start.year + 1, month=3, day=1)
    return dict(key=key, label=label, remaining=amount, start=start, expires=end)


def post_entry(tx, wallet, key, label, delta, additions=None):
    at = now()
    data = wallet.get(transaction=tx).to_dict() or {}
    lots = active_lots(data, at)
    expired = data.get("balance", 0) - balance(lots)
    if key == "signup" and data.get("welcomed"):
        if not expired:
            return
        delta = 0
    if balance(lots) + delta < 0:
        raise HTTPException(402, "Not enough credits. Choose another pack.")
    used = []
    if delta < 0:
        needed = -delta
        for lot in sorted(lots, key=lambda x: x["expires"] or datetime.max.replace(tzinfo=timezone.utc)):
            take = min(needed, lot["remaining"])
            used.append({**lot, "remaining": take})
            lot["remaining"] -= take
            needed -= take
            if not needed:
                break
    elif delta:
        for extra in additions or [grant(key, label, delta, at)]:
            if extra.get("expires") and extra["expires"] <= at:
                expired += extra["remaining"]
                continue
            match = next((lot for lot in lots if lot["key"] == extra["key"]), None)
            if match:
                match["remaining"] += extra["remaining"]
            else:
                lots.append(extra)
    lots = active_lots({"lots": lots}, at)
    tx.set(wallet, {"lots": lots, "balance": balance(lots),
                    "welcomed": data.get("welcomed", False) or key == "signup"}, merge=True)
    if expired:
        tx.create(wallet.collection("ledger").document("expiry_" + uuid.uuid4().hex),
                  {"label": "Credits expired", "delta": -expired, "created": at})
    if delta:
        tx.create(wallet.collection("ledger").document(key),
                  {"label": label, "delta": delta, "created": at})
    if delta:
        return dict(lots=lots, balance=balance(lots), created=at, used=used)


def activate(wallet):
    def apply(tx):
        result = post_entry(tx, wallet, "signup", "Free signup credits", 3)
        if result:
            enqueue(tx, wallet, "signup", "signup", result)
    atomic(apply)


def live():
    return not is_demo_mode() and get_public_key().startswith("rzp_live_")


def translator():
    return bool(os.getenv("SARVAM_API_KEY")) and os.getenv("MOCK_TRANSLATION", "false").lower() != "true"


@router.get("/account")
def account(wallet=Depends(owner)):
    # Reconcile interrupted workers when the owner next checks their balance.
    from app import main
    for pending in wallet.collection("translations").where("state", "==", "pending").stream():
        row = pending.to_dict()
        if (now() - row["created"]).total_seconds() < 30:
            continue
        job = main.get_job(row["job"]) or {}
        if job.get("status") == "completed":
            settle(wallet, pending.reference, job.get("generated_page_count") == row["pages"])
        elif job.get("status") == "failed" or (now() - row["created"]).total_seconds() > 3600:
            settle(wallet, pending.reference, False)
    history = wallet.collection("ledger").order_by("created", direction="DESCENDING").limit(20)
    lots = active_lots(wallet.get().to_dict() or {}, now())
    return {**preview_catalog(), "live": live(), "translator": translator(),
            "balance": balance(lots),
            "grants": [{"label": lot["label"], "remaining": lot["remaining"],
                        "valid_until": (lot["expires"].astimezone(IST) - timedelta(days=1)).strftime("%d %b %Y")
                        if lot["expires"] else None} for lot in lots],
            "history": [doc.to_dict() for doc in history.stream()]}


class Purchase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: str


class Receipt(BaseModel):
    razorpay_order_id: str = Field(pattern=r"^order_[A-Za-z0-9]+$")
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]+$")
    razorpay_signature: str = Field(min_length=1, max_length=256)


@router.post("/order")
def order(body: Purchase, wallet=Depends(owner)):
    plan = next((p for p in preview_catalog()["plans"] if p["name"] == body.plan), None)
    if not plan:
        raise HTTPException(400, "Unknown pack")
    if not live() or not translator():
        raise HTTPException(503, "Enterprise checkout is unavailable.")
    amount = plan["amount_paise"]
    try:
        result = razorpay_client.order.create(data={
            "receipt": "ent_" + uuid.uuid4().hex, "amount": amount, "currency": "INR",
            "notes": {"service": "Enterprise", "pack": plan["name"]},
        }, timeout=15)
    except Exception:
        raise HTTPException(502, "Unable to start Razorpay checkout. Please retry.")
    if result.get("amount") != amount or result.get("currency") != "INR":
        raise HTTPException(502, "Order mismatch")
    oid = result["id"]
    wallet.collection("orders").document(oid).create({**plan, "created": now(), "paid": False})
    return {"order_id": oid, "amount": amount, "key_id": get_public_key()}


def credit(wallet, ref, payment):
    def apply(tx):
        row = ref.get(transaction=tx).to_dict()
        if not row:
            raise HTTPException(404, "Order not found")
        if (payment.get("order_id") != ref.id or payment.get("status") != "captured"
                or payment.get("currency") != "INR" or payment.get("amount") != row["amount_paise"]
                or payment.get("amount_refunded", 0) or not payment.get("id")):
            raise HTTPException(409, "Payment not confirmed. Check payment status before paying again.")
        if row["paid"]:
            return False
        result = post_entry(tx, wallet, ref.id, row["name"] + " pack", row["credits"])
        enqueue(tx, wallet, ref.id, "payment", dict(result, name=row["name"], amount=row["amount_paise"] // 100,
                payment_id=payment["id"], base=row["base"], bonus=row["bonus"], credits=row["credits"]))
        tx.update(ref, {"paid": True, "payment_id": payment["id"]})
        return True
    return atomic(apply)


@router.post("/verify")
def verify(body: Receipt, wallet=Depends(owner)):
    ref = wallet.collection("orders").document(body.razorpay_order_id)
    if not live() or not ref.get().exists:
        raise HTTPException(404, "Order not found")
    try:
        razorpay_client.utility.verify_payment_signature(body.model_dump())
    except Exception:
        raise HTTPException(400, "Payment signature could not be verified.")
    try:
        payment = razorpay_client.payment.fetch(body.razorpay_payment_id, timeout=15)
    except Exception:
        raise HTTPException(502, "Retry payment verification before paying again.")
    if payment.get("id") != body.razorpay_payment_id:
        raise HTTPException(409, "Payment mismatch")
    credit(wallet, ref, payment)
    return {"verified": True}


@router.post("/recover")
def recover(wallet=Depends(owner)):
    # A redirect or browser close can lose Checkout's client callback. Read
    # captured payments directly from Razorpay for this user's saved orders.
    if not live():
        raise HTTPException(503, "Payment lookup unavailable")
    count = 0
    for doc in wallet.collection("orders").where("paid", "==", False).stream():
        try:
            payments = razorpay_client.order.payments(doc.id, timeout=10)["items"]
        except Exception:
            raise HTTPException(502, "Razorpay lookup unavailable. Please retry.")
        for payment in payments:
            if payment.get("status") == "captured" and not payment.get("amount_refunded"):
                count += int(credit(wallet, doc.reference, payment))
                break
    return {"recovered": count}


def quote(data):
    from app.main import SCANNED_PAGE_CHARACTER_ESTIMATE
    try:
        with fitz.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass or not pdf.page_count or not pdf.is_pdf:
                raise ValueError()
            counts = [len(page.get_text().strip()) for page in pdf]
    except Exception:
        raise HTTPException(422, "Please upload a readable, unlocked PDF.")
    cost = sum(((n or SCANNED_PAGE_CHARACTER_ESTIMATE) + CHARS_PER_CREDIT - 1)
               // CHARS_PER_CREDIT for n in counts)
    return {"pages": len(counts), "cost": cost, "scans": counts.count(0)}


def reserve(wallet, ref, details):
    def apply(tx):
        previous = ref.get(transaction=tx).to_dict()
        if previous:
            if previous["state"] == "returned":
                raise HTTPException(409, "Credits returned. Select the file again to retry.")
            return previous["job"], False
        job = str(uuid.uuid4())
        result = post_entry(tx, wallet, job, f"Translation · {details['pages']} page(s)", -details["cost"])
        tx.create(ref, {"allocations": result["used"], "job": job, "state": "pending", "created": now(), **details})
        return job, True
    return atomic(apply)


def settle(wallet, ref, success):
    def apply(tx):
        row = ref.get(transaction=tx).to_dict()
        if row["state"] != "pending":
            return
        allocations = row.get("allocations") or [dict(key="legacy", label="Previous balance",
                                                       remaining=row["cost"], expires=None)]
        if success:
            lots = active_lots(wallet.get(transaction=tx).to_dict() or {}, now())
            free = sum(a["remaining"] for a in allocations if a["key"] == "signup")
            enqueue(tx, wallet, row["job"], "usage", dict(free=free, paid=row["cost"] - free,
                    pages=row["pages"], balance=balance(lots), created=now()))
        else:
            post_entry(tx, wallet, "return_" + row["job"], "Translation credits returned",
                       row["cost"], allocations)
        tx.update(ref, {"state": "done" if success else "returned"})
    atomic(apply)


async def run(wallet, ref, job, path, source, target, pages, mode):
    from app import main
    try:
        await main.translate_pdf_task(job, path, source, target, pages, True, mode)
    finally:
        result = main.get_job(job) or {}
        settle(wallet, ref, result.get("status") == "completed" and result.get("generated_page_count") == pages)
        await drain(wallet)


@router.post("/translate")
def translate(background_tasks: BackgroundTasks, file: UploadFile, source: str = Form(...),
              target: str = Form(...), mode: str = Form(...), consent: bool = Form(False),
              accepted: int = Form(0), request_id: uuid.UUID = Form(...), wallet=Depends(owner)):
    from app import main
    languages = {"english", "marathi", "gujarati", "hindi"}
    if (not consent or source == target or {source, target} - languages
            or mode not in {"formal", "general", "casual"}):
        raise HTTPException(400, "Confirm consent, translation style and two different languages.")
    data = file.file.read(main.MAX_FILE_SIZE_BYTES + 1)
    if not data.startswith(b"%PDF-") or len(data) > main.MAX_FILE_SIZE_BYTES:
        raise HTTPException(400, "Upload a valid PDF within the file size limit.")
    details = quote(data)
    if accepted != details["cost"]:
        return details
    if not translator():
        raise HTTPException(503, "Translation unavailable. No credits used.")
    ref = wallet.collection("translations").document(str(request_id))
    job, new = reserve(wallet, ref, details)
    if new:
        try:
            path = str(Path(main.UPLOADS_DIR) / (job + ".pdf"))
            Path(path).write_bytes(data)
            uri = main._persist_artifact(path, f"jobs/{job}/original.pdf")
            main.create_job(job, file.filename, "translation")
            main.set_job_metadata(job, input_path=path, input_storage_uri=uri,
                                  page_count=details["pages"], translation_style=mode,
                                  source_language=source, target_language=target,
                                  privacy_consent=True, privacy_consent_at=now().isoformat(),
                                  privacy_policy_version="2026-01", enterprise_credits=accepted)
            background_tasks.add_task(run, wallet, ref, job, path, source, target, details["pages"], mode)
        except Exception:
            settle(wallet, ref, False)
            raise
    return {**details, "job_id": job}


def captured_order(event):
    """Only reconcile a signed event against an existing founder order."""
    from app.main import _firebase_services, _enterprise_owner
    from app.enterprise_events import ENTERPRISE_OWNER
    import re

    if event.get("event") not in {"payment.captured", "order.paid"} or not live():
        return None
    payment = event.get("payload", {}).get("payment", {}).get("entity", {})
    oid = payment.get("order_id") or ""
    if not re.fullmatch(r"order_[A-Za-z0-9]+", oid):
        return None
    auth, db = _firebase_services()
    try:
        user = auth.get_user_by_email(ENTERPRISE_OWNER)
    except auth.UserNotFoundError:
        return None
    if user.disabled or not _enterprise_owner({"email": user.email, "email_verified": user.email_verified}):
        return None
    wallet = db.collection("enterprise_wallets").document(user.uid)
    ref = wallet.collection("orders").document(oid)
    order_row = ref.get().to_dict()
    if not order_row:
        return None
    if order_row["paid"]:
        return wallet
    # Confirm current capture/refund state with the live merchant account.
    current = razorpay_client.payment.fetch(payment["id"], timeout=10)
    if current.get("id") != payment["id"]:
        raise HTTPException(409, "Payment mismatch")
    credit(wallet, ref, current)
    return wallet

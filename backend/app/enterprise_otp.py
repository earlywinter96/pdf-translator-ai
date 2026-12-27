"""Optional Enterprise email sign-in. No development credentials or simulated codes."""
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage

from fastapi import HTTPException
from pydantic import BaseModel, Field


class Address(BaseModel):
    email: str = Field(max_length=254)


class Verification(Address):
    code: str = Field(pattern=r"^[0-9]{6}$")


def enabled():
    return (os.getenv("ENTERPRISE_OTP_ENABLED") == "true"
            and len(os.getenv("ENTERPRISE_OTP_SECRET", "")) >= 32
            and all(os.getenv("ENTERPRISE_SMTP_" + k) for k in ("HOST", "USER", "PASSWORD", "FROM")))


def normalize(value):
    email = value.strip().lower()
    if not re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", email):
        raise HTTPException(400, "Enter a valid email address.")
    return email


def digest(value):
    return hmac.new(os.environ["ENTERPRISE_OTP_SECRET"].encode(), value.encode(), hashlib.sha256).hexdigest()


def deliver(email, code):
    msg = EmailMessage()
    msg["Subject"] = "Your LipiTranslate.in sign-in code"
    msg["From"] = os.environ["ENTERPRISE_SMTP_FROM"]
    msg["To"] = email
    msg.set_content(f"Your Enterprise sign-in code is {code}. It expires in five minutes. Do not share it.")
    with smtplib.SMTP(os.environ["ENTERPRISE_SMTP_HOST"], int(os.getenv("ENTERPRISE_SMTP_PORT", "587")), timeout=10) as client:
        client.starttls(context=ssl.create_default_context())
        client.login(os.environ["ENTERPRISE_SMTP_USER"], os.environ["ENTERPRISE_SMTP_PASSWORD"])
        client.send_message(msg)


def issue(db, email):
    from google.cloud import firestore
    code = f"{secrets.randbelow(1000000):06d}"
    collection = db.collection("enterprise_signin")
    reference = collection.document(digest(email))
    throttle = collection.document("send_limit")

    @firestore.transactional
    def reserve(tx):
        now = int(time.time())
        previous = reference.get(transaction=tx).to_dict() or {}
        traffic = throttle.get(transaction=tx).to_dict() or {}
        minute = now // 60
        count = traffic.get("count", 0) if traffic.get("minute") == minute else 0
        if now - previous.get("sent", 0) < 60 or count >= 20:
            raise HTTPException(429, "Wait a minute before requesting another code.")
        tx.set(throttle, {"minute": minute, "count": count + 1})
        tx.set(reference, {"sent": now, "attempts": 0, "proof": digest(email + ":" + code)})

    reserve(db.transaction())
    try:
        deliver(email, code)
    except Exception:
        raise HTTPException(503, "Email delivery is unavailable. Please try Google sign-in.")
    return {"sent": True}


def valid(record, proof, now):
    return (0 <= now - record.get("sent", 0) < 300 and record.get("attempts", 0) < 5
            and hmac.compare_digest(record.get("proof", ""), proof))


def verify(db, auth, email, code):
    from google.cloud import firestore
    reference = db.collection("enterprise_signin").document(digest(email))

    @firestore.transactional
    def consume(tx):
        record = reference.get(transaction=tx).to_dict()
        if not record:
            return False
        accepted = valid(record, digest(email + ":" + code), time.time())
        if accepted or record["attempts"] >= 4:
            tx.delete(reference)
        else:
            tx.update(reference, {"attempts": record["attempts"] + 1})
        return accepted

    if not consume(db.transaction()):
        raise HTTPException(400, "Invalid or expired code. Check your email or request another code.")
    try:
        try:
            user = auth.get_user_by_email(email)
        except auth.UserNotFoundError:
            user = auth.create_user(email=email, email_verified=True)
        if user.disabled or not user.email_verified:
            raise HTTPException(403, "Please use your existing sign-in method.")
        return {"token": auth.create_custom_token(user.uid).decode("ascii")}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Email sign-in is unavailable. Please try Google sign-in.")

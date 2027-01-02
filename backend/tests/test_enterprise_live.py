import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

import fitz
from fastapi import HTTPException, Response
from pydantic import ValidationError
from app.payment import enterprise_live as api


class Store:
    def __init__(self):
        self.rows = {}

    def get(self, transaction=None):
        return SimpleNamespace(to_dict=lambda: self.rows.get(self), exists=self in self.rows)

    def collection(self, name):
        return SimpleNamespace(document=lambda key: (name, key))

    def create(self, ref, values):
        assert ref not in self.rows
        self.rows[ref] = values

    def set(self, ref, values, merge):
        self.rows[ref] = values

    def update(self, ref, values):
        self.rows[ref].update(values)


class EnterpriseLive(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.wallet = Store()
        self.ref = Mock(id="order_123")
        self.ref.get.side_effect = lambda transaction=None: SimpleNamespace(
            to_dict=lambda: self.wallet.rows.get(self.ref))
        self.wallet.rows[self.ref] = dict(api.preview_catalog()["plans"][0], paid=False)
        self.payment = dict(id="pay_123", order_id="order_123", status="captured", amount=29900, currency="INR")
        self.enterContext(patch.object(api, "atomic", lambda f: f(self.wallet)))

    async def test_owner_required(self):
        for email in ("user@example.com", "lipitranslate.general@gmail.com"):
            with patch("app.main._require_firebase_user", return_value=dict(uid="user", email=email, email_verified=True)):
                with self.assertRaises(HTTPException) as denied:
                    await api.owner(Response(), "Bearer token")
                self.assertEqual(denied.exception.status_code, 403)

    def test_server_price_and_no_simulation(self):
        for extra in ({"amount": 1}, {"simulated": True}):
            with self.assertRaises(ValidationError):
                api.Purchase(plan="Starter", **extra)
        with patch.object(api, "live", return_value=True), patch.object(api, "translator", return_value=True), patch.object(api, "razorpay_client") as client:
            for plan in api.preview_catalog()["plans"]:
                client.order.create.return_value = dict(id="order_123", currency="INR", amount=plan["amount_paise"])
                result = api.order(api.Purchase(plan=plan["name"]), Mock())
                self.assertEqual(client.order.create.call_args.kwargs["data"]["amount"], plan["amount_paise"])
                self.assertEqual(result["amount"], plan["amount_paise"])

    def test_signature_required(self):
        with patch.object(api, "live", return_value=True), patch.object(api, "razorpay_client") as client:
            client.utility.verify_payment_signature.side_effect = ValueError()
            with self.assertRaises(HTTPException):
                api.verify(api.Receipt(razorpay_order_id="order_123", razorpay_payment_id="pay_123",
                                       razorpay_signature="invalid"), Mock())
            client.payment.fetch.assert_not_called()

    def test_reject_mismatch(self):
        for change in (dict(status="authorized"), dict(amount=1), dict(currency="USD"),
                       dict(order_id="order_other"), dict(amount_refunded=1)):
            with self.assertRaises(HTTPException):
                api.credit(self.wallet, self.ref, self.payment | change)
        self.assertNotIn(self.wallet, self.wallet.rows)

    def test_credit_spend_and_return_once(self):
        for _ in range(2):
            api.credit(self.wallet, self.ref, self.payment)
        self.assertEqual(self.wallet.rows[self.wallet]["balance"], 50)
        ref = Mock()
        ref.get.side_effect = lambda transaction: SimpleNamespace(to_dict=lambda: self.wallet.rows.get(ref))
        with self.assertRaises(HTTPException):
            api.reserve(self.wallet, ref, dict(cost=51, pages=51))
        for _ in range(2):
            api.reserve(self.wallet, ref, dict(cost=3, pages=2))
        self.assertEqual(self.wallet.rows[self.wallet]["balance"], 47)
        for _ in range(2):
            api.settle(self.wallet, ref, False)
        self.assertEqual(self.wallet.rows[self.wallet]["balance"], 50)

    def test_pdf_quote(self):
        with fitz.open() as pdf:
            pdf.new_page().insert_text((30, 50), "Sample")
            pdf.new_page()
            self.assertEqual(api.quote(pdf.tobytes()), dict(pages=2, cost=3, scans=1))

    def test_founder_lifecycle(self):
        from app.enterprise_email import credit_message, WORKSPACE
        from app.enterprise_events import alert, ENTERPRISE_OWNER
        for _ in range(2):
            api.activate(self.wallet)
        self.assertEqual(self.wallet.rows[self.wallet]["balance"], 3)
        for _ in range(2):
            api.credit(self.wallet, self.ref, self.payment)
        for key, expected in [("signup", ["3 free credits", "30 days"]),
                              ("order_123", ["₹299", "53 credits", "40 paid", "10 bonus", "pay_123", "12 months"])]:
            event = self.wallet.rows["notifications", key + "_email"]
            msg = credit_message("test@example.org", ENTERPRISE_OWNER, event["kind"], event["data"])
            for part in msg.iter_parts():
                for text in expected + [WORKSPACE]:
                    self.assertIn(text, part.get_content())
            self.assertEqual(msg["To"], ENTERPRISE_OWNER)
        ref = Mock()
        ref.get.side_effect = lambda transaction: SimpleNamespace(to_dict=lambda: self.wallet.rows.get(ref))
        job, _ = api.reserve(self.wallet, ref, dict(cost=4, pages=2))
        for _ in range(2):
            api.settle(self.wallet, ref, True)
            api.activate(self.wallet)
        usage = self.wallet.rows["notifications", job + "_telegram"]
        fields = alert("usage", usage["data"])[1]
        self.assertEqual((fields["Free credits used"], fields["Pack credits used"], fields["Balance"]), (3, 1, 49))
        self.assertEqual(self.wallet.rows[self.wallet]["balance"], 49)

    def test_expiry_and_failed_job(self):
        api.activate(self.wallet)
        api.credit(self.wallet, self.ref, self.payment)
        free, pack = self.wallet.rows[self.wallet]["lots"]
        ref = Mock()
        ref.get.side_effect = lambda transaction: SimpleNamespace(to_dict=lambda: self.wallet.rows.get(ref))
        job, _ = api.reserve(self.wallet, ref, dict(cost=5, pages=3))
        with patch.object(api, "now", return_value=free["expires"]):
            api.settle(self.wallet, ref, False)
            api.activate(self.wallet)
            self.assertEqual(self.wallet.rows[self.wallet]["balance"], 50)
            self.assertNotIn(("notifications", job + "_telegram"), self.wallet.rows)
        with patch.object(api, "now", return_value=pack["expires"]):
            api.activate(self.wallet)
            self.assertEqual(self.wallet.rows[self.wallet]["balance"], 0)

    def test_webhook_and_checkout_share_grant(self):
        from app.enterprise_events import ENTERPRISE_OWNER
        auth, db = Mock(), Mock()
        auth.get_user_by_email.return_value = SimpleNamespace(email=ENTERPRISE_OWNER, uid="uid",
                                                             email_verified=True, disabled=False)
        wallet = db.collection.return_value.document.return_value
        wallet.get.side_effect = self.wallet.get
        wallet.collection.side_effect = lambda name: SimpleNamespace(document=lambda key:
            self.ref if name == "orders" else (name, key))
        event = {"event": "payment.captured", "payload": {"payment": {"entity": self.payment}}}
        with patch("app.main._firebase_services", return_value=(auth, db)), patch.object(api, "live", return_value=True), patch.object(api, "razorpay_client") as client:
            client.payment.fetch.return_value = self.payment
            self.assertIs(api.captured_order(event), wallet)
            self.assertFalse(api.credit(wallet, self.ref, self.payment))
            self.assertIs(api.captured_order(event), wallet)
            self.assertEqual(self.wallet.rows[wallet]["balance"], 50)

    async def test_notifications_retry_separately(self):
        from app import enterprise_events as events
        api.activate(self.wallet)
        for channel in ["telegram", "email"]:
            ref = Mock()
            self.wallet.rows[ref] = self.wallet.rows["notifications", "signup_" + channel]
            ref.get.side_effect = lambda transaction: SimpleNamespace(to_dict=lambda: self.wallet.rows[ref])
            ref.update.side_effect = lambda data: self.wallet.update(ref, data)
            with patch.object(events, "notify_telegram", return_value=True) as bot, patch.object(events, "send_message") as mail, patch.dict("os.environ", ENTERPRISE_SMTP_FROM="test@example.org"):
                await events.deliver(ref)
                await events.deliver(ref)
                self.assertEqual((bot.call_count, mail.call_count), (1, 0) if channel == "telegram" else (0, 1))
                self.assertFalse(self.wallet.rows[ref]["pending"])

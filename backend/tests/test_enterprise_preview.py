import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.main import enterprise_plans
from app.payment.payment_config import estimate_margin_paise


class EnterprisePreviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_sign_in_required(self):
        with self.assertRaises(HTTPException) as error:
            await enterprise_plans(None)
        self.assertEqual(error.exception.status_code, 401)

    async def test_other_accounts_and_unverified_owner_denied(self):
        for email, verified in [
            ("user@example.com", True),
            ("lipitranslate.general@gmail.com", True),
            ("founder@lipitranslate.in", False),
        ]:
            with patch("app.main._require_firebase_user", return_value={"email": email, "email_verified": verified}):
                with self.assertRaises(HTTPException) as error:
                    await enterprise_plans("Bearer test")
                self.assertEqual(error.exception.status_code, 403)

    async def test_verified_owner_catalog(self):
        claims = {"email": "Founder@LipiTranslate.in", "email_verified": True}
        with patch("app.main._require_firebase_user", return_value=claims):
            response = await enterprise_plans("Bearer test")
        self.assertIn("no-store", response.headers["cache-control"])
        data = json.loads(response.body)
        plans = data["plans"]
        self.assertEqual([(p["amount_paise"], p["credits"]) for p in plans],
                         [(29900, 50), (59900, 110), (99900, 200), (159900, 350)])
        for plan in plans:
            credits = plan["credits"]
            self.assertEqual(plan["base"] + plan["bonus"], credits)
            remaining = estimate_margin_paise(plan["amount_paise"], credits * data["characters_per_credit"],
                                              credits, "scan_estimate")
            self.assertGreater(remaining, 0)


class EnterpriseEmailTests(unittest.TestCase):
    def test_otp_disabled_by_default(self):
        from app import main
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(main.enterprise_auth_options()["email_otp"])
            with self.assertRaises(HTTPException):
                main._otp_services()

    def test_attempts_expiry_and_incorrect_code(self):
        from app.enterprise_otp import valid
        record = {"sent": 100, "attempts": 0, "proof": "sample"}
        self.assertTrue(valid(record, "sample", 399))
        self.assertFalse(valid(record, "wrong", 101))
        self.assertFalse(valid(record, "sample", 400))
        self.assertFalse(valid(dict(record, attempts=5), "sample", 110))

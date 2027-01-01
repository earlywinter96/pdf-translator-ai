import os
import unittest
from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from app.enterprise_email import LOGO, SUPPORT
from app.enterprise_otp import deliver


class EnterpriseEmailTest(unittest.TestCase):
    @patch.dict(os.environ, {
        "ENTERPRISE_SMTP_HOST": "smtp.example.org",
        "ENTERPRISE_SMTP_USER": "sender@example.org",
        "ENTERPRISE_SMTP_PASSWORD": "unused",
        "ENTERPRISE_SMTP_FROM": "Original Name <sender@example.org>",
    })
    @patch("app.enterprise_otp.smtplib.SMTP")
    def test_branded_delivery(self, smtp):
        deliver("reader@example.org", "004201")
        client = smtp.return_value.__enter__.return_value
        client.starttls.assert_called_once()
        client.send_message.assert_called_once()
        message = client.send_message.call_args.args[0]
        parsed = BytesParser(policy=policy.default).parsebytes(message.as_bytes())
        self.assertEqual(parsed["From"].addresses[0].display_name, "LipiTranslate.in")
        self.assertEqual(parsed["From"].addresses[0].addr_spec, "sender@example.org")
        self.assertEqual(str(parsed["To"]), "reader@example.org")
        self.assertEqual(str(parsed["Reply-To"]), SUPPORT)
        self.assertNotIn("004201", parsed["Subject"])
        self.assertEqual(parsed.get_content_type(), "multipart/alternative")
        for kind in ("plain", "html"):
            body = parsed.get_body((kind,)).get_content()
            self.assertEqual(body.count("004201"), 1)
            self.assertIn("5 minutes", body)
            self.assertIn(SUPPORT, body)
        self.assertIn(LOGO, body)

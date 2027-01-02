"""LipiTranslate Enterprise sign-in email, with matching plain text and HTML."""
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from html import escape

BRAND = "LipiTranslate.in"
SUPPORT = "support@lipitranslate.in"
LOGO = "https://www.lipitranslate.in/lipitranslate-logo.png"
CODE_MINUTES = 5


def sign_in_message(sender: str, recipient: str, code: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = "Your LipiTranslate.in Enterprise sign-in code"
    msg["From"] = formataddr((BRAND, parseaddr(sender)[1]))
    msg["To"] = recipient
    msg["Reply-To"] = SUPPORT
    msg["Auto-Submitted"] = "auto-generated"
    msg.set_content(f"""LipiTranslate.in Enterprise

Your sign-in code is {code}

Enter this code on the Enterprise sign-in page within {CODE_MINUTES} minutes.
Keep it private. Our team will never ask you for this code.

If you didn't request this code, you can ignore this email.

Need help? {SUPPORT}
""")
    msg.add_alternative(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Your Enterprise sign-in code</title>
</head>
<body style="margin:0;padding:0;background:#fcfaf4;font-family:Arial,Helvetica,sans-serif">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all">Use your six-digit code to sign in to LipiTranslate.in Enterprise. It expires in {CODE_MINUTES} minutes.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#fcfaf4">
<tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border:1px solid #dedfd8;border-radius:16px;box-shadow:0 8px 24px #0f172a08">
<tr><td bgcolor="#ffffff" style="border-radius:15px 15px 0 0;padding:20px 6%;border-bottom:1px solid #dedfd8">
<table role="presentation" cellspacing="0" cellpadding="0"><tr>
<td width="56"><img src="{LOGO}" alt="" width="46" height="46" style="display:block;border:0"></td>
<td style="font:bold 24px Arial,sans-serif;color:#102137">Lipi<span style="color:#007970">Translate.in</span></td>
</tr></table>
</td></tr>
<tr><td style="padding:32px 6% 26px;color:#39485a;font:16px/24px Arial,sans-serif">
<p style="margin:0 0 8px;color:#007970;font:bold 12px/18px Arial,sans-serif;letter-spacing:1.6px">ENTERPRISE ACCESS</p>
<h1 style="margin:0 0 12px;color:#102137;font:bold 26px/32px Arial,sans-serif">Your sign-in code</h1>
<p style="margin:0 0 22px">Enter this code to sign in to LipiTranslate.in Enterprise.</p>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0">
<tr><td align="center" bgcolor="#e2f5ef" style="border:1px solid #75b5ac;border-radius:12px;padding:20px 0">
<div dir="ltr" style="color:#102137;font:bold 34px/42px 'Courier New',monospace;letter-spacing:6px;padding-left:6px;white-space:nowrap">{escape(code)}</div>
<div style="margin-top:5px;color:#00685f;font:14px/20px Arial,sans-serif">Expires in {CODE_MINUTES} minutes</div>
</td></tr></table>
<p style="margin:22px 0 8px;font:14px/21px Arial,sans-serif"><strong>Keep this code private.</strong> Our team will never ask you for it.</p>
<p style="margin:0;color:#475569;font:14px/21px Arial,sans-serif">If you didn’t request this code, you can ignore this email.</p>
</td></tr>
<tr><td style="padding:18px 6%;border-top:1px solid #dedfd8;color:#475569;font:14px/21px Arial,sans-serif">Need help? <a href="mailto:{SUPPORT}" style="color:#007970;text-decoration:underline">{SUPPORT}</a></td></tr>
</table>
</td></tr></table>
</body></html>""", subtype="html")
    return msg

"""LipiTranslate Enterprise emails, with matching plain text and HTML."""
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from html import escape

BRAND = "LipiTranslate.in"
SUPPORT = "support@lipitranslate.in"
LOGO = "https://www.lipitranslate.in/lipitranslate-logo.png"
CODE_MINUTES = 5


def message(sender, recipient, subject):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((BRAND, parseaddr(sender)[1]))
    msg["To"] = recipient
    msg["Reply-To"] = SUPPORT
    msg["Auto-Submitted"] = "auto-generated"
    return msg


def branded(subject, preview, content):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(subject)}</title>
</head>
<body style="margin:0;padding:0;background:#fcfaf4;font-family:Arial,Helvetica,sans-serif">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all">{escape(preview)}</div>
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
<p style="margin:0 0 8px;color:#007970;font:bold 12px/18px Arial,sans-serif;letter-spacing:1.6px">{content}</td></tr>
<tr><td style="padding:18px 6%;border-top:1px solid #dedfd8;color:#475569;font:14px/21px Arial,sans-serif">Need help? <a href="mailto:{SUPPORT}" style="color:#007970;text-decoration:underline">{SUPPORT}</a></td></tr>
</table>
</td></tr></table>
</body></html>"""


def sign_in_message(sender: str, recipient: str, code: str) -> EmailMessage:
    msg = message(sender, recipient, "Your LipiTranslate.in Enterprise sign-in code")
    msg.set_content(f"""LipiTranslate.in Enterprise

Your sign-in code is {code}

Enter this code on the Enterprise sign-in page within {CODE_MINUTES} minutes.
Keep it private. Our team will never ask you for this code.

If you didn't request this code, you can ignore this email.

Need help? {SUPPORT}
""")
    msg.add_alternative(branded("Your Enterprise sign-in code",
        f"Use your six-digit code to sign in to LipiTranslate.in Enterprise. It expires in {CODE_MINUTES} minutes.",
        f"""ENTERPRISE ACCESS</p>
<h1 style="margin:0 0 12px;color:#102137;font:bold 26px/32px Arial,sans-serif">Your sign-in code</h1>
<p style="margin:0 0 22px">Enter this code to sign in to LipiTranslate.in Enterprise.</p>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0">
<tr><td align="center" bgcolor="#e2f5ef" style="border:1px solid #75b5ac;border-radius:12px;padding:20px 0">
<div dir="ltr" style="color:#102137;font:bold 34px/42px 'Courier New',monospace;letter-spacing:6px;padding-left:6px;white-space:nowrap">{escape(code)}</div>
<div style="margin-top:5px;color:#00685f;font:14px/20px Arial,sans-serif">Expires in {CODE_MINUTES} minutes</div>
</td></tr></table>
<p style="margin:22px 0 8px;font:14px/21px Arial,sans-serif"><strong>Keep this code private.</strong> Our team will never ask you for it.</p>
<p style="margin:0;color:#475569;font:14px/21px Arial,sans-serif">If you didn’t request this code, you can ignore this email.</p>
"""), subtype="html")
    return msg


WORKSPACE = "https://www.lipitranslate.in/enterprise/workspace"


def credit_message(sender, recipient, kind, data):
    from datetime import timedelta
    from .enterprise_events import IST
    from .payment.enterprise import CHARS_PER_CREDIT

    total = data["balance"]
    receipt = details = ""
    if kind == "payment":
        label = "PAYMENT CONFIRMED"
        title = f"{data['credits']} credits added"
        intro = (f"Congratulations! Your {data['name']} payment of ₹{data['amount']:,} was successful. "
                 f"We’ve added {data['base']} paid credits and {data['bonus']} bonus credits to your workspace.")
        date = data["created"].astimezone(IST).strftime("%d %b %Y")
        details = f"Confirmed on {date} via Razorpay · One-time payment. Payment ID {data['payment_id']}"
        receipt = f'<p style="font:13px/20px Arial;color:#475569;margin:20px 0 0;border-top:1px solid #dedfd8;padding-top:14px">{escape(details)}</p>'
    else:
        label = "WELCOME TO ENTERPRISE"
        title = "Your 3 free credits are ready"
        intro = "Welcome to LipiTranslate.in Enterprise! Use your free credits to try your first PDF translation. No payment is required."
    breakdown = ""
    lines = []
    for lot in reversed(data["lots"]):
        validity = "No expiry"
        if lot["expires"]:
            start = lot["start"].astimezone(IST).strftime("%d %b %Y")
            end = (lot["expires"].astimezone(IST) - timedelta(days=1)).strftime("%d %b %Y")
            period = "30 days" if lot["key"] == "signup" else "12 months"
            validity = f"{start} – {end} IST · {period}"
        units = str(lot["remaining"]) + (" credit" if lot["remaining"] == 1 else " credits")
        lines.append(f"{lot['label']} · {units} · {validity}")
        breakdown += (f'<tr><td style="padding:12px 0 4px"><b>{escape(lot["label"])}</b><br>{validity}</td>'
                      f'<td align="right"><b>{units}</b></td></tr>')
    msg = message(sender, recipient, f"LipiTranslate.in Enterprise · {title}")
    usage = f"Each page uses one credit per {CHARS_PER_CREDIT:,} characters, rounded up. Scanned pages without readable text use two credits each."
    msg.set_content("\n".join([title, intro, f"Available balance · {total} credits", *lines, details,
        "Open your workspace, upload a PDF and choose languages and style.",
        "Select Check credit cost, then confirm to translate and download.", usage, WORKSPACE, SUPPORT]))
    intro = escape(intro)
    content = f'''{label}</p>
<h1 style="margin:0 0 12px;color:#102137;font:bold 26px/32px Arial,sans-serif">{title}</h1>
<p style="margin:0 0 18px">{intro}</p>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0">
<tr><td bgcolor="#e2f5ef" style="border:1px solid #91cbbc;border-radius:12px;padding:16px 18px">
<div style="font:14px/20px Arial;color:#00685f">Available balance</div>
<div style="font:bold 30px/38px Arial;color:#102137">{total} credits</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:10px;border-top:1px solid #b7dad0;color:#254840;font:14px/21px Arial">{breakdown}</table>
</td></tr></table>
<p style="margin:22px 0 8px;color:#102137;font:bold 17px Arial">How to use your credits</p>
<ol style="padding-left:20px;margin:0 0 12px;font:15px/23px Arial">
<li>Open your workspace and upload a PDF.</li>
<li>Choose your languages and translation style.</li>
<li>Select <b>Check credit cost</b>, then confirm to translate and download your PDF.</li></ol>
<p style="font:14px/21px Arial;color:#475569;margin:0 0 18px">{usage}</p>
<a href="{WORKSPACE}" style="display:block;text-align:center;background:#007970;color:white;text-decoration:none;font:bold 16px/22px Arial;padding:14px 8px;border-radius:9px">Open my workspace →</a>{receipt}
'''
    msg.add_alternative(branded(msg['Subject'], intro, content), subtype='html')
    return msg

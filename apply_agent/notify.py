"""Email by SMTP. Either Gmail (GMAIL_ADDRESS + GMAIL_APP_PASSWORD) or any SMTP server such as
Brevo, with Midan's variable names (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM). Settings in .env."""
from __future__ import annotations

import os
import mimetypes
import smtplib
from pathlib import Path
from email.message import EmailMessage


def send(subject: str, html: str | None = None, to: str | None = None, text: str | None = None,
         attachments: tuple = ()) -> bool:
    e = os.environ.get
    if e("SMTP_USER") and e("SMTP_PASSWORD"):
        host, port, user, pw = e("SMTP_HOST", "smtp-relay.brevo.com"), int(e("SMTP_PORT", "587")), e("SMTP_USER"), e("SMTP_PASSWORD")
        sender = e("SMTP_FROM", user)
    elif e("GMAIL_ADDRESS") and e("GMAIL_APP_PASSWORD"):
        host, port, user, pw = "smtp.gmail.com", 465, e("GMAIL_ADDRESS"), e("GMAIL_APP_PASSWORD").replace(" ", "")
        sender = user
    else:
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to or e("NOTIFY_TO") or e("GMAIL_ADDRESS") or sender
    msg.set_content(text or "This email needs an HTML viewer.")
    if html:
        msg.add_alternative(html, subtype="html")
    for f in map(Path, attachments):
        kind, _ = mimetypes.guess_type(f.name)
        main, sub = (kind or "application/octet-stream").split("/")
        msg.add_attachment(f.read_bytes(), maintype=main, subtype=sub, filename=f.name)
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=120) as s:
            s.login(user, pw); s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=120) as s:
            s.starttls(); s.login(user, pw); s.send_message(msg)
    return True

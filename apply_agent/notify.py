"""Email through Gmail SMTP with an app password (GMAIL_ADDRESS, GMAIL_APP_PASSWORD in .env)."""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage


def send(subject: str, html: str, to: str | None = None) -> bool:
    user, pw = os.environ.get("GMAIL_ADDRESS"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to or user
    msg.set_content("This email needs an HTML viewer.")
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, pw.replace(" ", ""))
        s.send_message(msg)
    return True

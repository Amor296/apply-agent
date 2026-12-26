"""T14: watch the inbox for replies to outreach we sent.

Reads Gmail by IMAP with the same app password (read-only, nothing is changed in the mailbox).
Only messages FROM an address we wrote to (out/*/*/status.json "sent_to"), or bounces that name
one of those addresses, are reported. Each message is reported once (out/replies-seen.json)."""
from __future__ import annotations

import email
import imaplib
import json
import os
from email.header import decode_header, make_header
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"


def sent_to() -> dict[str, str]:
    """address -> folder name, from every status.json that records a sent email."""
    out = {}
    for f in OUT.glob("*/*/status.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        if s.get("ok") and s.get("sent_to"):
            out[s["sent_to"].lower()] = f.parent.name
    return out


def _h(v) -> str:
    return str(make_header(decode_header(v or "")))


def _text(m) -> str:
    for part in m.walk() if m.is_multipart() else [m]:
        if part.get_content_type() == "text/plain":
            return (part.get_payload(decode=True) or b"").decode(part.get_content_charset() or "utf-8", "replace")
    return ""


def check() -> list[dict]:
    targets = sent_to()
    if not targets:
        return []
    user, pw = os.environ.get("GMAIL_ADDRESS"), (os.environ.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    if not (user and pw):
        return []
    seen_f = OUT / "replies-seen.json"
    seen = set(json.loads(seen_f.read_text())) if seen_f.exists() else set()
    found = []
    with imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=60) as im:
        im.login(user, pw)
        im.select("INBOX", readonly=True)
        queries = [f'(FROM "{a}")' for a in targets] + ['(FROM "mailer-daemon")']
        ids = set()
        for q in queries:
            typ, data = im.search(None, q)
            ids |= set(data[0].split()) if typ == "OK" and data[0] else set()
        for i in sorted(ids):
            typ, data = im.fetch(i, "(BODY.PEEK[])")
            m = email.message_from_bytes(data[0][1])
            mid = m.get("Message-ID") or i.decode()
            if mid in seen:
                continue
            frm, body = _h(m.get("From")).lower(), _text(m)
            hit = next((a for a in targets if a in frm), None)
            bounce = None if hit else next((a for a in targets if a in body.lower()), None)
            if hit or bounce:
                found.append({"who": targets[hit or bounce], "address": hit or bounce, "bounce": bool(bounce),
                              "subject": _h(m.get("Subject")), "date": m.get("Date"), "snippet": " ".join(body.split())[:300]})
            seen.add(mid)
    seen_f.write_text(json.dumps(sorted(seen)))
    return found

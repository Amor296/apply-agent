"""T5: read a CV file back as an ATS does (plain text) and check what survived."""
from __future__ import annotations

import re
from pathlib import Path

from .matcher import _aliases
from .render import PDF_CONTACT, SECTIONS, blocks
from .skills import groups


def extract(path: str | Path) -> str:
    path = Path(path)
    if path.suffix == ".docx":
        from docx import Document
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("–", "-")).strip().lower()


def check(path: str | Path, cv: dict, posting: dict | None = None) -> dict:
    path = Path(path)
    text = extract(path)
    flat = _flat(text)
    want = [s for s in SECTIONS if any(k == "heading" and t == s for k, t in blocks(cv))]
    lines_l = [l.strip().lower() for l in text.splitlines()]
    pos = [next((i for i, l in enumerate(lines_l) if l == s.lower()), -1) for s in want]
    sections_ok = sum(p >= 0 for p in pos)
    in_order = all(a < b for a, b in zip([p for p in pos if p >= 0], [p for p in pos if p >= 0][1:]))
    fields = PDF_CONTACT if path.suffix == ".pdf" else ("email", "phone", "city", "linkedin", "github", "website")
    lines = [t for k, t in blocks(cv, fields) if k != "heading"]
    content_ok = sum(_flat(t) in flat for t in lines)
    c = cv.get("contact", {})
    report = {
        "sections": f"{sections_ok}/{len(want)}", "sections_in_order": in_order,
        "content": f"{content_ok}/{len(lines)}",
        "email": bool(c.get("email")) and c["email"].lower() in flat,
        "phone": bool(c.get("phone")) and re.sub(r"\D", "", c["phone"]) in re.sub(r"\D", "", text),
        "lost_lines": [t[:70] for t in lines if _flat(t) not in flat][:5],
    }
    if posting:
        report.update(keywords(text, posting))
    return report


def keywords(text: str, posting: dict) -> dict:
    """Coverage of the posting's required items, and how early they appear (a recruiter reads the top first)."""
    low = text.replace("-", " ").lower()
    req = groups(posting.get("required", []))
    first = []
    for g in req:   # same alias rule as the matcher, but keep the position of the first mention
        hits = [m.start() for o in g for a in _aliases(o) if len(a) >= 2
                for m in [re.search(rf"(?<![a-z0-9+#]){re.escape(a.replace('-', ' '))}(?![a-z0-9+#])", low)] if m]
        first.append(min(hits) if hits else None)
    found = [p for p in first if p is not None]
    third = len(low) / 3
    return {"coverage": len(found) / len(req) if req else 1.0,
            "top_third": sum(p < third for p in found) / len(req) if req else 1.0}

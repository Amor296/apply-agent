"""T6: write a CV (writer output) as ATS-safe DOCX and PDF: one column, standard headings, no tables, images or text boxes."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

SECTIONS = ["Summary", "Skills", "Experience", "Projects", "Education", "Languages"]


def _date(d: str) -> str:
    if d in ("present", "Present"):
        return "Present"
    try:
        return datetime.strptime(d, "%Y-%m").strftime("%b %Y")
    except (ValueError, TypeError):
        return ""


def _span(it: dict) -> str:
    a, b = _date(it.get("start", "")), _date(it.get("end", ""))
    return f"{a} - {b}" if a and b else a or b


PDF_CONTACT = ("email", "phone", "city", "github", "website", "orcid")   # the PDF shows exactly these, in this order (Amr's choice)


def blocks(cv: dict, contact_fields=("email", "phone", "city", "linkedin", "github", "website", "orcid")) -> list[tuple[str, str]]:
    """The CV as (kind, text) lines, shared by both formats so DOCX and PDF say the same thing.
    kinds: name, headline, contact, heading, title, meta, bullet, text."""
    c = cv.get("contact", {})
    contact = [c.get(k, "") for k in contact_fields]
    out = [("name", cv.get("name", "")), ("headline", cv.get("headline", "")),
           ("contact", " | ".join(x for x in contact if x and x != "TODO"))]
    if cv.get("summary"):
        out += [("heading", "Summary"), ("text", cv["summary"])]
    if cv.get("skills"):
        out += [("heading", "Skills"), ("text", ", ".join(cv["skills"]))]
    if cv.get("experience"):
        out.append(("heading", "Experience"))
        for e in cv["experience"]:
            out += [("title", f"{e['role']}, {e['org']}"), ("meta", _span(e))] + [("bullet", b) for b in e["bullets"]]
    if cv.get("projects"):
        out.append(("heading", "Projects"))
        for p in cv["projects"]:
            out.append(("title", p["name"]))
            meta = " | ".join(x for x in (p.get("label", ""), p.get("url", "")) if x)
            if meta:
                out.append(("meta", meta))
            out += [("bullet", b) for b in p["bullets"]]
    if cv.get("education"):
        out.append(("heading", "Education"))
        for e in cv["education"]:
            out += [("title", f"{e['degree']}, {e['school']}"),
                    ("meta", " | ".join(x for x in (_span(e), e.get("grade", ""), e.get("status", "")) if x))]
            out += [("bullet", h) for h in e.get("highlights", [])[:3]]
    if cv.get("languages"):
        out += [("heading", "Languages"), ("text", ", ".join(cv["languages"]))]
    return [(k, t) for k, t in out if t]


def to_docx(cv: dict, path: str | Path) -> Path:
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    for kind, t in blocks(cv):
        if kind == "name":
            r = doc.add_paragraph().add_run(t); r.bold = True; r.font.size = Pt(20)
        elif kind == "headline":
            r = doc.add_paragraph().add_run(t); r.font.size = Pt(12)
        elif kind == "heading":
            doc.add_heading(t, level=1)
        elif kind == "title":
            r = doc.add_paragraph().add_run(t); r.bold = True
        elif kind == "meta":
            r = doc.add_paragraph().add_run(t); r.italic = True
        elif kind == "bullet":
            doc.add_paragraph(t, style="List Bullet")
        else:
            doc.add_paragraph(t)
    path = Path(path)
    doc.save(path)
    return path


def _font_paths():
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for reg, bold in ((win / "arial.ttf", win / "arialbd.ttf"),
                      (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))):
        if reg.exists() and bold.exists():
            return reg, bold
    return None


def to_pdf(cv: dict, path: str | Path) -> Path:
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_margins(18, 15, 18)
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    fonts = _font_paths()
    if fonts:
        pdf.add_font("cv", "", str(fonts[0])); pdf.add_font("cv", "B", str(fonts[1]))
        fam, clean = "cv", (lambda s: s)
    else:   # core font: Latin-1 only
        fam, clean = "Helvetica", (lambda s: s.replace("–", "-").replace("’", "'").encode("latin-1", "replace").decode("latin-1"))
    w = pdf.w - pdf.l_margin - pdf.r_margin
    for kind, t in blocks(cv, PDF_CONTACT):
        t = clean(t)
        if kind == "name":
            pdf.set_font(fam, "B", 20); pdf.multi_cell(w, 9, t)
        elif kind == "headline":
            pdf.set_font(fam, "", 12); pdf.multi_cell(w, 6, t)
        elif kind == "contact":
            pdf.set_font(fam, "", 9.5); pdf.multi_cell(w, 5, t); pdf.ln(2)
        elif kind == "heading":
            pdf.ln(2); pdf.set_font(fam, "B", 12.5); pdf.multi_cell(w, 7, t.upper())
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + w, pdf.get_y()); pdf.ln(1.5)
        elif kind == "title":
            pdf.set_font(fam, "B", 10.5); pdf.multi_cell(w, 5.5, t)
        elif kind == "meta":
            pdf.set_font(fam, "", 9.5); pdf.multi_cell(w, 5, t)
        elif kind == "bullet":
            pdf.set_font(fam, "", 10); pdf.set_x(pdf.l_margin + 4); pdf.multi_cell(w - 4, 5, "- " + t)   # plain dash: every parser reads it
        else:
            pdf.set_font(fam, "", 10); pdf.multi_cell(w, 5, t)
    path = Path(path)
    pdf.output(str(path))
    return path

"""T13: speculative applications. For each target: a tailored CV (DOCX + PDF) and a short email, checked, saved for review.

    python -m apply_agent.outreach            # prepare everything in out/outreach/
Nothing is sent here. Sending is a separate step that needs a yes per target.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

from .ats import check
from .daily import env
from .llm import generate_json
from .profile import load
from .render import to_docx, to_pdf
from .verify import check_text
from .writer import write

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "outreach"

EMAIL_SCHEMA = {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]}
EMAIL_PROMPT = """Write a short speculative application email (120-170 words) from a final-year AI student to {company}.
There is no open posting: ask whether they would consider an internship ({role}), in Cairo or remote.
Rules: use only facts from CANDIDATE. About the company use ONLY this: "{about}". Do not praise or describe the company beyond it.
Mention 2 concrete, relevant things the candidate did, with their real numbers. For team projects, only the candidate's part.
Plain, polite, confident English. No placeholders, no "Dear Hiring Manager" if a name is unknown: use "Hello {company} team,".
End with: the CV is attached, and links to the GitHub profile and Midan. Sign with the candidate's name and phone.

CANDIDATE:
{candidate}
"""


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def email_for(profile, target: dict, cv: dict, tries: int = 3) -> tuple[dict, list[str]]:
    facts = {"name": profile.contact.name, "phone": profile.contact.phone, "github": profile.contact.github,
             "website": profile.contact.website, "summary": cv["summary"],
             "experience": [{"role": e["role"], "org": e["org"], "bullets": e["bullets"]} for e in cv["experience"]],
             "projects": [{"name": p["name"], "team": p.get("label", ""), "bullets": p["bullets"]} for p in cv["projects"]],
             "education": [e["degree"] + ", " + e["school"] for e in cv["education"]]}
    prompt = EMAIL_PROMPT.format(company=target["name"], role=target["focus"]["role"], about=target["about"],
                                 candidate=json.dumps(facts, ensure_ascii=False))
    skills = target["focus"]["required"] + target["focus"].get("nice", [])
    feedback, problems = "", []
    for _ in range(tries):
        mail = generate_json(prompt + feedback, EMAIL_SCHEMA, temperature=0.3)
        problems = check_text(mail["body"] + " " + mail["subject"], profile, skills, own_only=False)
        if not problems:
            return mail, []
        feedback = "\n\nYOUR LAST EMAIL BROKE THE RULES. Fix:\n- " + "\n- ".join(problems)
    return mail, problems


def prepare(only: list[str] = ()) -> list[dict]:
    env()
    profile = load(ROOT / "profile.yaml")
    targets = yaml.safe_load((ROOT / "targets.yaml").read_text(encoding="utf-8"))["targets"]
    rows = []
    for i, t in enumerate(targets, 1):
        if only and slug(t["name"]) not in only:
            continue
        d = OUT / f"{i:02d}-{slug(t['name'])}"
        d.mkdir(parents=True, exist_ok=True)
        if (d / "status.json").exists():
            rows.append(json.loads((d / "status.json").read_text(encoding="utf-8"))); continue
        posting = {"title": t["focus"]["role"], "company": t["name"], "level": "intern", "location": "Cairo, Egypt",
                   "min_degree": "bachelor", "required": t["focus"]["required"], "nice": t["focus"].get("nice", [])}
        cv, log = write(profile, posting)
        stem = f"Amr-Alaa-CV-{slug(t['name'])}"
        ats = check(to_pdf(cv, d / f"{stem}.pdf"), cv, posting)
        to_docx(cv, d / f"{stem}.docx")
        mail, mail_problems = email_for(profile, t, cv)
        (d / "email.txt").write_text(f"To: {t.get('contact') or '(find the address: see README)'}\nSubject: {mail['subject']}\n\n{mail['body']}\n", encoding="utf-8")
        row = {"n": i, "name": t["name"], "kind": t["kind"], "dir": d.name, "cv_tries": log["tries"], "cv_fallback": log["fallback"],
               "cv_problems": log["problems"][-1], "email_problems": mail_problems, "ats_sections": ats["sections"],
               "top_third": round(ats["top_third"], 2), "projects": [p["name"] for p in cv["projects"]], "status": "ready for review"}
        (d / "status.json").write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding="utf-8")
        rows.append(row)
        print(f"{i:02d} {t['name']}: cv tries {log['tries']}, email problems {len(mail_problems)}, ats {ats['sections']}", flush=True)
    return rows


if __name__ == "__main__":
    rows = prepare(sys.argv[1:])
    print(f"{len(rows)} prepared in {OUT}")

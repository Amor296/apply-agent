"""T4: write a CV tailored to one posting. The model picks and rewrites; code copies the facts; verify.py checks."""
from __future__ import annotations

import json

from .llm import generate_json
from .matcher import _find, match
from .profile import Profile
from .skills import groups
from .verify import check_cv

SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "summary": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string"}},
        "experience": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "bullets": {"type": "array", "items": {"type": "string"}}}, "required": ["id", "bullets"]}},
        "projects": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "bullets": {"type": "array", "items": {"type": "string"}}}, "required": ["id", "bullets"]}},
    },
    "required": ["headline", "summary", "skills", "experience", "projects"],
}

PROMPT = """You tailor a CV to one job posting. Hard rules:
1. Use ONLY facts in the PROFILE below. Never add a number, tool, skill, employer, result or responsibility that is not there.
2. You may rephrase a bullet to use the posting's words, but only when the profile text supports it.
3. Team projects: code adds "My part: ..." as the first bullet. Your bullets describe the team project in neutral words ("The team built ...").
   The headline, summary and skills must only use what the candidate did alone or in my_part, never a teammate's part.
4. Pick the experience items and 2 to 4 projects that best match the posting. Put the best first. Keep each item to 2-4 bullets.
5. skills: pick from the PROFILE skills only, posting-relevant first, at most 18.
6. headline: a short title from the candidate's real roles and degree (e.g. "AI student and full-stack developer"). summary: 2-3 sentences, facts only.
Return ids exactly as given (E0, P3, ...).

POSTING:
{posting}

PROFILE:
{profile}
"""


def pool(profile: Profile) -> dict:
    return {
        "experience": {f"E{i}": {"role": e.role, "org": e.org, "kind": e.kind, "bullets": e.bullets} for i, e in enumerate(profile.experience)},
        "projects": {f"P{i}": {"name": p.name, "team": p.team, "my_part": p.my_part, "description": p.description,
                               "languages": p.languages, "tags": p.tags, "bullets": p.bullets} for i, p in enumerate(profile.projects)},
        "skills": sorted({s for g in profile.skills.values() for s in g}),
        "education": [{"school": e.school, "degree": e.degree, "highlights": e.highlights} for e in profile.education],
    }


def assemble(raw: dict, profile: Profile) -> dict:
    """Copy facts from the profile by id; drop unknown ids."""
    cv = {"name": profile.contact.name, "contact": profile.contact.model_dump(), "headline": raw["headline"],
          "summary": raw["summary"], "skills": raw["skills"], "experience": [], "projects": [],
          "education": [e.model_dump() for e in profile.education],
          "languages": [f"{l.name} ({l.level})" for l in profile.spoken_languages]}
    for it in raw["experience"]:
        i = int(it["id"][1:]) if it["id"][1:].isdigit() else -1
        if it["id"].startswith("E") and 0 <= i < len(profile.experience):
            e = profile.experience[i]
            cv["experience"].append({"id": it["id"], "role": e.role, "org": e.org, "start": e.start, "end": e.end, "bullets": it["bullets"]})
    for it in raw["projects"]:
        i = int(it["id"][1:]) if it["id"][1:].isdigit() else -1
        if it["id"].startswith("P") and 0 <= i < len(profile.projects):
            p = profile.projects[i]
            bullets = it["bullets"]
            if p.team:   # what the candidate did comes first, in the profile's own words
                bullets = [f"My part: {p.my_part}"] + [b for b in bullets if not b.startswith("My part")]
            cv["projects"].append({"id": it["id"], "name": p.name, "url": p.url, "team": p.team,
                                   "label": f"Team project with {', '.join(p.team)}" if p.team else "", "bullets": bullets})
    return cv


def fallback(cv: dict, profile: Profile, posting_skills: list[str]) -> dict:
    """Last resort: any bullet that still fails goes back to the profile's own words."""
    from .verify import check_text
    for sec, src in (("experience", profile.experience), ("projects", profile.projects)):
        for item in cv[sec]:
            orig = src[int(item["id"][1:])]
            original = ([orig.my_part] if getattr(orig, "my_part", "") else []) + orig.bullets
            item["bullets"] = [b if b.startswith("My part:") or not check_text(b, profile, posting_skills)
                               else (original[k] if k < len(original) else "") for k, b in enumerate(item["bullets"])]
            item["bullets"] = [b for b in item["bullets"] if b]
    for k in ("headline", "summary"):
        if check_text(cv[k], profile, posting_skills, own_only=True):
            cv[k] = profile.contact.title if k == "headline" else ""
    from .matcher import _sources
    own = _sources(profile, own_only=True)
    cv["skills"] = [s for s in cv["skills"] if _find(s, own)]
    return cv


def write(profile: Profile, posting: dict, tries: int = 3) -> tuple[dict, dict]:
    posting_skills = [s for g in groups(posting.get("required", [])) for s in g] + list(posting.get("nice", []))
    m = match(profile, posting)
    brief = {"title": posting.get("title"), "required": posting.get("required"), "nice": posting.get("nice"),
             "profile_has": [r.found for r in m.required + m.nice if r.found], "profile_lacks": m.missing}
    prompt = PROMPT.format(posting=json.dumps(brief, ensure_ascii=False), profile=json.dumps(pool(profile), ensure_ascii=False))
    log = {"tries": 0, "problems": [], "fallback": False}
    feedback = ""
    for _ in range(tries):
        log["tries"] += 1
        cv = assemble(generate_json(prompt + feedback, SCHEMA, temperature=0.2), profile)
        problems = check_cv(cv, profile, posting_skills)
        log["problems"].append(problems)
        if not problems:
            return cv, log
        feedback = "\n\nYOUR LAST ANSWER BROKE THE RULES. Fix these and answer again:\n- " + "\n- ".join(problems)
    log["fallback"] = True
    cv = fallback(cv, profile, posting_skills)
    log["problems"].append(check_cv(cv, profile, posting_skills))
    return cv, log


def generic(profile: Profile) -> dict:
    """The one-size CV a student sends everywhere: every job, the first 4 projects, all skills."""
    return {"headline": profile.contact.title, "summary": "",
            "skills": sorted({s for g in profile.skills.values() for s in g}),
            "experience": [{"role": e.role, "org": e.org, "start": e.start, "end": e.end, "bullets": e.bullets} for e in profile.experience],
            "projects": [{"name": p.name, "url": p.url, "label": f"Team project with {', '.join(p.team)}" if p.team else "",
                          "bullets": ([f"My part: {p.my_part}"] if p.my_part else []) + p.bullets} for p in profile.projects[:4]],
            "education": [e.model_dump() for e in profile.education],
            "contact": profile.contact.model_dump(), "name": profile.contact.name,
            "languages": [f"{l.name} ({l.level})" for l in profile.spoken_languages]}


def text_of(cv: dict) -> str:
    parts = [cv.get("headline", ""), cv.get("summary", ""), ", ".join(cv.get("skills", []))]
    for sec in ("experience", "projects"):
        for it in cv.get(sec, []):
            parts += [it.get("role", ""), it.get("org", ""), it.get("name", ""), *it.get("bullets", [])]
    for e in cv.get("education", []):
        parts += [e.get("degree", ""), *e.get("highlights", [])]
    return "\n".join(p for p in parts if p)


def coverage(cv: dict, posting: dict) -> float:
    """Share of the posting's required items that the CV text names (as an ATS keyword filter sees it)."""
    req = groups(posting.get("required", []))
    if not req:
        return 1.0
    src = [("cv", text_of(cv).replace("-", " ").lower())]
    return sum(any(_find(o, src) for o in g) for g in req) / len(req)

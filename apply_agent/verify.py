"""Rule R1: nothing in a CV may go beyond the profile. Pure code, no model."""
from __future__ import annotations

import re

from .matcher import _find, _sources
from .profile import Profile
from .skills import _table, canon

NUM = re.compile(r"(?<![\w.])\d[\d,.]*\+?%?")


def _num(s: str) -> str:
    return s.rstrip("+%.,").replace(",", "")


def profile_numbers(profile: Profile) -> set[str]:
    text = " ".join(t for _, t in _sources(profile))
    text += " " + " ".join(f"{x.start} {x.end}" for x in [*profile.experience, *profile.education])
    text += " " + profile.contact.phone   # the candidate's own phone number is a fact too
    return {_num(n) for n in NUM.findall(text)}


def known_skills(extra: list[str] = ()) -> set[str]:
    """Every skill name the checker recognises: the alias table plus the posting's own skills."""
    return set(_table()) | {canon(s) for s in extra}


def check_text(text: str, profile: Profile, posting_skills: list[str], own_only: bool = False) -> list[str]:
    problems = []
    nums = profile_numbers(profile)
    for n in NUM.findall(text):
        if _num(n) and _num(n) not in nums:
            problems.append(f"number {n} is not in the profile")
    sources = _sources(profile, own_only)
    low = " " + re.sub(r"[^a-z0-9+#/.]+", " ", re.sub(r"[.,;:](\s|$)", " ", text.lower())) + " "
    for skill in sorted(known_skills(posting_skills), key=len, reverse=True):
        if len(skill) < 2 or f" {skill} " not in low:
            continue
        if not _find(skill, sources):
            problems.append(f"skill '{skill}' is not backed by the candidate's own work" if own_only else f"skill '{skill}' is not backed by the profile")
    return problems


def check_cv(cv: dict, profile: Profile, posting_skills: list[str]) -> list[str]:
    problems = []
    own = [cv.get("headline", ""), cv.get("summary", "")]   # claims about the candidate: own work only
    texts = []
    for sec in ("experience", "projects"):
        for item in cv.get(sec, []):
            texts += item.get("bullets", [])
            if sec == "projects" and item.get("team"):
                if "team" not in item.get("label", "").lower():
                    problems.append(f"team project {item['name']} is not labelled as a team project")
                if not item.get("bullets") or not item["bullets"][0].startswith("My part:"):
                    problems.append(f"team project {item['name']} does not start with 'My part:'")
    for t in own:
        problems += [f"{p} (in: {t[:60]})" for p in check_text(t, profile, posting_skills, own_only=True)]
    for t in texts:
        problems += [f"{p} (in: {t[:60]})" for p in check_text(t, profile, posting_skills)]
    own_src = _sources(profile, own_only=True)
    have = {canon(s) for g in profile.skills.values() for s in g} | \
        {canon(l) for p in profile.projects if not p.team for l in p.languages}
    for s in cv.get("skills", []):
        if canon(s) not in have and not _find(s, own_src):
            problems.append(f"skills section lists '{s}', not shown in the candidate's own work")
    return problems
